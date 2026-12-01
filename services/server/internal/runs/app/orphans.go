// SPDX-License-Identifier: Apache-2.0

package app

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/patch"
)

// stallCheckBatch is the page size of the started active runs runs.stall_check reads at once, and
// reconcileBatch the most overdue queued runs and wake-ups of each kind one run of the job
// reconciles; the next run continues (issue 1067, 1048).
const (
	stallCheckBatch = 500
	reconcileBatch  = 200
)

// StallCheck is the use case of the periodic job runs.stall_check (M2-09 design note 10). It reads
// the started active runs in pages of stallCheckBatch and the persisted heartbeat of their agents
// through the agents port, and every run OrphanVerdict finds interrupted (missing from active_runs
// of a heartbeat more than agent.presence_timeout after its start) or stale (no heartbeat for
// longer than run.orphan_timeout) fails with that reason, one unit of work per run with the row
// locked and the verdict decided again, without an actor. Nothing is retried: no new run, no new
// invocation (R-AG-17). It marks every run still in running whose last_progress_at is older than
// run.stall_after and that has no stall notice yet (09 5.5 row "No progress", M2-51 design note
// 5): one unit of work per run sets stall_warned_at with one version step, and run.updated with
// add /stall_warned_at goes out after the commit; a run in waiting_input waits for a person and is
// never marked. A run whose cancel request is older than agent.cancel_grace ends as
// runs.cancel_timeout would end it. Then it reconciles the deadlines whose job may be lost
// (reconcile, issue 1048).
//
// A failure of one run (or of the heartbeat read of a page) does not stop the others: the marking
// runs without the verdicts, every step is tried, and the job returns all failures joined, so
// River retries it (issue 1047). Errors: those of the database and the agents port.
func (s *Service) StallCheck(ctx context.Context) error {
	if s.d.Heartbeats == nil {
		return errs.New(errs.CodeInternalError, "runs: the stall check has no heartbeat reader")
	}
	// The reconciliation runs the use cases of the jobs with the context of a job, without an actor
	// (runs.wake_due writes its notes as the agent); the checks of the started runs run anonymous.
	job := ctx
	ctx = actor.WithActor(ctx, actor.Anonymous())
	var failed []error
	var after ids.ID
	for {
		rows, err := s.d.Repo.OrphanCandidates(ctx, after, stallCheckBatch)
		if err != nil {
			failed = append(failed, err)
			break
		}
		failed = append(failed, s.checkStarted(ctx, rows)...)
		if len(rows) < stallCheckBatch {
			break
		}
		after = rows[len(rows)-1].ID
	}
	failed = append(failed, s.reconcile(job)...)
	return errors.Join(failed...)
}

// checkStarted applies the verdicts, the stall marking and the overdue cancel requests to one page
// of started active runs and returns the failures, each naming its run.
func (s *Service) checkStarted(ctx context.Context, rows []StallCandidate) []error {
	failed := s.endOrphans(ctx, rows)
	for _, r := range rows {
		if !s.stalled(r.State, r.StallWarnedAt, r.LastProgressAt, s.now()) {
			continue
		}
		if err := s.markStalled(ctx, r); err != nil {
			failed = append(failed, runFailure(r.ID, err))
		}
	}
	for _, r := range rows {
		if r.CancelRequestedAt.IsZero() || s.now().Before(r.CancelRequestedAt.Add(s.cfg.CancelGrace)) {
			continue
		}
		if err := s.cancelTimeoutIfDue(ctx, r.ID); err != nil {
			failed = append(failed, runFailure(r.ID, err))
		}
	}
	return failed
}

// endOrphans fails the interrupted and stale runs of one page; a failed heartbeat read skips them
// all. It returns the failures.
func (s *Service) endOrphans(ctx context.Context, rows []StallCandidate) []error {
	agentIDs := make([]ids.ID, 0, len(rows))
	for _, r := range rows {
		agentIDs = append(agentIDs, r.AgentID)
	}
	hbs, err := s.heartbeatsOf(ctx, agentIDs)
	if err != nil {
		return []error{err}
	}
	var failed []error
	w := lifecycle.OrphanWindows{PresenceTimeout: s.cfg.PresenceTimeout, OrphanTimeout: s.cfg.OrphanTimeout}
	for _, r := range rows {
		if lifecycle.OrphanVerdict(candidateRun(r), hbs[r.AgentID], s.d.Clock.Now(), w) == lifecycle.OrphanNone {
			continue
		}
		if err := s.endOrphan(ctx, r.ID, w); err != nil {
			failed = append(failed, runFailure(r.ID, err))
		}
	}
	return failed
}

// reconcile does the work of the deadline jobs whose job may be lost (issue 1048; ruling
// D-AR-04-2 schedules each deadline once): the queued runs past run.queued_max_age, past their
// hold or past agent.cancel_grace after their cancel request go through ExpireQueued,
// InvocationHoldTimeout and CancelTimeout; the pending wake-ups past their deadline and the due at
// wake-ups of a free thread go through WakeDue. At most reconcileBatch of each; every use case
// locks and decides again, so a job that runs at the same time changes nothing twice. ctx is the
// context of the job, without an actor, as the jobs run. It returns the failures, each naming its
// run or wake-up.
func (s *Service) reconcile(ctx context.Context) []error {
	var failed []error
	now := s.now()
	queued, err := s.d.Repo.OverdueQueuedRuns(ctx, OverdueQueued{ExpiredBefore: now.Add(-s.cfg.QueuedMaxAge), Now: now,
		CancelBefore: now.Add(-s.cfg.CancelGrace), Limit: reconcileBatch})
	if err != nil {
		failed = append(failed, err)
	}
	for _, id := range queued {
		for _, step := range []func(context.Context, ids.ID) error{s.cancelTimeoutIfDue, s.ExpireQueued, s.InvocationHoldTimeout} {
			if err := step(ctx, id); err != nil {
				failed = append(failed, runFailure(id, err))
			}
		}
	}
	return append(failed, s.reconcileWakes(ctx, now)...)
}

// reconcileWakes runs runs.wake_due for the overdue and the due wake-ups; nothing without bound
// wake-ups. It returns the failures.
func (s *Service) reconcileWakes(ctx context.Context, now time.Time) []error {
	b := s.wakes.Load()
	if b == nil {
		return nil
	}
	var failed []error
	for _, read := range []func(context.Context, time.Time, int) ([]ids.ID, error){b.d.Repo.OverdueWakes, b.d.Repo.DueAtWakes} {
		wakes, err := read(ctx, now, reconcileBatch)
		if err != nil {
			failed = append(failed, err)
			continue
		}
		for _, id := range wakes {
			if err := s.WakeDue(ctx, id, time.Time{}); err != nil {
				failed = append(failed, fmt.Errorf("runs: wake-up %s: %w", id, err))
			}
		}
	}
	return failed
}

// runFailure names the run of a failure of runs.stall_check.
func runFailure(id ids.ID, err error) error { return fmt.Errorf("runs: run %s: %w", id, err) }

// stalled reports a run of 09 5.5 row "No progress" at now: running, a last_progress_at older
// than run.stall_after and no stall notice. A run without last_progress_at (started before the
// column existed, ruling D-M2-51-2) is never stalled.
func (s *Service) stalled(state lifecycle.State, warnedAt, progressAt, now time.Time) bool {
	return state == lifecycle.StateRunning && warnedAt.IsZero() && !progressAt.IsZero() &&
		progressAt.Before(now.Add(-s.cfg.StallAfter))
}

// markStalled sets the stall notice of the run read as r in its own unit of work: the row is
// locked and must still be at r.Version and stalled (compare-and-swap), so a patch, a start or an
// end stored in between wins and the run is skipped. After the commit run.updated carries
// add /stall_warned_at from r.Version to the new version (04 11.3 item 7).
func (s *Service) markStalled(ctx context.Context, r StallCandidate) error {
	var event *eventlog.EphemeralEvent
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		event = nil
		row, found, err := s.d.Repo.LockRun(ctx, r.ID)
		if err != nil || !found {
			return err
		}
		now := s.now()
		if row.Version != r.Version || !s.stalled(row.State, row.StallWarnedAt, row.LastProgressAt, now) {
			return nil
		}
		stored, marked, err := s.d.Repo.MarkRunStalled(ctx, StallMark{ID: row.ID, Version: row.Version, At: now,
			StalledBefore: now.Add(-s.cfg.StallAfter)})
		if err != nil || !marked {
			return err
		}
		info, err := s.d.Threads.Info(ctx, row.ThreadID)
		if err != nil {
			return err
		}
		value, err := encode(stamp(stored.StallWarnedAt))
		if err != nil {
			return err
		}
		payload := s.updatedPayload(row, row.Version, stored.Version,
			[]patch.NormOp{{Op: patch.OpAdd, Path: pathStallWarnedAt, Value: value}})
		event = &eventlog.EphemeralEvent{
			Type: eventRunUpdated, SchemaVersion: runUpdatedSchemaVersion,
			Scope:      eventlog.Scope{SpaceID: info.SpaceID, ChannelID: info.ChannelID, ThreadID: row.ThreadID},
			Resource:   eventlog.ResourceRef{Kind: resourceRun, ID: row.ID, Version: stored.Version},
			OccurredAt: now, Payload: payload,
		}
		return nil
	})
	if err != nil || event == nil {
		return err
	}
	s.publishUpdated(ctx, *event)
	return nil
}

// heartbeatsOf reads the persisted heartbeat of every agent of agentIDs (each once).
func (s *Service) heartbeatsOf(ctx context.Context, agentIDs []ids.ID) (map[ids.ID]lifecycle.HeartbeatState, error) {
	slices.SortFunc(agentIDs, func(a, b ids.ID) int { return bytes.Compare(a[:], b[:]) })
	agentIDs = slices.Compact(agentIDs)
	states, err := s.d.Heartbeats.HeartbeatStates(ctx, agentIDs)
	if err != nil {
		return nil, err
	}
	out := make(map[ids.ID]lifecycle.HeartbeatState, len(states))
	for _, h := range states {
		out[h.AgentID] = lifecycle.HeartbeatState{At: h.LastHeartbeatAt, ActiveRuns: h.ActiveRunIDs, ActiveRunsReported: h.ActiveRunsReported}
	}
	return out, nil
}

// endOrphan fails one run found orphaned in its own unit of work: the row is locked, the
// persisted heartbeat of its agent read again and the verdict decided again on both, so a start,
// an end or a heartbeat of the adapter stored in between wins.
func (s *Service) endOrphan(ctx context.Context, id ids.ID, w lifecycle.OrphanWindows) error {
	return s.d.UoW.Do(ctx, func(ctx context.Context) error {
		row, found, err := s.d.Repo.LockRun(ctx, id)
		if err != nil || !found {
			return err
		}
		hbs, err := s.heartbeatsOf(ctx, []ids.ID{row.AgentID})
		if err != nil {
			return err
		}
		var reason string
		switch lifecycle.OrphanVerdict(activeRun(row), hbs[row.AgentID], s.d.Clock.Now(), w) {
		case lifecycle.OrphanInterrupted:
			reason = lifecycle.RunReasonInterrupted
		case lifecycle.OrphanStale:
			reason = lifecycle.RunReasonStale
		case lifecycle.OrphanNone:
			return nil
		}
		_, err = s.endRun(ctx, row, lifecycle.StateFailed, reason, lifecycle.SetterServer, TransitionStore{})
		return err
	})
}

// activeRun is the domain view of a run row for the verdicts.
func activeRun(r RunRow) lifecycle.LiveRun {
	return lifecycle.LiveRun{ID: r.ID, AgentID: r.AgentID, TriggeredBy: r.TriggeredBy, ThreadID: r.ThreadID, State: r.State,
		QueuedAt: r.QueuedAt, StartedAt: r.StartedAt}
}

// candidateRun is the domain view of a stall candidate for the verdicts.
func candidateRun(r StallCandidate) lifecycle.LiveRun {
	return lifecycle.LiveRun{ID: r.ID, AgentID: r.AgentID, TriggeredBy: r.TriggeredBy, ThreadID: r.ThreadID, State: r.State,
		QueuedAt: r.QueuedAt, StartedAt: r.StartedAt}
}
