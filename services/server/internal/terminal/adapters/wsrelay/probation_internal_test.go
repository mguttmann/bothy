// SPDX-License-Identifier: Apache-2.0

package wsrelay

import (
	"context"
	gosync "sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/terminal/app"
	"github.com/OWNER/bothy/services/server/internal/terminal/domain"
	"github.com/OWNER/bothy/services/server/test/terminal/fakehost"
)

// fakeClusterUC answers SessionOpenValid with true and counts its calls.
type fakeClusterUC struct {
	mu     gosync.Mutex
	checks int
}

func (*fakeClusterUC) HandleSignal(context.Context, domain.Signal)     {}
func (*fakeClusterUC) SendSignal(context.Context, domain.Signal) error { return nil }
func (*fakeClusterUC) HostCloseCodes(context.Context, []ids.ID) (map[ids.ID]domain.CloseCode, error) {
	return nil, nil
}
func (f *fakeClusterUC) SessionOpenValid(context.Context, ids.ID, ids.ID) (bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.checks++
	return true, nil
}
func (*fakeClusterUC) ResolveDuplicate(context.Context, ids.ID) error { return nil }
func (*fakeClusterUC) ConnectionLost(context.Context, ids.ID) error   { return nil }
func (*fakeClusterUC) StaleReplaced(context.Context, ids.ID) error    { return nil }

// TestHub_ProbationOnTheFakeClock (M2-47 Design note 7 d, srv-terminal-11): a session.open for a
// new control connection in its probation waits until twice terminal.host_duplicate_probe_timeout
// after its first announcement, measured and scheduled on the injected clock and timers: one tick
// before the end nothing is sent, at the end the database is asked again and the frame is queued.
func TestHub_ProbationOnTheFakeClock(t *testing.T) {
	t.Parallel()
	const probe = 3 * time.Second
	clk := clock.NewFake(time.Date(2026, 11, 30, 9, 0, 0, 0, time.UTC))
	timers := fakehost.NewClockTimers(clk)
	relay, err := NewRelay(RelayConfig{BufferMaxBytes: 1 << 16, OpenTimeout: time.Minute}, &fakeRelayUC{}, nil, timers, clk, nil)
	if err != nil {
		t.Fatal(err)
	}
	uc := &fakeClusterUC{}
	links := NewLinks(nil, nil)
	h, err := NewHub(ClusterConfig{Multi: true, HeartbeatInterval: time.Second, HeartbeatMissLimit: 1, DuplicateProbeTimeout: probe}, // nosemgrep: bothy-go-test-gateway-window -- a test of the probation deadline on the injected fake clock, which only the test moves
		uc, links, relay, clk, timers, nil)
	if err != nil {
		t.Fatal(err)
	}
	host := ids.New()
	k := newLink(nil, 4, time.Second)
	k.login.HostID = host
	links.put(k)
	k.announced(clk.Now())
	clk.Advance(probe) // half the probation passed before session.open
	if !h.holdOpen(k, host, app.SessionOpen{SessionID: ids.New()}) {
		t.Fatal("session.open was not held back during the probation")
	}
	timers.Advance(probe - time.Millisecond)
	if len(k.queue) != 0 || uc.checks != 0 {
		t.Fatalf("sent one tick before the end of the probation: %d frames, %d checks", len(k.queue), uc.checks)
	}
	timers.Advance(time.Millisecond)
	if len(k.queue) != 1 || uc.checks != 1 {
		t.Fatalf("at the end of the probation: %d frames, %d checks, want 1 and 1", len(k.queue), uc.checks)
	}
	clk.Advance(probe)
	if h.holdOpen(k, host, app.SessionOpen{SessionID: ids.New()}) {
		t.Fatal("session.open held back after the probation")
	}
}
