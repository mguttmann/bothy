// SPDX-License-Identifier: Apache-2.0

package ws

import (
	"context"
	"encoding/json"
	"net/netip"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/sync"
)

// The collaborators of the gateway these transport tests never use; they answer success.

type noCredentialLimit struct{}

func (noCredentialLimit) ReserveCredentials(netip.Addr) (bool, int, func(bool)) {
	return true, 0, func(bool) {}
}

type noAgentLimit struct{}

func (noAgentLimit) AllowAgent(actor.Actor) (bool, int, error) { return true, 0, nil }

type noRuns struct{}

func (noRuns) Patch(context.Context, runs.PatchRun) (runs.PatchResult, error) {
	return runs.PatchResult{}, nil
}

type noPresence struct{}

func (noPresence) Heartbeat(context.Context, json.RawMessage) (agents.PresenceStatus, error) {
	return agents.PresenceStatus{}, nil
}

func (noPresence) Statuses(context.Context, []ids.ID) ([]agents.PresenceStatus, error) {
	return nil, nil
}

func (noPresence) ProjectFolders(context.Context, actor.Actor, ids.ID) (agents.ProjectFolders, error) {
	return agents.ProjectFolders{}, nil
}

// noCursors is agents.Consumers that takes every consumer over at the head.
type noCursors struct{}

func (noCursors) Take(_ context.Context, consumer string, _ ids.ID, head int64) (agents.ConsumerState, error) {
	return agents.ConsumerState{Consumer: consumer, AckedSeq: head, Created: true}, nil
}

func (noCursors) AcceptAck(context.Context, string, int64, int64) error { return nil }

func (noCursors) Save(context.Context, agents.ConsumerKey, ids.ID, int64) error { return nil }

func (noCursors) Restart(context.Context, agents.ConsumerKey, ids.ID, int64) error { return nil }

type zeroPosition struct{}

func (zeroPosition) Position() int64 { return 0 }

type passHook struct{}

func (passHook) Prepare(_ context.Context, _ ids.ID, ev sync.Envelope) (sync.Envelope, bool, error) {
	return ev, true, nil
}

// testEngine returns a consumer engine over the fakes above.
func testEngine(t *testing.T) *app.ConsumerEngine {
	t.Helper()
	e, err := app.NewConsumerEngine(app.ConsumerConfig{MaxInflight: 10, AckTimeout: time.Hour, PersistInterval: time.Hour,
		IdleWindow: time.Minute, PageSize: 4, CursorEvery: 100, RetryBase: time.Millisecond, RetryCap: 10 * time.Millisecond},
		app.ConsumerDeps{Consumers: noCursors{}, CatchUp: catchUp{}, Position: zeroPosition{}, Hook: passHook{}, Epoch: epochSource{}})
	if err != nil {
		t.Fatal(err)
	}
	return e
}
