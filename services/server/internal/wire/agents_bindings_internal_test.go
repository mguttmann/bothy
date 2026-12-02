// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	agentshttp "github.com/OWNER/bothy/services/server/internal/agents/adapters/httpapi"
	agentsbuiltin "github.com/OWNER/bothy/services/server/internal/agents/app/builtin"
	agentscommands "github.com/OWNER/bothy/services/server/internal/agents/app/commands"
	agentsconsumers "github.com/OWNER/bothy/services/server/internal/agents/app/consumers"
	agentspresence "github.com/OWNER/bothy/services/server/internal/agents/app/presence"
	agentsreports "github.com/OWNER/bothy/services/server/internal/agents/app/reports"
	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
)

// The collaborators of the agents parts in this test: none is ever called, because every check
// fails before the first use (a call would panic on the nil interface they embed).
type (
	bindUoW       struct{ txn.UnitOfWork }
	bindRecorder  struct{ auditing.Recorder }
	bindFolders   struct{ agentsreports.FolderStore }
	bindPresence  struct{ agentspresence.Store }
	bindPrincipal struct{ dir agentspresence.Principals }
	bindCursors   struct{ agentsconsumers.Store }
	bindWaits     struct{ agentsreports.RunWaits }
	bindPublisher struct{ eventlog.EphemeralPublisher }
	bindFeed      struct{ agents.ConsumerFeed }
	bindRelay     struct{ agents.InterviewRelay }
)

func (p bindPrincipal) Principal(ctx context.Context, id ids.ID) (identity.PrincipalView, error) {
	return p.dir.Principal(ctx, id)
}

func (p bindPrincipal) Principals(ctx context.Context, list []ids.ID) (map[ids.ID]identity.PrincipalView, error) {
	return p.dir.Principals(ctx, list)
}

// unboundAgents builds the agents parts that take late bindings, over collaborators that are
// never called, with nothing bound.
func unboundAgents(t *testing.T) *Agents {
	t.Helper()
	rp, err := agentsreports.New(agentsreports.Config{PersistInterval: time.Second},
		agentsreports.Deps{Store: bindFolders{}, UoW: bindUoW{}, Authorizer: nopAuthz{}})
	if err != nil {
		t.Fatal(err)
	}
	tr, err := agentspresence.New(agentspresence.Config{PresenceTimeout: 3 * time.Second, PersistInterval: time.Second,
		MismatchAlertAfter: time.Second, HeartbeatInterval: time.Second}, agentspresence.Deps{Store: bindPresence{},
		Principals: bindPrincipal{}, UoW: bindUoW{}, Authorizer: nopAuthz{}, Audit: bindRecorder{}, Reports: rp})
	if err != nil {
		t.Fatal(err)
	}
	cons, err := agentsconsumers.New(bindCursors{}, nopAuthz{}, 1)
	if err != nil {
		t.Fatal(err)
	}
	iv, err := agentsbuiltin.NewInterviewer(agentsbuiltin.InterviewConfig{Timeout: time.Second, MaxTurns: 1, AnswerMaxChars: 1, PayloadMax: 1},
		agentsbuiltin.InterviewDeps{Authorizer: nopAuthz{}, UoW: bindUoW{}, Audit: bindRecorder{}})
	if err != nil {
		t.Fatal(err)
	}
	return &Agents{Reports: rp, Presence: tr, Consumers: cons, Interviewer: iv}
}

// wantUnbound checks that err names every one of names.
func wantUnbound(t *testing.T, err error, names ...string) {
	t.Helper()
	if err == nil {
		t.Fatalf("no start error, want one naming %q", names)
	}
	for _, n := range names {
		if !strings.Contains(err.Error(), n) {
			t.Errorf("start error %q does not name %q", err, n)
		}
	}
}

// TestAgentsStart_MissingBindingFailsTheStart (V3-74): a port of the agents module that a later
// step binds and that is still missing fails the start in the part that checks it, instead of an
// internal_error of the first request: the chat step part in every role (the wait reasons of runs,
// the command register), the presence step of the roles api and all (the publisher, the consumer
// feed and the interview relay of the gateway) before the tracker starts. With every port bound,
// both checks pass.
func TestAgentsStart_MissingBindingFailsTheStart(t *testing.T) {
	t.Parallel()
	ctx := context.Background()
	ag := unboundAgents(t)
	s := &server{role: RoleAPI, agentsState: agentsState{agents: ag}, chatState: chatState{chat: &Chat{}}}
	// No runs and no command register: the chat step part binds chat but fails the start.
	wantUnbound(t, s.bindAgentReadiness(ctx), "run waits (runs)", "command register")
	ag.Reports.BindRunWaits(bindWaits{})
	ag.Commands, ag.CommandHandlers = &agentscommands.Service{}, &agentshttp.Commands{}
	if err := ag.CheckBound(false); err != nil {
		t.Fatalf("every role: %v", err)
	}
	// The gateway bound nothing: the presence step fails before it starts the tracker (whose store
	// would panic here).
	wantUnbound(t, s.startPresence(ctx), "presence publisher (gateway)", "consumer feed (gateway)", "interview relay (gateway)")
	ag.Presence.BindPublisher(bindPublisher{})
	ag.Consumers.BindFeed(bindFeed{})
	if err := ag.Interviewer.BindRelay(bindRelay{}, nil); err != nil {
		t.Fatal(err)
	}
	if err := ag.CheckBound(true); err != nil {
		t.Fatalf("serving roles: %v", err)
	}
	if err := (&Agents{}).CheckBound(false); err == nil {
		t.Fatal("an agents module that was never built passes the check")
	}
}
