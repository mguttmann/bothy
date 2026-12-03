// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// Followups implements app.FollowupRepository: the rows of run_followups (M2-11). It is safe for
// concurrent use.
type Followups struct{ store }

// NewFollowups returns the follow-up store over pool, a pool of bothy_app.
func NewFollowups(pool *pg.Pool) *Followups { return &Followups{store{pool: pool}} }

// Compile-time check: Followups is the outgoing port of the follow-up rows.
var _ app.FollowupRepository = (*Followups)(nil)

// followupRow is the shape every follow-up query returns.
type followupRow struct {
	RunID, MessageID pgtype.UUID
	State            string
}

// toFollowup converts a row of run_followups.
func toFollowup(r followupRow) app.FollowupRow {
	return app.FollowupRow{RunID: pg.IDOf(r.RunID), MessageID: pg.IDOf(r.MessageID), State: lifecycle.FollowupState(r.State)}
}

// InsertFollowup implements app.FollowupRepository. Errors: internal outside a unit of work.
func (r *Followups) InsertFollowup(ctx context.Context, runID, messageID ids.ID) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	return mapError(q.InsertFollowup(ctx, sqlcgen.InsertFollowupParams{RunID: pg.UUID(runID), MessageID: pg.UUID(messageID)}),
		"inserting a follow-up")
}

// LockOpenFollowups implements app.FollowupRepository. Errors: internal outside a unit of work.
func (r *Followups) LockOpenFollowups(ctx context.Context, runID ids.ID) ([]app.FollowupRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockOpenFollowups(ctx, pg.UUID(runID))
	if err != nil {
		return nil, mapError(err, "locking the open follow-ups of a run")
	}
	out := make([]app.FollowupRow, len(rows))
	for i, row := range rows {
		out[i] = toFollowup(followupRow(row))
	}
	return out, nil
}

// RunFollowups implements app.FollowupRepository.
func (r *Followups) RunFollowups(ctx context.Context, runID ids.ID) ([]app.FollowupRow, error) {
	rows, err := r.read(ctx).RunFollowups(ctx, pg.UUID(runID))
	if err != nil {
		return nil, mapError(err, "reading the follow-ups of a run")
	}
	out := make([]app.FollowupRow, len(rows))
	for i, row := range rows {
		out[i] = toFollowup(followupRow(row))
	}
	return out, nil
}

// FollowupStatesOf implements app.FollowupRepository; an empty list reads nothing.
func (r *Followups) FollowupStatesOf(ctx context.Context, runID ids.ID, messageIDs []ids.ID) ([]app.FollowupRow, error) {
	if len(messageIDs) == 0 {
		return nil, nil
	}
	rows, err := r.read(ctx).FollowupStatesOf(ctx, sqlcgen.FollowupStatesOfParams{RunID: pg.UUID(runID), MessageIds: pg.UUIDs(messageIDs)})
	if err != nil {
		return nil, mapError(err, "reading follow-up states")
	}
	out := make([]app.FollowupRow, len(rows))
	for i, row := range rows {
		out[i] = toFollowup(followupRow(row))
	}
	return out, nil
}

// LockFollowup implements app.FollowupRepository. Errors: internal outside a unit of work.
func (r *Followups) LockFollowup(ctx context.Context, runID, messageID ids.ID) (app.FollowupRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.FollowupRow{}, false, err
	}
	row, err := q.LockFollowup(ctx, sqlcgen.LockFollowupParams{RunID: pg.UUID(runID), MessageID: pg.UUID(messageID)})
	if isNoRows(err) {
		return app.FollowupRow{}, false, nil
	}
	if err != nil {
		return app.FollowupRow{}, false, mapError(err, "locking a follow-up")
	}
	return toFollowup(followupRow(row)), true, nil
}

// SetFollowupStates implements app.FollowupRepository; an empty list writes nothing. Errors:
// internal outside a unit of work.
func (r *Followups) SetFollowupStates(ctx context.Context, runID ids.ID, messageIDs []ids.ID, state lifecycle.FollowupState, at time.Time) error {
	if len(messageIDs) == 0 {
		return nil
	}
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	return mapError(q.SetFollowupStates(ctx, sqlcgen.SetFollowupStatesParams{State: string(state), UpdatedAt: ts(at), RunID: pg.UUID(runID), MessageIds: pg.UUIDs(messageIDs)}),
		"storing follow-up states")
}

// MoveFollowups implements app.FollowupRepository; an empty list writes nothing. Errors: internal
// outside a unit of work.
func (r *Followups) MoveFollowups(ctx context.Context, fromRunID, toRunID ids.ID, messageIDs []ids.ID, at time.Time) error {
	if len(messageIDs) == 0 {
		return nil
	}
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	return mapError(q.MoveFollowups(ctx, sqlcgen.MoveFollowupsParams{ToRunID: pg.UUID(toRunID), UpdatedAt: ts(at), FromRunID: pg.UUID(fromRunID), MessageIds: pg.UUIDs(messageIDs)}),
		"moving follow-ups")
}

// FollowupOfMessage implements app.FollowupRepository.
func (r *Followups) FollowupOfMessage(ctx context.Context, messageID ids.ID) (app.FollowupRow, bool, error) {
	row, err := r.read(ctx).FollowupOfMessage(ctx, pg.UUID(messageID))
	if isNoRows(err) {
		return app.FollowupRow{}, false, nil
	}
	if err != nil {
		return app.FollowupRow{}, false, mapError(err, "reading the follow-up of a message")
	}
	return toFollowup(followupRow(row)), true, nil
}

// RaiseRunVersion implements app.Repository: version + 1 of the run. Errors: not_found for an
// unknown run, internal outside a unit of work.
func (r *Runs) RaiseRunVersion(ctx context.Context, id ids.ID) (int64, error) {
	q, err := r.write(ctx)
	if err != nil {
		return 0, err
	}
	v, err := q.RaiseRunVersion(ctx, pg.UUID(id))
	if isNoRows(err) {
		return 0, errs.New(errs.CodeNotFound, "runs: the run of a follow-up is gone")
	}
	return v, mapError(err, "raising the version of a run")
}

// LockActiveRunOfThread implements app.Repository. Errors: internal outside a unit of work.
func (r *Runs) LockActiveRunOfThread(ctx context.Context, threadID ids.ID) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.LockActiveRunOfThread(ctx, pg.UUID(threadID))
	return one(row, err, "locking the active run of a thread")
}

// LockActiveRunsOfMessage implements app.Repository. Errors: internal outside a unit of work.
func (r *Runs) LockActiveRunsOfMessage(ctx context.Context, messageID ids.ID) ([]app.RunRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockActiveRunsOfMessage(ctx, pg.UUID(messageID))
	return runs(rows, err, "locking the active runs of a message")
}

// isNoRows reports the error of a :one query without a row.
func isNoRows(err error) bool { return errors.Is(err, pgx.ErrNoRows) }
