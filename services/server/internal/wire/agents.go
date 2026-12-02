// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"errors"
	"log/slog"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents/adapters/authzsource"
	agentshttp "github.com/OWNER/bothy/services/server/internal/agents/adapters/httpapi"
	agentspg "github.com/OWNER/bothy/services/server/internal/agents/adapters/postgres"
	"github.com/OWNER/bothy/services/server/internal/agents/adapters/templatefs"
	"github.com/OWNER/bothy/services/server/internal/agents/adapters/templates"
	agentsbuiltin "github.com/OWNER/bothy/services/server/internal/agents/app/builtin"
	agentscommands "github.com/OWNER/bothy/services/server/internal/agents/app/commands"
	agentsconsumers "github.com/OWNER/bothy/services/server/internal/agents/app/consumers"
	agentspresence "github.com/OWNER/bothy/services/server/internal/agents/app/presence"
	agentsrecords "github.com/OWNER/bothy/services/server/internal/agents/app/records"
	agentsreports "github.com/OWNER/bothy/services/server/internal/agents/app/reports"
	"github.com/OWNER/bothy/services/server/internal/authz"
	"github.com/OWNER/bothy/services/server/internal/chat"
	identitypg "github.com/OWNER/bothy/services/server/internal/identity/adapters/postgres"
	identityapp "github.com/OWNER/bothy/services/server/internal/identity/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// AgentsConfig binds the keys of the agents use cases (api.page_size_default, api.page_size_max,
// audit.reason_max_chars, the definition limits agents.definition.* and agents.mcp_stdio_runners
// of A1-02, agents.hosted_token_ttl of A1-03 and agents.templates_dir of A1-06).
// The error names the key whose binding failed, never a value.
func AgentsConfig(v *config.Values) (agentsrecords.Config, error) {
	var c agentsrecords.Config
	if err := config.Bind(v, &c); err != nil {
		return agentsrecords.Config{}, err
	}
	return c, nil
}

// NewAgentPolicySource returns the authz.AgentPolicySource of the process over pool: the agents
// records with the principal directory of identity (M1-51). It replaces the empty source of
// M1-28 for the Authorizer and the rights hooks.
func NewAgentPolicySource(pool *pg.Pool) authz.AgentPolicySource {
	return authzsource.New(agentspg.NewRepository(pool), identityapp.NewDirectory(identitypg.NewRepository(pool)))
}

// newAgentDirectory returns the authz.AgentDirectory of the process over pool, the same source as
// NewAgentPolicySource: the list "Permission hints" of authz reads every agent through it (M6-07).
func newAgentDirectory(pool *pg.Pool) authz.AgentDirectory {
	return authzsource.New(agentspg.NewRepository(pool), identityapp.NewDirectory(identitypg.NewRepository(pool)))
}

// Agents is the agents module of the process (V3-74: one package per subject area under
// internal/agents/app): the records with their facts, trigger set and REST handlers, the
// definitions, templates and interview of built-in agents, the presence tracker with the reports
// of the runners, the consumer cursors and the command register. NewAgents builds everything but
// the command register, whose chat facts exist only in the chat step (BindCommands). The ports
// that exist only after the agents step are bound late (the readiness port of chat and the wait
// reasons of runs into Reports, the publisher, the consumer feed and the interview relay of the
// gateway); CheckBound fails the start while one is missing.
type Agents struct {
	// Service implements agents.Agents and agents.Hosting.
	Service *agentsrecords.Service
	// Definitions implements agents.Definitions, the definitions of built-in agents (A1-02).
	Definitions *agentsbuiltin.Definitions
	// Facts answers the reads of other modules about agents: agents.Facts (runs, stats, search),
	// agents.BackendSource (stats) and identity.HostedAgents (identity).
	Facts *agentsrecords.Facts
	// Consumers implements agents.Consumers and agents.ConsumerAPI; the gateway binds its engine as
	// the feed (mountGateway).
	Consumers *agentsconsumers.Service
	// Handlers are the REST handlers.
	Handlers *agentshttp.Agents
	// Presence is the presence tracker of the process (M2-20); the gateway binds its publisher
	// (mountGateway).
	Presence *agentspresence.Tracker
	// Reports applies the reports of the runners in every heartbeat and answers
	// listAgentProjectFolders (V3-74). The chat step binds the readiness port of chat and the wait
	// reasons of runs into it (bindAgentReadiness).
	Reports *agentsreports.Service
	// Switch implements authz.AgentPolicySwitch over Service (M2-21); the start steps bind it into
	// the resolver of authz (AuthzAdmin.BindAgentPolicySwitch).
	Switch *authzsource.Switch
	// Commands is the command register (M2-16) and CommandHandlers its REST handlers; nil until
	// BindCommands, which the chat step calls once chat exists.
	Commands        *agentscommands.Service
	CommandHandlers *agentshttp.Commands
	// Interviewer is the interview of "New agent" (A1-07) and InterviewHandlers its REST handlers.
	// The gateway step binds its relay (bindInterviewRelay).
	Interviewer       *agentsbuiltin.Interviewer
	InterviewHandlers *agentshttp.Interview
	// Templates is the template catalogue (A1-06).
	Templates *agentsbuiltin.TemplateService
}

// AgentsConfigs are the configurations of the agents module: the records and the shared agents
// keys (AgentsConfig), the presence (PresenceConfigFrom) and the interview (InterviewConfigFrom).
type AgentsConfigs struct {
	Agents    agentsrecords.Config
	Presence  agentspresence.Config
	Interview agentsbuiltin.InterviewConfig
}

// AgentsConfigsFrom binds the three configurations of the agents module. The error names the key
// whose binding failed, never a value.
func AgentsConfigsFrom(v *config.Values) (AgentsConfigs, error) {
	var c AgentsConfigs
	var err error
	if c.Agents, err = AgentsConfig(v); err != nil {
		return AgentsConfigs{}, err
	}
	if c.Presence, err = PresenceConfigFrom(v); err != nil {
		return AgentsConfigs{}, err
	}
	if c.Interview, err = InterviewConfigFrom(v); err != nil {
		return AgentsConfigs{}, err
	}
	return c, nil
}

// DefaultAgentsConfigs returns AgentsConfigs of the schema defaults, for tests that build the
// module by hand instead of loading a configuration; TestAgentsConfigs_Defaults holds it equal to
// the schema.
func DefaultAgentsConfigs() AgentsConfigs {
	return AgentsConfigs{
		Agents: agentsrecords.Config{
			PageSizeDefault: 50, PageSizeMax: 200, ReasonMaxChars: 500,
			DefinitionInstructionsMaxBytes: 65536, DefinitionMaxSkills: 32, DefinitionSkillDescriptionMaxChars: 300,
			DefinitionSkillBodyMaxBytes: 65536, DefinitionMaxSkillFiles: 8, DefinitionMaxMCPServers: 16, DefinitionMaxAllowedTools: 64,
			DefinitionMaxCostUSDPerRun: 50, MCPStdioRunners: []string{"npx", "uvx"}, HostedTokenTTL: 24 * time.Hour, MaxConsumers: 16,
		},
		Presence: agentspresence.Config{
			PresenceTimeout: 90 * time.Second, PersistInterval: 60 * time.Second, MismatchAlertAfter: 5 * time.Minute, HeartbeatInterval: 30 * time.Second,
		},
		Interview: agentsbuiltin.InterviewConfig{Timeout: 90 * time.Second, MaxTurns: 12, AnswerMaxChars: 4000, PayloadMax: 65536},
	}
}

// InterviewConfigFrom binds the keys of the interview (agents.builder_agent_id,
// agents.interview.*, sync.event_payload_max_bytes, docs/spec/26-builtin-agents.md 14). The error
// names the key whose binding failed, never a value.
func InterviewConfigFrom(v *config.Values) (agentsbuiltin.InterviewConfig, error) {
	var c agentsbuiltin.InterviewConfig
	if err := config.Bind(v, &c); err != nil {
		return agentsbuiltin.InterviewConfig{}, err
	}
	return c, nil
}

// CommandsConfig binds the keys of the command register (command.max_per_principal,
// command.description_max_chars, command.autocomplete_max_choices, sync.event_payload_max_bytes).
// The error names the key whose binding failed, never a value.
func CommandsConfig(v *config.Values) (agentscommands.Config, error) {
	var c agentscommands.Config
	if err := config.Bind(v, &c); err != nil {
		return agentscommands.Config{}, err
	}
	return c, nil
}

// CommandDeps are the collaborators of the command register from the other steps of the start.
type CommandDeps struct {
	UoW        txn.UnitOfWork
	Authorizer authorize.Authorizer
	Audit      auditing.Recorder
	Events     eventlog.Appender
	// Principals locks the owner's principal row (identity).
	Principals agentscommands.PrincipalLocker
	// Channels gives the channel facts of a list and a resolve (chat).
	Channels chat.TriggerFacts
}

// BindCommands builds the command register of the agents module (M2-16) over pool and its REST
// handlers. The chat step calls it, because the register reads channels through chat. Errors: a
// missing collaborator or a limit below 1.
func (ag *Agents) BindCommands(cfg agentscommands.Config, pool *pg.Pool, d CommandDeps) error {
	c, err := agentscommands.New(cfg, agentscommands.Deps{
		Store: agentspg.NewRepository(pool), UoW: d.UoW, Authorizer: d.Authorizer, Audit: d.Audit, Events: d.Events,
		Principals: d.Principals, Channels: d.Channels,
	})
	if err != nil {
		return err
	}
	ag.Commands, ag.CommandHandlers = c, agentshttp.NewCommands(c)
	return nil
}

// AgentsDeps are the collaborators of the agents module from the earlier steps of the start.
type AgentsDeps struct {
	// UoW runs every write; Authorizer decides every call and answers the trigger set of an agent
	// (authorize.AgentTriggerers, getAgentTriggerers).
	UoW        txn.UnitOfWork
	Authorizer authorize.Authorizer
	// Rights names agents as affected inside a rights change (the rights hook of authz).
	Rights authz.RightsChanges
	// Writes are the recorder, the appender and the measurement.
	Writes IdentityWrites
	// Identity is the identity module (principal writer, directory, token revocation and the
	// tokens of built-in agents, whose createToken asks the facts which agents are built in).
	Identity *Identity
	// Clock nil means clock.System(); Timers nil means agentspresence.RealTimers; Log nil discards.
	Clock  clock.Clock
	Timers agentspresence.Timers
	Log    *slog.Logger
}

// NewAgents builds the agents module over pool with cfg and d: the presence tracker and the
// reports of the runners first, so the records take the presence at construction, then the
// records, facts and trigger set, the definitions, the templates (the shipped ones and those of
// agents.templates_dir, read once, docs/spec/26-builtin-agents.md 7.2; a private template with a
// taken slug or one that fails is skipped and logged), the interview, the consumer cursors and the
// REST handlers. It opens no connection. Errors: a missing collaborator, an Authorizer without the
// trigger set, a value a use case refuses, a shipped template that fails and an
// agents.templates_dir that is no readable folder.
func NewAgents(cfg AgentsConfigs, pool *pg.Pool, d AgentsDeps) (*Agents, error) {
	id, w, az := d.Identity, d.Writes, d.Authorizer
	if id == nil || id.Principals == nil || id.Tokens == nil || id.Directory == nil {
		return nil, errors.New("wire: the agents module needs the identity module")
	}
	if d.UoW == nil || az == nil || w.Audit == nil {
		return nil, errors.New("wire: the agents module needs the unit of work, the Authorizer and the recorder")
	}
	set, ok := az.(authorize.AgentTriggerers)
	if !ok {
		return nil, errors.New("wire: the Authorizer of agents does not answer the trigger set of an agent")
	}
	log := orDiscard(d.Log)
	repo := agentspg.NewRepository(pool)
	ag := &Agents{}
	if err := ag.buildPresence(cfg.Presence, repo, d, log); err != nil {
		return nil, err
	}
	svc, err := agentsrecords.New(cfg.Agents, agentsrecords.Deps{
		Store: repo, Definitions: repo, Principals: id.Principals, Directory: id.Directory,
		Tokens: id.Tokens, Hosted: id.Tokens, Rights: d.Rights, UoW: d.UoW, Authorizer: az, Audit: w.Audit, Events: w.Events,
		Cursors: agentshttp.Cursors{}, Clock: d.Clock, Measure: w.Measure, Presence: ag.Presence, Log: log,
	})
	if err != nil {
		return nil, err
	}
	ag.Service, ag.Switch = svc, authzsource.NewSwitch(svc)
	if ag.Facts, err = agentsrecords.NewFacts(repo, id.Directory); err != nil {
		return nil, err
	}
	triggerers, err := agentsrecords.NewTriggerSet(az, set)
	if err != nil {
		return nil, err
	}
	if err := ag.buildBuiltin(cfg, repo, d, log); err != nil {
		return nil, err
	}
	if ag.Consumers, err = agentsconsumers.New(repo, az, cfg.Agents.MaxConsumers); err != nil {
		return nil, err
	}
	if ag.Handlers, err = agentshttp.New(agentshttp.Ports{
		Agents: svc, Hosting: svc, Triggerers: triggerers, Consumers: ag.Consumers, Presence: ag.Presence,
		HeartbeatInterval: cfg.Presence.HeartbeatInterval, ProjectFolders: ag.Reports, Definitions: ag.Definitions, Templates: ag.Templates,
	}); err != nil {
		return nil, err
	}
	// createToken asks the agents module whether an agent is built in (A1-03, 26 3.3 item 3).
	id.Tokens.BindHostedAgents(ag.Facts)
	return ag, nil
}

// buildPresence builds the reports of the runners and the presence tracker (M2-20,
// docs/DECISIONS.md D-M2-20-1). The stored presence and the reported project folders keep being
// written in maintenance mode (M7-08, D-M7-08-9): they are runtime state of the connections, which
// the next heartbeat replaces on a target, like the fencing column of ADR 0065 item 4.
func (ag *Agents) buildPresence(cfg agentspresence.Config, repo *agentspg.Repository, d AgentsDeps, log *slog.Logger) error {
	uow := txn.ExemptInMaintenance(d.UoW)
	rp, err := agentsreports.New(agentsreports.Config{PersistInterval: cfg.PersistInterval},
		agentsreports.Deps{Store: repo, UoW: uow, Authorizer: d.Authorizer})
	if err != nil {
		return err
	}
	tr, err := agentspresence.New(cfg, agentspresence.Deps{
		Store: repo, Principals: d.Identity.Directory, UoW: uow, Authorizer: d.Authorizer, Audit: d.Writes.Audit, Reports: rp,
		Clock: d.Clock, Timers: d.Timers, Log: log,
	})
	if err != nil {
		return err
	}
	ag.Presence, ag.Reports = tr, rp
	return nil
}

// buildBuiltin builds the definitions, the templates and the interview of built-in agents over the
// records of ag (A1-02, A1-06, A1-07). Without agents.builder_agent_id every interview falls back
// with builder_not_configured.
func (ag *Agents) buildBuiltin(cfg AgentsConfigs, repo *agentspg.Repository, d AgentsDeps, log *slog.Logger) error {
	limits := cfg.Agents.DefinitionLimits()
	var err error
	if ag.Definitions, err = agentsbuiltin.NewDefinitions(agentsbuiltin.DefinitionsConfig{PageSizeDefault: cfg.Agents.PageSizeDefault,
		PageSizeMax: cfg.Agents.PageSizeMax, Limits: limits}, agentsbuiltin.DefinitionsDeps{Records: ag.Service, Store: repo, UoW: d.UoW,
		Events: d.Writes.Events, Cursors: agentshttp.Cursors{}, Clock: d.Clock}); err != nil {
		return err
	}
	items, err := templatefs.Load(templates.FS(), cfg.Agents.TemplatesDir, limits, log)
	if err != nil {
		return err
	}
	if ag.Templates, err = agentsbuiltin.NewTemplates(d.Authorizer, items); err != nil {
		return err
	}
	if ag.Interviewer, err = agentsbuiltin.NewInterviewer(cfg.Interview, agentsbuiltin.InterviewDeps{
		Authorizer: d.Authorizer, UoW: d.UoW, Audit: d.Writes.Audit, Clock: d.Clock, Log: log, Limits: limits, Catalogue: ag.Templates,
	}); err != nil {
		return err
	}
	ag.InterviewHandlers = agentshttp.NewInterview(ag.Interviewer)
	return nil
}

// CheckBound fails the start while a port of the agents module that the later steps bind is
// missing (V3-74), so a missing binding is a start error instead of an internal_error of a
// request: in every role the readiness port of chat, the wait reasons of runs and the command
// register; with serving (the roles api and all) also the publisher of the presence, the consumer
// feed and the interview relay of the gateway.
func (ag *Agents) CheckBound(serving bool) error {
	if ag == nil || ag.Reports == nil || ag.Presence == nil || ag.Consumers == nil || ag.Interviewer == nil {
		return errors.New("wire: the agents module is not built")
	}
	errs := []error{ag.Reports.CheckBound()}
	if ag.Commands == nil || ag.CommandHandlers == nil {
		errs = append(errs, errors.New("agents: not bound at start: the command register (chat step)"))
	}
	if serving {
		errs = append(errs, ag.Presence.CheckBound(), ag.Consumers.CheckBound(), ag.Interviewer.CheckBound())
	}
	return errors.Join(errs...)
}
