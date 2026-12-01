// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"

	agentsmetrics "github.com/OWNER/bothy/services/server/internal/agents/adapters/otelmetrics"
	agentspresence "github.com/OWNER/bothy/services/server/internal/agents/app/presence"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/lifecycle"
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

// StartPresence is the start of the tracker in the roles api and all (D-M2-20-6): the start rule
// over the stored live agents, the flush loop, and the two presence gauges through gauges, nil
// meaning the global meter provider of platform/otel (the registration lives as long as the
// process). Errors: the start's and the meter's.
func (a *Agents) StartPresence(ctx context.Context, gauges func(samples func() []agentspresence.GaugeSample) error) error {
	if a == nil || a.Presence == nil {
		return errors.New("wire: no presence tracker built")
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
	return lifecycle.StopStep{Name: agentspresence.StopStepName, Phase: lifecycle.PhaseConnections, Run: a.Presence.Stop}
}
