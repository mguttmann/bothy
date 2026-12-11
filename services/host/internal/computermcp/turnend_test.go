// SPDX-License-Identifier: Apache-2.0

package computermcp

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/host/internal/platform/testkit"
)

// TestTurnEndClosesWithDone: when the turn ends (stdin closes) while a session is live, the
// server sends close, so the host ends the session with done and reports it for the audit
// (27 8.3, decisions.d/CU-speed-3.md), instead of a lost connection.
func TestTurnEndClosesWithDone(t *testing.T) {
	r := newRig(t)
	r.initialize()
	r.open()
	r.stop()
	if !r.host.gotClose() {
		t.Error("the end of stdin sent no close: the session ends connection_lost")
	}
}

// TestSignalClosesWithDone: a stop by a signal (the context of Serve ends) closes the session with
// done as well, within a bounded time.
func TestSignalClosesWithDone(t *testing.T) {
	host := newFakeHost(t)
	ctx, cancel := context.WithCancel(testkit.Context(t))
	runner := newFakeRunner(testkit.Context(t), t, host)
	r := &rig{t: t, ctx: ctx, host: host, runner: runner, pins: t.TempDir() + "/computer/pins.json", logBuf: &syncBuffer{}}
	r.start()
	r.initialize()
	r.open()
	cancel()
	select {
	case err := <-r.done:
		if err != nil {
			t.Fatalf("Serve: %v", err)
		}
	case <-time.After(testkit.Patience):
		t.Fatal("Serve did not end after the signal")
	}
	if !r.host.gotClose() {
		t.Error("the signal sent no close: the session ends connection_lost")
	}
}

// TestTurnEndWithoutSessionSendsNothing: an end without a live session (none opened, or done
// already) sends nothing more.
func TestTurnEndWithoutSessionSendsNothing(t *testing.T) {
	r := newRig(t)
	r.initialize()
	r.open()
	if res := r.call("done", map[string]any{}); res.IsError {
		t.Fatalf("done: %s", res.text())
	}
	r.host.mu.Lock()
	n := len(r.host.frames)
	r.host.mu.Unlock()
	r.stop()
	r.host.mu.Lock()
	defer r.host.mu.Unlock()
	if len(r.host.frames) != n {
		t.Errorf("%d frames after done", len(r.host.frames)-n)
	}
}

// TestTurnEndWaitOfTheSpec pins the bound that docs/spec/27-computer-use.md 7 and D-CU-speed-3-3
// name; it must stay below the CLI's SIGKILL 500 ms after its SIGINT.
func TestTurnEndWaitOfTheSpec(t *testing.T) {
	if turnEndWait != 400*time.Millisecond {
		t.Errorf("turnEndWait is %v, the spec says 400ms", turnEndWait)
	}
}
