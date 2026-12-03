// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"errors"
	"slices"
	gosync "sync"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// fakeHintAcks records the acknowledgements of notification.ack and answers err.
type fakeHintAcks struct {
	mu  gosync.Mutex
	got [][2]ids.ID
	err error
}

// Acknowledge implements app.HintAcknowledger.
func (f *fakeHintAcks) Acknowledge(_ context.Context, user, nid ids.ID) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.err != nil {
		return f.err
	}
	f.got = append(f.got, [2]ids.ID{user, nid})
	return nil
}

func (f *fakeHintAcks) recorded() [][2]ids.ID {
	f.mu.Lock()
	defer f.mu.Unlock()
	return slices.Clone(f.got)
}

// publishHint publishes notification.created of a hint without a thread to person on the hub of e.
func publishHint(t *testing.T, e *fenv, person ids.ID, ack bool) ids.ID {
	t.Helper()
	nid := ids.New()
	payload := map[string]any{"nid": nid, "kind": "mention", "quiet": false, "count": 1}
	if ack {
		payload["ack_requested"] = true
	}
	err := e.hub.PublishEphemeral(context.Background(), eventlog.EphemeralEvent{
		Type: "notification.created", SchemaVersion: 1, Audience: person,
		Resource: eventlog.ResourceRef{Kind: "user", ID: person}, Payload: payload,
	})
	if err != nil {
		t.Fatal(err)
	}
	return nid
}

// TestNotificationAck (13 4.7): a hint with ack_requested that the connection was offered is
// recorded once for its person; a second acknowledgement, a nid the connection never got, a hint
// without ack_requested and Alex's nid acknowledged by Sam record nothing; every op is authorized
// with gateway.connect and keeps the connection.
func TestNotificationAck(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	alex, sam := e.newPerson(), e.newPerson()
	alexC, samC := e.join(alex), e.join(sam)
	nid := publishHint(t, e, alex.ID, true)
	if len(hintsOf(t, alexC)) != 1 || hintsOf(t, alexC)[0]["ack_requested"] != true {
		t.Fatalf("Alex got %v", hintsOf(t, alexC))
	}
	plain := publishHint(t, e, alex.ID, false)
	for _, c := range []struct {
		cl  *client
		nid ids.ID
	}{{samC, nid}, {alexC, ids.New()}, {alexC, plain}, {alexC, nid}, {alexC, nid}} {
		e.send(c.cl.c, "notification.ack", map[string]any{"nid": c.nid})
	}
	if got := e.acks.recorded(); !slices.Equal(got, [][2]ids.ID{{alex.ID, nid}}) {
		t.Fatalf("acknowledgements %v, want Alex's one", got)
	}
	for _, cl := range []*client{alexC, samC} {
		wantOpen(t, cl.fc)
		if f := cl.errorFrames(); len(f) != 0 {
			t.Errorf("error frames %+v", f)
		}
	}
}

// TestNotificationAck_FailedWrite: a failed record answers error with its public code, keeps the
// connection, and the hint is not acknowledged a second time.
func TestNotificationAck_FailedWrite(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	alex := e.newPerson()
	cl := e.join(alex)
	nid := publishHint(t, e, alex.ID, true)
	e.acks.err = errs.New(errs.CodeUnavailable, "database down")
	e.send(cl.c, "notification.ack", map[string]any{"nid": nid})
	wantOpen(t, cl.fc)
	if f := cl.errorFrames(); len(f) != 1 || f[0].Op != "notification.ack" || f[0].Code != string(errs.CodeUnavailable) {
		t.Fatalf("error frames %+v", f)
	}
	e.acks.err = errors.New("boom")
	e.send(cl.c, "notification.ack", map[string]any{"nid": nid})
	if f := cl.errorFrames(); len(f) != 1 || len(e.acks.recorded()) != 0 {
		t.Fatalf("a taken nid was acknowledged again: frames %+v", f)
	}
}

// TestNotificationAck_RemembersABoundedSet: a connection that never acknowledges keeps only the
// newest hints; the oldest can no longer be acknowledged, the newest can.
func TestNotificationAck_RemembersABoundedSet(t *testing.T) {
	t.Parallel()
	e := newFocusEnv(t)
	alex := e.newPerson()
	cl := e.join(alex)
	var nids []ids.ID
	for range 65 {
		nids = append(nids, publishHint(t, e, alex.ID, true))
	}
	e.send(cl.c, "notification.ack", map[string]any{"nid": nids[0]})
	e.send(cl.c, "notification.ack", map[string]any{"nid": nids[64]})
	if got := e.acks.recorded(); !slices.Equal(got, [][2]ids.ID{{alex.ID, nids[64]}}) {
		t.Fatalf("acknowledgements %v, want only the newest", got)
	}
}

// TestNotificationAck_AcrossNodes (13 4.7, 6.3): a worker publishes a hint with ack_requested;
// the signal carries the flag, the api node that holds Alex's connection delivers it with
// ack_requested, and Alex's acknowledgement on that node is recorded.
func TestNotificationAck_AcrossNodes(t *testing.T) {
	t.Parallel()
	n := newTwoNodes(t)
	worker := newCluster(t, n.bus, n.w)
	if err := worker.Bind(nil, nil, nil); err != nil {
		t.Fatal(err)
	}
	alex := n.a.newPerson()
	alexB := n.b.join(alex)
	nid := ids.New()
	err := worker.Publisher(nil).PublishEphemeral(context.Background(), eventlog.EphemeralEvent{
		Type: "notification.created", SchemaVersion: 1, Audience: alex.ID,
		Resource: eventlog.ResourceRef{Kind: "user", ID: alex.ID},
		Payload:  map[string]any{"nid": nid, "kind": "dm", "quiet": false, "count": 1, "ack_requested": true},
	})
	if err != nil {
		t.Fatal(err)
	}
	hints := hintsOf(t, alexB)
	if len(hints) != 1 || hints[0]["ack_requested"] != true {
		t.Fatalf("hints on node B %v", hints)
	}
	n.b.send(alexB.c, "notification.ack", map[string]any{"nid": nid})
	if got := n.b.acks.recorded(); !slices.Equal(got, [][2]ids.ID{{alex.ID, nid}}) {
		t.Fatalf("acknowledgements on node B %v", got)
	}
}

// Compile-time check: the fake is the port.
var _ app.HintAcknowledger = (*fakeHintAcks)(nil)
