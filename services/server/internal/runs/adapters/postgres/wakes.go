// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// Wakes implements app.WakeRepository: the rows of run_wakes and run_autonomy (AR-04). It is safe
// for concurrent use.
type Wakes struct{ store }

// NewWakes returns the wake-up store over pool, a pool of bothy_app.
func NewWakes(pool *pg.Pool) *Wakes { return &Wakes{store{pool: pool}} }

// Compile-time check: Wakes is the outgoing port of the wake-ups.
var _ app.WakeRepository = (*Wakes)(nil)

// InsertWake implements app.WakeRepository: the statement names the one idempotency key of 03
// run_wakes the wake-up falls under (an outage: run_wakes_outage_key; a recovery or a usage_limit
// request without an outage: run_wakes_recover_key; none for reason agent). No returned row means
// that key exists, which gives inserted false and no error; any other conflict (a colliding id) is
// an error.
func (r *Wakes) InsertWake(ctx context.Context, w app.NewWake) (app.WakeRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.WakeRow{}, false, err
	}
	p := sqlcgen.InsertWakeParams{
		ID: pg.UUID(w.ID), AgentID: pg.UUID(w.AgentID), ThreadID: pg.UUID(w.ThreadID), SourceRunID: pg.UUID(w.SourceRunID),
		TriggeredBy: pg.UUID(w.TriggeredBy), Kind: string(w.Kind), Condition: w.Condition, Label: w.Label, Reason: string(w.Reason),
		Outage: optionalInt4(w.Outage), NotBefore: ts(w.NotBefore), Deadline: ts(w.Deadline), State: string(w.State),
		StateReason: optionalText(w.StateReason), CreatedAt: ts(w.CreatedAt),
	}
	var row sqlcgen.RunWake
	switch {
	case p.Outage.Valid:
		row, err = q.InsertWakeOutage(ctx, sqlcgen.InsertWakeOutageParams(p))
	case w.Reason == wake.WakeReasonRecovery || w.Reason == wake.WakeReasonUsageLimit:
		row, err = q.InsertWakeRecovery(ctx, sqlcgen.InsertWakeRecoveryParams(p))
	default:
		row, err = q.InsertWake(ctx, p)
	}
	return oneWake(row, err, "inserting a wake-up")
}

// Wake implements app.WakeRepository.
func (r *Wakes) Wake(ctx context.Context, id ids.ID) (app.WakeRow, bool, error) {
	row, err := r.read(ctx).GetWake(ctx, pg.UUID(id))
	return oneWake(row, err, "reading a wake-up")
}

// LockWake implements app.WakeRepository.
func (r *Wakes) LockWake(ctx context.Context, id ids.ID) (app.WakeRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.WakeRow{}, false, err
	}
	row, err := q.LockWake(ctx, pg.UUID(id))
	return oneWake(row, err, "locking a wake-up")
}

// WakeByOutage implements app.WakeRepository.
func (r *Wakes) WakeByOutage(ctx context.Context, sourceRunID ids.ID, outage int) (app.WakeRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.WakeRow{}, false, err
	}
	row, err := q.WakeByOutage(ctx, sqlcgen.WakeByOutageParams{SourceRunID: pg.UUID(sourceRunID), Outage: optionalInt4(outage)})
	return oneWake(row, err, "reading the wake-up of an outage")
}

// WakeBySourceReason implements app.WakeRepository.
func (r *Wakes) WakeBySourceReason(ctx context.Context, sourceRunID ids.ID, reason wake.Reason) (app.WakeRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.WakeRow{}, false, err
	}
	row, err := q.WakeBySourceReason(ctx, sqlcgen.WakeBySourceReasonParams{SourceRunID: pg.UUID(sourceRunID), Reason: string(reason)})
	return oneWake(row, err, "reading the recovery wake-up of a run")
}

// PendingUsageWakeOfRun implements app.WakeRepository.
func (r *Wakes) PendingUsageWakeOfRun(ctx context.Context, sourceRunID ids.ID) (app.WakeRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.WakeRow{}, false, err
	}
	row, err := q.PendingUsageWakeOfRun(ctx, pg.UUID(sourceRunID))
	return oneWake(row, err, "reading the pending usage-limit wake-up of a run")
}

// UpdateWake implements app.WakeRepository.
func (r *Wakes) UpdateWake(ctx context.Context, w app.WakeWrite) (app.WakeRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.WakeRow{}, false, err
	}
	p := sqlcgen.UpdateWakeParams{
		State: string(w.State), StateReason: optionalText(w.StateReason), At: optionalTS(w.At), NotBefore: optionalTS(w.NotBefore),
		Deadline: optionalTS(w.Deadline), ClearFired: w.ClearFired, FiredRunID: pg.NullableUUID(w.FiredRunID),
		FiredIntoRunID: pg.NullableUUID(w.FiredIntoRunID), ID: pg.UUID(w.ID), Version: w.Version,
	}
	if w.ResultText != "" {
		p.ResultText = pgtype.Text{String: w.ResultText, Valid: true}
	}
	row, err := q.UpdateWake(ctx, p)
	return oneWake(row, err, "changing a wake-up")
}

// CountPendingWakes implements app.WakeRepository.
func (r *Wakes) CountPendingWakes(ctx context.Context, threadID ids.ID) (int, error) {
	n, err := r.read(ctx).CountPendingWakes(ctx, pg.UUID(threadID))
	return int(n), mapError(err, "counting the pending wake-ups of a thread")
}

// CountUsageWakes implements app.WakeRepository.
func (r *Wakes) CountUsageWakes(ctx context.Context, sourceRunID ids.ID) (int, error) {
	n, err := r.read(ctx).CountUsageWakes(ctx, pg.UUID(sourceRunID))
	return int(n), mapError(err, "counting the usage-limit wake-ups of a run")
}

// PendingWakesOfAgent implements app.WakeRepository.
func (r *Wakes) PendingWakesOfAgent(ctx context.Context, agentID ids.ID) ([]app.WakeRow, error) {
	rows, err := r.read(ctx).PendingWakesOfAgent(ctx, pg.UUID(agentID))
	return wakes(rows, err, "reading the pending wake-ups of an agent")
}

// ThreadWakes implements app.WakeRepository.
func (r *Wakes) ThreadWakes(ctx context.Context, threadID ids.ID, after *app.WakeKey, limit int) ([]app.WakeRow, error) {
	p := sqlcgen.ThreadWakesParams{ThreadID: pg.UUID(threadID), PageLimit: int32(min(limit, maxPageRows))} // #nosec G115 -- bounded by maxPageRows
	if after != nil {
		p.HasAfter, p.AfterCreatedAt, p.AfterID = true, ts(after.CreatedAt), pg.UUID(after.ID)
	} else {
		p.AfterCreatedAt, p.AfterID = ts(time.Time{}), pg.UUID(ids.ID{})
	}
	rows, err := r.read(ctx).ThreadWakes(ctx, p)
	return wakes(rows, err, "reading the wake-ups of a thread")
}

// ReadyWakesOfThread implements app.WakeRepository.
func (r *Wakes) ReadyWakesOfThread(ctx context.Context, threadID ids.ID, now time.Time) ([]ids.ID, error) {
	rows, err := r.read(ctx).ReadyWakesOfThread(ctx, sqlcgen.ReadyWakesOfThreadParams{ThreadID: pg.UUID(threadID), Now: ts(now)})
	if err != nil {
		return nil, mapError(err, "reading the ready wake-ups of a thread")
	}
	out := make([]ids.ID, len(rows))
	for i, id := range rows {
		out[i] = pg.IDOf(id)
	}
	return out, nil
}

// OverdueWakes implements app.WakeRepository.
func (r *Wakes) OverdueWakes(ctx context.Context, now time.Time, limit int) ([]ids.ID, error) {
	n, err := rowLimit(limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).OverdueWakes(ctx, sqlcgen.OverdueWakesParams{Now: ts(now), RowLimit: n})
	return idList(rows, err, "reading the overdue wake-ups")
}

// DueAtWakes implements app.WakeRepository.
func (r *Wakes) DueAtWakes(ctx context.Context, now time.Time, limit int) ([]ids.ID, error) {
	n, err := rowLimit(limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).DueAtWakes(ctx, sqlcgen.DueAtWakesParams{Now: ts(now), RowLimit: n})
	return idList(rows, err, "reading the due wake-ups")
}

// PendingWakeCounts implements app.WakeRepository.
func (r *Wakes) PendingWakeCounts(ctx context.Context) (map[wake.Kind]int64, error) {
	rows, err := r.read(ctx).PendingWakeCounts(ctx)
	if err != nil {
		return nil, mapError(err, "counting the pending wake-ups")
	}
	out := make(map[wake.Kind]int64, len(rows))
	for _, row := range rows {
		out[wake.Kind(row.Kind)] = row.N
	}
	return out, nil
}

// LockAutonomy implements app.WakeRepository.
func (r *Wakes) LockAutonomy(ctx context.Context, threadID, personID ids.ID) (wake.Autonomy, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return wake.Autonomy{}, false, err
	}
	row, err := q.LockAutonomy(ctx, sqlcgen.LockAutonomyParams{ThreadID: pg.UUID(threadID), PersonID: pg.UUID(personID)})
	if errors.Is(err, pgx.ErrNoRows) {
		return wake.Autonomy{}, false, nil
	}
	if err != nil {
		return wake.Autonomy{}, false, mapError(err, "locking the autonomy counts")
	}
	return wake.Autonomy{Chain: int(row.ChainCount), Idle: int(row.IdleCount), EndedReason: row.EndedReason.String}, true, nil
}

// SaveAutonomy implements app.WakeRepository.
func (r *Wakes) SaveAutonomy(ctx context.Context, threadID, personID ids.ID, a wake.Autonomy, at time.Time) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	err = q.SaveAutonomy(ctx, sqlcgen.SaveAutonomyParams{
		ThreadID: pg.UUID(threadID), PersonID: pg.UUID(personID), ChainCount: int32(min(a.Chain, maxCount)), // #nosec G115 -- bounded by maxCount
		IdleCount: int32(min(a.Idle, maxCount)), EndedReason: optionalText(a.EndedReason), UpdatedAt: ts(at), // #nosec G115 -- bounded by maxCount
	})
	return mapError(err, "saving the autonomy counts")
}

// ResetAutonomy implements app.WakeRepository.
func (r *Wakes) ResetAutonomy(ctx context.Context, threadID, personID ids.ID, at time.Time) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	err = q.ResetAutonomy(ctx, sqlcgen.ResetAutonomyParams{ThreadID: pg.UUID(threadID), PersonID: pg.UUID(personID), UpdatedAt: ts(at)})
	return mapError(err, "resetting the autonomy counts")
}

// The bounds of the integer conversions: a page is never larger, a count never higher (integer
// columns of 03 run_autonomy).
const (
	maxPageRows = 1 << 20
	maxCount    = 1<<31 - 1
)

// optionalInt4 is an integer column, NULL for 0.
func optionalInt4(v int) pgtype.Int4 {
	return pgtype.Int4{Int32: int32(min(v, maxCount)), Valid: v != 0} // #nosec G115 -- bounded by maxCount
}

// oneWake converts the result of a single-row query; no rows is found false.
func oneWake(row sqlcgen.RunWake, err error, what string) (app.WakeRow, bool, error) {
	if errors.Is(err, pgx.ErrNoRows) {
		return app.WakeRow{}, false, nil
	}
	if err != nil {
		return app.WakeRow{}, false, mapError(err, what)
	}
	return toWake(row), true, nil
}

// wakes converts a list result.
func wakes(rows []sqlcgen.RunWake, err error, what string) ([]app.WakeRow, error) {
	if err != nil {
		return nil, mapError(err, what)
	}
	out := make([]app.WakeRow, len(rows))
	for i, row := range rows {
		out[i] = toWake(row)
	}
	return out, nil
}

// toWake converts a row of run_wakes.
func toWake(row sqlcgen.RunWake) app.WakeRow {
	return app.WakeRow{
		ID: pg.IDOf(row.ID), AgentID: pg.IDOf(row.AgentID), ThreadID: pg.IDOf(row.ThreadID), SourceRunID: pg.IDOf(row.SourceRunID),
		TriggeredBy: pg.IDOf(row.TriggeredBy), Kind: wake.Kind(row.Kind), Reason: wake.Reason(row.Reason),
		State: wake.State(row.State), StateReason: row.StateReason.String, Condition: row.Condition, Label: row.Label,
		Outage: int(row.Outage.Int32), NotBefore: pg.TimeOf(row.NotBefore), Deadline: pg.TimeOf(row.Deadline), CreatedAt: pg.TimeOf(row.CreatedAt),
		EndedAt: pg.TimeOf(row.EndedAt), ResultText: row.ResultText, FiredRunID: pg.IDOf(row.FiredRunID), FiredIntoRunID: pg.IDOf(row.FiredIntoRunID),
		Version: row.Version,
	}
}
