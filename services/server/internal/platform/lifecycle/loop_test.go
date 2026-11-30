// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"context"
	"strings"
	"syscall"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/platform/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
)

// TestBackgroundLoopPanicFailsTheRunner: a background loop that panics after the start fails the
// runner (02 "Panics"): the process does not crash, the stop plan runs, Run returns ExitFailure
// and Err names the loop and the panic (srv-wire-9).
func TestBackgroundLoopPanicFailsTheRunner(t *testing.T) {
	t.Parallel()
	h := newHarness(t, time.Minute)
	boom := make(chan struct{})
	h.r.Add(&component{name: "loop", rec: h.rec, start: func(context.Context) error {
		h.r.Background("sweeper", lifecycle.PhaseHTTP, func(ctx context.Context) {
			select {
			case <-boom:
				panic("bucket map corrupted")
			case <-ctx.Done():
			}
		})
		return nil
	}})
	h.r.OnStop(step(h.rec, "pool", lifecycle.PhaseDatabase, time.Second))
	rc, readyCh := ready(h.rec)
	h.r.Add(rc)
	done := h.runAsync(context.Background())
	waitCh(t, readyCh)
	close(boom)
	if code := wait(t, done); code != lifecycle.ExitFailure {
		t.Fatalf("exit = %d, want 1", code)
	}
	equal(t, h.rec.got(), []string{"start loop", "start ready", "stop pool"})
	if err := h.r.Err(); err == nil || !strings.Contains(err.Error(), "sweeper: panic: bucket map corrupted") {
		t.Fatalf("Err() = %v, want the loop name and the panic", err)
	}
}

// TestBackgroundLoopUnexpectedEndFailsTheRunner: a loop that returns while its context still runs
// is lost; the runner fails with the loop's name.
func TestBackgroundLoopUnexpectedEndFailsTheRunner(t *testing.T) {
	t.Parallel()
	h := newHarness(t, time.Minute)
	end := make(chan struct{})
	h.r.Background("live_box", lifecycle.PhaseHTTP, func(context.Context) { <-end })
	rc, readyCh := ready(h.rec)
	h.r.Add(rc)
	done := h.runAsync(context.Background())
	waitCh(t, readyCh)
	close(end)
	if code := wait(t, done); code != lifecycle.ExitFailure {
		t.Fatalf("exit = %d, want 1", code)
	}
	if err := h.r.Err(); err == nil || !strings.Contains(err.Error(), "live_box: stopped unexpectedly") {
		t.Fatalf("Err() = %v, want the loop name", err)
	}
}

// TestBackgroundLoopStopsQuietly: the stop step ends the loop and waits for it; the orderly end is
// no failure, and a second Stop returns at once.
func TestBackgroundLoopStopsQuietly(t *testing.T) {
	t.Parallel()
	h := newHarness(t, time.Minute)
	ended := make(chan struct{})
	loop := h.r.Go("flush", func(ctx context.Context) {
		<-ctx.Done()
		close(ended)
	})
	h.r.OnStop(lifecycle.StopStep{Name: "flush", Phase: lifecycle.PhaseDatabase, Run: loop.Stop})
	rc, readyCh := ready(h.rec)
	h.r.Add(rc)
	done := h.runAsync(context.Background())
	waitCh(t, readyCh)
	h.sigs <- syscall.SIGTERM
	if code := wait(t, done); code != lifecycle.ExitOK {
		t.Fatalf("exit = %d, want 0; Err = %v", code, h.r.Err())
	}
	waitCh(t, ended)
	ctx, cancel := context.WithTimeout(context.Background(), testkit.Patience)
	defer cancel()
	if err := loop.Stop(ctx); err != nil {
		t.Fatalf("second Stop = %v", err)
	}
}
