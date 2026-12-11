// SPDX-License-Identifier: Apache-2.0

package computer

import (
	"context"
	"log/slog"
	"sync"
	"time"

	"github.com/OWNER/bothy/services/host/internal/clock"
)

// Log codes of the restart of the helper (docs/spec/27-computer-use.md 9.3, FIX-CU-HELPER-CRASH).
const (
	// LogHelperRestart is one start of the helper after its connection broke, with the attempt
	// number of the window and the result (ok or failed).
	LogHelperRestart = "computer_helper_restart"
	// LogHelperRestartCapped: the window's attempts are used up; the helper starts again at the
	// next login or at a start of the person.
	LogHelperRestartCapped = "computer_helper_restart_capped"
	attrAttempt            = "attempt"
	attrResult             = "result"
)

// WindowsHelperStartTask is the scheduled task of the MSI that starts the helper in the session of
// the person at the console (infra/host/windows/helper-start-task.ps1); the host service's account
// may run it and nothing else.
const WindowsHelperStartTask = `\bothy-host\computer-helper-start`

// RestartDelays are the waits before the attempts of one window: an attempt runs only while no
// helper connected in the meantime, and their number is the cap of the window.
var RestartDelays = []time.Duration{5 * time.Second, 30 * time.Second, 2 * time.Minute, 5 * time.Minute, 10 * time.Minute}

// RestartWindow is the time over which the attempts count; a helper that keeps crashing is
// started at most len(RestartDelays) times in it.
const RestartWindow = time.Hour

// RestartOptions configures NewRestarter.
type RestartOptions struct {
	// Start starts the helper in the session of the person at the console (Windows: the
	// scheduled task of the MSI that runs start-computer-helper.ps1 as the system account).
	Start func(ctx context.Context) error
	// Connected reports whether a trusted helper is connected now.
	Connected func() bool
	// Clock times the waits and the window.
	Clock clock.Clock
	// Delays and Window default to RestartDelays and RestartWindow.
	Delays []time.Duration
	Window time.Duration
	// Log receives codes only; nil discards.
	Log *slog.Logger
}

// Restarter starts the helper again after its connection broke (Windows has no service manager
// for a program in the person's session, unlike the LaunchAgent of macOS): after each wait it
// starts the helper unless one connected meanwhile, with growing waits and at most
// len(Delays) starts per Window. A start of a helper that still runs is harmless: the second
// process ends by the helper's single-instance rule. It is safe for concurrent use.
type Restarter struct {
	o   RestartOptions
	log *slog.Logger

	mu      sync.Mutex
	running bool
	starts  []time.Time
}

// NewRestarter returns a Restarter for o.
func NewRestarter(o RestartOptions) *Restarter {
	if o.Delays == nil {
		o.Delays = RestartDelays
	}
	if o.Window == 0 {
		o.Window = RestartWindow
	}
	log := o.Log
	if log == nil {
		log = slog.New(slog.DiscardHandler)
	}
	return &Restarter{o: o, log: log}
}

// Gone takes the loss of the helper connection (EventGone); the attempts run on their own
// goroutine until a helper is connected, the window's cap is reached or ctx ends. A second loss
// while they run starts nothing new.
func (r *Restarter) Gone(ctx context.Context) {
	r.mu.Lock()
	if r.running {
		r.mu.Unlock()
		return
	}
	r.running = true
	r.mu.Unlock()
	go r.loop(ctx)
}

func (r *Restarter) loop(ctx context.Context) {
	defer func() {
		r.mu.Lock()
		r.running = false
		r.mu.Unlock()
	}()
	for {
		n, ok := r.recent()
		if !ok {
			r.log.LogAttrs(ctx, slog.LevelWarn, LogHelperRestartCapped, slog.String(attrCode, LogHelperRestartCapped),
				slog.Int(attrAttempt, n))
			return
		}
		t := r.o.Clock.NewTimer(r.o.Delays[n])
		select {
		case <-ctx.Done():
			t.Stop()
			return
		case <-t.C():
		}
		if r.o.Connected() {
			return
		}
		r.mu.Lock()
		r.starts = append(r.starts, r.o.Clock.Now())
		r.mu.Unlock()
		result, level := "ok", slog.LevelInfo
		if err := r.o.Start(ctx); err != nil {
			result, level = "failed", slog.LevelWarn
		}
		r.log.LogAttrs(ctx, level, LogHelperRestart, slog.String(attrCode, LogHelperRestart),
			slog.Int(attrAttempt, n+1), slog.String(attrResult, result))
	}
}

// recent drops the starts older than the window and returns their number; false when the cap
// is reached.
func (r *Restarter) recent() (int, bool) {
	r.mu.Lock()
	defer r.mu.Unlock()
	now := r.o.Clock.Now()
	kept := r.starts[:0]
	for _, s := range r.starts {
		if now.Sub(s) < r.o.Window {
			kept = append(kept, s)
		}
	}
	r.starts = kept
	return len(kept), len(kept) < len(r.o.Delays)
}
