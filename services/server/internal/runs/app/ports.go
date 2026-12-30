// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/patch"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
)

// RunRow is one row of runs as this module reads it. Zero values are NULL, except DurationMS,
// which HasDuration marks, and the JSON columns, which hold the stored object ("{}" at least).
type RunRow struct {
	ID, ThreadID, AgentID ids.ID
	// ChannelID is runs.channel_id, the copy of the channel of the thread that runs keeps for the
	// list reads (V3-79); zero for NULL (not filled by runs.channel_backfill yet). It is a filter
	// hint only: every read resolves the thread through chat again.
	ChannelID ids.ID
	// AgentSessionID is runs.agent_session_id: the agent_sessions row the run attached at its
	// start or at the first agent_session.report (M2-12); zero for NULL, always for a guest run.
	AgentSessionID ids.ID
	// TriggerKind is message, command, interaction, team or wake.
	TriggerKind string
	// TriggeringMessageID, TriggeringCommandID, TriggeringInteractionID and TriggeringWakeID (a wake
	// run, AR-04) name the trigger.
	TriggeringMessageID, TriggeringCommandID, TriggeringInteractionID, TriggeringWakeID ids.ID
	// TriggeredBy is the person who triggered.
	TriggeredBy ids.ID
	State       lifecycle.State
	// StateReason is a reason of 09 5.2; "" for NULL.
	StateReason string
	Version     int64
	// BillingModeExpected is never empty; BillingModeUsed "" for NULL.
	BillingModeExpected, BillingModeUsed string
	// InvocationJTI is runs.invocation_jti; RenewedFromJTI runs.renewed_from_jti and StartedJTI
	// runs.started_jti (zero for NULL).
	InvocationJTI, RenewedFromJTI, StartedJTI ids.ID
	// BillingEvidence is the stored object billing_evidence.v1 ("{}" at least).
	BillingEvidence []byte
	// Model, StatusLine, LastTextExcerpt and Summary are "" for NULL.
	Model, StatusLine, LastTextExcerpt, Summary string
	// Plan and Metrics are the stored JSON objects.
	Plan, Metrics []byte
	// CostMicros, Currency and CostIsEstimate are the cost columns.
	CostMicros     int64
	Currency       string
	CostIsEstimate bool
	// QueuedAt is never zero; StartedAt and FinishedAt are zero for NULL.
	QueuedAt, StartedAt, FinishedAt time.Time
	// InvocationHeldUntil is runs.invocation_held_until (R-DM-44, M3-07): the release time of a
	// held agent.invocation; zero for NULL (never held, or released).
	InvocationHeldUntil time.Time
	// DurationMS is runs.duration_ms when HasDuration.
	DurationMS  int64
	HasDuration bool
	// StallWarnedAt is runs.stall_warned_at, the stall notice of runs.stall_check; LastProgressAt
	// is runs.last_progress_at, the server time of the last start or stored patch (09 5.5,
	// M2-51). Zero for NULL.
	StallWarnedAt, LastProgressAt time.Time
	// CancelRequestedAt and CancelReason are the first cancel request of an active run that waits
	// for its adapter or runs.cancel_timeout (09 section 8): zero and "" while none was made.
	CancelRequestedAt time.Time
	CancelReason      string
}

// StallCandidate is the part of a started active run that runs.stall_check decides on (issue
// 1067): the verdicts of OrphanVerdict, the stall marking and an overdue cancel request.
type StallCandidate struct {
	ID, ThreadID, AgentID, TriggeredBy ids.ID
	State                              lifecycle.State
	Version                            int64
	// QueuedAt is never zero; StartedAt, StallWarnedAt, LastProgressAt and CancelRequestedAt are
	// zero for NULL.
	QueuedAt, StartedAt, StallWarnedAt, LastProgressAt, CancelRequestedAt time.Time
}

// OverdueQueued is the input of Repository.OverdueQueuedRuns.
type OverdueQueued struct {
	ExpiredBefore, Now, CancelBefore time.Time
	Limit                            int
}

// StepRow is one row of run_steps. Zero values are NULL.
type StepRow struct {
	ID, RunID ids.ID
	// Ordinal is given by AppendStep; ignored on input.
	Ordinal int
	// ParentStepID is zero for none.
	ParentStepID ids.ID
	// Kind, Name, Title and Status are the column values.
	Kind, Name, Title, Status string
	// Detail is the stored JSON object; nil or empty means "{}".
	Detail []byte
	// StartedAt is the start; FinishedAt zero for NULL.
	StartedAt, FinishedAt time.Time
}

// NewRun is the input of Repository.InsertRun: a run in queued with version 1.
type NewRun struct {
	ID, ThreadID, AgentID, TriggeredBy ids.ID
	// TriggerKind is message, command, interaction, team or wake; TriggeringMessageID is set for
	// message and team, TriggeringCommandID for command (M2-16), TriggeringInteractionID for
	// interaction (M2-15) and TriggeringWakeID for wake.
	TriggerKind                                                       string
	TriggeringMessageID, TriggeringCommandID, TriggeringInteractionID ids.ID
	// TriggeringWakeID is the wake-up of a wake run (AR-04); zero otherwise.
	TriggeringWakeID ids.ID
	// BillingModeExpected is the agent's billing mode at the acceptance (ruling D-M2-05-5).
	BillingModeExpected string
	// InvocationJTI is a fresh UUIDv7 that no token carries (ruling D-M2-05-4).
	InvocationJTI ids.ID
	// QueuedAt is the acceptance time.
	QueuedAt time.Time
	// InvocationHeldUntil is the release time of a held agent.invocation (M3-07); zero stores NULL
	// (not held).
	InvocationHeldUntil time.Time
	// StateReason is the wait reason of the new run (09 5.2.1): invocation_held for a held run, ""
	// (NULL) otherwise.
	StateReason string
}

// TransitionWrite is the input of Repository.TransitionRun: the compare-and-swap on state and
// version of 03 runs.
type TransitionWrite struct {
	ID ids.ID
	// From and Version are the expected current state and version.
	From    lifecycle.State
	Version int64
	// To is the new state; Reason the stored state_reason ("" for NULL).
	To     lifecycle.State
	Reason string
	// At is the time of the change: started_at = COALESCE(started_at, At) for running, finished_at
	// = At and duration_ms = At - started_at (NULL when never started) for an end state.
	At time.Time
	// Columns stored with the same swap (M2-09); zero values keep the column. StartedJTI also
	// clears renewed_from_jti (a start, 09 4.5.1).
	StartedJTI                                  ids.ID
	BillingModeUsed, Model, StatusLine, Summary string
	// BillingEvidence and Metrics are JSON objects; nil keeps the column.
	BillingEvidence, Metrics []byte
	// Cost are the cost columns of a finish that booked costs (M2-22); nil keeps them.
	Cost *CostColumns
}

// Feeder is one row of 03 run_feeders: a principal who fed a run through source (token.Feed*);
// PrincipalID is zero for an input that speaks for no person.
type Feeder struct {
	PrincipalID ids.ID
	Source      string
}

// DeliveryWrite is the input of Repository.RecordDelivery: the columns an allowed delivery
// stores (M2-08). JTI replaces invocation_jti and sets renewed_from_jti to
// RenewedFromJTI (NULL when zero, so a delivery clears it); a zero JTI keeps both (a delivery
// that may not start the run).
type DeliveryWrite struct {
	ID ids.ID
	// JTI is the jti of the new token when the matrix records it; zero otherwise.
	JTI ids.ID
	// RenewedFromJTI is the jti a renewal replaced or kept (M2-09); zero for a
	// delivery.
	RenewedFromJTI ids.ID
	// BillingModeExpected is the configured agents.billing_mode now.
	BillingModeExpected string
}

// PatchWrite is the input of Repository.WritePatch: the run and the change patch.Apply computed.
type PatchWrite struct {
	ID     ids.ID
	Change patch.Change
	// At is the server time of the patch, stored as runs.last_progress_at (09 5.5, M2-51).
	At time.Time
}

// StallMark is the input of Repository.MarkRunStalled (09 5.5, M2-51).
type StallMark struct {
	ID ids.ID
	// Version is the version the job read; another version means the run changed in between.
	Version int64
	// At is the time of the notice; StalledBefore is At minus run.stall_after: only a run whose
	// last_progress_at lies before it is marked.
	At, StalledBefore time.Time
}

// RunKey is the keyset position (queued_at DESC, id DESC) of the run lists; FinishedAt is the
// position (finished_at DESC, id DESC) of the run history (F-LAUFHISTORIE).
type RunKey struct {
	QueuedAt   time.Time
	FinishedAt time.Time
	ID         ids.ID
}

// ThreadRunsRead is the input of Repository.ThreadRuns.
type ThreadRunsRead struct {
	ThreadID ids.ID
	// After is the keyset position the page starts after; nil for the first page.
	After *RunKey
	Limit int
}

// LiveFacts are the live-frame facts of one run (Repository.LiveFacts): the kind and name of its
// newest running step ("" for none) and whether an active approval component waits.
type LiveFacts struct {
	StepKind, StepName string
	ApprovalPending    bool
}

// ActiveRunsRead is the input of Repository.ActiveRuns.
type ActiveRunsRead struct {
	// AgentID keeps one agent; zero for all.
	AgentID ids.ID
	// ChannelIDs keeps the runs of these channels plus the runs without a channel (V3-79); nil
	// reads every channel (the base frame of the live stream), an empty non-nil list only the runs
	// without a channel.
	ChannelIDs []ids.ID
	// After is the keyset position the batch starts after; nil for the first batch.
	After *RunKey
	Limit int
}

// StepFacts are the number of steps of a run and its highest ordinal (Repository.PatchStepFacts).
type StepFacts struct {
	Count, MaxOrdinal int
}

// RunThread is a run and its thread (Repository.RunsWithoutChannel, V3-79).
type RunThread struct {
	ID, ThreadID ids.ID
}

// RunChannel is the channel runs.channel_backfill found for a run (Repository.FillRunChannels).
type RunChannel struct {
	ID, ChannelID ids.ID
}

// HistoryRead is the input of Repository.HistoryRuns (F-LAUFHISTORIE): the finished runs of
// ChannelIDs plus the runs without a channel (V3-79), optionally of one agent and one end state.
type HistoryRead struct {
	// ChannelIDs are the visible channels of the caller's Scope, narrowed to one space; empty
	// reads nothing.
	ChannelIDs []ids.ID
	// AgentID keeps one agent; zero for all.
	AgentID ids.ID
	// State keeps completed, failed or cancelled; "" for all three.
	State string
	// After is the keyset position (FinishedAt and ID) the batch starts after; nil for the first.
	After *RunKey
	Limit int
}

// StepsRead is the input of Repository.Steps: the steps of RunID with ordinal above AfterOrdinal
// (0 for the first page), ascending, at most Limit.
type StepsRead struct {
	RunID        ids.ID
	AfterOrdinal int
	Limit        int
}

// ActiveCount is one group of the gauge bothy.run.active: the number of active runs of one agent
// in one state.
type ActiveCount struct {
	AgentID ids.ID
	State   lifecycle.State
	Count   int64
}

// Repository is the outgoing port of the run rows; adapters/postgres implements it over runs and
// run_steps. Reads join the ambient transaction of ctx; writes need one. The queries follow the
// visibility rule of D-M2-05-9: they read the rows of one thread or run whose visibility the use
// case checked first, the active runs whose threads the use case resolves and filters, or (the
// gauge) all active runs without a principal. Errors are kernel/errs errors.
type Repository interface {
	// InsertRun inserts r in queued with ON CONFLICT on the partial unique index of the active
	// run of a thread DO NOTHING; inserted is false when the thread has an active run (R-DM-14).
	InsertRun(ctx context.Context, r NewRun) (row RunRow, inserted bool, err error)
	// Run reads the run id; found is false for an unknown id.
	Run(ctx context.Context, id ids.ID) (row RunRow, found bool, err error)
	// ActiveRunOfThread reads the run in queued, running or waiting_input of the thread.
	ActiveRunOfThread(ctx context.Context, threadID ids.ID) (row RunRow, found bool, err error)
	// CompletedRunOfAgent reports whether the agent has a completed run in the thread: the
	// thread operator rule of 09 3.4 step 4a (addendum of 2026-10-30).
	CompletedRunOfAgent(ctx context.Context, threadID, agentID ids.ID) (bool, error)
	// LockRun reads the run id with its row lock for the rest of the unit of work (SELECT ... FOR
	// UPDATE, M2-08); found is false for an unknown id. It needs a unit of work.
	LockRun(ctx context.Context, id ids.ID) (row RunRow, found bool, err error)
	// LockRunForAnswer reads thread, agent, state and end of the run id with a shared row lock for the
	// rest of the unit of work (SELECT ... FOR SHARE, M2-19): an end of the run
	// waits for the commit of the answer, or the answer waits and sees the end state. found is
	// false for an unknown id. It needs a unit of work.
	LockRunForAnswer(ctx context.Context, id ids.ID) (run lifecycle.AnswerRun, found bool, err error)
	// RecordFeeders records the principals of one source of 03 run_feeders for the run, a zero
	// principal for an input that speaks for no person; a row already stored changes nothing. The
	// rows are append-only: nothing the server does removes them except the run's deletion.
	RecordFeeders(ctx context.Context, runID ids.ID, source string, principals []ids.ID) error
	// Feeders reads every recorded feeder of the run (03 run_feeders).
	Feeders(ctx context.Context, runID ids.ID) ([]Feeder, error)
	// RecordAnswer stores in 03 run_answers that the agent's message messageID answers the run
	// runID (an answer whose run_id the check accepted, or a live box anchor); a row already
	// stored changes nothing. The rows never change; they go with their run.
	RecordAnswer(ctx context.Context, messageID, runID ids.ID) error
	// AnswerRun reads the run the message answers (03 run_answers); found is false for none.
	AnswerRun(ctx context.Context, messageID ids.ID) (runID ids.ID, found bool, err error)
	// RecordDelivery stores the columns of an allowed delivery and raises version by one; the
	// caller holds the row lock and calls it only when a column changes. Errors: not_found for an
	// unknown run.
	RecordDelivery(ctx context.Context, w DeliveryWrite) (RunRow, error)
	// TransitionRun runs the compare-and-swap of w; changed is false when no row has the id, From
	// and Version (the caller reads the row to tell a missing run from a concurrent change).
	TransitionRun(ctx context.Context, w TransitionWrite) (row RunRow, changed bool, err error)
	// AppendStep inserts s with the next ordinal of its run (one more than the highest, 1 for the
	// first) and returns it as stored. The caller holds the row lock of the run (TransitionRun).
	AppendStep(ctx context.Context, s StepRow) (StepRow, error)
	// StepCounts counts the steps of each of runIDs in one statement; a run without steps is
	// absent.
	StepCounts(ctx context.Context, runIDs []ids.ID) (map[ids.ID]int, error)
	// Steps reads one page of steps of a run by ordinal.
	Steps(ctx context.Context, q StepsRead) ([]StepRow, error)
	// AllSteps reads every step of a run by ordinal.
	AllSteps(ctx context.Context, runID ids.ID) ([]StepRow, error)
	// ThreadRuns reads the runs of one thread in keyset order (queued_at DESC, id DESC).
	ThreadRuns(ctx context.Context, q ThreadRunsRead) ([]RunRow, error)
	// ActiveRuns reads the runs in queued, running or waiting_input in keyset order (queued_at
	// DESC, id DESC), optionally of one agent and of some channels (V3-79).
	ActiveRuns(ctx context.Context, q ActiveRunsRead) ([]RunRow, error)
	// HistoryRuns reads the finished runs of q.ChannelIDs and the finished runs without a channel
	// in keyset order (finished_at DESC, id DESC), optionally of one agent and one end state
	// (listRunHistory, F-LAUFHISTORIE, V3-79).
	HistoryRuns(ctx context.Context, q HistoryRead) ([]RunRow, error)
	// MoveRunsOfThread sets runs.channel_id of every run of threadID to channelID (chat.ThreadMoved,
	// in the transaction of the move; V3-79).
	MoveRunsOfThread(ctx context.Context, threadID, channelID ids.ID) error
	// RunsWithoutChannel reads the next page of runs without a channel in ascending id after
	// afterID (zero for the first), at most limit, with their threads (runs.channel_backfill).
	RunsWithoutChannel(ctx context.Context, afterID ids.ID, limit int) ([]RunThread, error)
	// FillRunChannels sets the channel of each run of fills where it is still NULL and returns the
	// number of rows it changed (runs.channel_backfill).
	FillRunChannels(ctx context.Context, fills []RunChannel) (int64, error)
	// ActiveCounts groups the active runs by agent and state for the gauge bothy.run.active.
	ActiveCounts(ctx context.Context) ([]ActiveCount, error)
	// RunningOfAgent reads the runs of agentID in state running in ascending id, never nil
	// (maintenance mode, M7-08).
	RunningOfAgent(ctx context.Context, agentID ids.ID) ([]runs.RunningRun, error)
	// LiveFacts reads the newest running step (kind and name) and the approval flag of each run of
	// runIDs for the live frame of stats (M6-15); a run without either is absent or has empty
	// values.
	LiveFacts(ctx context.Context, runIDs []ids.ID) (map[ids.ID]LiveFacts, error)
	// LiveSteps reads, per run of runIDs, the steps of its agent tree in step order: the task
	// steps, the running tool calls and the tool calls that started a task
	// (docs/design/topology-agent-tree.md 3); a run without any is absent.
	LiveSteps(ctx context.Context, runIDs []ids.ID) (map[ids.ID][]runs.LiveStep, error)
	// LockActiveRunsByStarter locks the active runs triggered by one of principalIDs in ascending
	// id (R-SY-11, M2-09). It needs a unit of work.
	LockActiveRunsByStarter(ctx context.Context, principalIDs []ids.ID) ([]RunRow, error)
	// LockQueuedRunsOfAgent locks the queued runs of agentID in ascending id (09 5.2.1).
	LockQueuedRunsOfAgent(ctx context.Context, agentID ids.ID) ([]RunRow, error)
	// SetQueuedReason stores the wait reason of the queued run id ("" stores NULL) with one
	// version step; found is false when the run is no longer queued.
	SetQueuedReason(ctx context.Context, id ids.ID, reason string) (row RunRow, found bool, err error)
	// LockActiveRunsByAgent locks the active runs of agentID in ascending id (09 2.1, M2-09). It
	// needs a unit of work.
	LockActiveRunsByAgent(ctx context.Context, agentID ids.ID) ([]RunRow, error)
	// PatchSteps reads every step of a run in ordinal order for a patch (M2-10): the caller holds
	// the row lock of the run (LockRun). Detail is loaded only for the summary step
	// (patch.IsSummaryStep), nil for every other step, so a run with many large details is not
	// read in full on every patch.
	PatchSteps(ctx context.Context, runID ids.ID) ([]StepRow, error)
	// PatchStepFacts reads the number of steps of a run and its highest ordinal (0 without steps)
	// for a patch that adds steps (V3-80); the caller holds the row lock of the run.
	PatchStepFacts(ctx context.Context, runID ids.ID) (StepFacts, error)
	// PatchStepsByID reads the steps of stepIDs of a run in ordinal order with the detail rule of
	// PatchSteps (V3-80); an id the run does not have is absent. The caller holds the row lock.
	PatchStepsByID(ctx context.Context, runID ids.ID, stepIDs []ids.ID) ([]StepRow, error)
	// WritePatch stores the change of one patch in the lock order of 03 (M2-10):
	// one UPDATE of the run row with version = version + 1 and stall_warned_at = NULL, then the
	// deletes, updates and inserts of run_steps; it returns the run row as stored. The caller holds
	// the row lock. Errors: not_found for an unknown run, internal outside a unit of work.
	WritePatch(ctx context.Context, w PatchWrite) (RunRow, error)
	// ActiveRunsOfThreads reads the active runs of threadIDs (at most one per thread, R-DM-14) for
	// the delivery reads of runs.LiveBox, whose recipients the gateway admitted.
	ActiveRunsOfThreads(ctx context.Context, threadIDs []ids.ID) ([]RunRow, error)
	// LockActiveRunsByThreads locks the active runs of the threads in ascending id (M8-03: a
	// channel became read-only). It needs a unit of work.
	LockActiveRunsByThreads(ctx context.Context, threadIDs []ids.ID) ([]RunRow, error)
	// OrphanCandidates reads at most limit runs in running or waiting_input with an id after
	// afterID (zero: from the start), ascending by id, for the job runs.stall_check (M2-09); a
	// thread has at most one (R-DM-14).
	OrphanCandidates(ctx context.Context, afterID ids.ID, limit int) ([]StallCandidate, error)
	// OverdueQueuedRuns returns at most q.Limit queued runs, ascending by id, queued at or before
	// q.ExpiredBefore, held until at or before q.Now, or with a cancel request at or before
	// q.CancelBefore (the reconciliation of runs.stall_check).
	OverdueQueuedRuns(ctx context.Context, q OverdueQueued) ([]ids.ID, error)
	// MarkRunStalled sets stall_warned_at to m.At and raises the version by one when the run is
	// still running at m.Version, has no notice and made no progress since m.StalledBefore; false
	// when the row did not match (09 5.5, M2-51). It needs a unit of work and the row lock.
	MarkRunStalled(ctx context.Context, m StallMark) (row RunRow, marked bool, err error)
	// RequestCancel stores at and reason as the cancel request of the active run id when it has
	// none; false when it has one or has ended. No version step. It needs
	// a unit of work and the row lock.
	RequestCancel(ctx context.Context, id ids.ID, at time.Time, reason string) (row RunRow, stored bool, err error)
	// LockActiveRunOfThread reads the run in queued, running or waiting_input of the thread with
	// its row lock for the rest of the unit of work (M2-11): a run that ended while
	// the statement waited is not found. It needs a unit of work.
	LockActiveRunOfThread(ctx context.Context, threadID ids.ID) (row RunRow, found bool, err error)
	// LockActiveRunsOfMessage reads the runs in queued, running or waiting_input whose triggering
	// message is messageID, in any thread, with their row locks in ascending id. It needs a unit of
	// work.
	LockActiveRunsOfMessage(ctx context.Context, messageID ids.ID) ([]RunRow, error)
	// RaiseRunVersion raises runs.version by one for a stored change of the run document outside a
	// patch (a follow-up accepted, refused or deleted, M2-11) and returns the new
	// version. The caller holds the row lock. Errors: not_found for an unknown run, internal
	// outside a unit of work.
	RaiseRunVersion(ctx context.Context, id ids.ID) (int64, error)
	// LockHeldRunsOfMessage locks the queued runs triggered by messageID whose agent.invocation is
	// held (invocation_held_until set), in ascending id, and returns their ids (M3-07, the
	// subscriber of files.FileFinalized). It needs a unit of work.
	LockHeldRunsOfMessage(ctx context.Context, messageID ids.ID) ([]ids.ID, error)
	// ReleaseHeldInvocation clears invocation_held_until and the wait reason invocation_held of a
	// queued held run, raises version by one and returns the row (M3-07, 09 5.2.1); released is
	// false when the run is not queued or not held, which leaves it unchanged. The caller holds
	// the row lock. Errors: internal outside a unit of work.
	ReleaseHeldInvocation(ctx context.Context, id ids.ID) (row RunRow, released bool, err error)
	// SetRunSession writes runs.agent_session_id of runID and nothing else: no version change and
	// no event (M2-12). It needs a unit of work. Errors: not_found for an
	// unknown run.
	SetRunSession(ctx context.Context, runID, sessionID ids.ID) error
	// SetCostTotal writes cost_micros, currency and cost_is_estimate of the run t.RunID and raises
	// version by one when one of them differs (M2-28); changed is false for an equal
	// or unknown run, which stays untouched. It needs a unit of work.
	SetCostTotal(ctx context.Context, t billing.RunCostTotal) (changed bool, err error)
	// SessionUsed reports whether some run of threadID has runs.agent_session_id = sessionID, the
	// difference of resume and bind (09 9.1, M2-12). A session row belongs to one
	// thread, so the thread bounds the lookup.
	SessionUsed(ctx context.Context, threadID, sessionID ids.ID) (bool, error)
}

// FollowupRow is one row of run_followups (M2-11).
type FollowupRow struct {
	RunID, MessageID ids.ID
	State            lifecycle.FollowupState
}

// FollowupRepository is the outgoing port of the run_followups rows (M2-11); adapters/postgres
// implements it next to Repository. Every read names the rows of one run, or one message, whose
// run the use case authorized or changes in the same unit of work (07 section 7.4 rule 1). Writes
// and locking reads need the unit of work; the caller holds the row lock of the run first (03
// section 6.3). Errors are kernel/errs errors.
type FollowupRepository interface {
	// InsertFollowup inserts the follow-up messageID of runID in queued.
	InsertFollowup(ctx context.Context, runID, messageID ids.ID) error
	// LockOpenFollowups locks the follow-ups of runID in queued or delivered in ascending
	// message_id.
	LockOpenFollowups(ctx context.Context, runID ids.ID) ([]FollowupRow, error)
	// RunFollowups reads every follow-up of runID in ascending message_id (the run document).
	RunFollowups(ctx context.Context, runID ids.ID) ([]FollowupRow, error)
	// FollowupStatesOf reads the follow-ups of runID among messageIDs.
	FollowupStatesOf(ctx context.Context, runID ids.ID, messageIDs []ids.ID) ([]FollowupRow, error)
	// LockFollowup reads the follow-up messageID of runID with its row lock; found is false
	// when the message is no follow-up of the run.
	LockFollowup(ctx context.Context, runID, messageID ids.ID) (row FollowupRow, found bool, err error)
	// SetFollowupStates stores state for the follow-ups messageIDs of runID.
	SetFollowupStates(ctx context.Context, runID ids.ID, messageIDs []ids.ID, state lifecycle.FollowupState, at time.Time) error
	// MoveFollowups moves the follow-ups messageIDs of fromRunID to toRunID in queued.
	MoveFollowups(ctx context.Context, fromRunID, toRunID ids.ID, messageIDs []ids.ID, at time.Time) error
	// FollowupOfMessage reads the follow-up of messageID without a lock; found is false when the
	// message is no follow-up.
	FollowupOfMessage(ctx context.Context, messageID ids.ID) (row FollowupRow, found bool, err error)
}

// RunBindings is the outgoing port of the acting-for resolution (07 guard rule SR9, M2-14): one run
// by primary key with the columns that bind a request to its triggering person. It is separate from
// Repository because it runs during the authentication of a request, before any unit of work and
// without a lock, and reads runs without the visible-channel predicate; adapters/postgres
// implements both.
type RunBindings interface {
	// RunBinding reads the run id; found is false for an unknown id. Errors are kernel/errs
	// errors (internal for a failed read).
	RunBinding(ctx context.Context, id ids.ID) (binding token.RunBinding, found bool, err error)
}

// ComputerSessions is the outgoing port of runs to the computer sessions of the module terminal
// (CU-04; internal/wire binds it to terminal/app.Service). terminal never imports
// runs internals; runs calls this port inside its own unit of work.
type ComputerSessions interface {
	// OnComputerRunEnded ends the run's computer session that is not closed with run_ended in the
	// caller's unit of work and reports whether the run ever opened a computer session (27 10.5).
	OnComputerRunEnded(ctx context.Context, runID ids.ID) (bool, error)
	// RunHoldsComputerSession reports whether the run has a computer session that is not closed
	// (07 SR13 item 5).
	RunHoldsComputerSession(ctx context.Context, runID ids.ID) (bool, error)
}
