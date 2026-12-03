// SPDX-License-Identifier: Apache-2.0

package app

import (
	"bytes"
	"context"
	"log/slog"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/patch"
)

// Values of the ephemeral event run.updated (05 section 6, table of ephemeral events).
const (
	eventRunUpdated         = string(authorize.EventRunUpdated)
	runUpdatedSchemaVersion = 1
	// pathStallWarnedAt is the member of the run document that runs.stall_check adds and the
	// next stored patch removes (09 5.5, M2-51).
	pathStallWarnedAt = "/stall_warned_at"
)

// A patch on an ended run is 409 conflict with reasonRunNotActive (answer.go), the reason of an
// answer to an ended run as well (ruling D-M2-10-1).

// Log messages of the patch use case; they carry the run id and codes only, never a value
// (SEC-LOG-4).
const (
	msgPublishFailed = "run.updated not published, the next patch or getRun heals the live box"
	logKeyRunID      = "bothy.run.id"
	logKeyMessageID  = "bothy.message.id"
	logKeyErrorType  = "error.type"
)

// patchOutcome is what one committed patch hands to the steps after the commit.
type patchOutcome struct {
	version int64
	event   eventlog.EphemeralEvent
	added   []patch.DocStep
	agentID ids.ID
	// channel and toolCalls are the channel of the run and the tool_call steps the patch finished
	// (tool_calls of the own measurement, M6-13).
	channel   ids.ID
	toolCalls []finishedToolCall
	// capReached is the answer's autonomy_cap_reached (09 5.8.6, AR-04).
	capReached bool
}

// Patch implements runs.Lifecycle (patchRun and the gateway op run.update, action run.update;
// M2-10). The order of the checks: the run is loaded without a lock and run.update is authorized on
// it (agent-self; authz audits the denials, an allowed patch writes no audit entry); the ops pass
// the static checks of patch.ParseOps; then, in one unit of work, the row is locked, a run that is
// not active gives 409 conflict run_not_active, a stale base_version 409 base_version_conflict with
// the document, the dynamic checks of patch.Apply run against the locked state, and the change is
// written in the lock order of 03 with exactly one version step, stall_warned_at cleared (its
// normalized ops then end with remove /stall_warned_at) and last_progress_at set to the server
// time. No event_log row, no event_seq, no audit_seq and no NOTIFY are written. Only after the unit
// of work returned without error, run.updated is published and bothy.run.steps counted.
//
// Errors: see runs.Lifecycle.Patch.
func (s *runLifecycle) Patch(ctx context.Context, in runs.PatchRun) (runs.PatchResult, error) {
	a := caller(ctx)
	row, found, err := s.d.Repo.Run(ctx, in.RunID)
	if err != nil {
		return runs.PatchResult{}, err
	}
	d, err := s.authorizeAgent(ctx, a, authorize.ActionRunUpdate, row, found, in.RunID, nil)
	if err != nil {
		return runs.PatchResult{}, err
	}
	if !d.Allowed() {
		return runs.PatchResult{}, d.Err()
	}
	raw := make([]patch.RawOp, 0, len(in.Ops))
	for _, o := range in.Ops {
		raw = append(raw, patch.RawOp{Op: o.Op, Path: o.Path, Value: o.Value})
	}
	ops, fields := patch.ParseOps(raw)
	if len(fields) > 0 {
		return runs.PatchResult{}, errs.New(errs.CodeValidationFailed, "the patch has invalid operations").WithFields(fields...)
	}
	var out patchOutcome
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		var err error
		out, err = s.patchLocked(ctx, a, in, ops)
		return err
	})
	if err != nil {
		return runs.PatchResult{}, err
	}
	s.afterPatch(ctx, out)
	return runs.PatchResult{Version: out.version, AutonomyCapReached: out.capReached}, nil
}

// patchLocked runs the locked part of Patch inside the unit of work of ctx: the row lock, the
// state and base_version checks, the dynamic checks and the write.
func (s *runLifecycle) patchLocked(ctx context.Context, a actor.Actor, in runs.PatchRun, ops []patch.Op) (patchOutcome, error) {
	row, found, err := s.d.Repo.LockRun(ctx, in.RunID)
	if err != nil {
		return patchOutcome{}, err
	}
	if !found {
		return patchOutcome{}, invisible()
	}
	// The state comes before the version: an adapter after cancel_timeout learns that the run
	// ended, not only that it is behind (ruling D-M2-10-1).
	if !row.State.Active() {
		return patchOutcome{}, errs.New(errs.CodeConflict, "the run is not active").WithReason(reasonRunNotActive)
	}
	if row.Version != in.BaseVersion {
		doc, err := s.documentOf(ctx, row)
		if err != nil {
			return patchOutcome{}, err
		}
		return patchOutcome{}, errs.New(errs.CodeBaseVersionConflict, "base_version is not the current version of the run").WithCurrent(doc)
	}
	state, err := s.patchState(ctx, row, ops)
	if err != nil {
		return patchOutcome{}, err
	}
	now := s.now()
	ch, norm, err := patch.Apply(state, ops, s.limits(), patch.Env{Now: now, NewID: ids.New})
	if err != nil {
		return patchOutcome{}, err
	}
	stored, capReached, err := s.writePatch(ctx, row, ch, ops, now)
	if err != nil {
		return patchOutcome{}, err
	}
	for _, f := range ch.Followups {
		if err := s.followups().SetState(ctx, row.ID, f.MessageID, f.State); err != nil {
			return patchOutcome{}, err
		}
	}
	info, err := s.d.Threads.Info(ctx, row.ThreadID)
	if err != nil {
		return patchOutcome{}, err
	}
	if !row.StallWarnedAt.IsZero() {
		// The stored patch cleared the stall notice (D-M2-10-2); clients learn it from the
		// normalized ops (09 5.5, 04 11.3 item 7, M2-51).
		norm = append(norm, patch.NormOp{Op: patch.OpRemove, Path: pathStallWarnedAt})
	}
	payload := s.updatedPayload(row, in.BaseVersion, stored.Version, norm)
	return patchOutcome{
		version: stored.Version, added: ch.AddedSteps, agentID: row.AgentID, capReached: capReached,
		channel: info.ChannelID, toolCalls: finishedToolCalls(state.Steps, ch.After.Steps),
		event: eventlog.EphemeralEvent{
			Type: eventRunUpdated, SchemaVersion: runUpdatedSchemaVersion,
			Actor:      &eventlog.ActorRef{Kind: eventlog.ActorAgent, PrincipalID: a.ID},
			Scope:      eventlog.Scope{SpaceID: info.SpaceID, ChannelID: info.ChannelID, ThreadID: row.ThreadID},
			Resource:   eventlog.ResourceRef{Kind: resourceRun, ID: row.ID, Version: stored.Version},
			OccurredAt: now, Payload: payload,
		},
	}, nil
}

// writePatch stores the change ch of row and, when ops name /metrics/autonomy_last, counts its
// idle flag once per input in the counts of the run's thread and person (09 5.8.6, AR-04), in the
// unit of the patch and after the run row (03 6.3). capReached is the answer's
// autonomy_cap_reached.
func (s *runLifecycle) writePatch(ctx context.Context, row RunRow, ch patch.Change, ops []patch.Op, now time.Time) (RunRow, bool, error) {
	stored, err := s.d.Repo.WritePatch(ctx, PatchWrite{ID: row.ID, Change: ch, At: now})
	if err != nil || !slices.ContainsFunc(ops, func(o patch.Op) bool { return o.Target == patch.TargetAutonomyLast }) {
		return stored, false, err
	}
	capReached, err := s.wk.idleReport(ctx, row, row.Metrics, stored.Metrics)
	return stored, capReached, err
}

// updatedPayload builds the payload of run.updated from the normalized ops; when its encoded form
// reaches sync.event_payload_max_bytes it goes without ops and with Truncated, and the gateway
// sends the whole document instead (04 section 2.2 rule 2).
func (s *runLifecycle) updatedPayload(row RunRow, base, version int64, norm []patch.NormOp) runs.RunUpdated {
	payload := runs.RunUpdated{RunID: row.ID, ThreadID: row.ThreadID, BaseVersion: base, Version: version,
		Ops: make([]runs.PatchOp, 0, len(norm))}
	for _, o := range norm {
		payload.Ops = append(payload.Ops, runs.PatchOp{Op: string(o.Op), Path: o.Path, Value: o.Value})
	}
	if b, err := encode(payload); err != nil || len(b) >= s.cfg.EventPayloadMaxBytes {
		payload.Ops, payload.Truncated = nil, true
	}
	return payload
}

// patchState reads the locked state a patch applies to: the run columns, the steps only when an
// op names a step (without their details, apart from the summary step's), and the states of the
// follow-ups the ops name.
func (s *runLifecycle) patchState(ctx context.Context, row RunRow, ops []patch.Op) (patch.DocumentState, error) {
	st := patch.DocumentState{
		StatusLine: row.StatusLine, LastTextExcerpt: row.LastTextExcerpt, Model: row.Model,
		Metrics: jsonObject(row.Metrics), Plan: jsonObject(row.Plan),
		Cost:      patch.Money{AmountMicros: row.CostMicros, Currency: row.Currency, IsEstimate: row.CostIsEstimate},
		Followups: map[ids.ID]string{},
	}
	var steps bool
	var followups []ids.ID
	for _, o := range ops {
		if o.Target == patch.TargetStep || o.Target == patch.TargetStepMember {
			steps = true
		}
		if o.Target == patch.TargetFollowupState {
			followups = append(followups, o.ID)
		}
	}
	if steps {
		rows, maxOrdinal, err := s.patchSteps(ctx, row.ID, ops)
		if err != nil {
			return patch.DocumentState{}, err
		}
		st.MaxOrdinal = maxOrdinal
		st.Steps = make([]patch.DocStep, 0, len(rows))
		for _, r := range rows {
			st.Steps = append(st.Steps, patch.DocStep{
				ID: r.ID, Ordinal: r.Ordinal, ParentStepID: r.ParentStepID, Kind: r.Kind, Name: r.Name, Title: r.Title,
				Status: r.Status, Detail: r.Detail, StartedAt: r.StartedAt, FinishedAt: r.FinishedAt,
			})
		}
	}
	if len(followups) > 0 {
		states, err := s.followups().States(ctx, row.ID, followups)
		if err != nil {
			return patch.DocumentState{}, err
		}
		st.Followups = states
	}
	return st, nil
}

// patchSteps reads the steps a patch applies to (V3-80). A patch without step adds reads only the
// steps its ops name. A patch with adds reads the number of steps and the highest ordinal first:
// while the run plus the adds stays within run.max_steps_persisted no summarization runs, so the
// named steps (the step ids of the ops and the parents of the adds) and the highest ordinal
// suffice; above it every step is read (at most run.max_steps_persisted plus the adds) for the
// summarization. maxOrdinal is 0 when every step is read.
func (s *runLifecycle) patchSteps(ctx context.Context, runID ids.ID, ops []patch.Op) ([]StepRow, int, error) {
	var named []ids.ID
	adds := 0
	for _, o := range ops {
		if o.Target == patch.TargetStepMember {
			named = append(named, o.ID)
		}
		if o.Target == patch.TargetStep {
			adds++
			named = append(named, o.ID)
			if in, ok := o.Value.(patch.StepInput); ok && !in.ParentStepID.IsZero() {
				named = append(named, in.ParentStepID)
			}
		}
	}
	slices.SortFunc(named, func(x, y ids.ID) int { return bytes.Compare(x[:], y[:]) })
	named = slices.Compact(named)
	maxOrdinal := 0
	if adds > 0 {
		facts, err := s.d.Repo.PatchStepFacts(ctx, runID)
		if err != nil {
			return nil, 0, err
		}
		if facts.Count+adds > s.cfg.MaxStepsPersisted {
			rows, err := s.d.Repo.PatchSteps(ctx, runID)
			return rows, 0, err
		}
		maxOrdinal = facts.MaxOrdinal
	}
	rows, err := s.d.Repo.PatchStepsByID(ctx, runID, named)
	return rows, maxOrdinal, err
}

// afterPatch publishes run.updated, records the tool_call steps the patch finished in tool_calls of
// the own measurement and counts the steps the adapter added; all of it happens only for a
// committed patch. A publish error is logged with the run id and never reaches the adapter: the
// patch is stored, and the next patch or a getRun heals the box (ADR 0025, Consequences).
func (s *runLifecycle) afterPatch(ctx context.Context, out patchOutcome) {
	ctx = context.WithoutCancel(ctx)
	s.publishUpdated(ctx, out.event)
	s.measureToolCalls(out.channel, out.agentID, out.toolCalls)
	if len(out.added) == 0 {
		return
	}
	handle, err := s.handleOf(ctx, out.agentID)
	if err != nil {
		return
	}
	for _, st := range out.added {
		s.d.Steps.StepAdded(ctx, handle, st.Kind)
	}
}

// limits returns the limits of the patch rules from the configuration.
func (s *runLifecycle) limits() patch.Limits {
	return patch.Limits{ExcerptMaxChars: s.cfg.ExcerptMaxChars, StatusLineMaxChars: s.cfg.StatusLineMaxChars,
		StepDetailMaxBytes: s.cfg.StepDetailMaxBytes, MaxStepsPersisted: s.cfg.MaxStepsPersisted}
}

// followups returns the follow-up port of a patch, the Followups service.
func (s *runLifecycle) followups() FollowupStates { return s.fu }

// jsonObject returns raw, or the empty object for an empty column value.
func jsonObject(raw []byte) []byte {
	if len(raw) == 0 {
		return []byte("{}")
	}
	return raw
}

// StepMetrics counts bothy.run.steps (signals.md 4.3): one per step an adapter added, after the
// commit, with the agent handle and the step kind; summary steps are not counted.
type StepMetrics interface {
	StepAdded(ctx context.Context, agentHandle, kind string)
}

// publishUpdated publishes one run.updated after its commit. A publish error is logged with the
// run id and goes no further: the change is stored, and the next patch or a getRun heals the box
// (ADR 0025, Consequences).
func (s *runLifecycle) publishUpdated(ctx context.Context, event eventlog.EphemeralEvent) {
	ctx = context.WithoutCancel(ctx)
	if box := s.publisher.Load(); box != nil {
		if err := box.p.PublishEphemeral(ctx, event); err != nil {
			s.d.Log.LogAttrs(ctx, slog.LevelWarn, msgPublishFailed, slog.String(logKeyRunID, event.Resource.ID.String()),
				slog.String(logKeyErrorType, errs.KindOf(err).String()))
		}
	}
}
