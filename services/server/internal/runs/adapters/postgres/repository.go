// SPDX-License-Identifier: Apache-2.0

// Package postgres is the PostgreSQL adapter of the runs module (M2-05): the sqlc queries of the
// tables of runs (runs, run_steps, run_followups, message_components, interactions, run_wakes,
// run_autonomy, the team tables, run_feeders and run_answers) in queries/, the generated code in
// sqlcgen/ and one store type per store port of app over them: Runs, Bindings, Followups,
// Components, Contexts, Stats, Wakes and Teams (docs/spec/03-data-model.md section 4.8). Only this
// package runs SQL on them (03 principle 12). The tables have no channel_id; every read follows the
// visibility rule of docs/DECISIONS.md D-M2-05-9, which tools/lint/sql_visibility.yaml records per
// query.
//
// Example:
//
//	runs := postgres.NewRuns(pool)
//	row, inserted, err := runs.InsertRun(ctx, app.NewRun{...}) // inside a unit of work
package postgres

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	runsport "github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
)

// store is what every store type of this package shares: the pool and the choice between the
// ambient transaction and the pool. Reads join the ambient transaction of ctx or use the pool;
// writes need the ambient transaction.
type store struct {
	pool *pg.Pool
}

// Runs implements app.Repository: the rows of runs, run_steps, run_feeders and run_answers. It is
// safe for concurrent use.
type Runs struct{ store }

// NewRuns returns the run store over pool, a pool of bothy_app.
func NewRuns(pool *pg.Pool) *Runs { return &Runs{store{pool: pool}} }

// Compile-time check: Runs is the outgoing port of the run rows.
var _ app.Repository = (*Runs)(nil)

// Bindings implements app.RunBindings, the binding read of the acting-for resolution (M2-14). It
// is safe for concurrent use.
type Bindings struct{ store }

// NewBindings returns the binding read over pool, a pool of bothy_app.
func NewBindings(pool *pg.Pool) *Bindings { return &Bindings{store{pool: pool}} }

// Compile-time check: Bindings is the binding read of the acting-for resolution.
var _ app.RunBindings = (*Bindings)(nil)

// read returns the queries for a read: the ambient transaction of ctx or the pool.
func (r *store) read(ctx context.Context) *sqlcgen.Queries {
	return sqlcgen.New(pg.Querier(ctx, r.pool))
}

// write returns the queries for a write: only the ambient transaction of ctx, because every write
// of a run belongs to the unit of work that appends its events.
func (r *store) write(ctx context.Context) (*sqlcgen.Queries, error) {
	tx, err := pg.Tx(ctx)
	if err != nil {
		return nil, err
	}
	return sqlcgen.New(tx), nil
}

// InsertRun implements app.Repository. The run starts in queued with version 1 and queued_at =
// r.QueuedAt; no returned row means the thread has an active run (the ON CONFLICT of
// runs_thread_active_key), which gives inserted false and no error.
func (r *Runs) InsertRun(ctx context.Context, n app.NewRun) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.InsertRun(ctx, sqlcgen.InsertRunParams{
		ID: pg.UUID(n.ID), ThreadID: pg.UUID(n.ThreadID), AgentID: pg.UUID(n.AgentID), TriggerKind: n.TriggerKind,
		TriggeringMessageID: pg.NullableUUID(n.TriggeringMessageID), TriggeringCommandID: pg.NullableUUID(n.TriggeringCommandID),
		TriggeringInteractionID: pg.NullableUUID(n.TriggeringInteractionID), TriggeringWakeID: pg.NullableUUID(n.TriggeringWakeID),
		TriggeredBy:         pg.UUID(n.TriggeredBy),
		BillingModeExpected: n.BillingModeExpected, InvocationJti: pg.UUID(n.InvocationJTI), QueuedAt: ts(n.QueuedAt),
		InvocationHeldUntil: optionalTS(n.InvocationHeldUntil), StateReason: optionalText(n.StateReason),
	})
	return one(row, err, "inserting a run")
}

// Run implements app.Repository.
func (r *Runs) Run(ctx context.Context, id ids.ID) (app.RunRow, bool, error) {
	row, err := r.read(ctx).GetRun(ctx, pg.UUID(id))
	return one(row, err, "reading a run")
}

// RunBinding implements app.RunBindings (M2-14): the binding columns of
// the run id, read on the pool and never in the ambient transaction, because the authentication
// of a request runs before its unit of work and takes no lock. found is false for an unknown id.
func (r *Bindings) RunBinding(ctx context.Context, id ids.ID) (token.RunBinding, bool, error) {
	row, err := sqlcgen.New(r.pool).GetRunBinding(ctx, pg.UUID(id))
	if errors.Is(err, pgx.ErrNoRows) {
		return token.RunBinding{}, false, nil
	}
	if err != nil {
		return token.RunBinding{}, false, mapError(err, "reading the binding of a run")
	}
	return token.RunBinding{ID: pg.IDOf(row.ID), AgentID: pg.IDOf(row.AgentID), TriggeredBy: pg.IDOf(row.TriggeredBy),
		ThreadID: pg.IDOf(row.ThreadID), State: row.State}, true, nil
}

// InvocationKeyInUseSince implements KeyUse of the module instance: the time the oldest run was
// queued that is active (queued, running or waiting_input) or whose result is still accepted at now
// (lifecycle.ResultMaxAge after its end); inUse is false without one. Every token such a run may
// still present was signed at or after that time.
func (r *Bindings) InvocationKeyInUseSince(ctx context.Context, now time.Time) (since time.Time, inUse bool, err error) {
	at, err := sqlcgen.New(r.pool).OldestRunInUseSince(ctx, ts(now.Add(-lifecycle.ResultMaxAge)))
	if err != nil {
		return time.Time{}, false, mapError(err, "reading the oldest run with a token in use")
	}
	return at.Time, at.Valid, nil
}

// ActiveRunOfThread implements app.Repository.
func (r *Runs) ActiveRunOfThread(ctx context.Context, threadID ids.ID) (app.RunRow, bool, error) {
	row, err := r.read(ctx).ActiveRunOfThread(ctx, pg.UUID(threadID))
	return one(row, err, "reading the active run of a thread")
}

// CompletedRunOfAgent implements app.Repository: whether the agent completed a run in the thread.
func (r *Runs) CompletedRunOfAgent(ctx context.Context, threadID, agentID ids.ID) (bool, error) {
	ok, err := r.read(ctx).CompletedRunOfAgent(ctx, sqlcgen.CompletedRunOfAgentParams{ThreadID: pg.UUID(threadID), AgentID: pg.UUID(agentID)})
	if err != nil {
		return false, mapError(err, "reading the completed runs of an agent in a thread")
	}
	return ok, nil
}

// TransitionRun implements app.Repository: the compare-and-swap on state and version. No row
// with the id, w.From and w.Version gives changed false and no error; the row is then unchanged.
func (r *Runs) TransitionRun(ctx context.Context, w app.TransitionWrite) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	p := sqlcgen.TransitionRunParams{
		ToState: string(w.To), Reason: w.Reason, At: ts(w.At), ID: pg.UUID(w.ID),
		FromState: string(w.From), Version: w.Version, StartedJti: pg.NullableUUID(w.StartedJTI),
		BillingModeUsed: optionalText(w.BillingModeUsed), BillingEvidence: w.BillingEvidence, Model: optionalText(w.Model),
		StatusLine: optionalText(w.StatusLine), Metrics: w.Metrics, Summary: optionalText(w.Summary),
	}
	if w.Cost != nil {
		p.CostMicros = pgtype.Int8{Int64: w.Cost.Micros, Valid: true}
		p.Currency = pgtype.Text{String: w.Cost.Currency, Valid: true}
		p.CostIsEstimate = pgtype.Bool{Bool: w.Cost.IsEstimate, Valid: true}
	}
	row, err := q.TransitionRun(ctx, p)
	return one(row, err, "changing the state of a run")
}

// LockRun implements app.Repository: the row of id with its row lock for the rest of the unit of
// work (SELECT ... FOR UPDATE). Errors: internal outside a unit of work.
func (r *Runs) LockRun(ctx context.Context, id ids.ID) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.LockRun(ctx, pg.UUID(id))
	return one(row, err, "locking a run")
}

// LockRunForAnswer implements app.Repository (M2-19): thread, agent, state and end of the run id with
// a shared row lock (FOR SHARE) for the rest of the unit of work. Errors: internal outside a unit
// of work.
func (r *Runs) LockRunForAnswer(ctx context.Context, id ids.ID) (lifecycle.AnswerRun, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return lifecycle.AnswerRun{}, false, err
	}
	row, err := q.LockRunForAnswer(ctx, pg.UUID(id))
	if errors.Is(err, pgx.ErrNoRows) {
		return lifecycle.AnswerRun{}, false, nil
	}
	if err != nil {
		return lifecycle.AnswerRun{}, false, mapError(err, "locking a run for an answer")
	}
	return lifecycle.AnswerRun{
		ID: pg.IDOf(row.ID), ThreadID: pg.IDOf(row.ThreadID), AgentID: pg.IDOf(row.AgentID), State: lifecycle.State(row.State),
		Reason: row.StateReason.String, FinishedAt: row.FinishedAt.Time, CancelRequested: row.CancelRequested,
	}, true, nil
}

// RecordDelivery implements app.Repository: the columns of an allowed delivery and version + 1.
// Errors: not_found for an unknown run, internal outside a unit of work.
func (r *Runs) RecordDelivery(ctx context.Context, w app.DeliveryWrite) (app.RunRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, err
	}
	row, err := q.RecordDelivery(ctx, sqlcgen.RecordDeliveryParams{
		Record: !w.JTI.IsZero(), Jti: pg.NullableUUID(w.JTI), RenewedFrom: pg.NullableUUID(w.RenewedFromJTI),
		BillingModeExpected: w.BillingModeExpected, ID: pg.UUID(w.ID),
	})
	out, found, err := one(row, err, "recording a delivery")
	if err == nil && !found {
		return app.RunRow{}, errs.New(errs.CodeNotFound, "runs: the run of a delivery is gone")
	}
	return out, err
}

// LockActiveRunsByStarter implements app.Repository. Errors: internal outside a unit of work.
func (r *Runs) LockActiveRunsByStarter(ctx context.Context, principalIDs []ids.ID) ([]app.RunRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	in := pg.UUIDs(principalIDs)
	rows, err := q.LockActiveRunsByStarter(ctx, in)
	return runs(rows, err, "locking the active runs of starters")
}

// LockActiveRunsByThreads implements app.Repository. Errors: internal outside a unit of work.
func (r *Runs) LockActiveRunsByThreads(ctx context.Context, threadIDs []ids.ID) ([]app.RunRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	in := pg.UUIDs(threadIDs)
	rows, err := q.LockActiveRunsByThreads(ctx, in)
	return runs(rows, err, "locking the active runs of threads")
}

// LockQueuedRunsOfAgent implements app.Repository: the queued runs of the agent, locked in
// ascending id (09 5.2.1). Errors: internal outside a unit of work.
func (r *Runs) LockQueuedRunsOfAgent(ctx context.Context, agentID ids.ID) ([]app.RunRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockQueuedRunsOfAgent(ctx, pg.UUID(agentID))
	return runs(rows, err, "locking the queued runs of an agent")
}

// SetQueuedReason implements app.Repository: the wait reason of a queued run ("" stores NULL)
// with one version step; found is false when the run is no longer queued (09 5.2.1). Errors:
// internal outside a unit of work.
func (r *Runs) SetQueuedReason(ctx context.Context, id ids.ID, reason string) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.SetQueuedReason(ctx, sqlcgen.SetQueuedReasonParams{ID: pg.UUID(id), Reason: reason})
	return one(row, err, "storing the wait reason of a run")
}

// LockActiveRunsByAgent implements app.Repository. Errors: internal outside a unit of work.
func (r *Runs) LockActiveRunsByAgent(ctx context.Context, agentID ids.ID) ([]app.RunRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return nil, err
	}
	rows, err := q.LockActiveRunsByAgent(ctx, pg.UUID(agentID))
	return runs(rows, err, "locking the active runs of an agent")
}

// OrphanCandidates implements app.Repository.
func (r *Runs) OrphanCandidates(ctx context.Context, afterID ids.ID, limit int) ([]app.StallCandidate, error) {
	n, err := rowLimit(limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).OrphanCandidates(ctx, sqlcgen.OrphanCandidatesParams{AfterID: pg.UUID(afterID), RowLimit: n})
	if err != nil {
		return nil, mapError(err, "reading the orphan candidates")
	}
	out := make([]app.StallCandidate, len(rows))
	for i, row := range rows {
		out[i] = app.StallCandidate{
			ID: pg.IDOf(row.ID), ThreadID: pg.IDOf(row.ThreadID), AgentID: pg.IDOf(row.AgentID), TriggeredBy: pg.IDOf(row.TriggeredBy),
			State: lifecycle.State(row.State), Version: row.Version, QueuedAt: pg.TimeOf(row.QueuedAt), StartedAt: pg.TimeOf(row.StartedAt),
			StallWarnedAt: pg.TimeOf(row.StallWarnedAt), LastProgressAt: pg.TimeOf(row.LastProgressAt),
			CancelRequestedAt: pg.TimeOf(row.CancelRequestedAt),
		}
	}
	return out, nil
}

// OverdueQueuedRuns implements app.Repository.
func (r *Runs) OverdueQueuedRuns(ctx context.Context, q app.OverdueQueued) ([]ids.ID, error) {
	n, err := rowLimit(q.Limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).OverdueQueuedRuns(ctx, sqlcgen.OverdueQueuedRunsParams{
		ExpiredBefore: ts(q.ExpiredBefore), Now: ts(q.Now), CancelBefore: ts(q.CancelBefore), RowLimit: n,
	})
	return idList(rows, err, "reading the overdue queued runs")
}

// idList converts a list of ids of a query.
func idList(rows []pgtype.UUID, err error, what string) ([]ids.ID, error) {
	if err != nil {
		return nil, mapError(err, what)
	}
	out := make([]ids.ID, len(rows))
	for i, id := range rows {
		out[i] = pg.IDOf(id)
	}
	return out, nil
}

// RequestCancel implements app.Repository with the query RequestRunCancel. Errors: internal
// outside a unit of work.
func (r *Runs) RequestCancel(ctx context.Context, id ids.ID, at time.Time, reason string) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.RequestRunCancel(ctx, sqlcgen.RequestRunCancelParams{At: ts(at), Reason: reason, ID: pg.UUID(id)})
	return one(row, err, "storing a cancel request")
}

// MarkRunStalled implements app.Repository with the compare-and-swap of the query MarkRunStalled.
// Errors: internal outside a unit of work.
func (r *Runs) MarkRunStalled(ctx context.Context, m app.StallMark) (app.RunRow, bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.RunRow{}, false, err
	}
	row, err := q.MarkRunStalled(ctx, sqlcgen.MarkRunStalledParams{
		At: ts(m.At), ID: pg.UUID(m.ID), Version: m.Version, StalledBefore: ts(m.StalledBefore),
	})
	return one(row, err, "marking a stalled run")
}

// SetRunSession implements app.Repository: runs.agent_session_id only. Errors: not_found for an
// unknown run, internal outside a unit of work.
func (r *Runs) SetRunSession(ctx context.Context, runID, sessionID ids.ID) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	n, err := q.SetRunSession(ctx, sqlcgen.SetRunSessionParams{SessionID: pg.NullableUUID(sessionID), ID: pg.UUID(runID)})
	if err != nil {
		return mapError(err, "setting the session of a run")
	}
	if n == 0 {
		return errs.New(errs.CodeNotFound, "runs: the run of a session is gone")
	}
	return nil
}

// SetCostTotal implements app.Repository: the reconciled cost columns of one run, version + 1
// only when a value differs. Errors: internal outside a unit of work.
func (r *Runs) SetCostTotal(ctx context.Context, t billing.RunCostTotal) (bool, error) {
	q, err := r.write(ctx)
	if err != nil {
		return false, err
	}
	n, err := q.SetRunCostTotal(ctx, sqlcgen.SetRunCostTotalParams{ID: pg.UUID(t.RunID), CostMicros: t.AmountMicros, Currency: t.Currency,
		CostIsEstimate: t.IsEstimate})
	if err != nil {
		return false, mapError(err, "setting the cost of a run")
	}
	return n > 0, nil
}

// SessionUsed implements app.Repository.
func (r *Runs) SessionUsed(ctx context.Context, threadID, sessionID ids.ID) (bool, error) {
	used, err := r.read(ctx).SessionUsed(ctx, sqlcgen.SessionUsedParams{ThreadID: pg.UUID(threadID), SessionID: pg.UUID(sessionID)})
	if err != nil {
		return false, mapError(err, "reading whether a run used a session")
	}
	return used, nil
}

// AppendStep implements app.Repository. A nil or empty Detail stores "{}"; StartedAt is the time of
// the use case's clock.
func (r *Runs) AppendStep(ctx context.Context, s app.StepRow) (app.StepRow, error) {
	q, err := r.write(ctx)
	if err != nil {
		return app.StepRow{}, err
	}
	detail := s.Detail
	if len(detail) == 0 {
		detail = []byte("{}")
	}
	row, err := q.AppendStep(ctx, sqlcgen.AppendStepParams{
		ID: pg.UUID(s.ID), RunID: pg.UUID(s.RunID), ParentStepID: pg.NullableUUID(s.ParentStepID),
		Kind: s.Kind, Name: s.Name, Title: s.Title, Status: s.Status, Detail: detail,
		StartedAt: ts(s.StartedAt), FinishedAt: optionalTS(s.FinishedAt),
	})
	if err != nil {
		return app.StepRow{}, mapError(err, "appending a run step")
	}
	return toStep(row), nil
}

// StepCounts implements app.Repository in one statement; an empty runIDs reads nothing.
func (r *Runs) StepCounts(ctx context.Context, runIDs []ids.ID) (map[ids.ID]int, error) {
	out := make(map[ids.ID]int, len(runIDs))
	if len(runIDs) == 0 {
		return out, nil
	}
	keys := pg.UUIDs(runIDs)
	rows, err := r.read(ctx).StepCounts(ctx, keys)
	if err != nil {
		return nil, mapError(err, "counting run steps")
	}
	for _, row := range rows {
		out[pg.IDOf(row.RunID)] = int(row.Steps)
	}
	return out, nil
}

// LiveFacts implements app.Repository: one statement for the whole batch (M6-15).
func (r *Runs) LiveFacts(ctx context.Context, runIDs []ids.ID) (map[ids.ID]app.LiveFacts, error) {
	out := make(map[ids.ID]app.LiveFacts, len(runIDs))
	if len(runIDs) == 0 {
		return out, nil
	}
	keys := pg.UUIDs(runIDs)
	rows, err := r.read(ctx).LiveFacts(ctx, keys)
	if err != nil {
		return nil, mapError(err, "reading the live facts of runs")
	}
	for _, row := range rows {
		out[pg.IDOf(row.RunID)] = app.LiveFacts{StepKind: row.StepKind, StepName: row.StepName, ApprovalPending: row.ApprovalPending}
	}
	return out, nil
}

// LiveSteps implements app.Repository: one statement for the whole batch
// (docs/design/topology-agent-tree.md 3).
func (r *Runs) LiveSteps(ctx context.Context, runIDs []ids.ID) (map[ids.ID][]runsport.LiveStep, error) {
	out := make(map[ids.ID][]runsport.LiveStep, len(runIDs))
	if len(runIDs) == 0 {
		return out, nil
	}
	keys := pg.UUIDs(runIDs)
	rows, err := r.read(ctx).LiveSteps(ctx, keys)
	if err != nil {
		return nil, mapError(err, "reading the live steps of runs")
	}
	for _, row := range rows {
		run := pg.IDOf(row.RunID)
		out[run] = append(out[run], runsport.LiveStep{ID: pg.IDOf(row.ID), ParentID: pg.IDOf(row.ParentStepID), Kind: row.Kind, Name: row.Name,
			Title: row.Title, Status: row.Status, LastTool: row.LastTool, StartedAt: pg.TimeOf(row.StartedAt), FinishedAt: pg.TimeOf(row.FinishedAt)})
	}
	return out, nil
}

// Steps implements app.Repository.
func (r *Runs) Steps(ctx context.Context, s app.StepsRead) ([]app.StepRow, error) {
	limit, err := rowLimit(s.Limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).Steps(ctx, sqlcgen.StepsParams{
		RunID: pg.UUID(s.RunID), AfterOrdinal: int32(min(max(s.AfterOrdinal, 0), maxInt32)), RowLimit: limit,
	})
	return steps(rows, err, "reading run steps")
}

// AllSteps implements app.Repository.
func (r *Runs) AllSteps(ctx context.Context, runID ids.ID) ([]app.StepRow, error) {
	rows, err := r.read(ctx).AllSteps(ctx, pg.UUID(runID))
	return steps(rows, err, "reading all run steps")
}

// ThreadRuns implements app.Repository.
func (r *Runs) ThreadRuns(ctx context.Context, t app.ThreadRunsRead) ([]app.RunRow, error) {
	limit, err := rowLimit(t.Limit)
	if err != nil {
		return nil, err
	}
	at, id := after(t.After)
	rows, err := r.read(ctx).ThreadRuns(ctx, sqlcgen.ThreadRunsParams{
		ThreadID: pg.UUID(t.ThreadID), AfterAt: at, AfterID: id, RowLimit: limit,
	})
	return runs(rows, err, "reading the runs of a thread")
}

// ActiveRuns implements app.Repository.
func (r *Runs) ActiveRuns(ctx context.Context, a app.ActiveRunsRead) ([]app.RunRow, error) {
	limit, err := rowLimit(a.Limit)
	if err != nil {
		return nil, err
	}
	at, id := after(a.After)
	p := sqlcgen.ActiveRunsParams{AgentID: pg.NullableUUID(a.AgentID), AfterAt: at, AfterID: id, RowLimit: limit}
	if a.ChannelIDs != nil {
		// A non-nil list, also an empty one, is the filter; nil (NULL) reads every channel.
		p.ChannelIds = pg.UUIDs(a.ChannelIDs)
	}
	rows, err := r.read(ctx).ActiveRuns(ctx, p)
	return runs(rows, err, "reading the active runs")
}

// HistoryRuns implements app.Repository.
func (r *Runs) HistoryRuns(ctx context.Context, q app.HistoryRead) ([]app.RunRow, error) {
	limit, err := rowLimit(q.Limit)
	if err != nil {
		return nil, err
	}
	if len(q.ChannelIDs) == 0 {
		return []app.RunRow{}, nil
	}
	p := sqlcgen.HistoryRunsParams{ChannelIds: pg.UUIDs(q.ChannelIDs), AgentID: pg.NullableUUID(q.AgentID), RowLimit: limit}
	if q.State != "" {
		p.EndState = pgtype.Text{String: q.State, Valid: true}
	}
	if q.After != nil {
		p.AfterAt, p.AfterID = ts(q.After.FinishedAt), pg.UUID(q.After.ID)
	}
	if len(q.ChannelIDs) > historyPerChannelMax {
		rows, err := r.read(ctx).HistoryRunsWide(ctx, sqlcgen.HistoryRunsWideParams(p))
		return runs(rows, err, "reading the run history")
	}
	rows, err := r.read(ctx).HistoryRuns(ctx, p)
	return runs(rows, err, "reading the run history")
}

// historyPerChannelMax is the most visible channels for which HistoryRuns reads one keyset batch
// per channel; above it HistoryRunsWide scans the finished runs in order, which stops early when
// most channels are visible (V3-79, measured in TestRepository_HistoryLoad).
const historyPerChannelMax = 64

// MoveRunsOfThread implements app.Repository in the unit of work of the move.
func (r *Runs) MoveRunsOfThread(ctx context.Context, threadID, channelID ids.ID) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	return mapError(q.MoveRunsOfThread(ctx, sqlcgen.MoveRunsOfThreadParams{ThreadID: pg.UUID(threadID), ChannelID: pg.UUID(channelID)}),
		"moving the runs of a thread")
}

// RunsWithoutChannel implements app.Repository.
func (r *Runs) RunsWithoutChannel(ctx context.Context, afterID ids.ID, limit int) ([]app.RunThread, error) {
	n, err := rowLimit(limit)
	if err != nil {
		return nil, err
	}
	rows, err := r.read(ctx).RunsWithoutChannel(ctx, sqlcgen.RunsWithoutChannelParams{AfterID: pg.UUID(afterID), RowLimit: n})
	if err != nil {
		return nil, mapError(err, "reading the runs without a channel")
	}
	out := make([]app.RunThread, 0, len(rows))
	for _, row := range rows {
		out = append(out, app.RunThread{ID: pg.IDOf(row.ID), ThreadID: pg.IDOf(row.ThreadID)})
	}
	return out, nil
}

// FillRunChannels implements app.Repository.
func (r *Runs) FillRunChannels(ctx context.Context, fills []app.RunChannel) (int64, error) {
	if len(fills) == 0 {
		return 0, nil
	}
	q, err := r.write(ctx)
	if err != nil {
		return 0, err
	}
	runIDs, channelIDs := make([]ids.ID, 0, len(fills)), make([]ids.ID, 0, len(fills))
	for _, f := range fills {
		runIDs, channelIDs = append(runIDs, f.ID), append(channelIDs, f.ChannelID)
	}
	n, err := q.FillRunChannels(ctx, sqlcgen.FillRunChannelsParams{RunIds: pg.UUIDs(runIDs), ChannelIds: pg.UUIDs(channelIDs)})
	return n, mapError(err, "filling the channels of runs")
}

// ActiveCounts implements app.Repository.
func (r *Runs) ActiveCounts(ctx context.Context) ([]app.ActiveCount, error) {
	rows, err := r.read(ctx).ActiveCounts(ctx)
	if err != nil {
		return nil, mapError(err, "counting the active runs")
	}
	out := make([]app.ActiveCount, len(rows))
	for i, row := range rows {
		out[i] = app.ActiveCount{AgentID: pg.IDOf(row.AgentID), State: lifecycle.State(row.State), Count: row.Active}
	}
	return out, nil
}

// RunningOfAgent implements app.Repository.
func (r *Runs) RunningOfAgent(ctx context.Context, agentID ids.ID) ([]runsport.RunningRun, error) {
	rows, err := r.read(ctx).RunningRunsOfAgent(ctx, pg.UUID(agentID))
	if err != nil {
		return nil, mapError(err, "reading the running runs of an agent")
	}
	out := make([]runsport.RunningRun, len(rows))
	for i, row := range rows {
		out[i] = runsport.RunningRun{ID: pg.IDOf(row.ID), ThreadID: pg.IDOf(row.ThreadID)}
	}
	return out, nil
}

// maxInt32 bounds the integer parameters of the queries.
const maxInt32 = 1<<31 - 1

// rowLimit converts the page or batch size of the use case, which comes from api.page_size_max
// and is never below one; anything else is a programming error of the caller.
func rowLimit(n int) (int32, error) {
	if n < 1 || n > maxInt32 {
		return 0, errs.New(errs.CodeInternalError, "runs: a read without a valid limit")
	}
	return int32(n), nil
}

// after converts the keyset position: nil gives two NULL parameters (the first page).
func after(k *app.RunKey) (pgtype.Timestamptz, pgtype.UUID) {
	if k == nil {
		return pgtype.Timestamptz{}, pgtype.UUID{}
	}
	return ts(k.QueuedAt), pg.UUID(k.ID)
}

// one converts a single-row result: no row is found == false.
func one(row sqlcgen.Run, err error, what string) (app.RunRow, bool, error) {
	if errors.Is(err, pgx.ErrNoRows) {
		return app.RunRow{}, false, nil
	}
	if err != nil {
		return app.RunRow{}, false, mapError(err, what)
	}
	return toRun(row), true, nil
}

// runs converts a list result.
func runs(rows []sqlcgen.Run, err error, what string) ([]app.RunRow, error) {
	if err != nil {
		return nil, mapError(err, what)
	}
	out := make([]app.RunRow, len(rows))
	for i, row := range rows {
		out[i] = toRun(row)
	}
	return out, nil
}

// steps converts a list result.
func steps(rows []sqlcgen.RunStep, err error, what string) ([]app.StepRow, error) {
	if err != nil {
		return nil, mapError(err, what)
	}
	out := make([]app.StepRow, len(rows))
	for i, row := range rows {
		out[i] = toStep(row)
	}
	return out, nil
}

// toRun converts a row of runs.
func toRun(row sqlcgen.Run) app.RunRow {
	return app.RunRow{
		ID: pg.IDOf(row.ID), ThreadID: pg.IDOf(row.ThreadID), ChannelID: pg.IDOf(row.ChannelID), AgentID: pg.IDOf(row.AgentID),
		AgentSessionID: pg.IDOf(row.AgentSessionID), TriggerKind: row.TriggerKind, TriggeringMessageID: pg.IDOf(row.TriggeringMessageID),
		TriggeringCommandID: pg.IDOf(row.TriggeringCommandID), TriggeringInteractionID: pg.IDOf(row.TriggeringInteractionID),
		TriggeringWakeID: pg.IDOf(row.TriggeringWakeID), TriggeredBy: pg.IDOf(row.TriggeredBy), State: lifecycle.State(row.State), StateReason: row.StateReason.String,
		Version: row.Version, BillingModeExpected: row.BillingModeExpected, BillingModeUsed: row.BillingModeUsed.String,
		InvocationJTI: pg.IDOf(row.InvocationJti), RenewedFromJTI: pg.IDOf(row.RenewedFromJti), StartedJTI: pg.IDOf(row.StartedJti),
		BillingEvidence: row.BillingEvidence, Model: row.Model.String, StatusLine: row.StatusLine.String,
		LastTextExcerpt: row.LastTextExcerpt.String, Summary: row.Summary.String, Plan: row.Plan, Metrics: row.Metrics,
		CostMicros: row.CostMicros, Currency: row.Currency, CostIsEstimate: row.CostIsEstimate,
		QueuedAt: pg.TimeOf(row.QueuedAt), StartedAt: pg.TimeOf(row.StartedAt), FinishedAt: pg.TimeOf(row.FinishedAt),
		InvocationHeldUntil: pg.TimeOf(row.InvocationHeldUntil), DurationMS: row.DurationMs.Int64, HasDuration: row.DurationMs.Valid,
		StallWarnedAt: pg.TimeOf(row.StallWarnedAt), LastProgressAt: pg.TimeOf(row.LastProgressAt),
		CancelRequestedAt: pg.TimeOf(row.CancelRequestedAt), CancelReason: row.CancelReason.String,
	}
}

// toStep converts a row of run_steps.
func toStep(row sqlcgen.RunStep) app.StepRow {
	return app.StepRow{
		ID: pg.IDOf(row.ID), RunID: pg.IDOf(row.RunID), Ordinal: int(row.Ordinal), ParentStepID: pg.IDOf(row.ParentStepID),
		Kind: row.Kind, Name: row.Name, Title: row.Title, Status: row.Status, Detail: row.Detail,
		StartedAt: pg.TimeOf(row.StartedAt), FinishedAt: pg.TimeOf(row.FinishedAt),
	}
}

// mapError turns a database error of the operation what into a kernel/errs error: a kernel/errs
// error passes, anything else is internal (never SQL text or a value).
func mapError(err error, what string) error {
	if err == nil {
		return nil
	}
	if _, ok := errs.As(err); ok {
		return err
	}
	return errs.Wrap(errs.CodeInternalError, err, "runs: "+what+" failed")
}

// optionalText is NULL for "".
func optionalText(v string) pgtype.Text { return pgtype.Text{String: v, Valid: v != ""} }

// ts converts a time for a parameter in UTC, cut to the microseconds the column keeps, so a
// value read back equals the value written.
func ts(t time.Time) pgtype.Timestamptz {
	return pgtype.Timestamptz{Time: t.UTC().Truncate(time.Microsecond), Valid: true}
}

// optionalTS converts an optional time: the zero time becomes NULL.
func optionalTS(t time.Time) pgtype.Timestamptz {
	if t.IsZero() {
		return pgtype.Timestamptz{}
	}
	return ts(t)
}
