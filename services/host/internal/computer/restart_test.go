// SPDX-License-Identifier: Apache-2.0

package computer

import (
	"bytes"
	"context"
	"errors"
	"log/slog"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/host/internal/clock/clocktest"
	"github.com/OWNER/bothy/services/host/internal/platform/testkit"
)

// restartRig drives a Restarter with a fake clock; the helper connects only when told.
type restartRig struct {
	t         *testing.T
	clk       *clocktest.Fake
	r         *Restarter
	starts    atomic.Int32
	connected atomic.Bool
	fail      atomic.Bool
	mu        sync.Mutex
	logs      bytes.Buffer
}

func newRestartRig(t *testing.T) *restartRig {
	t.Helper()
	g := &restartRig{t: t, clk: clocktest.New(time.Date(2026, 12, 11, 13, 0, 0, 0, time.UTC))}
	g.r = NewRestarter(RestartOptions{
		Start: func(context.Context) error {
			g.starts.Add(1)
			if g.fail.Load() {
				return errors.New("task refused")
			}
			return nil
		},
		Connected: g.connected.Load,
		Clock:     g.clk,
		Delays:    []time.Duration{time.Second, 2 * time.Second, 3 * time.Second},
		Window:    time.Hour,
		Log:       slog.New(slog.NewTextHandler(lockedWriter{g}, nil)),
	})
	return g
}

type lockedWriter struct{ g *restartRig }

func (w lockedWriter) Write(p []byte) (int, error) {
	w.g.mu.Lock()
	defer w.g.mu.Unlock()
	return w.g.logs.Write(p)
}

func (g *restartRig) log() string {
	g.mu.Lock()
	defer g.mu.Unlock()
	return g.logs.String()
}

// waitTimer waits until the restarter waits on a timer.
func (g *restartRig) waitTimer() {
	g.t.Helper()
	deadline := testkit.Deadline()
	for g.clk.Pending() == 0 {
		if time.Now().After(deadline) {
			g.t.Fatal("the restarter does not wait")
		}
		time.Sleep(time.Millisecond)
	}
}

// waitIdle waits until the attempts ended.
func (g *restartRig) waitIdle() {
	g.t.Helper()
	deadline := testkit.Deadline()
	for {
		g.r.mu.Lock()
		running := g.r.running
		g.r.mu.Unlock()
		if !running {
			return
		}
		if time.Now().After(deadline) {
			g.t.Fatal("the restarter does not end")
		}
		time.Sleep(time.Millisecond)
	}
}

// waitStarts waits until n starts ran.
func (g *restartRig) waitStarts(n int32) {
	g.t.Helper()
	deadline := testkit.Deadline()
	for g.starts.Load() < n {
		if time.Now().After(deadline) {
			g.t.Fatalf("starts = %d, want %d", g.starts.Load(), n)
		}
		time.Sleep(time.Millisecond)
	}
}

func TestRestarterStartsTheHelperAfterItIsGone(t *testing.T) {
	g := newRestartRig(t)
	g.r.Gone(context.Background())
	g.waitTimer()
	g.clk.Advance(time.Second)
	g.waitStarts(1)
	g.connected.Store(true) // the started helper connects
	g.waitTimer()
	g.clk.Advance(2 * time.Second)
	g.waitIdle()
	if got := g.starts.Load(); got != 1 {
		t.Errorf("starts = %d, want 1", got)
	}
	if l := g.log(); !strings.Contains(l, "msg="+LogHelperRestart) || !strings.Contains(l, "attempt=1") || !strings.Contains(l, "result=ok") {
		t.Errorf("log = %q", l)
	}
}

func TestRestarterStartsNothingWhenTheHelperCameBack(t *testing.T) {
	g := newRestartRig(t)
	g.r.Gone(context.Background())
	g.waitTimer()
	g.connected.Store(true) // the login or the person started it meanwhile
	g.clk.Advance(time.Second)
	g.waitIdle()
	if got := g.starts.Load(); got != 0 {
		t.Errorf("starts = %d, want 0", got)
	}
}

func TestRestarterCapsAHelperThatKeepsCrashing(t *testing.T) {
	g := newRestartRig(t)
	g.fail.Store(true)
	g.r.Gone(context.Background())
	for i, d := range []time.Duration{time.Second, 2 * time.Second, 3 * time.Second} {
		g.waitTimer()
		g.clk.Advance(d)
		g.waitStarts(int32(i + 1))
	}
	g.waitIdle()
	l := g.log()
	if !strings.Contains(l, "msg="+LogHelperRestartCapped) || !strings.Contains(l, "result=failed") {
		t.Errorf("log = %q", l)
	}
	// Within the window a new loss starts nothing.
	g.r.Gone(context.Background())
	g.waitIdle()
	if got := g.starts.Load(); got != 3 {
		t.Errorf("starts = %d, want 3", got)
	}
	// After the window the attempts start again.
	g.clk.Advance(time.Hour)
	g.r.Gone(context.Background())
	g.waitTimer()
	g.clk.Advance(time.Second)
	g.waitStarts(4)
}

func TestRestarterRunsOneLoopAndEndsWithItsContext(t *testing.T) {
	g := newRestartRig(t)
	ctx, cancel := context.WithCancel(context.Background())
	g.r.Gone(ctx)
	g.r.Gone(ctx)
	g.waitTimer()
	if p := g.clk.Pending(); p != 1 {
		t.Errorf("pending timers = %d, want 1", p)
	}
	cancel()
	g.waitIdle()
	if got := g.starts.Load(); got != 0 {
		t.Errorf("starts = %d, want 0", got)
	}
}

// The waits, the cap and the window are the ones docs/spec/27-computer-use.md 9.2 names.
func TestRestartBoundsOfTheSpec(t *testing.T) {
	want := []time.Duration{5 * time.Second, 30 * time.Second, 2 * time.Minute, 5 * time.Minute, 10 * time.Minute}
	if len(RestartDelays) != len(want) {
		t.Fatalf("RestartDelays = %v", RestartDelays)
	}
	for i := range want {
		if RestartDelays[i] != want[i] {
			t.Errorf("RestartDelays = %v, want %v", RestartDelays, want)
		}
	}
	if RestartWindow != time.Hour {
		t.Errorf("RestartWindow = %v", RestartWindow)
	}
}
