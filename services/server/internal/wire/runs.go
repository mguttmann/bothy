// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"crypto/rand"
	"errors"
	"log/slog"

	"github.com/OWNER/bothy/services/server/internal/agents"
	agentspg "github.com/OWNER/bothy/services/server/internal/agents/adapters/postgres"
	agentspresence "github.com/OWNER/bothy/services/server/internal/agents/app/presence"
	authztelemetry "github.com/OWNER/bothy/services/server/internal/authz/adapters/telemetry"
	"github.com/OWNER/bothy/services/server/internal/billing"
	"github.com/OWNER/bothy/services/server/internal/chat"
	chatpg "github.com/OWNER/bothy/services/server/internal/chat/adapters/postgres"
	chatapp "github.com/OWNER/bothy/services/server/internal/chat/app"
	"github.com/OWNER/bothy/services/server/internal/files"
	"github.com/OWNER/bothy/services/server/internal/gateway/adapters/autocompleterelay"
	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/measure"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/messaging"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	runsactingfor "github.com/OWNER/bothy/services/server/internal/runs/adapters/actingfor"
	runshttp "github.com/OWNER/bothy/services/server/internal/runs/adapters/httpapi"
	runsjobs "github.com/OWNER/bothy/services/server/internal/runs/adapters/jobs"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/messagingsource"
	runsmetrics "github.com/OWNER/bothy/services/server/internal/runs/adapters/otelmetrics"
	runspg "github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres"
	runsapp "github.com/OWNER/bothy/services/server/internal/runs/app"
	synctelemetry "github.com/OWNER/bothy/services/server/internal/sync/adapters/telemetry"
)

// RunsConfig binds the keys of the runs use cases (api.page_size_default, api.page_size_max,
// run.step_detail_max_bytes, run.queued_max_age, and for M2-09 auth.clock_leeway,
// agent.cancel_grace, agent.presence_timeout, run.orphan_timeout, audit.reason_max_chars, and for
// M2-10 run.excerpt_max_chars, run.max_steps_persisted, sync.event_payload_max_bytes, for
// AUD-srv-runs-01 run.status_line_max_chars and run.summary_max_chars, for M3-07
// file.invocation_hold_max, for M2-13 agent.context_max_bytes and agent.context_message_max_bytes,
// and for M3-09 voice.transcript_hold_max). The error names the key whose binding failed, never a
// value.
func RunsConfig(v *config.Values) (runsapp.Config, error) {
	var c runsapp.Config
	if err := config.Bind(v, &c); err != nil {
		return runsapp.Config{}, err
	}
	return c, nil
}

// Runs is the runs module of the process (M2-05): the acceptance of a triggering message, the
// lifecycle Open and Transition, the reads of runs.Runs with their REST handlers, and the metrics
// of signals.md 4.3 on the global meter provider of platform/otel.
type Runs struct {
	// Service implements runs.Runs, Open, Transition and the source of bothy.run.active.
	Service *runsapp.Service
	// Handlers are the REST handlers.
	Handlers *runshttp.Runs
	// CommandHandlers is the handler of invokeCommand (M2-16).
	CommandHandlers *runshttp.CommandExec
	// Invocations issues and verifies the invocation tokens (M2-06); nil until
	// BindInvocationTokens, which the signing keys step calls.
	Invocations *runsapp.InvocationTokens
	// Expiry schedules runs.queued_expiry (M2-08); the jobs step binds its inserter (BindJobs).
	Expiry *runsjobs.Scheduler
	// CancelTimeouts schedules runs.cancel_timeout (M2-09); the jobs step binds its inserter
	// (BindJobs).
	CancelTimeouts *runsjobs.CancelScheduler
	// ComponentExpiry schedules runs.component_expiry (M2-15); the jobs step binds its inserter
	// (BindJobs).
	ComponentExpiry *runsjobs.ComponentScheduler
	// Holds schedules runs.invocation_hold_timeout (M3-07); the jobs step binds its inserter
	// (BindJobs).
	Holds *runsjobs.HoldScheduler
	// Sessions are the agent sessions the runs use at the invocation and the start (M2-12);
	// buildRuns sets them, and fillHandlers mounts their REST handlers. nil in a world without
	// them.
	Sessions *AgentSessions
	// AppDispatches schedules runs.app_dispatch (M2-25); the jobs step binds its inserter
	// (BindJobs).
	AppDispatches *runsjobs.DispatchScheduler
	// Wakes schedules runs.wake_due (AR-04); BindWakes creates it and the jobs step binds its
	// inserter (BindJobs). nil until BindWakes.
	Wakes *runsjobs.WakeScheduler
	// wakeRepo is the repository of the wake-ups, the source of bothy.run.wake.pending.
	wakeRepo *runspg.Wakes
	// Teams schedules runs.team_input (FEAT-TEAM-CHANNEL-SERVER); BindTeams creates it and the jobs
	// step binds its inserter (BindJobs). nil until BindTeams.
	Teams *runsjobs.TeamScheduler
	// log takes the failed reads of the gauges.
	log *slog.Logger
}

// WakesConfig binds the keys of the wake-ups (09 21, stage AR): run.wake_max_pending,
// run.wake_max_wait, run.wake_min_delay, run.usage_wake_max, run.wake_label_max_chars,
// run.autonomous_chain_max and run.autonomous_idle_max. The error names the key whose binding
// failed, never a value.
func WakesConfig(v *config.Values) (runsapp.WakeConfig, error) {
	var c runsapp.WakeConfig
	if err := config.Bind(v, &c); err != nil {
		return runsapp.WakeConfig{}, err
	}
	return c, nil
}

// WakeDeps are the collaborators of the wake-ups from the other steps: the notes of messaging and
// the owner role of authz.
type WakeDeps struct {
	Notes  runsapp.WakeNotes
	Owners runsapp.Owners
}

// BindWakes binds the wake-ups of stage AR (AR-04) to the use cases and the REST handlers: the
// repository over pool, the scheduler of runs.wake_due (bound to the job runtime by BindJobs),
// the notes, the owner role and the counters of signals.md 4.3. Errors: those of BindWakes and of
// the meter provider.
func (r *Runs) BindWakes(cfg runsapp.WakeConfig, pool *pg.Pool, d WakeDeps) error {
	m, err := runsmetrics.NewWakes(nil)
	if err != nil {
		return err
	}
	sched := &runsjobs.WakeScheduler{}
	repo := runspg.NewWakes(pool)
	if err := r.Service.BindWakes(cfg, runsapp.WakeDeps{Repo: repo, Schedule: sched, Notes: d.Notes, Owners: d.Owners, Metrics: m}); err != nil {
		return err
	}
	r.Wakes, r.wakeRepo = sched, repo
	r.Handlers.BindWakes(r.Service.Wakes())
	return nil
}

// TeamsConfig binds the keys of the team channels (09 21, FEAT-TEAM-CHANNEL-SERVER):
// team.turn_budget, team.pingpong_max, team.max_members and team.handle_max_chars. The error names
// the key whose binding failed, never a value.
func TeamsConfig(v *config.Values) (runsapp.TeamConfig, error) {
	var c runsapp.TeamConfig
	if err := config.Bind(v, &c); err != nil {
		return runsapp.TeamConfig{}, err
	}
	return c, nil
}

// TeamDeps are the collaborators of the team channels from the other steps: the copies and notes
// of messaging, the readers and the owner role of authz.
type TeamDeps struct {
	Messages runsapp.TeamMessages
	Readers  runsapp.TeamReaders
	Owners   runsapp.Owners
}

// BindTeams binds the team channels (FEAT-TEAM-CHANNEL-SERVER) to the use cases and the REST
// handlers: the repository over pool, the scheduler of runs.team_input (bound to the job runtime
// by BindJobs), the copies, the readers and the owner role. Errors: those of BindTeams.
func (r *Runs) BindTeams(cfg runsapp.TeamConfig, pool *pg.Pool, d TeamDeps) error {
	sched := &runsjobs.TeamScheduler{}
	if err := r.Service.BindTeams(cfg, runsapp.TeamDeps{
		Repo: runspg.NewTeams(pool), Messages: d.Messages, Readers: d.Readers, Owners: d.Owners, Schedule: sched,
	}); err != nil {
		return err
	}
	r.Teams = sched
	r.Handlers.BindTeams(r.Service.Teams())
	return nil
}

// RegisterWakeGauge registers the gauge bothy.run.wake.pending (AR-04) on the global meter
// provider; nothing happens before BindWakes.
func (r *Runs) RegisterWakeGauge() error {
	if r.wakeRepo == nil {
		return nil
	}
	_, err := runsmetrics.RegisterWakePendingGauge(nil, r.wakeRepo, r.log)
	return err
}

// RunsDeps are the collaborators of the runs module from the other steps of the start: the
// messaging use cases (anchor and trigger state), the thread and channel ports of chat and the
// agent facts of agents.
type RunsDeps struct {
	Events   eventlog.Appender
	Messages runsapp.MessageWriter
	Threads  runsapp.ThreadPort
	Channels chat.TriggerFacts
	Agents   agents.Facts
	// Metrics records committed transitions; nil means runs/adapters/otelmetrics on the global
	// meter provider of platform/otel.
	Metrics runsapp.Metrics
	// Measure is the own measurement of the process (M6-13); nil records nothing.
	Measure measure.Recorder
	// Versions reads the permission version a delivery check pins; Audit writes the audit entry
	// of a denial at delivery (M2-08). Both are required.
	Versions runsapp.PermissionVersions
	Audit    runsapp.AuditRecorder
	// Expiry schedules runs.queued_expiry; nil means the scheduler over the job runtime of the
	// process (Runs.BindJobs). A test world without jobs passes one that schedules nothing.
	Expiry runsapp.ExpiryScheduler
	// CancelTimeouts schedules runs.cancel_timeout (M2-09); nil means the scheduler over the job
	// runtime of the process (Runs.BindJobs).
	CancelTimeouts runsapp.CancelTimeoutScheduler
	// Heartbeats reads the persisted heartbeat for runs.stall_check (M2-09); nil means the reader
	// of the agents module over pool.
	Heartbeats runsapp.HeartbeatReader
	// Components is the source of the components that messaging received (M2-15); NewRuns binds
	// it to the new use cases, and a world without it receives no cards from messaging. Cards (the
	// card port of messaging) and ThreadLocks (the thread lock of chat) default to Messages and
	// Threads when those implement them; NewRuns refuses when neither brings them.
	Components  *messagingsource.Source
	Cards       runsapp.CardMessages
	ThreadLocks runsapp.ThreadLocker
	// ComponentExpiry schedules runs.component_expiry (M2-15); nil means the scheduler over the
	// job runtime of the process (Runs.BindJobs).
	ComponentExpiry runsapp.ComponentExpiryScheduler
	// Files answers whether the attachments of a triggering message are final and where a file
	// is attached (M3-07); the server passes the files module, a test world without files
	// runstest.NoFiles. Required.
	Files files.Attachments
	// Holds schedules runs.invocation_hold_timeout (M3-07); nil means the scheduler over the job
	// runtime of the process (Runs.BindJobs).
	Holds runsapp.HoldScheduler
	// Transcripts answers the transcription mode of the author of a voice message (M3-09); the
	// server passes the files module, a test world without voice runstest.VoiceOff. Required.
	Transcripts runsapp.VoiceModes
	// Sessions decides the session of every operator invocation and attaches it at the start
	// (agents, M2-12); it also reads the session row of a run. The process passes the agent
	// sessions, a test world without them runstest.NoSessions. Required.
	Sessions agents.Sessions
	// Costs books the cost reports of finishRun (billing, M2-22); the process passes the billing
	// module, a test world without billing runstest.NoCosts. Required.
	Costs billing.Costs
	// AppDispatches schedules runs.app_dispatch (M2-25); nil means the scheduler over the job
	// runtime of the process (Runs.BindJobs).
	AppDispatches runsapp.DispatchScheduler
}

// Compile-time check: the chat use cases are the places of the run history, which runs takes
// from its Threads (F-LAUFHISTORIE).
var _ runsapp.HistoryPlaces = (*chatapp.Service)(nil)

// Compile-time check: the messaging port declares the system note that runs writes for wake-ups
// (WakeNotes), so runs depends on the port and not on the messaging use cases
// (AUD-PKG-Q05-server-chat-messaging-search).
var _ runsapp.WakeNotes = messaging.Messages(nil)

// NewRuns builds the runs module over pool with the unit of work uow, the Authorizer az and the
// collaborators d, the clock (nil means clock.System()) and log (nil means slog.Default()), which
// with bothy.authz.errors records a listed run that fails run.read (filter_mismatch). It opens no
// connection. Errors: a missing collaborator, a limit the use cases refuse, or an instrument.
func NewRuns(cfg runsapp.Config, pool *pg.Pool, uow txn.UnitOfWork, az authorize.Authorizer, d RunsDeps, clk clock.Clock,
	log *slog.Logger) (*Runs, error) {
	if az == nil || d.Events == nil || d.Messages == nil || d.Threads == nil || d.Channels == nil || d.Agents == nil {
		return nil, errors.New("wire: the runs module needs the Authorizer, the appender, messaging, chat and agents")
	}
	counter, err := authztelemetry.NewErrorCounter(nil)
	if err != nil {
		return nil, err
	}
	if d.Metrics == nil {
		m, err := runsmetrics.New(nil)
		if err != nil {
			return nil, err
		}
		d.Metrics = m
	}
	telemetry, err := runsmetrics.NewDelivery(nil, nil)
	if err != nil {
		return nil, err
	}
	scheds := defaultSchedulers(&d)
	sched, cancels, holds, dispatches := scheds.expiry, scheds.cancels, scheds.holds, scheds.dispatches
	if d.Heartbeats == nil {
		hb, err := agentspresence.NewHeartbeatReader(agentspg.NewRepository(pool))
		if err != nil {
			return nil, err
		}
		d.Heartbeats = hb
	}
	mismatches, err := runsmetrics.NewMismatches(nil)
	if err != nil {
		return nil, err
	}
	// The chat names of the run history (F-LAUFHISTORIE): the statistics reader of chat names the
	// channel and thread of each run the use case already authorized.
	chats, err := chatapp.NewStats(chatpg.NewRepository(pool))
	if err != nil {
		return nil, err
	}
	steps, err := stepMetrics(d.Metrics)
	if err != nil {
		return nil, err
	}
	clk, log = orSystemClock(clk), orDefaultLog(log)
	deps := runsapp.Deps{
		Repo: runspg.NewRuns(pool), UoW: uow, Authorizer: az, Events: d.Events, Messages: d.Messages, Threads: d.Threads,
		Channels: d.Channels, Agents: d.Agents, Cursors: runshttp.Cursors{}, Errors: counter, Log: log, Clock: clk, Metrics: d.Metrics,
		Versions: d.Versions, Audit: d.Audit, Telemetry: telemetry, Expiry: d.Expiry, CancelTimeouts: d.CancelTimeouts,
		Heartbeats: d.Heartbeats, Mismatches: mismatches, FollowupRows: runspg.NewFollowups(pool), Steps: steps, Sessions: d.Sessions,
		Costs: d.Costs, ContextRows: runspg.NewContexts(pool), Files: d.Files, Holds: d.Holds, Uncorrelated: synctelemetry.Uncorrelated,
		Measure: measure.OrNop(d.Measure), Transcripts: d.Transcripts, AppDispatches: d.AppDispatches, Chats: chats,
	}
	svc, components, err := newRunsService(cfg, deps, d, runspg.NewComponents(pool))
	if err != nil {
		return nil, err
	}
	return &Runs{log: log, Service: svc, Handlers: runshttp.New(svc), CommandHandlers: runshttp.NewCommandExec(svc), Expiry: sched,
		CancelTimeouts: cancels, ComponentExpiry: components, Holds: holds, AppDispatches: dispatches}, nil
}

// orSystemClock returns clk, clock.System() for nil.
func orSystemClock(clk clock.Clock) clock.Clock {
	if clk == nil {
		return clock.System()
	}
	return clk
}

// orDefaultLog returns log, slog.Default() for nil.
func orDefaultLog(log *slog.Logger) *slog.Logger {
	if log == nil {
		return slog.Default()
	}
	return log
}

// runsSchedulers are the job schedulers NewRuns creates for the deps that bring none; the jobs
// step binds their inserter (Runs.BindJobs).
type runsSchedulers struct {
	expiry     *runsjobs.Scheduler
	cancels    *runsjobs.CancelScheduler
	holds      *runsjobs.HoldScheduler
	dispatches *runsjobs.DispatchScheduler
}

// defaultSchedulers sets a scheduler over the job runtime of the process for every scheduler d
// leaves nil (runs.queued_expiry, runs.cancel_timeout, runs.invocation_hold_timeout and
// runs.app_dispatch) and returns the ones it created.
func defaultSchedulers(d *RunsDeps) runsSchedulers {
	var s runsSchedulers
	if d.Expiry == nil {
		s.expiry = &runsjobs.Scheduler{}
		d.Expiry = s.expiry
	}
	if d.CancelTimeouts == nil {
		s.cancels = &runsjobs.CancelScheduler{}
		d.CancelTimeouts = s.cancels
	}
	if d.Holds == nil {
		s.holds = &runsjobs.HoldScheduler{}
		d.Holds = s.holds
	}
	if d.AppDispatches == nil {
		s.dispatches = &runsjobs.DispatchScheduler{}
		d.AppDispatches = s.dispatches
	}
	return s
}

// newRunsService builds the runs use cases over deps with the component collaborators of d
// (componentDeps) and the run-context collaborators (withContext, M2-13) and binds the component
// source of messaging to them (M2-15). It returns the scheduler of runs.component_expiry that
// BindJobs binds (nil when there is none to bind).
func newRunsService(cfg runsapp.Config, deps runsapp.Deps, d RunsDeps, repo *runspg.Components) (*runsapp.Service,
	*runsjobs.ComponentScheduler, error) {
	if err := withContext(&deps, deps.Authorizer, d); err != nil {
		return nil, nil, err
	}
	components, err := componentDeps(&deps, d, repo)
	if err != nil {
		return nil, nil, err
	}
	svc, err := runsapp.New(cfg, deps)
	if err != nil {
		return nil, nil, err
	}
	if d.Components != nil {
		if err := d.Components.Bind(svc); err != nil {
			return nil, nil, err
		}
	}
	return svc, components, nil
}

// componentDeps sets the component collaborators of deps (M2-15): the store over the pool, the
// card port of messaging (d.Cards, else the messaging port when it is one), the thread lock of chat
// (d.ThreadLocks, else the thread port when it is one) and the scheduler of
// runs.component_expiry, which it returns for BindJobs when d brings none. Errors: a card port or a
// thread lock that is missing.
func componentDeps(deps *runsapp.Deps, d RunsDeps, repo *runspg.Components) (*runsjobs.ComponentScheduler, error) {
	cards, locks := d.Cards, d.ThreadLocks
	if cards == nil {
		cards, _ = d.Messages.(runsapp.CardMessages)
	}
	if locks == nil {
		locks, _ = d.Threads.(runsapp.ThreadLocker)
	}
	if cards == nil || locks == nil {
		return nil, errors.New("wire: the components of runs need the card port of messaging and the thread lock of chat")
	}
	var sched *runsjobs.ComponentScheduler
	expiry := d.ComponentExpiry
	if expiry == nil {
		sched = &runsjobs.ComponentScheduler{}
		expiry = sched
	}
	deps.Components, deps.Cards, deps.ThreadLocks, deps.ComponentExpiry = repo, cards, locks, expiry
	return sched, nil
}

// withContext adds the collaborators of the run context to deps (M2-13): the context reads of the
// messaging use cases behind d.Messages, the TriggerHolders of the authz Authorizer az (02 section
// 4.5, kernel/authorize) and the session-row read of the agent sessions d.Sessions. Each is taken
// from the value the process already wires, so no second instance exists; the places of the run
// history and the threads of a read-only channel come from the thread port. Errors: a collaborator
// that does not implement its port, so no use case runs with a silently missing part.
func withContext(out *runsapp.Deps, az authorize.Authorizer, d RunsDeps) error {
	cm, ok := d.Messages.(runsapp.ContextMessages)
	if !ok {
		return errors.New("wire: the messaging port of runs does not read the run context")
	}
	th, ok := az.(authorize.TriggerHolders)
	if !ok {
		return errors.New("wire: the Authorizer of runs does not answer the trigger holders")
	}
	out.ContextMessages, out.TriggerHolders = cm, th
	// The chat use cases behind d.Threads change the operator of a thread for retriggerMessage
	// (F-PROJEKT-BEREIT); a thread port without it is refused here rather than at the first request
	// (srv-wire-13).
	ops, ok := d.Threads.(runsapp.ThreadOperators)
	if !ok {
		return errors.New("wire: the thread port of runs does not change the operator of a thread")
	}
	out.ThreadOperators = ops
	// The places of the run history and the threads of a channel that became read-only come from
	// the chat use cases behind d.Threads as well (F-LAUFHISTORIE, M8-03).
	places, ok := d.Threads.(runsapp.HistoryPlaces)
	if !ok {
		return errors.New("wire: the thread port of runs does not answer the places of the run history")
	}
	threads, ok := d.Threads.(runsapp.ChannelThreads)
	if !ok {
		return errors.New("wire: the thread port of runs does not name the threads of a channel")
	}
	out.History, out.ChannelThreads = places, threads
	if d.Sessions == nil {
		return errors.New("wire: the runs module needs the agent sessions")
	}
	rs, ok := d.Sessions.(agents.RunSessions)
	if !ok {
		return errors.New("wire: the agent sessions of runs do not read the session row of a run")
	}
	out.RunSessions = rs
	return nil
}

// stepMetrics returns m as the counter of bothy.run.steps when it is one (runs/adapters/otelmetrics
// is), else the counter of otelmetrics on the global meter provider (a test world that brings its
// own transition metrics). Errors: those of the meter.
func stepMetrics(m runsapp.Metrics) (runsapp.StepMetrics, error) {
	if sm, ok := m.(runsapp.StepMetrics); ok {
		return sm, nil
	}
	return runsmetrics.New(nil)
}

// BindJobs gives the schedulers of runs.queued_expiry, runs.cancel_timeout,
// runs.component_expiry and runs.app_dispatch the inserter of the job runtime; the jobs step calls it once the runtime exists. A Runs built with its own
// scheduler ignores it for that scheduler.
func (r *Runs) BindJobs(ins jobs.Inserter) {
	if r == nil {
		return
	}
	if r.Expiry != nil {
		r.Expiry.Bind(ins)
	}
	if r.CancelTimeouts != nil {
		r.CancelTimeouts.Bind(ins)
	}
	if r.ComponentExpiry != nil {
		r.ComponentExpiry.Bind(ins)
	}
	if r.Holds != nil {
		r.Holds.Bind(ins)
	}
	if r.Wakes != nil {
		r.Wakes.Bind(ins)
	}
	if r.Teams != nil {
		r.Teams.Bind(ins)
	}
	if r.AppDispatches != nil {
		r.AppDispatches.Bind(ins)
	}
}

// RegisterActiveGauge registers the observable gauge bothy.run.active over the runs of r on the
// global meter provider of platform/otel for the life of the process; the worker role calls it
// (signals.md 4.3, D-M2-05-15). Errors: those of the meter.
func (r *Runs) RegisterActiveGauge() error {
	_, err := runsmetrics.RegisterActiveGauge(nil, r.Service, r.log)
	return err
}

// fillHandlers sets the nil runs handlers of h to the ones r built (the reads, invokeCommand and the agent session operations);
// a nil r leaves h unchanged.
func (r *Runs) fillHandlers(h *Handlers) {
	if r != nil && h.Runs == nil {
		h.Runs = r.Handlers
	}
	if r != nil && h.CommandExec == nil {
		h.CommandExec = r.CommandHandlers
	}
	if r != nil && r.Sessions != nil && h.AgentSessions == nil {
		h.AgentSessions = r.Sessions.Handlers
	}
}

// InvocationTokenConfigFrom binds the keys of the invocation tokens (agent.invocation_token_ttl,
// auth.clock_leeway; M2-06). The error names the key whose binding failed, never a value.
func InvocationTokenConfigFrom(v *config.Values) (runsapp.InvocationTokenConfig, error) {
	var c runsapp.InvocationTokenConfig
	if err := config.Bind(v, &c); err != nil {
		return runsapp.InvocationTokenConfig{}, err
	}
	return c, nil
}

// Compile-time check (brief M2-14 design note 3h): the acting-for source of runs implements the
// source port identity declares; it has only kernel types in its signature, so runs does not
// import identity and no module edge is added.
var _ identity.ActingForSource = (*runsactingfor.Source)(nil)

// ActingForSource returns the source of the acting-for binding of guard rule SR9 (brief M2-14):
// the resolution of the Invocation-Token header over the invocation tokens of BindInvocationTokens
// and the binding read of the runs table on pool, outside any unit of work. Errors: the invocation
// tokens are not bound yet.
func (r *Runs) ActingForSource(pool *pg.Pool) (*runsactingfor.Source, error) {
	if r.Invocations == nil {
		return nil, errors.New("wire: the acting-for source needs the invocation tokens (BindInvocationTokens)")
	}
	uc, err := runsapp.NewActingFor(r.Invocations, runspg.NewBindings(pool))
	if err != nil {
		return nil, err
	}
	return runsactingfor.NewSource(uc), nil
}

// BindInvocationTokens builds the invocation tokens of the runs module (M2-06) once per process
// over the signing keys of instance (purpose invocation), the instance row (the issuer), the
// process clock and a UUIDv7 generator over it. The start calls it in the signing keys step, which
// runs after the chat step that built r. Errors: a second bind, a configuration the service
// refuses.
func (r *Runs) BindInvocationTokens(cfg runsapp.InvocationTokenConfig, keys runsapp.InvocationKeys, state runsapp.InstanceState,
	clk clock.Clock) error {
	if r.Invocations != nil {
		return errors.New("wire: the invocation tokens are bound already")
	}
	if clk == nil {
		clk = clock.System()
	}
	it, err := runsapp.NewInvocationTokens(cfg, runsapp.InvocationTokenDeps{Keys: keys, State: state, Clock: clk,
		IDs: ids.NewGenerator(clk, rand.Reader)})
	if err != nil {
		return err
	}
	if r.Service != nil {
		// The delivery check signs the token of every allowed delivery (M2-08).
		if err := r.Service.BindTokens(it); err != nil {
			return err
		}
	}
	r.Invocations = it
	return nil
}

// AutocompleteConfigFrom binds the keys of autocompletion (command.autocomplete_timeout,
// command.autocomplete_max_choices; M2-17). The error names the key whose binding failed, never a
// value.
func AutocompleteConfigFrom(v *config.Values) (runsapp.AutocompleteConfig, error) {
	var c runsapp.AutocompleteConfig
	if err := config.Bind(v, &c); err != nil {
		return runsapp.AutocompleteConfig{}, err
	}
	return c, nil
}

// bindAutocomplete binds the relay of autocompletion (gateway/adapters/autocompleterelay over the
// hub of gw, with the correlator of the event log) and its keys into the runs use cases (M2-17).
// Without runs or without a hub (a gateway over a given delivery in tests of the connection) it
// binds nothing, and autocompleteCommand answers with an internal error.
func bindAutocomplete(v *config.Values, rn *Runs, gw *Gateway) error {
	if rn == nil || gw == nil || gw.Hub == nil {
		return nil
	}
	cfg, err := AutocompleteConfigFrom(v)
	if err != nil {
		return err
	}
	return rn.Service.BindAutocomplete(cfg, runsapp.AutocompleteDeps{Relay: autocompleterelay.New(gw.Hub, synctelemetry.Correlator{})})
}
