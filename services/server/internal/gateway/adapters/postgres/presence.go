// SPDX-License-Identifier: Apache-2.0

// Package postgres implements the outgoing ports of the gateway across several api nodes over
// PostgreSQL (M7-17, R-DM-51): the presence writer's store and the presence reader over the table
// gateway_presence, which only the gateway reads and writes (03 principle 12, ADR 0050), and the
// sender of the gateway signals on the channel ephemeral.
package postgres

import (
	"context"
	"errors"
	"strings"
	"time"

	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/gateway/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/presence"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// PresenceStore implements app.PresenceStore over gateway_presence and gateway_presence_nodes. It
// is safe for concurrent use.
type PresenceStore struct {
	pool *pg.Pool
	uow  txn.UnitOfWork
}

// Compile-time check.
var _ app.PresenceStore = (*PresenceStore)(nil)

// NewPresenceStore returns the store over pool; uow is the unit of work of platform/pg the flush
// writes in (R-AR-06: only platform/pg opens and ends transactions).
func NewPresenceStore(pool *pg.Pool, uow txn.UnitOfWork) *PresenceStore {
	return &PresenceStore{pool: pool, uow: uow}
}

// Flush implements app.PresenceStore in one unit of work: the refresh of the node row, the upsert
// of the changed rows (all rows when the node row was missing) and the delete of the gone ones,
// then the delete of the stale nodes with their rows. Errors: those of the unit of work, which
// rolls back.
func (s *PresenceStore) Flush(ctx context.Context, f app.PresenceFlush) error {
	return s.uow.Do(ctx, func(ctx context.Context) error {
		return flushPresence(ctx, sqlcgen.New(pg.Querier(ctx, s.pool)), f)
	})
}

// flushPresence runs the statements of Flush on q.
func flushPresence(ctx context.Context, q *sqlcgen.Queries, f app.PresenceFlush) error {
	at := pgtype.Timestamptz{Time: f.At, Valid: true}
	created, err := q.TouchPresenceNode(ctx, sqlcgen.TouchPresenceNodeParams{NodeID: pg.UUID(f.Node), At: at})
	if err != nil {
		return err
	}
	// A missing node row means the rows of the node may be missing too (a crash of the database
	// empties both UNLOGGED tables, a stale node lost its rows): all of them again, as at the
	// periodic full flush.
	full := f.Full || created
	upsert := f.Changed
	if full {
		upsert = f.Rows
	}
	if err := upsertPresence(ctx, q, f.Node, upsert, at); err != nil {
		return err
	}
	staleBefore := pgtype.Timestamptz{Time: f.StaleBefore, Valid: true}
	switch {
	case full:
		err = q.DeleteOtherPresence(ctx, sqlcgen.DeleteOtherPresenceParams{NodeID: pg.UUID(f.Node), SessionIds: sessionsOf(f.Rows)})
		if err == nil {
			err = q.DeleteOrphanPresence(ctx, staleBefore)
		}
	case len(f.Gone) > 0:
		err = q.DeleteGonePresence(ctx, sqlcgen.DeleteGonePresenceParams{NodeID: pg.UUID(f.Node), SessionIds: uuids(f.Gone)})
	}
	if err != nil {
		return err
	}
	stale, err := q.DeleteStaleNodes(ctx, staleBefore)
	if err != nil || len(stale) == 0 {
		return err
	}
	return q.DeleteNodesPresence(ctx, stale)
}

// upsertPresence writes rows of node with updated_at at; nothing without rows.
func upsertPresence(ctx context.Context, q *sqlcgen.Queries, node ids.ID, rows []app.PresenceRow, at pgtype.Timestamptz) error {
	if len(rows) == 0 {
		return nil
	}
	p := sqlcgen.UpsertPresenceParams{NodeID: pg.UUID(node), At: at, SessionIds: sessionsOf(rows)}
	for _, r := range rows {
		p.PrincipalIds = append(p.PrincipalIds, pg.UUID(r.PrincipalID))
		p.DeviceIds = append(p.DeviceIds, pg.UUID(r.DeviceID))
		p.Focus = append(p.Focus, uuidArray(r.Focus))
		p.Idle = append(p.Idle, r.Idle)
	}
	return q.UpsertPresence(ctx, p)
}

// sessionsOf returns the gateway sessions of rows.
func sessionsOf(rows []app.PresenceRow) []pgtype.UUID {
	out := make([]pgtype.UUID, 0, len(rows))
	for _, r := range rows {
		out = append(out, pg.UUID(r.SessionID))
	}
	return out
}

// uuids returns list as pgtype.UUID.
func uuids(list []ids.ID) []pgtype.UUID {
	out := make([]pgtype.UUID, 0, len(list))
	for _, id := range list {
		out = append(out, pg.UUID(id))
	}
	return out
}

// DeleteNode implements app.PresenceStore in one unit of work.
func (s *PresenceStore) DeleteNode(ctx context.Context, node ids.ID) error {
	return s.uow.Do(ctx, func(ctx context.Context) error {
		q := sqlcgen.New(pg.Querier(ctx, s.pool))
		if err := q.DeleteNodePresence(ctx, pg.UUID(node)); err != nil {
			return err
		}
		return q.DeletePresenceNode(ctx, pg.UUID(node))
	})
}

// uuidArray returns the PostgreSQL array literal of list, for example {a,b}; {} when empty.
func uuidArray(list []ids.ID) string {
	var b strings.Builder
	b.WriteByte('{')
	for i, id := range list {
		if i > 0 {
			b.WriteByte(',')
		}
		b.WriteString(id.String())
	}
	b.WriteByte('}')
	return b.String()
}

// PresenceView implements the kernel port presence.View over gateway_presence (13 12 point 4,
// R-DM-51): the presence of every api node for the decision of the consumer push in a process
// without the hub of those connections (role worker, and role all with cluster.mode multi). It
// answers exactly what the hub's view answers for the same connections: per person one entry per
// device, the newest row of the device first; the rows of a node whose row in
// gateway_presence_nodes was not refreshed within cluster.presence_ttl are ignored. It is safe for
// concurrent use.
type PresenceView struct {
	pool *pg.Pool
	ttl  time.Duration
	clk  clock.Clock
}

// Compile-time check.
var _ presence.View = (*PresenceView)(nil)

// NewPresenceView returns the view over pool that ignores rows older than ttl
// (cluster.presence_ttl) at the time of clk (nil means clock.System()). Errors: a ttl that is not
// positive.
func NewPresenceView(pool *pg.Pool, ttl time.Duration, clk clock.Clock) (*PresenceView, error) {
	if pool == nil || ttl <= 0 {
		return nil, errors.New("postgres: the presence view needs the pool and a positive cluster.presence_ttl")
	}
	if clk == nil {
		clk = clock.System()
	}
	return &PresenceView{pool: pool, ttl: ttl, clk: clk}, nil
}

// Connections implements presence.View. People without a fresh row are absent; every returned
// slice is new. Errors: those of the database (the caller rolls its round back).
func (v *PresenceView) Connections(ctx context.Context, userIDs []ids.ID) (map[ids.ID][]presence.Connection, error) {
	out := map[ids.ID][]presence.Connection{}
	if len(userIDs) == 0 {
		return out, nil
	}
	people := make([]pgtype.UUID, 0, len(userIDs))
	for _, u := range userIDs {
		people = append(people, pg.UUID(u))
	}
	rows, err := sqlcgen.New(pg.Querier(ctx, v.pool)).PresenceOf(ctx, sqlcgen.PresenceOfParams{
		PrincipalIds: people, FreshAfter: pgtype.Timestamptz{Time: v.clk.Now().Add(-v.ttl), Valid: true},
	})
	if err != nil {
		return nil, err
	}
	seen := map[[2]ids.ID]bool{}
	for _, r := range rows {
		person, device := pg.IDOf(r.PrincipalID), pg.IDOf(r.DeviceID)
		if seen[[2]ids.ID{person, device}] {
			continue
		}
		seen[[2]ids.ID{person, device}] = true
		focus := make([]ids.ID, 0, len(r.FocusThreadIds))
		for _, f := range r.FocusThreadIds {
			focus = append(focus, pg.IDOf(f))
		}
		out[person] = append(out[person], presence.Connection{DeviceID: device, Focus: focus, Idle: r.Idle})
	}
	return out, nil
}

// SignalSender implements app.SignalSender with pg_notify on the pool, in its own statement. It is
// safe for concurrent use.
type SignalSender struct {
	pool *pg.Pool
}

// Compile-time check.
var _ app.SignalSender = (*SignalSender)(nil)

// NewSignalSender returns the sender over pool.
func NewSignalSender(pool *pg.Pool) *SignalSender { return &SignalSender{pool: pool} }

// Send implements app.SignalSender.
func (s *SignalSender) Send(ctx context.Context, payload []byte) error {
	return sqlcgen.New(s.pool).NotifyEphemeral(ctx, string(payload))
}
