// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"log/slog"
	"sync/atomic"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/files"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/measure"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/runs"
)

// The use cases of runs are cut into sub-services along their themes (docs/design/runs-structure.md):
// acceptance, runLifecycle, delivery, cards, reads, Followups, wakeOps and teamOps. Each holds the
// collaborators it uses in its own dependency struct, which embeds coreDeps, and names the
// sub-services it calls as fields; core holds the configuration, the collaborators every
// sub-service uses and the parts bound later in the start. Service composes them and implements
// the ports.

// coreDeps are the collaborators every sub-service uses.
type coreDeps struct {
	Repo       Repository
	UoW        txn.UnitOfWork
	Authorizer authorize.Authorizer
	Events     eventlog.Appender
	Messages   MessageWriter
	Threads    ThreadPort
	Agents     agents.Facts
	Clock      clock.Clock
	Log        *slog.Logger
}

// core is what every sub-service shares: the configuration, the common collaborators and the
// parts the start binds after New (each nil until its Bind call; Service.Unbound names the
// missing ones).
type core struct {
	cfg Config
	d   coreDeps
	// tokens is the issuer of the delivery tokens, bound in the signing keys step (BindTokens).
	tokens atomic.Pointer[tokenBox]
	// commands is the command register of agents (M2-16), bound in the chat step (BindCommands).
	commands atomic.Pointer[commandBox]
	// autocomplete is the relay and the registry of open autocomplete requests (M2-17), bound
	// with the gateway (BindAutocomplete).
	autocomplete autocompleteState
	// apps is the dispatcher of the module apps (M2-25), bound once apps exists
	// (BindAppDispatcher).
	apps appDispatcherState
	// publisher relays run.updated (BindPublisher; M2-10).
	publisher atomic.Pointer[publisherBox]
	// wakes are the wake-ups of stage AR, bound with BindWakes (AR-04).
	wakes atomic.Pointer[wakeBox]
	// teams holds the team channels once BindTeams ran (FEAT-TEAM-CHANNEL-SERVER).
	teams atomic.Pointer[teamBox]
	// computer holds the computer sessions of terminal once BindComputer ran (CU-04).
	computer atomic.Pointer[computerBox]
	// fu are the follow-ups (M2-11).
	fu *Followups
}

// acceptanceDeps are the collaborators of the acceptance of a triggering message.
type acceptanceDeps struct {
	coreDeps
	Channels        chat.TriggerFacts
	Errors          ErrorCounter
	Files           files.Attachments
	Holds           HoldScheduler
	Sessions        agents.Sessions
	Transcripts     VoiceModes
	Uncorrelated    func(ctx context.Context) context.Context
	ThreadOperators ThreadOperators
	ChannelThreads  ChannelThreads
}

// acceptance is the trigger decision and the acceptance of a triggering message, the hold of an
// invocation, retrigger and retry and the subscribers of other modules.
type acceptance struct {
	*core
	d    acceptanceDeps
	life *runLifecycle
	tm   *teamOps
	wk   *wakeOps
}

// lifecycleDeps are the collaborators of the life of a run.
type lifecycleDeps struct {
	coreDeps
	Audit          AuditRecorder
	CancelTimeouts CancelTimeoutScheduler
	Costs          billing.Costs
	Heartbeats     HeartbeatReader
	Measure        measure.Recorder
	Metrics        Metrics
	Mismatches     MismatchCounter
	Sessions       agents.Sessions
	Steps          StepMetrics
}

// runLifecycle is the life of a run: Open and Transition, start, renewal check, wait, finish,
// cancel, the stall check, the patch and the answers with run_id.
type runLifecycle struct {
	*core
	d lifecycleDeps
	// backfillAfter is the id runs.channel_backfill stopped after on this node (zero: from the
	// start), so runs whose thread no longer resolves do not hold back the newer ones (V3-79).
	backfillAfter atomic.Pointer[ids.ID]
	acc           *acceptance
	crd           *cards
	dlv           *delivery
	wk            *wakeOps
}

// deliveryDeps are the collaborators of the delivery check.
type deliveryDeps struct {
	coreDeps
	Audit      AuditRecorder
	Components ComponentRepository
	Expiry     ExpiryScheduler
	Measure    measure.Recorder
	Telemetry  DeliveryTelemetry
	Versions   PermissionVersions
}

// delivery is the check before every invocation-bearing event and the token it signs.
type delivery struct {
	*core
	d    deliveryDeps
	life *runLifecycle
	tm   *teamOps
	wk   *wakeOps
}

// cardsDeps are the collaborators of components, interactions, commands and the app dispatch.
type cardsDeps struct {
	coreDeps
	AppDispatches   DispatchScheduler
	Audit           AuditRecorder
	Cards           CardMessages
	Channels        chat.TriggerFacts
	ComponentExpiry ComponentExpiryScheduler
	Components      ComponentRepository
	Errors          ErrorCounter
	Measure         measure.Recorder
	ThreadLocks     ThreadLocker
	Versions        PermissionVersions
}

// cards are components and interactions, command execution, autocompletion and the app dispatch.
type cards struct {
	*core
	d    cardsDeps
	acc  *acceptance
	life *runLifecycle
}

// readsDeps are the collaborators of the reads.
type readsDeps struct {
	coreDeps
	Channels        chat.TriggerFacts
	Chats           HistoryChats
	ContextMessages ContextMessages
	ContextRows     ContextRepository
	Cursors         Cursors
	Errors          ErrorCounter
	Files           files.Attachments
	History         HistoryPlaces
	RunSessions     agents.RunSessions
	TriggerHolders  authorize.TriggerHolders
}

// reads are the reads of runs: the run document, the lists, the history, the live box, the run
// context and the gauge.
type reads struct {
	*core
	d    readsDeps
	life *runLifecycle
	tm   *teamOps
}

// followupsDeps are the collaborators of the follow-ups.
type followupsDeps struct {
	coreDeps
	Versions PermissionVersions
}

// wakeOpsDeps are the collaborators of the wake-ups besides the ones BindWakes brings.
type wakeOpsDeps struct {
	coreDeps
	Audit    AuditRecorder
	Channels chat.TriggerFacts
	Cursors  Cursors
	Versions PermissionVersions
}

// wakeOps are the wake-ups of stage AR (the configuration and the store come with BindWakes).
type wakeOps struct {
	*core
	d    wakeOpsDeps
	acc  *acceptance
	life *runLifecycle
}

// teamOpsDeps are the collaborators of the team channels besides the ones BindTeams brings.
type teamOpsDeps struct {
	coreDeps
	Audit    AuditRecorder
	Channels chat.TriggerFacts
	Files    files.Attachments
}

// teamOps are the team channels (the configuration and the store come with BindTeams).
type teamOps struct {
	*core
	d    teamOpsDeps
	acc  *acceptance
	life *runLifecycle
	wk   *wakeOps
}

// Service implements runs.Runs, runs.Delivery (M2-08), the lifecycle Open and Transition, the
// acceptance of messaging.MessagePosted (Acceptor), the jobs of runs and the source of the gauge
// bothy.run.active as the composition of its sub-services. It is safe for concurrent use.
type Service struct {
	*core
	*acceptance
	*runLifecycle
	*delivery
	*cards
	*reads
	*wakeOps
	*teamOps
}

// Compile-time check: Service is the incoming port.
var _ runs.Runs = (*Service)(nil)

// New returns the use cases. Errors: a nil collaborator of d (named by its field) or a limit
// below 1.
//
// Example:
//
//	svc, err := app.New(cfg, app.Deps{Repo: repo, UoW: uow, ...}) // every field set
func New(cfg Config, d Deps) (*Service, error) {
	if err := d.check(); err != nil {
		return nil, err
	}
	if err := cfg.check(); err != nil {
		return nil, err
	}
	c := &core{cfg: cfg, d: coreDeps{Repo: d.Repo, UoW: d.UoW, Authorizer: d.Authorizer, Events: d.Events, Messages: d.Messages,
		Threads: d.Threads, Agents: d.Agents, Clock: d.Clock, Log: d.Log}}
	acc := &acceptance{core: c, d: acceptanceDeps{coreDeps: c.d, Channels: d.Channels, Errors: d.Errors, Files: d.Files, Holds: d.Holds,
		Sessions: d.Sessions, Transcripts: d.Transcripts, Uncorrelated: d.Uncorrelated, ThreadOperators: d.ThreadOperators,
		ChannelThreads: d.ChannelThreads}}
	life := &runLifecycle{core: c, d: lifecycleDeps{coreDeps: c.d, Audit: d.Audit, CancelTimeouts: d.CancelTimeouts, Costs: d.Costs,
		Heartbeats: d.Heartbeats, Measure: d.Measure, Metrics: d.Metrics, Mismatches: d.Mismatches, Sessions: d.Sessions, Steps: d.Steps}}
	dlv := &delivery{core: c, d: deliveryDeps{coreDeps: c.d, Audit: d.Audit, Components: d.Components, Expiry: d.Expiry,
		Measure: d.Measure, Telemetry: d.Telemetry, Versions: d.Versions}}
	crd := &cards{core: c, d: cardsDeps{coreDeps: c.d, AppDispatches: d.AppDispatches, Audit: d.Audit, Cards: d.Cards,
		Channels: d.Channels, ComponentExpiry: d.ComponentExpiry, Components: d.Components, Errors: d.Errors, Measure: d.Measure,
		ThreadLocks: d.ThreadLocks, Versions: d.Versions}}
	rd := &reads{core: c, d: readsDeps{coreDeps: c.d, Channels: d.Channels, Chats: d.Chats, ContextMessages: d.ContextMessages,
		ContextRows: d.ContextRows, Cursors: d.Cursors, Errors: d.Errors, Files: d.Files, History: d.History,
		RunSessions: d.RunSessions, TriggerHolders: d.TriggerHolders}}
	wk := &wakeOps{core: c, d: wakeOpsDeps{coreDeps: c.d, Audit: d.Audit, Channels: d.Channels, Cursors: d.Cursors,
		Versions: d.Versions}}
	tm := &teamOps{core: c, d: teamOpsDeps{coreDeps: c.d, Audit: d.Audit, Channels: d.Channels, Files: d.Files}}
	fu := &Followups{core: c, d: followupsDeps{coreDeps: c.d, Versions: d.Versions}, rows: d.FollowupRows}
	acc.life, acc.tm, acc.wk = life, tm, wk
	life.acc, life.crd, life.dlv, life.wk = acc, crd, dlv, wk
	dlv.life, dlv.tm, dlv.wk = life, tm, wk
	crd.acc, crd.life = acc, life
	rd.life, rd.tm = life, tm
	wk.acc, wk.life = acc, life
	tm.acc, tm.life, tm.wk = acc, life, wk
	fu.acc, fu.crd, fu.dlv, fu.tm = acc, crd, dlv, tm
	c.fu = fu
	return &Service{core: c, acceptance: acc, runLifecycle: life, delivery: dlv, cards: crd, reads: rd, wakeOps: wk, teamOps: tm}, nil
}

// Unbound names the parts the start binds after New that are still missing: the invocation tokens
// (BindTokens), the command register (BindCommands), the autocompletion (BindAutocomplete), the app
// dispatcher (BindAppDispatcher), the publisher of run.updated (BindPublisher), the wake-ups
// (BindWakes), the team channels (BindTeams) and the computer sessions (BindComputer). internal/wire
// refuses to finish the start while it names one.
func (s *Service) Unbound() []string {
	var out []string
	for _, b := range []struct {
		name  string
		bound bool
	}{
		{"tokens", s.tokens.Load() != nil}, {"commands", s.commands.Load() != nil},
		{"autocomplete", s.autocomplete.Load() != nil}, {"apps", s.apps.Load() != nil},
		{"publisher", s.publisher.Load() != nil}, {"wakes", s.wakes.Load() != nil},
		{"teams", s.teams.Load() != nil}, {"computer", s.computer.Load() != nil},
	} {
		if !b.bound {
			out = append(out, b.name)
		}
	}
	return out
}
