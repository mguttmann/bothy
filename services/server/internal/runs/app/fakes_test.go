// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"bytes"
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"slices"
	"sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/files"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/reqmeta"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/messaging"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/runstest"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/patch"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
)

// t0 is the clock of the unit tests.
var t0 = time.Date(2026, 10, 14, 9, 0, 0, 0, time.UTC)

// repo is an in-memory app.Repository with the partial unique index of the active run of a thread.
type repo struct {
	mu    sync.Mutex
	runs  []app.RunRow
	steps []app.StepRow
	// histories are the inputs of HistoryRuns and actives those of ActiveRuns, in call order
	// (V3-79).
	histories []app.HistoryRead
	actives   []app.ActiveRunsRead
	// answerLocks counts LockRunForAnswer (M2-19).
	answerLocks int
	// patches counts the stored patches (WritePatch).
	patches int
	// fullStepReads counts PatchSteps, stepFactReads PatchStepFacts and namedStepRows the rows
	// PatchStepsByID returned (V3-80).
	fullStepReads, stepFactReads, namedStepRows int
	// stepFactsErr, when set, is the error of PatchStepFacts.
	stepFactsErr error
	// locks counts the row locks (LockRun).
	locks int
	// feeders is run_feeders: InsertRun records the trigger as the database trigger of 00108 does;
	// the follow-ups and interactions are recorded by the tests that need them.
	feeders map[ids.ID][]app.Feeder
	// answers is run_answers: message to the run it answers.
	answers map[ids.ID]ids.ID
}

// RecordFeeders implements app.Repository; a row already stored changes nothing.
func (r *repo) RecordFeeders(_ context.Context, run ids.ID, source string, principals []ids.ID) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.recordLocked(run, source, principals...)
	return nil
}

// recordLocked adds feeders under r.mu.
func (r *repo) recordLocked(run ids.ID, source string, principals ...ids.ID) {
	if r.feeders == nil {
		r.feeders = map[ids.ID][]app.Feeder{}
	}
	for _, p := range principals {
		f := app.Feeder{PrincipalID: p, Source: source}
		if !slices.Contains(r.feeders[run], f) {
			r.feeders[run] = append(r.feeders[run], f)
		}
	}
}

// Feeders implements app.Repository.
func (r *repo) Feeders(_ context.Context, run ids.ID) ([]app.Feeder, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	return slices.Clone(r.feeders[run]), nil
}

// RecordAnswer implements app.Repository.
func (r *repo) RecordAnswer(_ context.Context, message, run ids.ID) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.answers == nil {
		r.answers = map[ids.ID]ids.ID{}
	}
	if _, ok := r.answers[message]; !ok {
		r.answers[message] = run
	}
	return nil
}

// AnswerRun implements app.Repository.
func (r *repo) AnswerRun(_ context.Context, message ids.ID) (ids.ID, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	run, ok := r.answers[message]
	return run, ok, nil
}

// LockRunForAnswer implements app.Repository: the four columns of the answer check (M2-19).
func (r *repo) LockRunForAnswer(ctx context.Context, id ids.ID) (lifecycle.AnswerRun, bool, error) {
	r.mu.Lock()
	r.answerLocks++
	r.mu.Unlock()
	row, found, err := r.Run(ctx, id)
	if err != nil || !found {
		return lifecycle.AnswerRun{}, found, err
	}
	return lifecycle.AnswerRun{
		ID: row.ID, ThreadID: row.ThreadID, AgentID: row.AgentID, State: row.State,
		Reason: row.StateReason, FinishedAt: row.FinishedAt, CancelRequested: !row.CancelRequestedAt.IsZero(),
	}, true, nil
}

func (r *repo) InsertRun(_ context.Context, n app.NewRun) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.runs {
		if x.ThreadID == n.ThreadID && x.State.Active() {
			return app.RunRow{}, false, nil
		}
	}
	row := app.RunRow{
		ID: n.ID, ThreadID: n.ThreadID, AgentID: n.AgentID, TriggerKind: n.TriggerKind, TriggeringMessageID: n.TriggeringMessageID,
		TriggeredBy: n.TriggeredBy, State: lifecycle.StateQueued, Version: 1, BillingModeExpected: n.BillingModeExpected,
		InvocationJTI: n.InvocationJTI, Plan: []byte("{}"), Metrics: []byte("{}"), Currency: "USD", CostIsEstimate: true, QueuedAt: n.QueuedAt,
		InvocationHeldUntil: n.InvocationHeldUntil, StateReason: n.StateReason,
	}
	r.runs = append(r.runs, row)
	r.recordLocked(row.ID, token.FeedTrigger, row.TriggeredBy)
	return row, true, nil
}

func (r *repo) Run(_ context.Context, id ids.ID) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.runs {
		if x.ID == id {
			return x, true, nil
		}
	}
	return app.RunRow{}, false, nil
}

func (r *repo) LockRun(ctx context.Context, id ids.ID) (app.RunRow, bool, error) {
	r.mu.Lock()
	r.locks++
	r.mu.Unlock()
	return r.Run(ctx, id)
}

func (r *repo) RecordDelivery(_ context.Context, w app.DeliveryWrite) (app.RunRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID != w.ID {
			continue
		}
		if !w.JTI.IsZero() {
			x.InvocationJTI, x.RenewedFromJTI = w.JTI, w.RenewedFromJTI
		}
		x.BillingModeExpected, x.Version = w.BillingModeExpected, x.Version+1
		r.runs[i] = x
		return x, nil
	}
	return app.RunRow{}, errs.New(errs.CodeNotFound, "")
}

func (r *repo) ActiveRunOfThread(_ context.Context, thread ids.ID) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.runs {
		if x.ThreadID == thread && x.State.Active() {
			return x, true, nil
		}
	}
	return app.RunRow{}, false, nil
}

func (r *repo) CompletedRunOfAgent(_ context.Context, thread, agent ids.ID) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.runs {
		if x.ThreadID == thread && x.AgentID == agent && x.State == lifecycle.StateCompleted {
			return true, nil
		}
	}
	return false, nil
}

func (r *repo) LockActiveRunOfThread(ctx context.Context, thread ids.ID) (app.RunRow, bool, error) {
	return r.ActiveRunOfThread(ctx, thread)
}

// LockActiveRunsOfMessage returns the active runs message triggered, ascending by id.
func (r *repo) LockActiveRunsOfMessage(_ context.Context, message ids.ID) ([]app.RunRow, error) {
	return r.lockActive(func(x app.RunRow) bool { return x.TriggeringMessageID == message }), nil
}

// LockHeldRunsOfMessage returns the held queued runs of message ascending by id; journaled as
// "held-lookup".
func (r *repo) LockHeldRunsOfMessage(_ context.Context, message ids.ID) ([]ids.ID, error) {
	held := r.lockActive(func(x app.RunRow) bool {
		return x.State == lifecycle.StateQueued && x.TriggeringMessageID == message && !x.InvocationHeldUntil.IsZero()
	})
	out := make([]ids.ID, 0, len(held))
	for _, x := range held {
		out = append(out, x.ID)
	}
	return out, nil
}

// ReleaseHeldInvocation clears the column of a held queued run and raises its version, like the
// UPDATE of queries/hold.sql; released is false when no such row exists.
func (r *repo) ReleaseHeldInvocation(_ context.Context, id ids.ID) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID == id && x.State == lifecycle.StateQueued && !x.InvocationHeldUntil.IsZero() {
			r.runs[i].InvocationHeldUntil, r.runs[i].Version = time.Time{}, x.Version+1
			if x.StateReason == lifecycle.WaitInvocationHeld {
				r.runs[i].StateReason = ""
			}
			return r.runs[i], true, nil
		}
	}
	return app.RunRow{}, false, nil
}

// LockQueuedRunsOfAgent returns the queued runs of agent in ascending id, like queries/run_lifecycle.sql.
func (r *repo) LockQueuedRunsOfAgent(_ context.Context, agent ids.ID) ([]app.RunRow, error) {
	return r.lockActive(func(x app.RunRow) bool { return x.AgentID == agent && x.State == lifecycle.StateQueued }), nil
}

// SetQueuedReason stores the wait reason of a queued run with one version step.
func (r *repo) SetQueuedReason(_ context.Context, id ids.ID, reason string) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID == id && x.State == lifecycle.StateQueued {
			r.runs[i].StateReason, r.runs[i].Version = reason, x.Version+1
			return r.runs[i], true, nil
		}
	}
	return app.RunRow{}, false, nil
}

func (r *repo) RaiseRunVersion(_ context.Context, id ids.ID) (int64, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID == id {
			r.runs[i].Version++
			return r.runs[i].Version, nil
		}
	}
	return 0, errs.New(errs.CodeNotFound, "")
}

// followupRepo is the in-memory app.FollowupRepository; the writes are journaled as
// "followup:insert", "followup:set" and "followup:move".
type followupRepo struct {
	j    *journal
	mu   sync.Mutex
	rows []app.FollowupRow
}

func (f *followupRepo) InsertFollowup(_ context.Context, run, message ids.ID) error {
	f.j.add("followup:insert", app.FollowupRow{RunID: run, MessageID: message, State: lifecycle.FollowupQueued})
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, r := range f.rows {
		if r.MessageID == message {
			return errs.New(errs.CodeInternalError, "unique message_id")
		}
	}
	f.rows = append(f.rows, app.FollowupRow{RunID: run, MessageID: message, State: lifecycle.FollowupQueued})
	return nil
}

func (f *followupRepo) of(run ids.ID, keep func(app.FollowupRow) bool) []app.FollowupRow {
	f.mu.Lock()
	defer f.mu.Unlock()
	var out []app.FollowupRow
	for _, r := range f.rows {
		if r.RunID == run && keep(r) {
			out = append(out, r)
		}
	}
	slices.SortFunc(out, func(a, b app.FollowupRow) int { return bytes.Compare(a.MessageID[:], b.MessageID[:]) })
	return out
}

func (f *followupRepo) LockOpenFollowups(_ context.Context, run ids.ID) ([]app.FollowupRow, error) {
	return f.of(run, func(r app.FollowupRow) bool { return r.State.Open() }), nil
}

func (f *followupRepo) RunFollowups(_ context.Context, run ids.ID) ([]app.FollowupRow, error) {
	return f.of(run, func(app.FollowupRow) bool { return true }), nil
}

func (f *followupRepo) FollowupStatesOf(_ context.Context, run ids.ID, list []ids.ID) ([]app.FollowupRow, error) {
	return f.of(run, func(r app.FollowupRow) bool { return slices.Contains(list, r.MessageID) }), nil
}

func (f *followupRepo) LockFollowup(_ context.Context, run, message ids.ID) (app.FollowupRow, bool, error) {
	rows := f.of(run, func(r app.FollowupRow) bool { return r.MessageID == message })
	if len(rows) == 0 {
		return app.FollowupRow{}, false, nil
	}
	return rows[0], true, nil
}

func (f *followupRepo) SetFollowupStates(_ context.Context, run ids.ID, list []ids.ID, st lifecycle.FollowupState, _ time.Time) error {
	if len(list) == 0 {
		return nil
	}
	f.j.add("followup:set", followupSet{Run: run, Messages: slices.Clone(list), State: st})
	f.mu.Lock()
	defer f.mu.Unlock()
	for i, r := range f.rows {
		if r.RunID == run && slices.Contains(list, r.MessageID) {
			f.rows[i].State = st
		}
	}
	return nil
}

func (f *followupRepo) MoveFollowups(_ context.Context, from, to ids.ID, list []ids.ID, _ time.Time) error {
	if len(list) == 0 {
		return nil
	}
	f.j.add("followup:move", followupSet{Run: to, Messages: slices.Clone(list), State: lifecycle.FollowupQueued})
	f.mu.Lock()
	defer f.mu.Unlock()
	for i, r := range f.rows {
		if r.RunID == from && slices.Contains(list, r.MessageID) {
			f.rows[i].RunID, f.rows[i].State = to, lifecycle.FollowupQueued
		}
	}
	return nil
}

func (f *followupRepo) FollowupOfMessage(_ context.Context, message ids.ID) (app.FollowupRow, bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, r := range f.rows {
		if r.MessageID == message {
			return r, true, nil
		}
	}
	return app.FollowupRow{}, false, nil
}

// followupSet is the journaled argument of a follow-up state write or move.
type followupSet struct {
	Run      ids.ID
	Messages []ids.ID
	State    lifecycle.FollowupState
}

func (r *repo) TransitionRun(_ context.Context, w app.TransitionWrite) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID != w.ID || x.State != w.From || x.Version != w.Version {
			continue
		}
		x.State, x.StateReason, x.Version = w.To, w.Reason, x.Version+1
		if w.To == lifecycle.StateRunning && x.StartedAt.IsZero() {
			x.StartedAt = w.At
		}
		if w.To.Ended() {
			x.FinishedAt = w.At
			if !x.StartedAt.IsZero() {
				x.DurationMS, x.HasDuration = w.At.Sub(x.StartedAt).Milliseconds(), true
			}
		}
		if !w.StartedJTI.IsZero() {
			x.StartedJTI, x.RenewedFromJTI, x.LastProgressAt = w.StartedJTI, ids.ID{}, w.At
		}
		x.BillingModeUsed = cmp.Or(w.BillingModeUsed, x.BillingModeUsed)
		x.Model, x.StatusLine, x.Summary = cmp.Or(w.Model, x.Model), cmp.Or(w.StatusLine, x.StatusLine), cmp.Or(w.Summary, x.Summary)
		if w.BillingEvidence != nil {
			x.BillingEvidence = w.BillingEvidence
		}
		if w.Metrics != nil {
			x.Metrics = w.Metrics
		}
		r.runs[i] = x
		return x, true, nil
	}
	return app.RunRow{}, false, nil
}

// lockActive returns the active runs that keep holds, ascending by id.
func (r *repo) lockActive(keep func(app.RunRow) bool) []app.RunRow {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.RunRow
	for _, x := range r.runs {
		if x.State.Active() && keep(x) {
			out = append(out, x)
		}
	}
	slices.SortFunc(out, func(a, b app.RunRow) int { return bytes.Compare(a.ID[:], b.ID[:]) })
	return out
}

func (r *repo) LockActiveRunsByStarter(_ context.Context, principals []ids.ID) ([]app.RunRow, error) {
	return r.lockActive(func(x app.RunRow) bool { return slices.Contains(principals, x.TriggeredBy) }), nil
}

func (r *repo) LockActiveRunsByAgent(_ context.Context, agent ids.ID) ([]app.RunRow, error) {
	return r.lockActive(func(x app.RunRow) bool { return x.AgentID == agent }), nil
}

func (r *repo) LockActiveRunsByThreads(_ context.Context, threads []ids.ID) ([]app.RunRow, error) {
	return r.lockActive(func(x app.RunRow) bool { return slices.Contains(threads, x.ThreadID) }), nil
}

func (r *repo) SetRunSession(_ context.Context, runID, sessionID ids.ID) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID == runID {
			r.runs[i].AgentSessionID = sessionID
			return nil
		}
	}
	return errs.New(errs.CodeNotFound, "")
}

func (r *repo) SetCostTotal(_ context.Context, t billing.RunCostTotal) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID != t.RunID {
			continue
		}
		if x.CostMicros == t.AmountMicros && x.Currency == t.Currency && x.CostIsEstimate == t.IsEstimate {
			return false, nil
		}
		r.runs[i].CostMicros, r.runs[i].Currency, r.runs[i].CostIsEstimate = t.AmountMicros, t.Currency, t.IsEstimate
		r.runs[i].Version++
		return true, nil
	}
	return false, nil
}

func (r *repo) SessionUsed(_ context.Context, threadID, sessionID ids.ID) (bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	return slices.ContainsFunc(r.runs, func(x app.RunRow) bool { return x.ThreadID == threadID && x.AgentSessionID == sessionID }), nil
}

func (r *repo) OrphanCandidates(_ context.Context, after ids.ID, limit int) ([]app.StallCandidate, error) {
	var out []app.StallCandidate
	for _, x := range r.lockActive(func(x app.RunRow) bool { return x.State != lifecycle.StateQueued }) {
		if bytes.Compare(x.ID[:], after[:]) <= 0 || len(out) == limit {
			continue
		}
		out = append(out, app.StallCandidate{ID: x.ID, ThreadID: x.ThreadID, AgentID: x.AgentID, TriggeredBy: x.TriggeredBy,
			State: x.State, Version: x.Version, QueuedAt: x.QueuedAt, StartedAt: x.StartedAt, StallWarnedAt: x.StallWarnedAt,
			LastProgressAt: x.LastProgressAt, CancelRequestedAt: x.CancelRequestedAt})
	}
	return out, nil
}

func (r *repo) OverdueQueuedRuns(_ context.Context, q app.OverdueQueued) ([]ids.ID, error) {
	var out []ids.ID
	for _, x := range r.lockActive(func(x app.RunRow) bool { return x.State == lifecycle.StateQueued }) {
		due := !x.QueuedAt.After(q.ExpiredBefore) || (!x.InvocationHeldUntil.IsZero() && !x.InvocationHeldUntil.After(q.Now)) ||
			(!x.CancelRequestedAt.IsZero() && !x.CancelRequestedAt.After(q.CancelBefore))
		if due && len(out) < q.Limit {
			out = append(out, x.ID)
		}
	}
	return out, nil
}

// MarkRunStalled is the compare-and-swap of adapters/postgres.
func (r *repo) MarkRunStalled(_ context.Context, m app.StallMark) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID != m.ID || x.Version != m.Version || x.State != lifecycle.StateRunning || !x.StallWarnedAt.IsZero() ||
			x.LastProgressAt.IsZero() || !x.LastProgressAt.Before(m.StalledBefore) {
			continue
		}
		x.StallWarnedAt, x.Version = m.At, x.Version+1
		r.runs[i] = x
		return x, true, nil
	}
	return app.RunRow{}, false, nil
}

func (r *repo) RequestCancel(_ context.Context, id ids.ID, at time.Time, reason string) (app.RunRow, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i, x := range r.runs {
		if x.ID != id || !x.CancelRequestedAt.IsZero() || !x.State.Active() {
			continue
		}
		x.CancelRequestedAt, x.CancelReason = at, reason
		r.runs[i] = x
		return x, true, nil
	}
	return app.RunRow{}, false, nil
}

func (r *repo) AppendStep(_ context.Context, s app.StepRow) (app.StepRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	n := 0
	for _, x := range r.steps {
		if x.RunID == s.RunID {
			n = max(n, x.Ordinal)
		}
	}
	s.Ordinal = n + 1
	r.steps = append(r.steps, s)
	return s, nil
}

func (r *repo) StepCounts(_ context.Context, runIDs []ids.ID) (map[ids.ID]int, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	out := map[ids.ID]int{}
	for _, s := range r.steps {
		if slices.Contains(runIDs, s.RunID) {
			out[s.RunID]++
		}
	}
	return out, nil
}

func (r *repo) Steps(_ context.Context, q app.StepsRead) ([]app.StepRow, error) {
	all, _ := r.AllSteps(context.Background(), q.RunID)
	var out []app.StepRow
	for _, s := range all {
		if s.Ordinal > q.AfterOrdinal && len(out) < q.Limit {
			out = append(out, s)
		}
	}
	return out, nil
}

func (r *repo) AllSteps(_ context.Context, run ids.ID) ([]app.StepRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.StepRow
	for _, s := range r.steps {
		if s.RunID == run {
			out = append(out, s)
		}
	}
	slices.SortFunc(out, func(a, b app.StepRow) int { return a.Ordinal - b.Ordinal })
	return out, nil
}

// keyset returns the rows of keep in (queued_at DESC, id DESC) order after after, at most limit.
func (r *repo) keyset(keep func(app.RunRow) bool, after *app.RunKey, limit int) []app.RunRow {
	r.mu.Lock()
	defer r.mu.Unlock()
	var all []app.RunRow
	for _, x := range r.runs {
		if keep(x) {
			all = append(all, x)
		}
	}
	slices.SortFunc(all, func(a, b app.RunRow) int {
		if c := b.QueuedAt.Compare(a.QueuedAt); c != 0 {
			return c
		}
		return bytes.Compare(b.ID[:], a.ID[:])
	})
	var out []app.RunRow
	for _, x := range all {
		if after != nil {
			if x.QueuedAt.After(after.QueuedAt) || (x.QueuedAt.Equal(after.QueuedAt) && bytes.Compare(x.ID[:], after.ID[:]) >= 0) {
				continue
			}
		}
		if len(out) == limit {
			break
		}
		out = append(out, x)
	}
	return out
}

func (r *repo) ThreadRuns(_ context.Context, q app.ThreadRunsRead) ([]app.RunRow, error) {
	return r.keyset(func(x app.RunRow) bool { return x.ThreadID == q.ThreadID }, q.After, q.Limit), nil
}

// ActiveRuns implements app.Repository like adapters/postgres: the active runs of q.ChannelIDs and
// the runs without a channel (every channel for nil) in keyset order.
func (r *repo) ActiveRuns(_ context.Context, q app.ActiveRunsRead) ([]app.RunRow, error) {
	r.mu.Lock()
	r.actives = append(r.actives, q)
	r.mu.Unlock()
	return r.keyset(func(x app.RunRow) bool {
		return x.State.Active() && (q.AgentID.IsZero() || x.AgentID == q.AgentID) && inChannels(x, q.ChannelIDs, q.ChannelIDs == nil)
	}, q.After, q.Limit), nil
}

// inChannels reports whether the run is in one of channels or has no channel; all keeps every run.
func inChannels(x app.RunRow, channels []ids.ID, all bool) bool {
	return all || x.ChannelID.IsZero() || slices.Contains(channels, x.ChannelID)
}

// historyReads returns the inputs of HistoryRuns so far.
func (r *repo) historyReads() []app.HistoryRead {
	r.mu.Lock()
	defer r.mu.Unlock()
	return slices.Clone(r.histories)
}

// activeReads returns the inputs of ActiveRuns so far.
func (r *repo) activeReads() []app.ActiveRunsRead {
	r.mu.Lock()
	defer r.mu.Unlock()
	return slices.Clone(r.actives)
}

// MoveRunsOfThread implements app.Repository like adapters/postgres.
func (r *repo) MoveRunsOfThread(_ context.Context, threadID, channelID ids.ID) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	for i := range r.runs {
		if r.runs[i].ThreadID == threadID {
			r.runs[i].ChannelID = channelID
		}
	}
	return nil
}

// RunsWithoutChannel implements app.Repository like adapters/postgres: ascending id after afterID.
func (r *repo) RunsWithoutChannel(_ context.Context, afterID ids.ID, limit int) ([]app.RunThread, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.RunThread
	for _, x := range r.runs {
		if x.ChannelID.IsZero() && bytes.Compare(x.ID[:], afterID[:]) > 0 {
			out = append(out, app.RunThread{ID: x.ID, ThreadID: x.ThreadID})
		}
	}
	slices.SortFunc(out, func(a, b app.RunThread) int { return bytes.Compare(a.ID[:], b.ID[:]) })
	if len(out) > limit {
		out = out[:limit]
	}
	return out, nil
}

// FillRunChannels implements app.Repository like adapters/postgres: only NULL columns change.
func (r *repo) FillRunChannels(_ context.Context, fills []app.RunChannel) (int64, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var n int64
	for _, f := range fills {
		for i := range r.runs {
			if r.runs[i].ID == f.ID && r.runs[i].ChannelID.IsZero() {
				r.runs[i].ChannelID = f.ChannelID
				n++
			}
		}
	}
	return n, nil
}

// HistoryRuns implements app.Repository like adapters/postgres: the finished runs of the channels
// and the finished runs without a channel in (finished_at DESC, id DESC) order after q.After.
func (r *repo) HistoryRuns(_ context.Context, q app.HistoryRead) ([]app.RunRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.histories = append(r.histories, q)
	var all []app.RunRow
	for _, x := range r.runs {
		if x.State.Ended() && inChannels(x, q.ChannelIDs, false) && (q.AgentID.IsZero() || x.AgentID == q.AgentID) &&
			(q.State == "" || string(x.State) == q.State) {
			all = append(all, x)
		}
	}
	slices.SortFunc(all, func(a, b app.RunRow) int {
		if c := b.FinishedAt.Compare(a.FinishedAt); c != 0 {
			return c
		}
		return bytes.Compare(b.ID[:], a.ID[:])
	})
	out := []app.RunRow{}
	for _, x := range all {
		if a := q.After; a != nil && (x.FinishedAt.After(a.FinishedAt) || (x.FinishedAt.Equal(a.FinishedAt) && bytes.Compare(x.ID[:], a.ID[:]) >= 0)) {
			continue
		}
		if len(out) == q.Limit {
			break
		}
		out = append(out, x)
	}
	return out, nil
}

// RunningOfAgent implements app.Repository like adapters/postgres.
func (r *repo) RunningOfAgent(_ context.Context, agentID ids.ID) ([]runs.RunningRun, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	out := []runs.RunningRun{}
	for _, x := range r.runs {
		if x.AgentID == agentID && x.State == lifecycle.StateRunning {
			out = append(out, runs.RunningRun{ID: x.ID, ThreadID: x.ThreadID})
		}
	}
	slices.SortFunc(out, func(a, b runs.RunningRun) int { return bytes.Compare(a.ID[:], b.ID[:]) })
	return out, nil
}

// LiveFacts implements app.Repository like adapters/postgres: the newest running step per run;
// the fake has no components, so no approval waits (M6-15).
func (r *repo) LiveFacts(_ context.Context, runIDs []ids.ID) (map[ids.ID]app.LiveFacts, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	out := map[ids.ID]app.LiveFacts{}
	for _, id := range runIDs {
		best := -1
		for _, st := range r.steps {
			if st.RunID == id && st.Status == "running" && st.Ordinal > best {
				best = st.Ordinal
				out[id] = app.LiveFacts{StepKind: st.Kind, StepName: st.Name}
			}
		}
	}
	return out, nil
}

// LiveSteps implements app.Repository like adapters/postgres: per run the task steps, the
// running tool calls and the tool calls that started a task, in step order, with detail.last_tool.
func (r *repo) LiveSteps(_ context.Context, runIDs []ids.ID) (map[ids.ID][]runs.LiveStep, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	task := func(kind string) bool { return kind == "subagent" || kind == "workflow" || kind == "background_job" }
	out := map[ids.ID][]runs.LiveStep{}
	for _, id := range runIDs {
		var mine []app.StepRow
		starters := map[ids.ID]bool{}
		for _, st := range r.steps {
			if st.RunID == id {
				mine = append(mine, st)
				if task(st.Kind) && !st.ParentStepID.IsZero() {
					starters[st.ParentStepID] = true
				}
			}
		}
		slices.SortFunc(mine, func(a, b app.StepRow) int { return a.Ordinal - b.Ordinal })
		for _, st := range mine {
			if !task(st.Kind) && (st.Kind != "tool_call" || st.Status != "running") && !starters[st.ID] {
				continue
			}
			var detail struct {
				LastTool string `json:"last_tool"`
			}
			_ = json.Unmarshal(st.Detail, &detail)
			out[id] = append(out[id], runs.LiveStep{ID: st.ID, ParentID: st.ParentStepID, Kind: st.Kind, Name: st.Name, Title: st.Title,
				Status: st.Status, LastTool: detail.LastTool, StartedAt: st.StartedAt, FinishedAt: st.FinishedAt})
		}
	}
	return out, nil
}

func (r *repo) PatchSteps(ctx context.Context, run ids.ID) ([]app.StepRow, error) {
	r.mu.Lock()
	r.fullStepReads++
	r.mu.Unlock()
	all, err := r.AllSteps(ctx, run)
	for i := range all {
		if all[i].Name != patch.SummaryStepName {
			all[i].Detail = nil
		}
	}
	return all, err
}

// PatchStepFacts implements app.Repository like adapters/postgres; it counts the call.
func (r *repo) PatchStepFacts(_ context.Context, run ids.ID) (app.StepFacts, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.stepFactReads++
	if r.stepFactsErr != nil {
		return app.StepFacts{}, r.stepFactsErr
	}
	var f app.StepFacts
	for _, st := range r.steps {
		if st.RunID == run {
			f.Count++
			f.MaxOrdinal = max(f.MaxOrdinal, st.Ordinal)
		}
	}
	return f, nil
}

// PatchStepsByID implements app.Repository like adapters/postgres; it counts the rows it returns.
func (r *repo) PatchStepsByID(ctx context.Context, run ids.ID, stepIDs []ids.ID) ([]app.StepRow, error) {
	all, err := r.AllSteps(ctx, run)
	if err != nil {
		return nil, err
	}
	out := []app.StepRow{}
	for _, st := range all {
		if st.Name != patch.SummaryStepName {
			st.Detail = nil
		}
		if slices.Contains(stepIDs, st.ID) {
			out = append(out, st)
		}
	}
	r.mu.Lock()
	r.namedStepRows += len(out)
	r.mu.Unlock()
	return out, nil
}

// WritePatch applies the change like adapters/postgres: one version step, stall_warned_at
// cleared and last_progress_at set, then deletes, updates and inserts of steps.
func (r *repo) WritePatch(_ context.Context, w app.PatchWrite) (app.RunRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.patches++
	ch := w.Change
	for i, x := range r.runs {
		if x.ID != w.ID {
			continue
		}
		if ch.StatusLine.Set {
			x.StatusLine = ch.StatusLine.Value
		}
		if ch.LastTextExcerpt.Set {
			x.LastTextExcerpt = ch.LastTextExcerpt.Value
		}
		if ch.Model.Set {
			x.Model = ch.Model.Value
		}
		if ch.Metrics != nil {
			x.Metrics = ch.Metrics
		}
		if ch.Plan != nil {
			x.Plan = ch.Plan
		}
		if ch.Cost != nil {
			x.CostMicros, x.Currency, x.CostIsEstimate = ch.Cost.AmountMicros, ch.Cost.Currency, ch.Cost.IsEstimate
		}
		x.Version++
		x.StallWarnedAt, x.LastProgressAt = time.Time{}, w.At
		r.runs[i] = x
		kept := r.steps[:0]
		for _, s := range r.steps {
			if s.RunID != w.ID || !slices.Contains(ch.DeleteSteps, s.ID) {
				kept = append(kept, s)
			}
		}
		r.steps = kept
		for _, u := range ch.UpdateSteps {
			for j, s := range r.steps {
				if s.ID != u.ID {
					continue
				}
				if u.Status != nil {
					s.Status = *u.Status
				}
				if u.Title != nil {
					s.Title = *u.Title
				}
				if u.Detail != nil {
					s.Detail = u.Detail
				}
				if u.FinishedAt != nil {
					s.FinishedAt = *u.FinishedAt
				}
				if u.Ordinal != nil {
					s.Ordinal = *u.Ordinal
				}
				r.steps[j] = s
			}
		}
		for _, s := range ch.InsertSteps {
			r.steps = append(r.steps, app.StepRow{ID: s.ID, RunID: w.ID, Ordinal: s.Ordinal, ParentStepID: s.ParentStepID, Kind: s.Kind,
				Name: s.Name, Title: s.Title, Status: s.Status, Detail: s.Detail, StartedAt: s.StartedAt, FinishedAt: s.FinishedAt})
		}
		return x, nil
	}
	return app.RunRow{}, errs.New(errs.CodeNotFound, "")
}

func (r *repo) ActiveRunsOfThreads(_ context.Context, list []ids.ID) ([]app.RunRow, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.RunRow
	for _, x := range r.runs {
		if x.State.Active() && slices.Contains(list, x.ThreadID) {
			out = append(out, x)
		}
	}
	return out, nil
}

func (r *repo) ActiveCounts(context.Context) ([]app.ActiveCount, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []app.ActiveCount
	for _, x := range r.runs {
		if x.State.Active() {
			out = append(out, app.ActiveCount{AgentID: x.AgentID, State: x.State, Count: 1})
		}
	}
	return out, nil
}

// call is one recorded call of a fake collaborator, in order.
type call struct {
	what string
	arg  any
}

// journal records the calls of the fakes of one test in order.
type journal struct {
	mu    sync.Mutex
	calls []call
}

func (j *journal) add(what string, arg any) {
	j.mu.Lock()
	defer j.mu.Unlock()
	j.calls = append(j.calls, call{what, arg})
}

func (j *journal) list() []call {
	j.mu.Lock()
	defer j.mu.Unlock()
	return slices.Clone(j.calls)
}

// whats returns the names of the recorded calls.
func (j *journal) whats() []string {
	var out []string
	for _, c := range j.list() {
		out = append(out, c.what)
	}
	return out
}

// count returns how often what was called.
func (j *journal) count(what string) int {
	n := 0
	for _, c := range j.list() {
		if c.what == what {
			n++
		}
	}
	return n
}

// msgs is the fake MessageWriter; facts holds the trigger facts of TriggerMessageOf (a missing
// message reads as a human text message of Alex without mentions in the main thread).
type msgs struct {
	j     *journal
	facts *msgFacts
}

// msgFacts are the stored trigger facts of the fake messages.
type msgFacts struct {
	mu   sync.Mutex
	m    map[ids.ID]messaging.TriggerMessage
	dflt messaging.TriggerMessage
	// unknown principals are missing from PrincipalRefs; refsErr fails it.
	unknown map[ids.ID]bool
	refsErr error
}

func (m msgs) SetTriggerState(_ context.Context, cmd messaging.SetTriggerStateCmd) error {
	m.j.add("trigger", cmd)
	if m.facts != nil {
		m.facts.mu.Lock()
		f, ok := m.facts.m[cmd.MessageID]
		if !ok {
			f = m.facts.dflt
			f.ID = cmd.MessageID
		}
		f.TriggerState, f.TriggerStateReason = cmd.State, cmd.Reason
		m.facts.m[cmd.MessageID] = f
		m.facts.mu.Unlock()
	}
	return nil
}

func (m msgs) TriggerMessageOf(_ context.Context, id ids.ID) (messaging.TriggerMessage, error) {
	m.j.add("read-message", id)
	if m.facts == nil {
		return messaging.TriggerMessage{ID: id, Origin: "human", Kind: "text", Author: messaging.PrincipalRef{ID: ids.New(), Kind: "user", Handle: "alex", DisplayName: "Alex"}}, nil
	}
	m.facts.mu.Lock()
	defer m.facts.mu.Unlock()
	f, ok := m.facts.m[id]
	if !ok {
		f = m.facts.dflt
		f.ID = id
	}
	return f, nil
}

// PrincipalRefs renders every id as a person named Alex (M2-16).
func (m msgs) PrincipalRefs(_ context.Context, list []ids.ID) (map[ids.ID]messaging.PrincipalRef, error) {
	out := map[ids.ID]messaging.PrincipalRef{}
	if m.facts != nil {
		m.facts.mu.Lock()
		defer m.facts.mu.Unlock()
		if m.facts.refsErr != nil {
			return nil, m.facts.refsErr
		}
	}
	for _, id := range list {
		if m.facts != nil && m.facts.unknown[id] {
			continue
		}
		out[id] = messaging.PrincipalRef{ID: id, Kind: "user", Handle: "alex", DisplayName: "Alex"}
	}
	return out, nil
}

func (m msgs) CreateRunAnchor(_ context.Context, cmd messaging.RunAnchorCmd) (messaging.AnchorRef, error) {
	m.j.add("anchor", cmd)
	return messaging.AnchorRef{MessageID: ids.New(), ThreadSeq: 1}, nil
}

func (m msgs) AppendSystemLine(_ context.Context, l messaging.SystemLine) (messaging.Message, error) {
	m.j.add("system-line", l)
	return messaging.Message{ID: ids.New(), ThreadID: l.ThreadID, Kind: "system", Origin: "system", SystemCode: l.Code}, nil
}

// events is the fake appender; an append whose context carries a request correlation id is
// journaled as "correlated" too.
type events struct{ j *journal }

func (e events) Append(ctx context.Context, evs ...eventlog.Event) error {
	for _, ev := range evs {
		e.j.add("event", ev)
		if reqmeta.CorrelationID(ctx) != "" {
			e.j.add("correlated", ev.Type)
		}
	}
	return nil
}

// threads is the fake ThreadPort over a map of threads; chans gives RepinThreadOperator the
// effective operators of the channels.
type threads struct {
	j     *journal
	mu    sync.Mutex
	infos map[ids.ID]chat.ThreadInfo
	chans channels
}

// RepinThreadOperator gives a thread the effective operator of its channel (F-PROJEKT-BEREIT).
func (t *threads) RepinThreadOperator(_ context.Context, id ids.ID) (bool, error) {
	t.mu.Lock()
	defer t.mu.Unlock()
	in, ok := t.infos[id]
	if !ok {
		return false, errs.New(errs.CodeNotFound, "")
	}
	op := t.chans[in.ChannelID].EffectiveOperatorID
	if in.Kind != "thread" || op.IsZero() || op == in.OperatorAgentID {
		return false, nil
	}
	t.j.add("repin", id)
	in.OperatorAgentID = op
	t.infos[id] = in
	return true, nil
}

func (t *threads) Info(_ context.Context, id ids.ID) (chat.ThreadInfo, error) {
	t.mu.Lock()
	defer t.mu.Unlock()
	if in, ok := t.infos[id]; ok {
		return in, nil
	}
	return chat.ThreadInfo{}, errs.New(errs.CodeNotFound, "")
}

// LockForMessageChange records the thread lock of a model command (M2-16).
func (t *threads) LockForMessageChange(_ context.Context, id ids.ID) error {
	t.j.add("lock-thread", id)
	return nil
}

func (t *threads) Locate(_ context.Context, list []ids.ID) ([]chat.ThreadInfo, error) {
	t.mu.Lock()
	defer t.mu.Unlock()
	var out []chat.ThreadInfo
	for _, id := range list {
		if in, ok := t.infos[id]; ok {
			out = append(out, in)
		}
	}
	return out, nil
}

func (t *threads) Create(_ context.Context, _ actor.Actor, cmd chat.CreateThreadCmd) (chat.Thread, error) {
	t.j.add("thread", cmd)
	t.mu.Lock()
	defer t.mu.Unlock()
	id := ids.New()
	ch := t.chans[cmd.ChannelID]
	info := chat.ThreadInfo{ID: id, ChannelID: cmd.ChannelID, SpaceID: ch.SpaceID, ChannelKind: ch.Kind, Kind: "thread", State: "open",
		OperatorAgentID: ch.EffectiveOperatorID}
	if cmd.Parent != nil {
		main := t.infos[cmd.Parent.ThreadID]
		info.SpaceID, info.ChannelKind, info.OperatorAgentID = main.SpaceID, main.ChannelKind, ids.ID{}
	}
	t.infos[id] = info
	return chat.Thread{ID: id, ChannelID: cmd.ChannelID, Kind: "thread"}, nil
}

// channels is the fake chat.TriggerFacts.
type channels map[ids.ID]chat.TriggerChannel

func (c channels) TriggerChannel(_ context.Context, id ids.ID) (chat.TriggerChannel, error) {
	if ch, ok := c[id]; ok {
		return ch, nil
	}
	return chat.TriggerChannel{}, errs.New(errs.CodeNotFound, "")
}

// agentFacts is the fake agents.Facts.
type agentFacts map[ids.ID]agents.RunFacts

func (a agentFacts) RunFacts(_ context.Context, list []ids.ID) (map[ids.ID]agents.RunFacts, error) {
	out := map[ids.ID]agents.RunFacts{}
	for _, id := range list {
		if f, ok := a[id]; ok {
			out[id] = f
		}
	}
	return out, nil
}

// cursors encodes the key as JSON with the list and binding in front.
type cursors struct{}

type cursorBody struct {
	List    string          `json:"l"`
	Binding string          `json:"b"`
	Key     json.RawMessage `json:"k"`
}

func (cursors) Encode(list string, binding []byte, key any) (string, error) {
	k, err := json.Marshal(key)
	if err != nil {
		return "", err
	}
	b, err := json.Marshal(cursorBody{List: list, Binding: string(binding), Key: k})
	return string(b), err
}

func (cursors) Decode(list string, binding []byte, s string, key any) error {
	var c cursorBody
	if err := json.Unmarshal([]byte(s), &c); err != nil || c.List != list || c.Binding != string(binding) {
		return errs.New(errs.CodeCursorInvalid, "")
	}
	return json.Unmarshal(c.Key, key)
}

// decision is a scripted verdict of the fake authorizer.
type decision struct {
	allowed bool
	reason  string
}

// authz is the fake Authorizer: per action and filter mode a function of the resource; the calls
// are journaled as "authz:<action>:<mode>".
type authz struct {
	j      *journal
	decide func(act authorize.Action, filter bool, r authorize.Resource) decision
	scope  []ids.ID
	// principalCheck, when set, refuses run.update with forbidden for a principal it rejects (the
	// AgentSelf rule of M1-28 as the tests script it).
	principalCheck func(p authorize.Principal, r authorize.Resource) bool
	// mu guards principals and pins: the principal and the pinned version of every call.
	mu         sync.Mutex
	principals []authorize.Principal
	pins       []int64
}

func (a *authz) Authorize(ctx context.Context, p authorize.Principal, act authorize.Action, r authorize.Resource) (authorize.Decision, error) {
	a.mu.Lock()
	v, _ := authorize.PinnedPermissionVersion(ctx)
	a.principals, a.pins = append(a.principals, p), append(a.pins, v)
	a.mu.Unlock()
	filter := authorize.IsFilter(ctx)
	mode := "request"
	if filter {
		mode = "filter"
	}
	a.j.add("authz:"+string(act)+":"+mode, r)
	d := decision{allowed: true}
	if a.decide != nil {
		d = a.decide(act, filter, r)
	}
	if a.principalCheck != nil && act == authorize.ActionRunUpdate && r.OwnerID != (ids.ID{}) && !a.principalCheck(p, r) {
		d = decision{reason: "not_self"}
	}
	if d.allowed {
		return authorize.Decision{Outcome: authorize.OutcomeAllow}, nil
	}
	return authorize.Decision{Outcome: authorize.OutcomeForbidden, Reason: authorize.Reason(d.reason)}, nil
}

func (a *authz) Scope(context.Context, authorize.Principal, authorize.Action) (authorize.Scope, error) {
	sc := slices.Clone(a.scope)
	slices.SortFunc(sc, func(x, y ids.ID) int { return bytes.Compare(x[:], y[:]) })
	return authorize.Scope{ChannelIDs: sc}, nil
}

func (a *authz) Observe(context.Context, authorize.LogEvent) {}

// uow is the fake unit of work: it runs fn in a txn unit and calls the AfterCommit functions
// when fn succeeds.
type uow struct{}

func (uow) Do(ctx context.Context, fn func(ctx context.Context) error, _ ...txn.Option) error {
	u, c := txn.NewControlledUnit(txn.NewRegistry(), txn.Options{})
	c.SetPhase(txn.PhaseWork)
	if err := fn(txn.WithUnit(ctx, u)); err != nil {
		return err
	}
	c.Committed()
	return nil
}

// errCounter counts the reasons of bothy.authz.errors.
type errCounter struct {
	mu sync.Mutex
	n  map[string]int
}

func (e *errCounter) CountError(_ context.Context, reason string) {
	e.mu.Lock()
	defer e.mu.Unlock()
	if e.n == nil {
		e.n = map[string]int{}
	}
	e.n[reason]++
}

// metricsRecorder records the committed transitions and the booked costs.
type metricsRecorder struct {
	mu    sync.Mutex
	list  []app.Transitioned
	costs []app.BookedCost
}

func (m *metricsRecorder) RunTransitioned(_ context.Context, t app.Transitioned) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.list = append(m.list, t)
}

func (m *metricsRecorder) CostBooked(_ context.Context, c app.BookedCost) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.costs = append(m.costs, c)
}

// logBuffer is a JSON log for the assertions on the log lines.
type logBuffer struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (l *logBuffer) Write(p []byte) (int, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.b.Write(p)
}

func (l *logBuffer) String() string {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.b.String()
}

// world is the test world of the app tests: one space with a text channel C (operator Lotse), its
// main thread and a thread T of C; agents Lotse and Texter; the person Alex.
type world struct {
	t *testing.T
	// maintenance builds the use cases with server.maintenance_mode = read_only (M7-08).
	maintenance         bool
	j                   *journal
	repo                *repo
	threads             *threads
	channels            channels
	agents              agentFacts
	authz               *authz
	errs                *errCounter
	metrics             *metricsRecorder
	log                 *logBuffer
	svc                 *app.Service
	acc                 *app.Acceptor
	space, channel      ids.ID
	main, thread        ids.ID
	lotse, texter, alex ids.ID
	dmChannel, dmThread ids.ID
	clk                 *clock.Fake
	defaultSwitches     chat.TriggerChannel
	msgFacts            *msgFacts
	audit               *auditJournal
	telemetry           *telemetryJournal
	pub                 *publisher
	steps               *stepCounter
	payloadMax          int
	uow                 txn.UnitOfWork
	fus                 *followupRepo
	// gate, when set, makes the ports of the next build fail at its armed call (faults_test.go).
	gate  *faultGate
	files *attachments
	// modes is the fake files.Transcripts mode of voice messages (M3-09).
	modes *voiceModes
	// sessions is the fake agents.Sessions; nil builds the use cases without them.
	sessions *sessions
}

// newWorld builds the world.
func newWorld(t *testing.T) *world {
	t.Helper()
	w := &world{
		t: t, j: &journal{}, repo: &repo{}, errs: &errCounter{}, metrics: &metricsRecorder{}, log: &logBuffer{},
		space: ids.New(), channel: ids.New(), main: ids.New(), thread: ids.New(), lotse: ids.New(), texter: ids.New(), alex: ids.New(),
		dmChannel: ids.New(), dmThread: ids.New(), clk: clock.NewFake(t0), audit: &auditJournal{}, telemetry: &telemetryJournal{},
		pub: &publisher{}, steps: &stepCounter{}, payloadMax: 65536,
	}
	w.fus = &followupRepo{j: w.j}
	w.files = &attachments{j: w.j, pending: map[ids.ID]files.PendingReason{}, attached: map[ids.ID]files.AttachmentRef{}}
	w.modes = &voiceModes{j: w.j, mode: files.ModeAgent}
	w.msgFacts = &msgFacts{m: map[ids.ID]messaging.TriggerMessage{}, dflt: messaging.TriggerMessage{
		Origin: "human", Kind: "text", ThreadID: w.main, ChannelID: w.channel,
		Author: messaging.PrincipalRef{ID: w.alex, Kind: "user", Handle: "alex", DisplayName: "Alex"},
	}}
	w.threads = &threads{j: w.j, infos: map[ids.ID]chat.ThreadInfo{
		w.main:     {ID: w.main, ChannelID: w.channel, SpaceID: w.space, ChannelKind: "text", Kind: "main", State: "open"},
		w.thread:   {ID: w.thread, ChannelID: w.channel, SpaceID: w.space, ChannelKind: "text", Kind: "thread", State: "open", OperatorAgentID: w.lotse},
		w.dmThread: {ID: w.dmThread, ChannelID: w.dmChannel, ChannelKind: "dm", Kind: "main", State: "open"},
	}}
	w.defaultSwitches = chat.TriggerChannel{
		ChannelID: w.channel, SpaceID: w.space, Kind: "text", EffectiveOperatorID: w.lotse, RequireMention: true, AutoThread: true,
	}
	w.channels = channels{w.channel: w.defaultSwitches, w.dmChannel: {ChannelID: w.dmChannel, Kind: "dm"}}
	w.threads.chans = w.channels
	w.agents = agentFacts{
		w.lotse:  {ID: w.lotse, Handle: "lotse", Status: "active", BillingMode: "organization", ToolClass: "chat"},
		w.texter: {ID: w.texter, Handle: "texter", Status: "active", BillingMode: "organization", ToolClass: "chat"},
	}
	w.authz = &authz{j: w.j, scope: []ids.ID{w.channel}}
	w.build()
	return w
}

// build (re)creates the use cases over the fakes of w.
func (w *world) build() {
	d := w.deps()
	svc, err := app.New(w.config(), d)
	if err != nil {
		w.t.Fatal(err)
	}
	svc.BindPublisher(w.pub)
	w.svc = svc
	w.acc = app.NewAcceptor()
	if err := w.acc.Bind(svc); err != nil {
		w.t.Fatal(err)
	}
}

// config is the configuration of the use cases of w.
func (w *world) config() app.Config {
	return app.Config{PageSizeDefault: 3, PageSizeMax: 5, StepDetailMaxBytes: 256, QueuedMaxAge: queuedMaxAge,
		ClockLeeway: 30 * time.Second, CancelGrace: 30 * time.Second, PresenceTimeout: 90 * time.Second, OrphanTimeout: 15 * time.Minute, StallAfter: 10 * time.Minute, ReasonMaxChars: 500,
		ComponentDefaultTTL: 24 * time.Hour, ComponentMaxPerMessage: 25, ComponentCustomIDMaxChars: 100, ComponentFormMaxFields: 10, MaxContentBytes: 4096,
		ExcerptMaxChars: 20, MaxStepsPersisted: 4, StatusLineMaxChars: statusLineMaxChars, SummaryMaxChars: summaryMaxChars,
		EventPayloadMaxBytes: w.payloadMax, InvocationHoldMax: holdMax,
		TranscriptHoldMax: transcriptHoldMax, MaintenanceMode: map[bool]string{true: "read_only"}[w.maintenance]}
}

// deps are the collaborators of the use cases over the fakes of w, behind the fault gate when
// w.gate is set.
func (w *world) deps() app.Deps {
	d := app.Deps{
		Repo: w.repo, UoW: cmp.Or[txn.UnitOfWork](w.uow, uow{}), Authorizer: w.authz, Events: events{w.j}, Messages: msgs{w.j, w.msgFacts}, Threads: w.threads, Channels: w.channels,
		Agents: w.agents, Cursors: cursors{}, Errors: w.errs, Log: slog.New(slog.NewJSONHandler(w.log, nil)), Clock: w.clk, Metrics: w.metrics,
		Versions: versions{}, Audit: w.audit, Telemetry: w.telemetry, Expiry: expiryJournal{w.j},
		Steps: w.steps, FollowupRows: w.fus, Files: w.files, Holds: holdJournal{w.j}, Sessions: w.agentSessions(),
		Transcripts: w.modes, ThreadOperators: w.threads, CancelTimeouts: cancelJournal{w.j},
		History: &places{t: w.threads}, ChannelThreads: &places{t: w.threads}, RunSessions: w.runSessions(),
	}
	// The parts the base world does not exercise answer like an installation without them.
	d = runstest.Off(d)
	if w.gate != nil {
		d = w.gate.wrap(d)
	}
	return d
}

// agentSessions returns the fake sessions as the port, runstest.NoSessions when the world has none.
func (w *world) agentSessions() agents.Sessions {
	if w.sessions == nil {
		return runstest.NoSessions{}
	}
	return w.sessions
}

// runSessions returns the session-row read of the fake sessions when they read one, else
// runstest.NoSessions.
func (w *world) runSessions() agents.RunSessions {
	if rs, ok := w.agentSessions().(agents.RunSessions); ok {
		return rs
	}
	return runstest.NoSessions{}
}

// posted returns a MessagePosted of a text message of Alex in thread.
func (w *world) posted(thread ids.ID, mentions ...ids.ID) messaging.MessagePosted {
	in := w.threads.infos[thread]
	return messaging.MessagePosted{
		MessageID: ids.New(), ThreadID: thread, ChannelID: in.ChannelID, SpaceID: in.SpaceID, ThreadKind: in.Kind, ThreadSeq: 1,
		AuthorID: w.alex, AuthorKind: "user", Origin: "human", Kind: "text", ClientMsgID: ids.New(), MentionedIDs: mentions, CreatedAt: t0,
	}
}

// post runs the acceptance of ev in a unit of work as Alex.
func (w *world) post(ev messaging.MessagePosted) error {
	ctx := actor.WithActor(context.Background(), actor.Actor{ID: ev.AuthorID, Kind: actor.Kind(ev.AuthorKind)})
	return uow{}.Do(ctx, func(ctx context.Context) error { return w.acc.OnMessagePosted(ctx, ev) })
}

// mustPost is post that fails the test on an error.
func (w *world) mustPost(ev messaging.MessagePosted) {
	w.t.Helper()
	if err := w.post(ev); err != nil {
		w.t.Fatal(err)
	}
}

// triggers returns the trigger state commands of the journal.
func (w *world) triggers() []messaging.SetTriggerStateCmd {
	var out []messaging.SetTriggerStateCmd
	for _, c := range w.j.list() {
		if c.what == "trigger" {
			out = append(out, c.arg.(messaging.SetTriggerStateCmd))
		}
	}
	return out
}

// errVeto is the error a vetoing step of a test returns.
var errVeto = errors.New("veto")

// statusLineMaxChars and summaryMaxChars are run.status_line_max_chars and run.summary_max_chars
// of the world: longer than every text the other tests send, short enough for the cut tests.
const (
	statusLineMaxChars = 200
	summaryMaxChars    = 300
)

// queuedMaxAge is run.queued_max_age of the unit tests.
const queuedMaxAge = 48 * time.Hour

// versions is the fake permission version.
type versions struct{}

func (versions) PermissionVersion(context.Context) (int64, error) { return 9, nil }

// auditJournal records the audit entries with the actor of their context.
type auditJournal struct {
	mu      sync.Mutex
	entries []auditing.Entry
	actors  []actor.Actor
}

func (a *auditJournal) Record(ctx context.Context, e auditing.Entry) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	p, _ := actor.FromContext(ctx)
	a.entries, a.actors = append(a.entries, e), append(a.actors, p)
	return nil
}

func (a *auditJournal) list() ([]auditing.Entry, []actor.Actor) {
	a.mu.Lock()
	defer a.mu.Unlock()
	return slices.Clone(a.entries), slices.Clone(a.actors)
}

// telemetryJournal records the denial counter and the decisions of the spans.
type telemetryJournal struct {
	mu        sync.Mutex
	denied    []string
	decisions []string
}

func (t *telemetryJournal) Denied(_ context.Context, handle, reason string) {
	t.mu.Lock()
	defer t.mu.Unlock()
	t.denied = append(t.denied, handle+":"+reason)
}

func (t *telemetryJournal) StartDispatch(ctx context.Context, _ ids.ID, _ string) (context.Context, func(string)) {
	return ctx, func(d string) {
		t.mu.Lock()
		defer t.mu.Unlock()
		t.decisions = append(t.decisions, d)
	}
}

// expiryJournal records the scheduled jobs.
type expiryJournal struct{ j *journal }

func (e expiryJournal) ScheduleQueuedExpiry(_ context.Context, run ids.ID, at time.Time) error {
	e.j.add("expiry", expiryAt{run, at})
	return nil
}

// cancelJournal records the scheduled runs.cancel_timeout jobs as "cancel-timeout".
type cancelJournal struct{ j *journal }

func (c cancelJournal) Schedule(_ context.Context, run ids.ID, at time.Time) error {
	c.j.add("cancel-timeout", expiryAt{run, at})
	return nil
}

// expiryAt is one scheduled job.
type expiryAt struct {
	run ids.ID
	at  time.Time
}

// publisher records the published ephemeral events.
type publisher struct {
	mu  sync.Mutex
	evs []eventlog.EphemeralEvent
	err error
}

func (p *publisher) PublishEphemeral(_ context.Context, ev eventlog.EphemeralEvent) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.evs = append(p.evs, ev)
	return p.err
}

func (p *publisher) list() []eventlog.EphemeralEvent {
	p.mu.Lock()
	defer p.mu.Unlock()
	return slices.Clone(p.evs)
}

// stepCounter records bothy.run.steps as handle:kind.
type stepCounter struct {
	mu   sync.Mutex
	list []string
}

func (s *stepCounter) StepAdded(_ context.Context, handle, kind string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.list = append(s.list, handle+":"+kind)
}

// holdMax is file.invocation_hold_max of the unit tests.
const holdMax = 3 * time.Minute

// transcriptHoldMax is voice.transcript_hold_max of the world (M3-09), unlike holdMax so a test
// tells the windows apart.
const transcriptHoldMax = 7 * time.Minute

// holdJournal records the scheduled runs.invocation_hold_timeout jobs as "hold".
type holdJournal struct{ j *journal }

func (h holdJournal) ScheduleInvocationHoldTimeout(_ context.Context, run ids.ID, at time.Time) error {
	h.j.add("hold", expiryAt{run, at})
	return nil
}

// attachments is the fake files.Attachments: the pending reason per message and the attachment of
// a file; ForMessages knows no attachment lists (the run context is tested in
// runcontext_internal_test.go). The reads are journaled as "files:pending", "files:message-of" and
// "files:for-messages".
type attachments struct {
	j        *journal
	mu       sync.Mutex
	pending  map[ids.ID]files.PendingReason
	attached map[ids.ID]files.AttachmentRef
}

// setPending sets the attachments of message pending for their files (p) or final.
func (a *attachments) setPending(message ids.ID, p bool) {
	r := files.PendingNone
	if p {
		r = files.PendingFiles
	}
	a.setReason(message, r)
}

// setReason sets the pending reason of message (M3-09).
func (a *attachments) setReason(message ids.ID, r files.PendingReason) {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.pending[message] = r
}

func (a *attachments) attach(file, message, thread, channel ids.ID) {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.attached[file] = files.AttachmentRef{MessageID: message, ThreadID: thread, ChannelID: channel, Position: 1}
}

func (a *attachments) Attach(context.Context, files.AttachCmd) ([]files.Attachment, error) {
	return nil, errs.New(errs.CodeInternalError, "runs never attaches")
}

func (a *attachments) ForMessages(_ context.Context, messages []ids.ID) (map[ids.ID][]files.Attachment, error) {
	a.j.add("files:for-messages", slices.Clone(messages))
	return map[ids.ID][]files.Attachment{}, nil
}

func (a *attachments) DeleteForMessage(context.Context, ids.ID) error {
	return errs.New(errs.CodeInternalError, "runs never deletes attachments")
}

func (a *attachments) Relay(context.Context, files.RelayCmd) ([]files.Attachment, error) {
	return nil, errs.New(errs.CodeInternalError, "runs never relays; messaging does")
}

func (a *attachments) MessageOf(_ context.Context, file ids.ID) (files.AttachmentRef, bool, error) {
	a.j.add("files:message-of", file)
	a.mu.Lock()
	defer a.mu.Unlock()
	ref, ok := a.attached[file]
	return ref, ok, nil
}

func (a *attachments) Pending(ctx context.Context, message ids.ID) (files.PendingReason, error) {
	if !txn.InUnit(ctx) {
		return files.PendingNone, errs.New(errs.CodeInternalError, "Pending outside a unit of work")
	}
	a.j.add("files:pending", message)
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.pending[message], nil
}

// voiceModes is the fake mode of files.Transcripts (M3-09): one mode for every subject, or err;
// each call is journaled as "files:mode" with the subject.
type voiceModes struct {
	j    *journal
	mu   sync.Mutex
	mode files.Mode
	err  error
}

// set makes m the mode of every subject.
func (v *voiceModes) set(m files.Mode) {
	v.mu.Lock()
	defer v.mu.Unlock()
	v.mode = m
}

func (v *voiceModes) Mode(_ context.Context, subject ids.ID, kind string) (files.Mode, error) {
	v.j.add("files:mode", subjectRef{subject, kind})
	v.mu.Lock()
	defer v.mu.Unlock()
	return v.mode, v.err
}

// subjectRef is the subject of a Mode call.
type subjectRef struct {
	id   ids.ID
	kind string
}
