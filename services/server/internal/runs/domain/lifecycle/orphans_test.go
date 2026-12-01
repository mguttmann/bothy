// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// TestOrphanVerdict covers interrupted and stale of brief M2-09 notes 10a and 10b and their
// boundaries.
func TestOrphanVerdict(t *testing.T) {
	t.Parallel()
	w := lifecycle.OrphanWindows{PresenceTimeout: 30 * time.Second, OrphanTimeout: 5 * time.Minute}
	start := time.Date(2026, 3, 1, 12, 0, 0, 0, time.UTC)
	runID, other := ids.New(), ids.New()
	running := lifecycle.LiveRun{ID: runID, State: lifecycle.StateRunning, QueuedAt: start.Add(-time.Second), StartedAt: start}
	waiting := running
	waiting.State = lifecycle.StateWaitingInput
	queued := lifecycle.LiveRun{ID: runID, State: lifecycle.StateQueued, QueuedAt: start}
	beat := func(at time.Time, runs ...ids.ID) lifecycle.HeartbeatState {
		return lifecycle.HeartbeatState{At: at, ActiveRuns: runs, ActiveRunsReported: true}
	}
	rows := []struct {
		name string
		run  lifecycle.LiveRun
		hb   lifecycle.HeartbeatState
		now  time.Time
		want lifecycle.OrphanOutcome
	}{
		{"heartbeat exactly presence_timeout after start", running, beat(start.Add(w.PresenceTimeout), other), start.Add(w.PresenceTimeout), lifecycle.OrphanNone},
		{"heartbeat later than presence_timeout", running, beat(start.Add(w.PresenceTimeout+time.Nanosecond), other), start.Add(time.Minute), lifecycle.OrphanInterrupted},
		{"waiting_input interrupted", waiting, beat(start.Add(time.Minute)), start.Add(time.Minute), lifecycle.OrphanInterrupted},
		{"run listed", running, beat(start.Add(time.Minute), other, runID), start.Add(time.Minute), lifecycle.OrphanNone},
		{"active_runs not reported", running, lifecycle.HeartbeatState{At: start.Add(time.Minute)}, start.Add(time.Minute), lifecycle.OrphanNone},
		{"heartbeat before the start", running, beat(start.Add(-time.Minute)), start.Add(time.Minute), lifecycle.OrphanNone},
		// stale: both the heartbeat and the start must be older than run.orphan_timeout.
		{"no heartbeat, started exactly orphan_timeout ago", running, lifecycle.HeartbeatState{}, start.Add(w.OrphanTimeout), lifecycle.OrphanNone},
		{"no heartbeat, started longer ago", running, lifecycle.HeartbeatState{}, start.Add(w.OrphanTimeout + time.Nanosecond), lifecycle.OrphanStale},
		{"no heartbeat waiting_input", waiting, lifecycle.HeartbeatState{}, start.Add(time.Hour), lifecycle.OrphanStale},
		{"heartbeat exactly orphan_timeout old", running, beat(start.Add(time.Minute), runID), start.Add(time.Minute + w.OrphanTimeout), lifecycle.OrphanNone},
		{"heartbeat older than orphan_timeout", running, beat(start.Add(time.Minute), runID), start.Add(time.Minute + w.OrphanTimeout + time.Nanosecond), lifecycle.OrphanStale},
		{"old heartbeat, recent start", running, beat(start.Add(-time.Hour)), start.Add(w.OrphanTimeout), lifecycle.OrphanNone},
		{"stale before interrupted", running, beat(start.Add(time.Minute)), start.Add(time.Hour), lifecycle.OrphanStale},
		{"recent heartbeat listing the run", running, beat(start.Add(time.Hour), runID), start.Add(time.Hour), lifecycle.OrphanNone},
		// Only started runs.
		{"queued", queued, lifecycle.HeartbeatState{}, start.Add(time.Hour), lifecycle.OrphanNone},
		{"queued missing from a heartbeat", queued, beat(start.Add(time.Hour)), start.Add(time.Hour), lifecycle.OrphanNone},
		{"running without started_at", lifecycle.LiveRun{ID: runID, State: lifecycle.StateRunning}, lifecycle.HeartbeatState{}, start.Add(time.Hour), lifecycle.OrphanNone},
		{"ended", lifecycle.LiveRun{ID: runID, State: lifecycle.StateFailed, StartedAt: start}, lifecycle.HeartbeatState{}, start.Add(time.Hour), lifecycle.OrphanNone},
	}
	for _, r := range rows {
		if got := lifecycle.OrphanVerdict(r.run, r.hb, r.now, w); got != r.want {
			t.Errorf("%s: got %d, want %d", r.name, got, r.want)
		}
	}
}
