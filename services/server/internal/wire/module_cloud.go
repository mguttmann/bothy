// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"

	agentsessions "github.com/OWNER/bothy/services/server/internal/agents/app/sessions"
	"github.com/OWNER/bothy/services/server/internal/authz"
	cloudhttp "github.com/OWNER/bothy/services/server/internal/cloud/adapters/httpapi"
	cloudpg "github.com/OWNER/bothy/services/server/internal/cloud/adapters/postgres"
	cloudapp "github.com/OWNER/bothy/services/server/internal/cloud/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	runsapp "github.com/OWNER/bothy/services/server/internal/runs/app"
)

// cloudState is the part of the server state the cloud module fills.
type cloudState struct {
	// cloud are the REST handlers of the cloud module (CA-17, CA-18).
	cloud *cloudhttp.Cloud
}

// moduleCloud is the name of the module in architecture/modules.yaml.
const moduleCloud = "cloud"

// cloudWiring wires the cloud module: its start after runs and agents, whose facts decide the place
// of a run, its REST handlers and its participant of the job retention.ops.
func cloudWiring() moduleWiring {
	return moduleWiring{
		module: moduleCloud,
		parts:  []part{{order: 1510, restore: restoreRuns, step: moduleTerminal, start: (*server).startCloud}},
		handlers: func(s *server, h *Handlers) {
			if h.Cloud == nil {
				h.Cloud = s.cloud
			}
		},
		jobs: func(s *server, m *JobModules) error {
			return m.registerRetention(cloudpg.NewRetention(s.currentPool()), m.RetentionConfig.Cloud)
		},
	}
}

// startCloud builds the cloud module over the pool, the unit of work and the recorder of audit,
// the Authorizer and the facts of chat, identity, agents and runs.
func (s *server) startCloud(context.Context) error {
	var cfg cloudapp.Config
	if err := config.Bind(s.values, &cfg); err != nil {
		return err
	}
	s.mu.Lock()
	pool, a, az, rn := s.pool, s.audit, s.authorizer, s.runs
	s.mu.Unlock()
	if a == nil || az == nil || rn == nil || rn.Sessions == nil {
		return errors.New("wire: the cloud module needs audit, the Authorizer and runs with its agent sessions")
	}
	structure := NewStructureSource(pool)
	svc, err := cloudapp.New(cfg, cloudapp.Deps{Repo: cloudpg.NewRepository(pool), UoW: a.UoW(), Authorizer: az, Audit: a.Recorder(),
		Structure: cloudStructure{src: structure}, Cursors: cloudhttp.Cursors{}, Clock: s.deps.Clock,
		Runs: cloudRuns{runs: rn.Service, sessions: rn.Sessions.Service, principals: principalSource(pool)}})
	if err != nil {
		return err
	}
	s.mu.Lock()
	s.cloud = cloudhttp.New(svc, svc, svc)
	s.mu.Unlock()
	return nil
}

// cloudStructure binds cloudapp.Structure to the structure source of chat. A DM channel has no
// switch: its existence is nobody's business but its participants'.
type cloudStructure struct{ src authz.StructureSource }

// Thread implements cloudapp.Structure.
func (c cloudStructure) Thread(ctx context.Context, id ids.ID) (cloudapp.ThreadFacts, bool, error) {
	t, found, err := c.src.Thread(ctx, id)
	if err != nil || !found {
		return cloudapp.ThreadFacts{}, false, err
	}
	ok, err := c.ChannelHasSwitch(ctx, t.ChannelID)
	return cloudapp.ThreadFacts{ChannelID: t.ChannelID, HasSwitch: ok && !t.Deleted}, true, err
}

// ChannelHasSwitch implements cloudapp.Structure.
func (c cloudStructure) ChannelHasSwitch(ctx context.Context, id ids.ID) (bool, error) {
	ch, found, err := c.src.Channel(ctx, id)
	return found && ch.Kind != authz.ChannelDM, err
}

// cloudRuns binds cloudapp.Runs to the run of runs, the session of agents and the owner role of
// identity.
type cloudRuns struct {
	runs       *runsapp.Service
	sessions   *agentsessions.Service
	principals authz.PrincipalSource
}

// CloudRun implements cloudapp.Runs.
func (c cloudRuns) CloudRun(ctx context.Context, id ids.ID) (cloudapp.RunFacts, bool, error) {
	run, found, err := c.runs.PlaceFacts(ctx, id)
	if err != nil || !found {
		return cloudapp.RunFacts{}, false, err
	}
	p, known, err := c.principals.Principal(ctx, run.TriggeredBy)
	if err != nil {
		return cloudapp.RunFacts{}, false, err
	}
	ref, err := c.sessions.SessionRef(ctx, run.ThreadID, run.AgentID, run.AgentSessionID)
	if err != nil {
		return cloudapp.RunFacts{}, false, err
	}
	return cloudapp.RunFacts{ThreadID: run.ThreadID, AgentID: run.AgentID, SessionRef: ref,
		OwnerTriggered: known && p.IsOwner && p.Status == authz.PrincipalActive}, true, nil
}
