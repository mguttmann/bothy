// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"
	"log/slog"

	agentsmetrics "github.com/OWNER/bothy/services/server/internal/agents/adapters/otelmetrics"
	agentspg "github.com/OWNER/bothy/services/server/internal/agents/adapters/postgres"
	agentspresence "github.com/OWNER/bothy/services/server/internal/agents/app/presence"
	agentsreports "github.com/OWNER/bothy/services/server/internal/agents/app/reports"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// PresenceConfigFrom binds the keys of the presence tracker (M2-20): agent.presence_timeout,
// agent.heartbeat_persist_interval, billing.mismatch_alert_after and sync.heartbeat_interval. The
// error names the key whose binding failed, never a value.
func PresenceConfigFrom(v *config.Values) (agentspresence.Config, error) {
	var c agentspresence.Config
	if err := config.Bind(v, &c); err != nil {
		return agentspresence.Config{}, err
	}
	return c, nil
}

// PresenceDeps are the collaborators of the presence tracker that the agents step has.
type PresenceDeps struct {
	UoW        txn.UnitOfWork
	Authorizer authorize.Authorizer
	Audit      auditing.Recorder
	// Clock nil means clock.System(); Timers nil means agentspresence.RealTimers; Log nil discards.
	Clock  clock.Clock
	Timers agentspresence.Timers
	Log    *slog.Logger
}

// BindPresence builds the presence tracker of the process over pool (M2-20, docs/DECISIONS.md
// D-M2-20-1) with the reports of the runners it applies in every heartbeat (project readiness,
// project folders, folder moves and wait reasons, V3-74), and binds both into the agent use cases
// and the REST handlers of sendHeartbeat and listAgentProjectFolders. The ephemeral publisher (the
// gateway hub), the readiness port of chat and the wait reasons of runs are bound later
// (Tracker.BindPublisher in mountGateway, Reports.BindReadiness and Reports.BindRunWaits in the
// chat step), before the public listener starts. Errors: a missing collaborator or a window the
// tracker refuses.
func (a *Agents) BindPresence(cfg agentspresence.Config, pool *pg.Pool, d PresenceDeps) error {
	if a == nil || a.directory == nil || d.UoW == nil || d.Authorizer == nil || d.Audit == nil {
		return errors.New("wire: the presence tracker needs the agents module, the unit of work, the Authorizer and the recorder")
	}
	repo := agentspg.NewRepository(pool)
	// The stored presence and the reported project folders keep being written in maintenance mode
	// (M7-08, D-M7-08-9): they are runtime state of the connections, which the next heartbeat
	// replaces on a target, like the fencing column of ADR 0065 item 4.
	uow := txn.ExemptInMaintenance(d.UoW)
	rp, err := agentsreports.New(agentsreports.Config{PersistInterval: cfg.PersistInterval},
		agentsreports.Deps{Store: repo, UoW: uow, Authorizer: d.Authorizer})
	if err != nil {
		return err
	}
	tr, err := agentspresence.New(cfg, agentspresence.Deps{
		Store: repo, Principals: a.directory, UoW: uow, Authorizer: d.Authorizer, Audit: d.Audit, Reports: rp,
		Clock: d.Clock, Timers: d.Timers, Log: orDiscard(d.Log),
	})
	if err != nil {
		return err
	}
	a.Presence, a.Reports = tr, rp
	a.Service.BindPresence(tr)
	a.Handlers.WithPresence(tr, rp, cfg.HeartbeatInterval)
	return nil
}

// StartPresence is the start of the tracker in the roles api and all (D-M2-20-6): the start rule
// over the stored live agents, the flush loop, and the two presence gauges through gauges, nil
// meaning the global meter provider of platform/otel (the registration lives as long as the
// process). Errors: the start's and the meter's.
func (a *Agents) StartPresence(ctx context.Context, gauges func(samples func() []agentspresence.GaugeSample) error) error {
	if a == nil || a.Presence == nil {
		return errors.New("wire: no presence tracker bound")
	}
	if err := a.Presence.Start(ctx); err != nil {
		return err
	}
	if gauges != nil {
		return gauges(a.Presence.Samples)
	}
	_, err := agentsmetrics.RegisterPresence(nil, a.Presence.Samples)
	return err
}

// PresenceStopStep returns the stop step agent_presence in lifecycle.PhaseConnections (D-M2-20-5).
// Steps of one phase run in reverse registration order, so the server registers it before the
// stop step of the gateway connections: it runs after them, when no heartbeat can arrive. It
// stops the timers without publishing and writes every dirty entry within the rest of
// shutdown.total_timeout.
func (a *Agents) PresenceStopStep() lifecycle.StopStep {
	return lifecycle.StopStep{Name: agentspresence.StopStepName, Phase: lifecycle.PhaseConnections, Run: func(ctx context.Context) error {
		if a.Presence == nil {
			return nil
		}
		return a.Presence.Stop(ctx)
	}}
}
