// SPDX-License-Identifier: Apache-2.0

package runstest

import (
	"context"
	"log/slog"
	"reflect"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/files"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/measure"
	"github.com/OWNER/bothy/services/server/internal/messaging"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// The collaborators of app.Deps for a test world without the module behind them. app.New refuses a
// nil collaborator, so a world that does not exercise files, voice, agent sessions or billing
// passes these: each answers like an installation where that part has nothing to say (no pending
// attachment, transcription off, no session row, no booking), and an operation the world must not
// reach is an internal error.

// errOff is the internal error of an operation a world without the module must not reach.
func errOff(what string) error {
	return errs.New(errs.CodeInternalError, "runstest: "+what+" is off in this test world")
}

// NoFiles is files.Attachments of a world without files: no message has attachments, so no
// invocation is held and a run context lists none.
type NoFiles struct{}

// Compile-time check: NoFiles is the port.
var _ files.Attachments = NoFiles{}

// Attach is refused: the world has no files to attach.
func (NoFiles) Attach(context.Context, files.AttachCmd) ([]files.Attachment, error) {
	return nil, errOff("attaching a file")
}

// ForMessages answers no attachments.
func (NoFiles) ForMessages(context.Context, []ids.ID) (map[ids.ID][]files.Attachment, error) {
	return map[ids.ID][]files.Attachment{}, nil
}

// DeleteForMessage has nothing to delete.
func (NoFiles) DeleteForMessage(context.Context, ids.ID) error { return nil }

// MessageOf knows no file.
func (NoFiles) MessageOf(context.Context, ids.ID) (files.AttachmentRef, bool, error) {
	return files.AttachmentRef{}, false, nil
}

// Pending answers that nothing is pending.
func (NoFiles) Pending(context.Context, ids.ID) (files.PendingReason, error) {
	return files.PendingNone, nil
}

// Relay copies nothing: no message has attachments.
func (NoFiles) Relay(context.Context, files.RelayCmd) ([]files.Attachment, error) { return nil, nil }

// VoiceOff is the transcription mode of a world without voice: off for everyone, so a triggering
// voice message has no transcription path.
type VoiceOff struct{}

// Mode answers files.ModeOff.
func (VoiceOff) Mode(context.Context, ids.ID, string) (files.Mode, error) { return files.ModeOff, nil }

// NoSessions is agents.Sessions and agents.RunSessions of a world without agent sessions: every
// operator run is new without a row, a start attaches none and accepts any model, and a run never
// has a session to book on or to end.
type NoSessions struct{}

// Compile-time checks: NoSessions is both ports.
var (
	_ agents.Sessions    = NoSessions{}
	_ agents.RunSessions = NoSessions{}
)

// List is refused: the world has no sessions.
func (NoSessions) List(context.Context, actor.Actor, ids.ID) ([]agents.Session, error) {
	return nil, errOff("listing sessions")
}

// Reset is refused: the world has no sessions.
func (NoSessions) Reset(context.Context, actor.Actor, ids.ID) (agents.Session, error) {
	return agents.Session{}, errOff("resetting a session")
}

// Bind is refused: the world has no sessions.
func (NoSessions) Bind(context.Context, actor.Actor, ids.ID, agents.BindCmd) (agents.Session, error) {
	return agents.Session{}, errOff("binding a session")
}

// Report is refused: the world has no sessions.
func (NoSessions) Report(context.Context, actor.Actor, ids.ID, agents.ReportCmd) (agents.Session, error) {
	return agents.Session{}, errOff("reporting a session")
}

// ForInvocation answers no row, so the run is new.
func (NoSessions) ForInvocation(context.Context, agents.InvocationSessionQuery) (agents.InvocationSession, error) {
	return agents.InvocationSession{}, nil
}

// AttachOnStart attaches no row.
func (NoSessions) AttachOnStart(context.Context, agents.AttachOnStartCmd) (ids.ID, error) {
	return ids.ID{}, nil
}

// CheckStartModel accepts every model.
func (NoSessions) CheckStartModel(string) error { return nil }

// AddCost is refused: no run of the world has a session.
func (NoSessions) AddCost(context.Context, agents.AddSessionCost) error {
	return errOff("booking on a session")
}

// ApplyCostTotals is refused: no run of the world has a session.
func (NoSessions) ApplyCostTotals(context.Context, []agents.SessionCostTotal) error {
	return errOff("applying session totals")
}

// EndForComputerUse has no session to end.
func (NoSessions) EndForComputerUse(context.Context, ids.ID) error { return nil }

// RunSession finds no row.
func (NoSessions) RunSession(context.Context, ids.ID, ids.ID) (agents.Session, bool, error) {
	return agents.Session{}, false, nil
}

// NoCosts is billing.Costs of a world without billing: a finish that reports costs is an internal
// error, every other finish books nothing.
type NoCosts struct{}

// Compile-time check: NoCosts is the port.
var _ billing.Costs = NoCosts{}

// ValidateReports refuses every report: the world books no costs.
func (NoCosts) ValidateReports([]billing.CostReport) error { return errOff("a finish with costs") }

// BookRun is refused: the world books no costs.
func (NoCosts) BookRun(context.Context, billing.BookRun) (billing.Booking, error) {
	return billing.Booking{}, errOff("booking a run")
}

// ThreadCosts is refused: the world books no costs.
func (NoCosts) ThreadCosts(context.Context, billing.ThreadCostsQuery) (billing.ThreadCosts, error) {
	return billing.ThreadCosts{}, errOff("reading thread costs")
}

// Totals is refused: the world books no costs.
func (NoCosts) Totals(context.Context, billing.TotalsQuery) ([]billing.Total, error) {
	return nil, errOff("reading cost totals")
}

// Reconcile is refused: the world books no costs.
func (NoCosts) Reconcile(context.Context, billing.ReconcileInput) (billing.ReconcileResult, error) {
	return billing.ReconcileResult{}, errOff("reconciling costs")
}

// Estimates is refused: the world books no costs.
func (NoCosts) Estimates(context.Context, billing.EstimatesQuery) (billing.EstimatePage, error) {
	return billing.EstimatePage{}, errOff("reading cost estimates")
}

// Off returns d with every collaborator d leaves nil set to the fake of a world without that part:
// the stores, schedulers and readers of components, follow-ups, wake-ups of a delivery, the run
// context, the run history, the agent sessions, billing, files and voice answer like an
// installation where the part has nothing to do, an operation the world must not reach is an
// internal error, and the counters record nothing. The core collaborators (Repo, UoW, Authorizer,
// Events, Messages, Threads, Channels, Agents, Cursors and Clock) are never filled, so app.New still
// names the one a world forgot.
//
// Example:
//
//	svc, err := app.New(cfg, runstest.Off(app.Deps{Repo: repo, UoW: uow, ...}))
func Off(d app.Deps) app.Deps {
	parts := []any{
		NoFiles{}, VoiceOff{}, NoSessions{}, NoCosts{}, noComponents{}, noCards{}, noThreadLocks{}, noSchedules{}, noHeartbeats{},
		noCounters{}, noChats{}, noContext{}, noFollowups{}, noAudit{}, noVersions{}, noPlaces{}, noOperators{},
		measure.OrNop(nil), slog.New(slog.DiscardHandler), uncorrelated,
	}
	core := map[string]bool{"Repo": true, "UoW": true, "Authorizer": true, "Events": true, "Messages": true, "Threads": true,
		"Channels": true, "Agents": true, "Cursors": true, "Clock": true}
	v := reflect.ValueOf(&d).Elem()
	for i := range v.NumField() {
		f, name := v.Field(i), v.Type().Field(i).Name
		if core[name] || !f.IsNil() {
			continue
		}
		for _, p := range parts {
			if pv := reflect.ValueOf(p); pv.Type().AssignableTo(f.Type()) {
				f.Set(pv)
				break
			}
		}
	}
	return d
}

// uncorrelated is the identity: a test world has no trace correlation to remove.
func uncorrelated(ctx context.Context) context.Context { return ctx }

// noComponents is the component store of a world without cards: no message has components, no
// interaction exists, and a write is an internal error.
type noComponents struct{}

func (noComponents) InsertComponents(context.Context, []app.ComponentRow) error {
	return errOff("a card")
}
func (noComponents) ComponentsOfMessages(context.Context, []ids.ID) ([]app.ComponentRow, error) {
	return nil, nil
}
func (noComponents) Component(context.Context, ids.ID) (app.ComponentRow, bool, error) {
	return app.ComponentRow{}, false, nil
}
func (noComponents) LockComponent(context.Context, ids.ID) (app.ComponentRow, bool, error) {
	return app.ComponentRow{}, false, nil
}
func (noComponents) LockSingleUseGroup(context.Context, ids.ID) ([]app.ComponentRow, error) {
	return nil, nil
}
func (noComponents) LockSingleUseSet(context.Context, ids.ID) ([]app.ComponentRow, error) {
	return nil, nil
}
func (noComponents) LockDueComponents(context.Context, ids.ID, time.Time) ([]app.ComponentRow, error) {
	return nil, nil
}
func (noComponents) NextComponentExpiry(context.Context, ids.ID) (time.Time, bool, error) {
	return time.Time{}, false, nil
}
func (noComponents) SetComponent(context.Context, app.ComponentWrite) (app.ComponentRow, error) {
	return app.ComponentRow{}, errOff("a card")
}
func (noComponents) ActiveComponentMessagesOfRun(context.Context, ids.ID) ([]ids.ID, error) {
	return nil, nil
}
func (noComponents) LockActiveRunComponents(context.Context, ids.ID, ids.ID) ([]app.ComponentRow, error) {
	return nil, nil
}
func (noComponents) ActiveUnboundComponentMessages(context.Context, ids.ID, ids.ID, int) ([]ids.ID, error) {
	return nil, nil
}
func (noComponents) LockActiveComponentsOfMessage(context.Context, ids.ID) ([]app.ComponentRow, error) {
	return nil, nil
}
func (noComponents) DeleteComponentsOfMessage(context.Context, ids.ID) (int64, error) { return 0, nil }
func (noComponents) InsertInteraction(context.Context, app.NewInteraction) (app.InteractionRow, error) {
	return app.InteractionRow{}, errOff("an interaction")
}
func (noComponents) InteractionByClientID(context.Context, ids.ID, ids.ID) (app.InteractionRow, bool, error) {
	return app.InteractionRow{}, false, nil
}
func (noComponents) Interaction(context.Context, ids.ID) (app.InteractionRow, bool, error) {
	return app.InteractionRow{}, false, nil
}
func (noComponents) LockInteraction(context.Context, ids.ID) (app.InteractionRow, bool, error) {
	return app.InteractionRow{}, false, nil
}
func (noComponents) SetInteractionState(context.Context, ids.ID, string, []byte, time.Time) (app.InteractionRow, error) {
	return app.InteractionRow{}, errOff("an interaction")
}
func (noComponents) RunOfInteraction(context.Context, ids.ID) (ids.ID, bool, error) {
	return ids.ID{}, false, nil
}
func (noComponents) LockRunShared(context.Context, ids.ID) (app.RunRow, bool, error) {
	return app.RunRow{}, false, nil
}

// noCards refuses every card operation: the world has no card messages.
type noCards struct{}

func (noCards) LockCard(context.Context, ids.ID) (messaging.CardFacts, error) {
	return messaging.CardFacts{}, errOff("a card")
}
func (noCards) Authors(context.Context, []ids.ID) (map[ids.ID]ids.ID, error) {
	return map[ids.ID]ids.ID{}, nil
}
func (noCards) ComponentsChanged(context.Context, ids.ID) (int64, error) { return 0, errOff("a card") }
func (noCards) CardFits(context.Context, ids.ID) error                   { return errOff("a card") }
func (noCards) PrincipalOf(context.Context, ids.ID) (messaging.PrincipalRef, error) {
	return messaging.PrincipalRef{}, errOff("a card")
}

// noThreadLocks refuses the lock of a card's thread.
type noThreadLocks struct{}

func (noThreadLocks) LockForMessageChange(context.Context, ids.ID) error {
	return errOff("the lock of a card thread")
}

// noSchedules schedules nothing: the expiry of a queued run, of a component and of a held
// invocation; a cancel timeout and an app dispatch are internal errors (a world without jobs and
// without apps).
type noSchedules struct{}

func (noSchedules) ScheduleQueuedExpiry(context.Context, ids.ID, time.Time) error    { return nil }
func (noSchedules) ScheduleComponentExpiry(context.Context, ids.ID, time.Time) error { return nil }
func (noSchedules) ScheduleInvocationHoldTimeout(context.Context, ids.ID, time.Time) error {
	return nil
}
func (noSchedules) Schedule(context.Context, ids.ID, time.Time) error {
	return errOff("the cancel timeout")
}
func (noSchedules) ScheduleAppDispatch(context.Context, app.DispatchJob) error {
	return errOff("an app dispatch")
}

// noHeartbeats refuses the read of the stall check: the world has no presence.
type noHeartbeats struct{}

func (noHeartbeats) HeartbeatStates(context.Context, []ids.ID) ([]agents.HeartbeatState, error) {
	return nil, errOff("the heartbeat read")
}

// noCounters records nothing: the transitions, the steps, the delivery signals, the billing mode
// mismatches and the errors of the rights check.
type noCounters struct{}

func (noCounters) RunTransitioned(context.Context, app.Transitioned) {}
func (noCounters) CostBooked(context.Context, app.BookedCost)        {}
func (noCounters) StepAdded(context.Context, string, string)         {}
func (noCounters) Denied(context.Context, string, string)            {}
func (noCounters) StartDispatch(ctx context.Context, _ ids.ID, _ string) (context.Context, func(string)) {
	return ctx, func(string) {}
}
func (noCounters) BillingModeMismatch(context.Context, string) {}
func (noCounters) CountError(context.Context, string)          {}

// noChats names no chat of the run history.
type noChats struct{}

func (noChats) StatsRunChats(context.Context, []ids.ID, []ids.ID) ([]chat.StatsRunChat, error) {
	return nil, nil
}

// noContext refuses the reads of the run context: the world has no context.
type noContext struct{}

func (noContext) ContextWindow(context.Context, messaging.ContextQuery) (messaging.ContextPage, error) {
	return messaging.ContextPage{}, errOff("the run context")
}
func (noContext) ContextMessage(context.Context, ids.ID) (messaging.Message, bool, error) {
	return messaging.Message{}, false, errOff("the run context")
}
func (noContext) EarlierSessionRun(context.Context, app.RunRow, ids.ID) (bool, ids.ID, error) {
	return false, ids.ID{}, errOff("the run context")
}
func (noContext) DeliveredFollowups(context.Context, ids.ID, ids.ID, []ids.ID) ([]ids.ID, error) {
	return nil, errOff("the run context")
}
func (noContext) SessionFeeders(context.Context, app.RunRow, ids.ID) ([]ids.ID, error) {
	return nil, errOff("the run context")
}
func (noContext) WithTrigger(context.Context, authorize.Resource, []ids.ID) ([]ids.ID, error) {
	return nil, errOff("the run context")
}

// noFollowups is the follow-up store of a world without follow-ups: no run has one, and storing
// one is an internal error.
type noFollowups struct{}

func (noFollowups) InsertFollowup(context.Context, ids.ID, ids.ID) error {
	return errOff("a follow-up")
}
func (noFollowups) LockOpenFollowups(context.Context, ids.ID) ([]app.FollowupRow, error) {
	return nil, nil
}
func (noFollowups) RunFollowups(context.Context, ids.ID) ([]app.FollowupRow, error) { return nil, nil }
func (noFollowups) FollowupStatesOf(context.Context, ids.ID, []ids.ID) ([]app.FollowupRow, error) {
	return nil, nil
}
func (noFollowups) LockFollowup(context.Context, ids.ID, ids.ID) (app.FollowupRow, bool, error) {
	return app.FollowupRow{}, false, nil
}
func (noFollowups) SetFollowupStates(context.Context, ids.ID, []ids.ID, lifecycle.FollowupState, time.Time) error {
	return nil
}
func (noFollowups) MoveFollowups(context.Context, ids.ID, ids.ID, []ids.ID, time.Time) error {
	return nil
}
func (noFollowups) FollowupOfMessage(context.Context, ids.ID) (app.FollowupRow, bool, error) {
	return app.FollowupRow{}, false, nil
}

// noAudit refuses every audit entry: a world without audit must not reach an audited decision.
type noAudit struct{}

func (noAudit) Record(context.Context, auditing.Entry) error { return errOff("an audit entry") }

// noVersions refuses the permission version: a world without instance must not deliver.
type noVersions struct{}

func (noVersions) PermissionVersion(context.Context) (int64, error) {
	return 0, errOff("the permission version")
}

// noPlaces refuses the chat reads of the run history and of a read-only channel.
type noPlaces struct{}

func (noPlaces) ChannelIDsOfSpace(context.Context, ids.ID) ([]ids.ID, error) {
	return nil, errOff("the places of the run history")
}
func (noPlaces) ThreadIDsOfChannels(context.Context, []ids.ID) ([]ids.ID, error) {
	return nil, errOff("the threads of a channel")
}

// noOperators refuses to change the operator of a thread.
type noOperators struct{}

func (noOperators) RepinThreadOperator(context.Context, ids.ID) (bool, error) {
	return false, errOff("the operator of a thread")
}
