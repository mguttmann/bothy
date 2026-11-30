// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"encoding/json"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/internal/sync"
)

// channelEvent is a durable message.created of seq in the channel of th.
func channelEvent(th chat.ThreadInfo, seq int64) sync.Event {
	return sync.Event{Seq: seq, ID: ids.New(), Type: "message.created", SchemaVersion: 1, OccurredAt: t0, SpaceID: th.SpaceID,
		ChannelID: th.ChannelID, ThreadID: th.ID, ReceiveAction: "channel.read", Payload: json.RawMessage(`{}`), PermissionVersion: 1}
}

// pagesOf returns the page reads of l so far.
func pagesOf(l *consumerLog) int {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.pages
}

// TestDispatch_WakesOnlyCandidateConsumers: the hub wakes the runner of an agent consumer only
// for an event whose candidates hold the agent (AUD-Q12, performance-9): an event of a channel the
// agent cannot read reads no page, an event of its channel does, and a channel.created makes the
// new channel a candidate of the agent.
func TestDispatch_WakesOnlyCandidateConsumers(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	agent := e.newAgent()
	mine, other := e.w.thread(e.support), e.w.thread(e.support)
	e.w.grant(agent.ID, mine.ChannelID, levelRead)
	clog := &consumerLog{hidden: map[int64]bool{}}
	cursors := newCursorStore()
	cursors.acked[agents.ConsumerKey{AgentID: agent.ID, Consumer: "default"}] = 0
	eng, err := app.NewConsumerEngine(app.ConsumerConfig{MaxInflight: 10, AckTimeout: time.Hour, PersistInterval: time.Hour,
		IdleWindow: time.Minute, PageSize: 4, CursorEvery: 100, RetryBase: time.Millisecond, RetryCap: 10 * time.Millisecond},
		app.ConsumerDeps{Consumers: cursors, CatchUp: clog, Position: e.hub, Hook: dropHook{}, Epoch: staticEpoch{}, Clock: e.clk})
	if err != nil {
		t.Fatal(err)
	}
	e.hub.BindConsumers(eng)
	qc := newQConn(64)
	c, sess := app.NewTestConnection(qc, agent)
	sess.Consumer = "default"
	e.hub.Register(context.Background(), c, sess)
	t.Cleanup(func() { e.hub.Detach(c) })
	if err := e.hub.Attach(context.Background(), c, 0, 0); err != nil {
		t.Fatal(err)
	}
	testkit.Until(t, "catchup.complete", func() bool { return queuedOp(qc, "catchup.complete") })
	before := pagesOf(clog)

	clog.add(1)
	e.hub.Dispatch(context.Background(), channelEvent(other, 1))
	time.Sleep(50 * time.Millisecond)
	if got := pagesOf(clog); got != before {
		t.Fatalf("an event of a channel the agent cannot read woke its runner: %d page reads, want %d", got, before)
	}

	clog.add(2)
	e.hub.Dispatch(context.Background(), channelEvent(mine, 2))
	testkit.Until(t, "the page of the agent's channel", func() bool { return pagesOf(clog) > before })

	// A new channel the agent may read without a rights change becomes a candidate through
	// channel.created.
	created := e.w.thread(e.support)
	clog.add(3)
	ev := channelEvent(created, 3)
	ev.Type = "channel.created"
	e.hub.Dispatch(context.Background(), ev)
	testkit.Until(t, "the page of channel.created", func() bool { return pagesOf(clog) > before+1 })
	after := pagesOf(clog)
	clog.add(4)
	e.hub.Dispatch(context.Background(), channelEvent(created, 4))
	testkit.Until(t, "the page of the new channel", func() bool { return pagesOf(clog) > after })
}
