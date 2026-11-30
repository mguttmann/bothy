// SPDX-License-Identifier: Apache-2.0

package wsrelay

import (
	"log/slog"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/internal/terminal/app"
	"github.com/OWNER/bothy/services/server/internal/terminal/domain"
	"github.com/OWNER/bothy/services/server/test/terminal/fakehost"
)

// The keepalive of the relay (srv-terminal-8): the interval on the fake timers, the pong wait on
// the real clock (a network wait, kept short here).
const (
	pingEvery = 10 * time.Second
	pongWait  = 200 * time.Millisecond
	// armedWithPing are the timers of a lone device side of a started session with its keepalive
	// waiting: the slot deadline, the lone timer and the ping interval.
	armedWithPing = 3
)

// keepaliveRelay returns a relay with the keepalive on a fake clock, a started active session of
// one device and its log.
func keepaliveRelay(t *testing.T) (*Relay, *fakeRelayUC, *fakehost.ClockTimers, ids.ID, ids.ID, *lockedBuffer) {
	t.Helper()
	clk := clock.NewFake(time.Date(2026, 11, 30, 9, 0, 0, 0, time.UTC))
	timers := fakehost.NewClockTimers(clk)
	uc := &fakeRelayUC{}
	logs := &lockedBuffer{}
	r, err := NewRelay(RelayConfig{BufferMaxBytes: 1 << 16, OpenTimeout: time.Hour, PingInterval: pingEvery, PongTimeout: pongWait},
		uc, nil, timers, clk, slog.New(slog.NewJSONHandler(logs, nil)))
	if err != nil {
		t.Fatal(err)
	}
	session, device := ids.New(), ids.New()
	t0 := clk.Now()
	r.Expect(app.Expectation{SessionID: session, HostID: ids.New(), DeviceID: device, Deadline: t0.Add(time.Hour), Started: true,
		Times: domain.SessionTimes{State: domain.SessionActive, OpenedAt: t0, StartedAt: t0}})
	return r, uc, timers, session, device, logs
}

// devicePresent reports whether the session has a device side on r.
func devicePresent(r *Relay, session ids.ID) bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	s := r.slots[session]
	return s != nil && s.dev != nil
}

// TestRelay_PongMissingEndsTheSide (srv-terminal-8): a device that vanished without a close (its
// connection reads nothing, so it answers no ping) ends terminal.relay_pong_timeout after the ping
// of terminal.relay_ping_interval like a device that closed: the side leaves the slot and the
// started session detaches; one record names the session and the side.
func TestRelay_PongMissingEndsTheSide(t *testing.T) {
	t.Parallel()
	r, uc, timers, session, device, logs := keepaliveRelay(t)
	srv := relayServer(t, r, session, ids.New(), device)
	// A client that never reads: its library answers no ping.
	dead, _, err := fakehost.Dial(testkit.Context(t), "ws"+strings.TrimPrefix(srv.URL, "http")+"/dev")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = dead.CloseNow() })
	waitFor(t, "the device side", func() bool { return devicePresent(r, session) })
	waitFor(t, "the ping interval", func() bool { return timers.Pending() == armedWithPing })
	timers.Advance(pingEvery)
	waitFor(t, "the end of the silent device", func() bool { return !devicePresent(r, session) })
	waitFor(t, "the detach", func() bool { return uc.count("detach") == 1 })
	recs := logs.records(msgPongMissing)
	if len(recs) != 1 || recs[0][logSessionID] != session.String() || recs[0]["bothy.terminal.side"] != string(domain.SideClient) {
		t.Fatalf("records %v, want one with the session and side client", recs)
	}
}

// TestRelay_PongKeepsALivePeer (srv-terminal-8): a device whose library reads answers the pings,
// so it stays over several intervals.
func TestRelay_PongKeepsALivePeer(t *testing.T) {
	t.Parallel()
	r, uc, timers, session, device, logs := keepaliveRelay(t)
	srv := relayServer(t, r, session, ids.New(), device)
	dial(t, testkit.Context(t), srv, "/dev")
	waitFor(t, "the device side", func() bool { return devicePresent(r, session) })
	for range 3 {
		waitFor(t, "the ping interval", func() bool { return timers.Pending() == armedWithPing })
		timers.Advance(pingEvery)
		time.Sleep(2 * pongWait) // longer than the pong wait of the real clock
	}
	if !devicePresent(r, session) || uc.count("detach") != 0 || len(logs.records(msgPongMissing)) != 0 {
		t.Fatalf("a live device was dropped: present %v, calls %s", devicePresent(r, session), uc.all())
	}
}
