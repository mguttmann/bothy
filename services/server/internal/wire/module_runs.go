// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"
	"fmt"
	"strings"

	gatewaypg "github.com/OWNER/bothy/services/server/internal/gateway/adapters/postgres"
	gatewayapp "github.com/OWNER/bothy/services/server/internal/gateway/app"
	instancepg "github.com/OWNER/bothy/services/server/internal/instance/adapters/postgres"
	instanceapp "github.com/OWNER/bothy/services/server/internal/instance/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	runspg "github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres"
)

// runsState is the part of the server state the runs module fills.
type runsState struct {
	// runs is the runs module (M2-05), built in the chat step over messaging, chat and agents; the
	// chat step binds the acceptance of the unit of work to it.
	runs *Runs
}

// moduleRuns is the name of the module in architecture/modules.yaml and of its start step, where it has one.
const moduleRuns = "runs"

// runsWiring wires the runs module into the start step chat, after messaging, binds its
// acting-for source into identity at the start of step sessions (SR9, M2-14), checks at the end of
// the step routes that every part bound after the build is bound (checkRunsBound), and wires its jobs
// runs.queued_expiry (M2-08), runs.cancel_timeout and runs.stall_check (M2-09) and
// runs.component_expiry (M2-15), runs.invocation_hold_timeout (M3-07) and runs.app_dispatch
// (M2-25).
func runsWiring() moduleWiring {
	return moduleWiring{
		module: moduleRuns,
		parts: []part{
			{order: 1320, restore: restoreRuns, step: moduleChat, start: (*server).startRuns},
			{order: 1890, restore: restoreRuns, step: stepSessions, start: (*server).bindActingFor},
			// After the routes, where the gateway binds the autocompletion and the publisher: every
			// part of runs that a later step binds must be bound (V3-RUNS-STRUCTURE).
			{order: 2010, restore: restoreSkips, step: "routes", start: (*server).checkRunsBound},
		},
		handlers: func(s *server, h *Handlers) { s.runs.fillHandlers(h) },
		jobs: func(s *server, m *JobModules) error {
			s.mu.Lock()
			rn := s.runs
			s.mu.Unlock()
			if rn != nil {
				m.QueuedExpiry, m.RunsLifecycle, m.ComponentExpiry, m.InvocationHolds = rn.Service, rn.Service, rn.Service, rn.Service
				m.AppDispatch = rn.Service
				m.WakeDue = rn.Service
				m.TeamInput = rn.Service
			}
			// runs.stall_check runs every agent.presence_timeout (M2-09, D-M2-09-19).
			m.StallInterval = s.values.Duration(keyPresenceTimeout)
			// The texts of runs, steps and wake-ups follow retention.content (AUD-PKG-R2-owner-server).
			return m.registerRetention(runspg.NewRetention(s.currentPool()), m.RetentionConfig.ContentPeriod())
		},
		bindJobs: func(s *server, ins jobs.Inserter) {
			s.mu.Lock()
			rn := s.runs
			s.mu.Unlock()
			if rn != nil {
				rn.BindJobs(ins)
			}
		},
	}
}

// startRuns builds the runs module (M2-05) in the chat step over messaging (anchor and trigger
// state), the threads and channel facts of chat, the agent facts of the agents step and the
// billing module that books the costs of a finish (M2-22), binds the
// acceptance of the unit of work and the component source of messaging (M2-15) to it and, in the
// worker role, registers the gauge bothy.run.active on the global meter provider.
func (s *server) startRuns(context.Context) error {
	cfg, err := RunsConfig(s.values)
	if err != nil {
		return err
	}
	s.mu.Lock()
	pool, a, az, sy, c, m, ag, comps, bl, f := s.pool, s.audit, s.authorizer, s.sync, s.chat, s.messaging, s.agents, s.cardComponents, s.billing, s.files
	s.mu.Unlock()
	if ag == nil {
		return errors.New("wire: the runs module needs the agents step")
	}
	if a == nil || sy == nil || c == nil || m == nil || bl == nil || f == nil {
		return errors.New("wire: the runs module needs audit, sync, chat, messaging, billing and files")
	}
	scfg, err := SessionsConfig(s.values)
	if err != nil {
		return err
	}
	// The agent sessions (M2-12) are part of the agents module; runs decides them at every
	// invocation and attaches them at the start, and fillHandlers mounts their REST handlers.
	ss, err := NewAgentSessions(scfg, pool, a.UoW(), az, SessionWrites{Audit: a.Recorder(), Events: sy.Appender()}, c.Service, c.Service,
		s.deps.Clock, s.logger())
	if err != nil {
		return err
	}
	rn, err := NewRuns(cfg, pool, a.UoW(), az, RunsDeps{
		Events: sy.Appender(), Messages: m.Service, Threads: c.Service, Channels: c.Service, Agents: ag.Service,
		Versions: instanceapp.NewVersions(instancepg.NewRepository(pool)), Audit: a.Recorder(), Sessions: ss.Service,
		Components: comps, Cards: m.Service, ThreadLocks: c.Service, Files: f.Service, Costs: bl.Service,
		Measure:     s.measureRecorder(),
		Transcripts: f.Service,
	}, s.deps.Clock, s.logger())
	if err != nil {
		return err
	}
	rn.Sessions = ss
	if err := s.bindCommands(pool, a, az, sy, c, ag, rn); err != nil {
		return err
	}
	if err := a.RunsAcceptor().Bind(rn.Service); err != nil {
		return err
	}
	// retriggerMessage is a messaging route decided by runs (F-PROJEKT-BEREIT).
	m.Handlers.BindRetriggers(rn.Service)
	if err := s.bindWakes(rn, pool, az, m); err != nil {
		return err
	}
	if err := s.bindTeams(rn, pool, az, m); err != nil {
		return err
	}
	pub, err := s.runsPublisher(gatewaypg.NewSignalSender(pool))
	if err != nil {
		return err
	}
	if pub != nil {
		rn.Service.BindPublisher(pub)
	}
	s.mu.Lock()
	s.runs = rn
	s.mu.Unlock()
	return nil
}

// bindWakes binds the wake-ups of stage AR (AR-04) to rn in every role: a runner asks for them
// only while it reports wakes, so an installation without such a runner never creates one. In the
// worker role it registers the gauges bothy.run.active and bothy.run.wake.pending.
func (s *server) bindWakes(rn *Runs, pool *pg.Pool, az processAuthorizer, m *Messaging) error {
	wcfg, err := WakesConfig(s.values)
	if err != nil {
		return err
	}
	if err := rn.BindWakes(wcfg, pool, WakeDeps{Notes: m.Service, Owners: az}); err != nil {
		return err
	}
	if !s.worker() {
		return nil
	}
	if err := rn.RegisterActiveGauge(); err != nil {
		return err
	}
	return rn.RegisterWakeGauge()
}

// bindTeams binds the team channels (FEAT-TEAM-CHANNEL-SERVER) to rn in every role: the
// acceptance schedules runs.team_input in the api role, the job runs in the worker role.
func (s *server) bindTeams(rn *Runs, pool *pg.Pool, az processAuthorizer, m *Messaging) error {
	cfg, err := TeamsConfig(s.values)
	if err != nil {
		return err
	}
	return rn.BindTeams(cfg, pool, TeamDeps{Messages: m.Service, Readers: az, Owners: az})
}

// runsPublisher returns the publisher of the run.updated events a process without a gateway hub
// produces: in role worker the jobs of runs (the stall marking of runs.stall_check, M2-51) send
// run.updated, so it goes to the api nodes as a gateway signal over sender, where the cluster
// hands it to the live box of the connections that focus the thread (02 11.6, 09 5.5,
// D-M7-17-7). In roles api and all the gateway binds its own publisher (mountGateway); nil then.
func (s *server) runsPublisher(sender gatewayapp.SignalSender) (eventlog.EphemeralPublisher, error) {
	if s.role != RoleWorker {
		return nil, nil
	}
	gwCfg, err := GatewayConfigFrom(s.values)
	if err != nil {
		return nil, err
	}
	cluster, err := gatewayapp.NewCluster(gatewayapp.ClusterConfig{Node: s.nodeID(), TypingTTL: gwCfg.TypingTTL},
		gatewayapp.ClusterDeps{Sender: sender, Clock: s.deps.Clock, Log: s.logger()})
	if err != nil {
		return nil, err
	}
	return cluster.Publisher(nil), nil
}

// bindCommands builds the command register of agents over chat and binds it to the command
// execution of runs (M2-16).
func (s *server) bindCommands(pool *pg.Pool, a *Audit, az authorize.Authorizer, sy *Sync, c *Chat, ag *Agents, rn *Runs) error {
	cfg, err := CommandsConfig(s.values)
	if err != nil {
		return err
	}
	s.mu.Lock()
	id := s.identity
	s.mu.Unlock()
	if id == nil || id.Principals == nil {
		return errors.New("wire: the command register needs the identity module")
	}
	if err := ag.BindCommands(cfg, pool, CommandDeps{UoW: a.UoW(), Authorizer: az, Audit: a.Recorder(), Events: sy.Appender(),
		Principals: id.Principals, Channels: c.Service}); err != nil {
		return err
	}
	return rn.Service.BindCommands(ag.Commands)
}

// bindActingFor binds the acting-for source of runs (07 guard rule SR9, M2-14) into identity at
// the start of step sessions, before startSessions builds the Authenticator: the Invocation-Token
// header of an agent's request resolves through runs. The signing keys step bound the invocation
// tokens before this step. Without runs the header stays invalid (identity.NoActingForSource).
func (s *server) bindActingFor(context.Context) error {
	s.mu.Lock()
	id, rn, pool := s.identity, s.runs, s.pool
	s.mu.Unlock()
	if id == nil {
		return errors.New("wire: the acting-for binding needs the identity step")
	}
	if rn == nil {
		return nil
	}
	src, err := rn.ActingForSource(pool)
	if err != nil {
		return err
	}
	id.BindActingFor(src)
	return nil
}

// checkRunsBound refuses to finish the start while a part of runs that a later step binds is
// missing (runsapp.Service.Unbound): the invocation tokens, the command register, the app
// dispatcher, the publisher of run.updated, the wake-ups, the team channels and the computer
// sessions in every serving role, and the autocompletion where the process serves the gateway,
// whose hub relays it. So a miswiring fails the start instead of answering internal_error later.
func (s *server) checkRunsBound(context.Context) error {
	s.mu.Lock()
	rn, gw := s.runs, s.gateway
	s.mu.Unlock()
	if rn == nil || rn.Service == nil {
		return errors.New("wire: the runs module was not built")
	}
	var missing []string
	for _, name := range rn.Service.Unbound() {
		if name == "autocomplete" && (gw == nil || gw.Hub == nil) {
			continue
		}
		missing = append(missing, name)
	}
	if len(missing) > 0 {
		return fmt.Errorf("wire: the runs module is missing bindings: %s", strings.Join(missing, ", "))
	}
	return nil
}
