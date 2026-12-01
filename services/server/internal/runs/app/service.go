// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"reflect"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/files"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/measure"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/messaging"
)

// Config holds the configuration of the runs use cases, bound in internal/wire (wire.RunsConfig).
type Config struct {
	// PageSizeDefault is api.page_size_default, the page size of a list without limit.
	PageSizeDefault int `config:"api.page_size_default"`
	// PageSizeMax is api.page_size_max; larger limits are capped (06 section 6 point 3).
	PageSizeMax int `config:"api.page_size_max"`
	// StepDetailMaxBytes is run.step_detail_max_bytes, the largest encoded detail of a step (03
	// run_steps); the detail of the adapter_reason step is cut to it.
	StepDetailMaxBytes int `config:"run.step_detail_max_bytes"`
	// MaintenanceMode is server.maintenance_mode: in read_only the delivery holds the events of
	// runs that are not running (Delivery.Prepare, M7-08).
	MaintenanceMode string `config:"server.maintenance_mode"`
	// QueuedMaxAge is run.queued_max_age: a run still queued that long fails with
	// agent_unavailable, by the job runs.queued_expiry or at the next delivery (09 5.5, M2-08).
	QueuedMaxAge time.Duration `config:"run.queued_max_age"`
	// EventPayloadMaxBytes is sync.event_payload_max_bytes: option values whose command.invoked or
	// agent.invocation would not fit are refused with /options too_large (M2-16 design note 10 i),
	// the interaction.created payload with the values must stay below it (04 2.2 rule 2; M2-15
	// design note 9), and a run.updated whose encoded payload reaches it is published without ops
	// (04 section 2.2 rule 2, M2-10).
	EventPayloadMaxBytes int `config:"sync.event_payload_max_bytes"`
	// ClockLeeway is auth.clock_leeway, the server's tolerance after exp of an invocation token at
	// startRun and resumeRun (ruling D-M2-09-4).
	ClockLeeway time.Duration `config:"auth.clock_leeway"`
	// CancelGrace is agent.cancel_grace: a cancel request the adapter does not confirm within it
	// ends the run with cancel_timeout (09 8, the job runs.cancel_timeout).
	CancelGrace time.Duration `config:"agent.cancel_grace"`
	// PresenceTimeout is agent.presence_timeout, the window of interrupted (09 4.8) and the
	// interval of the job runs.stall_check.
	PresenceTimeout time.Duration `config:"agent.presence_timeout"`
	// OrphanTimeout is run.orphan_timeout, the window of stale (09 5.5).
	OrphanTimeout time.Duration `config:"run.orphan_timeout"`
	// StallAfter is run.stall_after: runs.stall_check sets stall_warned_at of a running run
	// whose last_progress_at is older (09 5.5, M2-51).
	StallAfter time.Duration `config:"run.stall_after"`
	// ExcerptMaxChars is run.excerpt_max_chars: a patched last_text_excerpt keeps that many
	// runes (M2-10).
	ExcerptMaxChars int `config:"run.excerpt_max_chars"`
	// MaxStepsPersisted is run.max_steps_persisted: above it a patch merges older finished steps
	// into the summary step (M2-10, 03 run_steps).
	MaxStepsPersisted int `config:"run.max_steps_persisted"`
	// StatusLineMaxChars is run.status_line_max_chars and SummaryMaxChars run.summary_max_chars:
	// the status line of a patch or of awaitRunInput and the summary of finishRun keep their first
	// runes up to it, so the summary of a run fits run.state_changed (AUD-srv-runs-01).
	StatusLineMaxChars int `config:"run.status_line_max_chars"`
	SummaryMaxChars    int `config:"run.summary_max_chars"`
	// ReasonMaxChars is audit.reason_max_chars, the longest reason of cancelRun in Unicode
	// characters (D-M2-09-11).
	ReasonMaxChars int `config:"audit.reason_max_chars"`
	// ComponentDefaultTTL is component.default_ttl, the expiry of a component without its own
	// expires_at (M2-15, 09 section 21).
	ComponentDefaultTTL time.Duration `config:"component.default_ttl"`
	// ComponentMaxPerMessage is component.max_per_message, the most components of one card.
	ComponentMaxPerMessage int `config:"component.max_per_message"`
	// ComponentCustomIDMaxChars is component.custom_id_max_chars, the longest custom_id in
	// characters.
	ComponentCustomIDMaxChars int `config:"component.custom_id_max_chars"`
	// ComponentFormMaxFields is component.form_max_fields, the most fields of one form.
	ComponentFormMaxFields int `config:"component.form_max_fields"`
	// MaxContentBytes is message.max_content_bytes, the bound of response.text of
	// respondToInteraction (ruling D-M2-15-16).
	MaxContentBytes int `config:"message.max_content_bytes"`
	// InvocationHoldMax is file.invocation_hold_max: the longest time the acceptance holds the
	// agent.invocation of a run while an attachment of its triggering message is not final; the
	// job runs.invocation_hold_timeout releases it then (12 section 10, M3-07).
	InvocationHoldMax time.Duration `config:"file.invocation_hold_max"`
	// TranscriptHoldMax is voice.transcript_hold_max: the longest time the acceptance holds the
	// agent.invocation of a voice message whose server transcript is pending while its file is
	// final (03 R-DM-44 and R-DM-47, 12 section 10, M3-09).
	TranscriptHoldMax time.Duration `config:"voice.transcript_hold_max"`
	// ContextMaxBytes is agent.context_max_bytes, the sum of content_md of thread_context and
	// channel_context in a run context, without the triggering message (09 4.6, M2-13).
	ContextMaxBytes int `config:"agent.context_max_bytes"`
	// ContextMessageMaxBytes is agent.context_message_max_bytes: content_md of one element of a
	// run context is cut to it (09 4.6, M2-13). getRunContext answers internal_error while either
	// is below 1 (a test world without the context); the configuration schema requires at least 1.
	ContextMessageMaxBytes int `config:"agent.context_message_max_bytes"`
}

// check refuses limits below 1 and a default page above the largest.
func (c Config) check() error {
	if c.PageSizeDefault < 1 || c.PageSizeDefault > c.PageSizeMax {
		return errors.New("runs: api.page_size_default must be at least 1 and not above api.page_size_max")
	}
	if c.StepDetailMaxBytes < 1 {
		return errors.New("runs: run.step_detail_max_bytes must be at least 1")
	}
	if c.ExcerptMaxChars < 1 || c.MaxStepsPersisted < 1 {
		return errors.New("runs: run.excerpt_max_chars and run.max_steps_persisted must be at least 1")
	}
	if c.StatusLineMaxChars < 1 || c.SummaryMaxChars < 1 {
		return errors.New("runs: run.status_line_max_chars and run.summary_max_chars must be at least 1")
	}
	if c.QueuedMaxAge <= 0 {
		return errors.New("runs: run.queued_max_age must be positive")
	}
	if c.EventPayloadMaxBytes < 1 {
		return errors.New("runs: sync.event_payload_max_bytes must be at least 1")
	}
	if c.InvocationHoldMax <= 0 || c.TranscriptHoldMax <= 0 {
		return errors.New("runs: file.invocation_hold_max and voice.transcript_hold_max must be positive")
	}
	if c.ClockLeeway < 0 || c.CancelGrace <= 0 || c.PresenceTimeout <= 0 || c.OrphanTimeout <= 0 || c.StallAfter <= 0 || c.ReasonMaxChars < 1 {
		return errors.New("runs: auth.clock_leeway must not be negative and agent.cancel_grace, agent.presence_timeout, " +
			"run.orphan_timeout, run.stall_after and audit.reason_max_chars must be positive")
	}
	if c.ComponentDefaultTTL <= 0 || c.ComponentMaxPerMessage < 1 || c.ComponentCustomIDMaxChars < 1 || c.ComponentFormMaxFields < 1 ||
		c.EventPayloadMaxBytes < 1 || c.MaxContentBytes < 1 {
		return errors.New("runs: component.default_ttl, component.max_per_message, component.custom_id_max_chars, " +
			"component.form_max_fields, sync.event_payload_max_bytes and message.max_content_bytes must be positive")
	}
	return nil
}

// MessageWriter is the part of messaging.Messages that runs writes through (M2-05): the live box
// anchor, the trigger state of the triggering message and the fail-open line of an agent session
// (M2-12). None authorizes; runs decided.
type MessageWriter interface {
	SetTriggerState(ctx context.Context, cmd messaging.SetTriggerStateCmd) error
	CreateRunAnchor(ctx context.Context, cmd messaging.RunAnchorCmd) (messaging.AnchorRef, error)
	// TriggerMessageOf reads the trigger facts of a message without content (M2-08).
	TriggerMessageOf(ctx context.Context, messageID ids.ID) (messaging.TriggerMessage, error)
	// PrincipalRefs renders principals as PrincipalRef: the invoker of a command (M2-16).
	PrincipalRefs(ctx context.Context, principalIDs []ids.ID) (map[ids.ID]messaging.PrincipalRef, error)
	// AppendSystemLine writes the system line agent_session.resume_failed of a bind_failed report
	// in the caller's unit of work, without reopening a closed thread (M2-12, R-DM-42).
	AppendSystemLine(ctx context.Context, l messaging.SystemLine) (messaging.Message, error)
}

// ExpiryScheduler inserts the job runs.queued_expiry of a run in the unit of work of ctx, to run
// at or after at (M2-08 design note 11); adapters/jobs implements it over jobs.Inserter.InsertTx.
type ExpiryScheduler interface {
	ScheduleQueuedExpiry(ctx context.Context, runID ids.ID, at time.Time) error
}

// HoldScheduler inserts the job runs.invocation_hold_timeout of a run in the unit of work of ctx,
// to run at or after at, the release time of its held agent.invocation (M3-07); adapters/jobs
// implements it over jobs.Inserter.InsertTx.
type HoldScheduler interface {
	ScheduleInvocationHoldTimeout(ctx context.Context, runID ids.ID, at time.Time) error
}

// ThreadPort is the part of chat.Threads runs uses: the routing data of one or many threads, the
// auto thread of 09 section 3.7 and the thread row lock that serializes a model command with the
// message acceptance (M2-16).
type ThreadPort interface {
	Info(ctx context.Context, threadID ids.ID) (chat.ThreadInfo, error)
	LockForMessageChange(ctx context.Context, threadID ids.ID) error
	Locate(ctx context.Context, threadIDs []ids.ID) ([]chat.ThreadInfo, error)
	Create(ctx context.Context, a actor.Actor, cmd chat.CreateThreadCmd) (chat.Thread, error)
}

// ThreadOperators is the part of chat that changes the fixed operator of a thread (09 3.8,
// F-PROJEKT-BEREIT): RepinThreadOperator gives the thread the effective operator of its channel in
// the caller's unit of work and reports whether it changed.
type ThreadOperators interface {
	RepinThreadOperator(ctx context.Context, threadID ids.ID) (bool, error)
}

// Cursors is the outgoing port that encodes and checks the opaque list cursors (06
// "Pagination"); adapters/httpapi implements it with platform/httpserver. Decode answers every
// mismatch with 400 cursor_invalid.
type Cursors interface {
	Encode(list string, binding []byte, key any) (string, error)
	Decode(list string, binding []byte, s string, key any) error
}

// ErrorCounter counts programming errors of the rights check in bothy.authz.errors with the
// attribute bothy.reason (07 section 7.4 rule 3); internal/wire passes the counter of
// authz/adapters/telemetry.
type ErrorCounter interface {
	CountError(ctx context.Context, reason string)
}

// Deps are the collaborators of the runs use cases. Every field is required: New refuses a nil one
// and names it, so a missing collaborator is a start error and never a path at runtime. A test
// world passes a fake for every part it does not exercise (adapters/runstest holds the shared ones).
type Deps struct {
	// Repo reads and writes runs and run_steps.
	Repo Repository
	// UoW runs reads that belong together in one transaction (READ COMMITTED, not one snapshot);
	// the writes join the caller's unit of work.
	UoW txn.UnitOfWork
	// Authorizer decides agent.invoke, run.read and run.overview.read.
	Authorizer authorize.Authorizer
	// Events appends run.state_changed.
	Events eventlog.Appender
	// Messages writes the anchor and the trigger state (messaging).
	Messages MessageWriter
	// Threads gives thread routing data and creates the auto thread (chat).
	Threads ThreadPort
	// Channels gives the channel facts of the trigger decision (chat).
	Channels chat.TriggerFacts
	// Agents gives the agent facts of the decision and the handles of the metrics (agents).
	Agents agents.Facts
	// Cursors encodes and checks the list cursors.
	Cursors Cursors
	// Errors counts filter mismatches of the lists and trigger or command decision mismatches in
	// bothy.authz.errors.
	Errors ErrorCounter
	// Log receives the lines of filter mismatches and trigger mismatches.
	Log *slog.Logger
	// Clock gives the times of acceptance and transitions.
	Clock clock.Clock
	// Metrics records committed transitions.
	Metrics Metrics
	// Versions reads the permission version a delivery check pins (instance.Versions); Audit
	// writes the audit entry of a denial at delivery and of every other audited decision of runs.
	Versions PermissionVersions
	Audit    AuditRecorder
	// Telemetry records the delivery signals.
	Telemetry DeliveryTelemetry
	// Expiry schedules runs.queued_expiry for every new run.
	Expiry ExpiryScheduler
	// CancelTimeouts schedules runs.cancel_timeout for every cancel request (M2-09).
	CancelTimeouts CancelTimeoutScheduler
	// Heartbeats reads the persisted heartbeat of agents for runs.stall_check (agents, M2-09).
	Heartbeats HeartbeatReader
	// Mismatches counts bothy.agent.billing_mode_mismatch at every I3 mismatch.
	Mismatches MismatchCounter
	// Components reads and writes message_components and interactions (M2-15).
	Components ComponentRepository
	// Cards locks card messages and announces their component changes (messaging, M2-15).
	Cards CardMessages
	// ThreadLocks locks the thread of a card before an interaction may open a run in it (chat,
	// M2-15).
	ThreadLocks ThreadLocker
	// ComponentExpiry schedules runs.component_expiry per card (M2-15).
	ComponentExpiry ComponentExpiryScheduler
	// FollowupRows reads and writes run_followups (M2-11).
	FollowupRows FollowupRepository
	// Steps counts bothy.run.steps for the steps an adapter adds.
	Steps StepMetrics
	// Measure is the own measurement (kernel/measure, M6-13): runs_started, runs_finished,
	// tool_calls, approval_cards, invocations_denied, cost, sli.run_start and sli.turn_duration.
	Measure measure.Recorder
	// History are the chat reads of the run history (listRunHistory, F-LAUFHISTORIE): the channels
	// of a space and the threads of channels (chat.Structure).
	History HistoryPlaces
	// Chats names the chats of the run history (chat.StatsSource).
	Chats HistoryChats
	// ChannelThreads names the threads of a channel that became read-only (chat, M8-03).
	ChannelThreads ChannelThreads
	// Files answers whether the attachments of a triggering message are final and where a file
	// is attached (files.Attachments, M3-07).
	Files files.Attachments
	// Holds schedules runs.invocation_hold_timeout for every held run (M3-07).
	Holds HoldScheduler
	// Transcripts answers the effective transcription mode of the author of a voice message
	// (files.Transcripts, M3-09); only a voice message asks.
	Transcripts VoiceModes
	// Uncorrelated returns ctx without the trace correlation the appender attaches (the span
	// context of platform/otel), for the append of a released agent.invocation, which carries no
	// correlation_id (M3-07).
	Uncorrelated func(ctx context.Context) context.Context
	// Sessions are the agent sessions of a thread (agents, M2-12): ForInvocation decides the
	// session of every operator invocation, AttachOnStart the row a starting run attaches.
	Sessions agents.Sessions
	// Costs books the cost reports of finishRun into cost_entries (billing, M2-22).
	Costs billing.Costs
	// ContextMessages reads the windows and messages of the run context (messaging, M2-13);
	// TriggerHolders answers who has trigger on the channel (authz through kernel/authorize);
	// RunSessions reads the session row of a run (agents); ContextRows are the run-context reads
	// of runs.
	ContextMessages ContextMessages
	TriggerHolders  authorize.TriggerHolders
	RunSessions     agents.RunSessions
	ContextRows     ContextRepository
	// ThreadOperators gives a thread the channel's operator when a failed message is triggered
	// again (chat, retriggerMessage, F-PROJEKT-BEREIT).
	ThreadOperators ThreadOperators
	// AppDispatches inserts the job runs.app_dispatch with every app command and every interaction
	// on an app card (M2-25).
	AppDispatches DispatchScheduler
}

// check refuses a nil collaborator and names the first one by its field.
func (d Deps) check() error {
	v := reflect.ValueOf(d)
	for i := range v.NumField() {
		f := v.Field(i)
		if k := f.Kind(); (k == reflect.Interface || k == reflect.Pointer || k == reflect.Func) && f.IsNil() {
			return fmt.Errorf("runs: New needs Deps.%s", v.Type().Field(i).Name)
		}
	}
	return nil
}

// VoiceModes is the part of files.Transcripts the acceptance reads (M3-09 design note 12 b): the
// effective transcription mode of a subject, voice.transcription_mode with service reported as off
// while voice.enabled is off for the subject. internal/wire passes the files module.
type VoiceModes interface {
	Mode(ctx context.Context, subjectID ids.ID, subjectKind string) (files.Mode, error)
}

// ChannelThreads is the part of chat.Structure the subscriber of chat.ChannelReadOnlySet uses: every
// thread of the channels, ascending.
type ChannelThreads interface {
	ThreadIDsOfChannels(ctx context.Context, channelIDs []ids.ID) ([]ids.ID, error)
}

// computerBox holds the bound computer sessions.
type computerBox struct{ c ComputerSessions }

// BindComputer binds the computer sessions of the module terminal (CU-04); the terminal step runs
// after runs, so internal/wire binds them there.
func (s *core) BindComputer(c ComputerSessions) { s.computer.Store(&computerBox{c: c}) }

// computerSessions returns the bound computer sessions, nil before BindComputer.
func (s *core) computerSessions() ComputerSessions {
	if b := s.computer.Load(); b != nil {
		return b.c
	}
	return nil
}

// publisherBox holds the bound publisher of run.updated.
type publisherBox struct{ p eventlog.EphemeralPublisher }

// BindPublisher makes p the publisher of run.updated after committed patches (M2-10). The start
// calls it once the gateway of the process exists, which is built after runs; until then patches
// are stored and publish nothing (the next patch or getRun heals the box). A nil p is ignored.
func (s *core) BindPublisher(p eventlog.EphemeralPublisher) {
	if p != nil {
		s.publisher.Store(&publisherBox{p: p})
	}
}

// now is the clock time in the precision of the columns.
func (s *core) now() time.Time { return s.d.Clock.Now().UTC().Truncate(time.Microsecond) }

// caller returns the principal of the request in ctx; anonymous when there is none, which
// authorize refuses with 401.
func caller(ctx context.Context) actor.Actor {
	if a, ok := actor.FromContext(ctx); ok {
		return a
	}
	return actor.Anonymous()
}

// needUnit refuses a write outside the caller's unit of work: Open and Transition are
// consequences that must commit with their cause (02 section 8.3).
func needUnit(ctx context.Context, what string) error {
	if !txn.InUnit(ctx) {
		return errs.New(errs.CodeInternalError, "runs: "+what+" outside a unit of work")
	}
	return nil
}

// invisible is the not_found of a missing run or thread, the same value as an invisible one
// (02 section 9.2).
func invisible() error { return errs.New(errs.CodeNotFound, "") }
