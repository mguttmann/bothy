// SPDX-License-Identifier: Apache-2.0

package lifecycle

import (
	"context"
	"errors"
	"fmt"
	"sync"
)

// Loop is a background loop of the process that Runner.Go started: a goroutine that runs for the
// life of the process until Stop ends its context.
type Loop struct {
	cancel   context.CancelFunc
	done     chan struct{}
	stopOnce sync.Once
	stopped  chan struct{}
}

// Go starts run in its own goroutine with a context of its own, independent of any start context
// (a Component leaves long-running work to its own goroutines, which must not depend on the start
// context), and returns the Loop that Stop ends. run must return when its context ends. A panic in
// run, or a return before Stop was called, is a fatal runtime error: the runner fails with name
// (Fail), so the process ends through its stop plan with exit code ExitFailure instead of
// crashing without it (docs/spec/02-architecture.md "Panics").
//
// Example:
//
//	loop := r.Go("ratelimit_sweeper", limiter.Run)
//	r.OnStop(lifecycle.StopStep{Name: "ratelimit_sweeper", Phase: lifecycle.PhaseHTTP, Run: loop.Stop})
func (r *Runner) Go(name string, run func(ctx context.Context)) *Loop {
	ctx, cancel := context.WithCancel(context.Background())
	l := &Loop{cancel: cancel, done: make(chan struct{}), stopped: make(chan struct{})}
	go func() {
		defer close(l.done)
		err := guard(func() error {
			run(ctx)
			return nil
		})
		select {
		case <-l.stopped:
			// The orderly end, also when run panicked while it stopped.
			return
		default:
		}
		if err == nil {
			err = errors.New("stopped unexpectedly")
		}
		r.Fail(fmt.Errorf("%s: %w", name, err))
	}()
	return l
}

// Background starts run with Go and registers the stop step name in phase that stops it (Stop);
// the step has no budget of its own. It is the whole pattern of a loop whose stop step only ends
// it.
func (r *Runner) Background(name string, phase Phase, run func(ctx context.Context)) {
	l := r.Go(name, run)
	r.OnStop(StopStep{Name: name, Phase: phase, Run: l.Stop})
}

// Stop ends the context of the loop and waits until run returned or ctx ended; it returns the
// error of ctx then. Calling it again is harmless.
func (l *Loop) Stop(ctx context.Context) error {
	l.stopOnce.Do(func() {
		close(l.stopped)
		l.cancel()
	})
	select {
	case <-l.done:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

// Done is closed when run has returned.
func (l *Loop) Done() <-chan struct{} {
	return l.done
}
