// SPDX-License-Identifier: Apache-2.0

package wsrelay

import (
	"context"
	"encoding/json"
	"log/slog"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/otel/attr"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/internal/terminal/app"
	"github.com/OWNER/bothy/services/server/internal/terminal/domain"
	"github.com/OWNER/bothy/services/server/test/terminal/fakehost"
)

// The callbacks of the relay into the use cases: a failed call is logged with the session and the
// callback and counted, a failed state callback is retried and, when it never reaches the row, the
// slot is made to match the row (srv-terminal-4); the observer of the log tail hands its units of
// work to the worker of the relay (srv-terminal-6).

// count returns how often the callback name was recorded.
func (f *fakeRelayUC) count(name string) int {
	f.mu.Lock()
	defer f.mu.Unlock()
	n := 0
	for _, c := range f.calls {
		if c == name {
			n++
		}
	}
	return n
}

// pairedRelay returns a relay on a fake clock with a started, detached session whose two sides
// paired over real connections, the codes their clients receive and the log of the relay. The
// first RelayActivate of the pairing fails fails times.
func pairedRelay(t *testing.T, fails int) (*Relay, *fakeRelayUC, *fakehost.ClockTimers, ids.ID, chan int, chan int, *lockedBuffer) {
	t.Helper()
	clk := clock.NewFake(time.Date(2026, 11, 30, 9, 0, 0, 0, time.UTC))
	timers := fakehost.NewClockTimers(clk)
	uc := &fakeRelayUC{stateFails: fails}
	logs := &lockedBuffer{}
	r, err := NewRelay(RelayConfig{BufferMaxBytes: 1 << 16, OpenTimeout: time.Minute}, uc, nil, timers, clk,
		slog.New(slog.NewJSONHandler(logs, nil)))
	if err != nil {
		t.Fatal(err)
	}
	session, host, device := ids.New(), ids.New(), ids.New()
	t0 := clk.Now()
	r.Expect(app.Expectation{SessionID: session, HostID: host, DeviceID: device, Deadline: t0.Add(time.Hour), Started: true,
		Times: domain.SessionTimes{State: domain.SessionDetached, OpenedAt: t0, StartedAt: t0, DetachedAt: t0}})
	srv := relayServer(t, r, session, host, device)
	ctx := testkit.Context(t)
	_, devCode := dial(t, ctx, srv, "/dev")
	_, hostCode := dial(t, ctx, srv, "/host")
	waitFor(t, "the first activation", func() bool { return uc.count("activate") == 1 })
	return r, uc, timers, session, devCode, hostCode, logs
}

// TestRelay_ActivateRetriedAfterAStoreError (srv-terminal-4): a RelayActivate that fails with a
// store error is logged with the session and the callback, counted, and tried again after
// stateRetryBase; the pairing goes on.
func TestRelay_ActivateRetriedAfterAStoreError(t *testing.T) {
	t.Parallel()
	r, uc, timers, session, devCode, _, logs := pairedRelay(t, 1)
	waitFor(t, "the failure", func() bool { return uc.count("failed:activate") == 1 })
	timers.Advance(stateRetryBase - time.Millisecond)
	if n := uc.count("activate"); n != 1 {
		t.Fatalf("retried before stateRetryBase: %d calls", n)
	}
	timers.Advance(time.Millisecond)
	if n, f := uc.count("activate"), uc.count("failed:activate"); n != 2 || f != 1 {
		t.Fatalf("activate %d times with %d failures, want 2 and 1", n, f)
	}
	r.mu.Lock()
	paired := r.slots[session] != nil && r.slots[session].paired
	r.mu.Unlock()
	if !paired {
		t.Fatal("the pairing ended after a retried activation")
	}
	select {
	case c := <-devCode:
		t.Fatalf("the device closed with %d", c)
	default:
	}
	recs := logs.records(msgRelayFailed)
	var rec map[string]any
	if len(recs) > 0 {
		rec = recs[len(recs)-1]
	}
	if rec == nil || rec[logSessionID] != session.String() || rec[attr.TerminalCallback] != cbActivate || rec["error.type"] != errorRelay {
		t.Fatalf("log record %v, want the session, the callback activate and error.type relay", rec)
	}
}

// TestRelay_ActivateFailsForGoodClosesTheSides (srv-terminal-4): when every attempt of
// RelayActivate fails, the row stays detached, so terminal.sweep would end the session in use after
// terminal.detach_grace; the relay closes the sides instead (the device with 4102, the host with
// 1000, both come back through a new grant) and its slot is detached like the row, so the sweep
// and the relay's detach limit end only a session nobody uses.
func TestRelay_ActivateFailsForGoodClosesTheSides(t *testing.T) {
	t.Parallel()
	r, uc, timers, session, devCode, hostCode, _ := pairedRelay(t, 1+stateRetries)
	for n := range stateRetries {
		waitFor(t, "the failed attempt", func() bool { return uc.count("failed:activate") == n+1 })
		timers.Advance(stateRetryBase << n)
	}
	if n, f := uc.count("activate"), uc.count("failed:activate"); n != 1+stateRetries || f != 1+stateRetries {
		t.Fatalf("activate %d times with %d failures, want %d", n, f, 1+stateRetries)
	}
	for name, want := range map[string]struct {
		ch   chan int
		code int
	}{"device": {devCode, int(domain.StreamHostUnavailable)}, "host": {hostCode, int(domain.StreamNormal)}} {
		if c := testkit.Receive(t, name+" closed", want.ch); c != want.code {
			t.Errorf("%s closed with %d, want %d", name, c, want.code)
		}
	}
	r.mu.Lock()
	s := r.slots[session]
	state, paired := s.times.State, s.paired
	r.mu.Unlock()
	if paired || state != domain.SessionDetached {
		t.Fatalf("slot paired %v in %s, want unpaired and detached like the row", paired, state)
	}
}

// TestRelay_ObserverNeverWaitsOnTheStore (srv-terminal-6): with cluster.mode multi the observer of
// the log tail learns of a start or a detach of another node and causes a RelayDetach or a
// RelayActivate; ObserveLogEvent returns while that unit of work still waits on the store (the
// worker of the relay runs it), and the unit runs afterwards in order.
func TestRelay_ObserverNeverWaitsOnTheStore(t *testing.T) {
	t.Parallel()
	for _, tc := range []struct {
		name, state, call string
		started, paired   bool
	}{
		// Started elsewhere after a pairing here ended: the session detaches (markStarted).
		{name: "detach", state: domain.SessionActive, call: "detach"},
		// Detached by another node while it pairs here: the session is active again.
		{name: "activate", state: domain.SessionDetached, call: "activate", started: true, paired: true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()
			hold := make(chan struct{})
			uc := &fakeRelayUC{stateHold: hold}
			r, _, _ := clusterRelay(t, uc)
			session, host := ids.New(), ids.New()
			r.Expect(app.Expectation{SessionID: session, HostID: host, DeviceID: ids.New(), Deadline: time.Now().Add(time.Hour), Started: tc.started})
			r.mu.Lock()
			r.slots[session].pairedOnce, r.slots[session].paired = true, tc.paired
			r.mu.Unlock()
			payload, err := json.Marshal(sessionEnd{HostID: host.String(), State: tc.state})
			if err != nil {
				t.Fatal(err)
			}
			done := make(chan struct{})
			go func() {
				r.ObserveLogEvent(context.Background(), eventSessionChg, session, payload)
				close(done)
			}()
			testkit.Receive(t, "the observer to return while the store waits", done)
			if n := uc.count(tc.call); n != 0 {
				t.Fatalf("%s ran before the store answered: %d", tc.call, n)
			}
			close(hold)
			waitFor(t, "the handed-off "+tc.call, func() bool { return uc.count(tc.call) == 1 })
			r.waitDrained()
		})
	}
}
