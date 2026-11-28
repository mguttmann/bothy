// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"

	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// Compile-time check: Repository is the outgoing port of the run-context reads as well (M2-13).
var _ app.ContextRepository = (*Repository)(nil)

// EarlierSessionRun implements app.ContextRepository with the one statement EarlierSessionRun;
// outside a unit of work it reads on the pool.
func (r *Repository) EarlierSessionRun(ctx context.Context, row app.RunRow, sessionID ids.ID) (bool, ids.ID, error) {
	got, err := r.read(ctx).EarlierSessionRun(ctx, sqlcgen.EarlierSessionRunParams{ThreadID: pg.UUID(row.ThreadID), AgentID: pg.UUID(row.AgentID),
		SessionID: pg.UUID(sessionID), RunID: pg.UUID(row.ID), QueuedAt: pgtype.Timestamptz{Time: row.QueuedAt, Valid: true}})
	if err != nil {
		return false, ids.ID{}, mapError(err, "reading the earlier runs of a session")
	}
	return got.Used, pg.IDOf(got.TriggerMessageID), nil
}

// DeliveredFollowups implements app.ContextRepository; an empty list reads nothing.
func (r *Repository) DeliveredFollowups(ctx context.Context, threadID, sessionID ids.ID, messageIDs []ids.ID) ([]ids.ID, error) {
	if len(messageIDs) == 0 {
		return []ids.ID{}, nil
	}
	rows, err := r.read(ctx).DeliveredFollowupsOfSession(ctx, sqlcgen.DeliveredFollowupsOfSessionParams{ThreadID: pg.UUID(threadID),
		SessionID: pg.UUID(sessionID), MessageIds: pg.UUIDs(messageIDs)})
	if err != nil {
		return nil, mapError(err, "reading the delivered follow-ups of a session")
	}
	out := make([]ids.ID, 0, len(rows))
	for _, id := range rows {
		out = append(out, pg.IDOf(id))
	}
	return out, nil
}

// SessionFeeders implements app.ContextRepository; a NULL principal is the zero ID.
func (r *Repository) SessionFeeders(ctx context.Context, row app.RunRow, sessionID ids.ID) ([]ids.ID, error) {
	rows, err := r.read(ctx).SessionFeeders(ctx, sqlcgen.SessionFeedersParams{ThreadID: pg.UUID(row.ThreadID), AgentID: pg.UUID(row.AgentID),
		SessionID: pg.UUID(sessionID), RunID: pg.UUID(row.ID), QueuedAt: pgtype.Timestamptz{Time: row.QueuedAt, Valid: true}})
	if err != nil {
		return nil, mapError(err, "reading the record of the earlier runs of a session")
	}
	out := make([]ids.ID, 0, len(rows))
	for _, p := range rows {
		var id ids.ID
		if p.Valid {
			id = pg.IDOf(p)
		}
		out = append(out, id)
	}
	return out, nil
}
