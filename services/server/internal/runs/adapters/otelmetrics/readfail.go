// SPDX-License-Identifier: Apache-2.0

package otelmetrics

import (
	"log/slog"
	"sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// readFailureLogEvery bounds the log lines of a gauge whose read keeps failing: one line per
// interval, with the number of failures since the last line.
const readFailureLogEvery = time.Minute

// The attribute keys of the failure line.
const (
	keyMetric    = "bothy.metric"
	keyCount     = "bothy.count"
	keyErrorType = "error.type"
)

// readFailures logs the failed reads of one gauge callback at Warn, at most once per
// readFailureLogEvery (17 rule 4: a failed read drops the points, the line makes it visible). It is
// safe for concurrent use.
type readFailures struct {
	log   *slog.Logger
	gauge string
	now   func() time.Time

	mu     sync.Mutex
	last   time.Time
	missed int
}

// newReadFailures returns the failure log of gauge; nil log means slog.Default().
func newReadFailures(log *slog.Logger, gauge string) *readFailures {
	if log == nil {
		log = slog.Default()
	}
	return &readFailures{log: log, gauge: gauge, now: time.Now}
}

// report counts one failed read and writes the line when the last one is older than
// readFailureLogEvery.
func (f *readFailures) report(err error) {
	f.mu.Lock()
	f.missed++
	now := f.now()
	if !f.last.IsZero() && now.Sub(f.last) < readFailureLogEvery {
		f.mu.Unlock()
		return
	}
	n := f.missed
	f.last, f.missed = now, 0
	f.mu.Unlock()
	f.log.Warn("runs: a gauge read failed; its points are dropped",
		slog.String(keyMetric, f.gauge), slog.Int(keyCount, n),
		slog.String(keyErrorType, errs.KindOf(err).String()))
}
