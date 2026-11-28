// SPDX-License-Identifier: Apache-2.0

package runs_test

// Tests of runs.stall_check after issues 1047 and 1048: a failure does not stop the rest of the
// job, and the job does the work of a deadline job that got lost.

import (
	"context"
	"errors"
	"net/http"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents/adapters/agentstest"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// TestStallCheck_FailuresDoNotStopTheRest (issue 1047): a failed heartbeat read skips the verdicts
// of the page but not the stall marking nor an overdue cancel request; a failed end of one stale
// run leaves the next one to end; the job returns the failures.
func TestStallCheck_FailuresDoNotStopTheRest(t *testing.T) {
	t.Parallel()
	w := runsWorld(t)
	stalled, _, _ := w.started()
	cancelled, _, _ := w.started()
	w.want(w.cancel("alex", cancelled.ID), http.StatusAccepted, "")
	w.clk.Advance(stallAfter + time.Second)
	agentstest.PersistHeartbeat(t, w.db, w.lotse, w.clk.Now(), []ids.ID{ids.MustParse(stalled.ID), ids.MustParse(cancelled.ID)})
	w.heartbeats.failNextReads(1)
	if err := w.runs.StallCheck(context.Background()); !errors.Is(err, errHeartbeatRead) {
		t.Fatalf("StallCheck: %v, want the read failure", err)
	}
	if _, warned := w.progressOf(stalled.ID); warned.IsZero() {
		t.Fatal("the stall marking did not run after the failed read")
	}
	if got := w.lifecycle(cancelled.ID); got.State != "cancelled" || got.Reason != "cancel_timeout" {
		t.Fatalf("the run with the overdue cancel request: %+v", got)
	}

	// Two stale runs: the end of the first fails (its heartbeat read after the page read), the
	// second ends.
	w.wantOK(w.finish("lotse", stalled.ID, `"state":"completed"`))
	a, _, _ := w.started()
	b, _, _ := w.started()
	w.clk.Advance(15*time.Minute + time.Second)
	w.heartbeats.failNextReads(2)
	if err := w.runs.StallCheck(context.Background()); !errors.Is(err, errHeartbeatRead) {
		t.Fatalf("StallCheck: %v, want the read failure", err)
	}
	first, second := w.lifecycle(a.ID), w.lifecycle(b.ID)
	if first.State != "running" || second.State != "failed" || second.Reason != "stale" {
		t.Fatalf("after one failed end: %+v, %+v", first, second)
	}
	must(t, w.runs.StallCheck(context.Background()))
	if got := w.lifecycle(a.ID); got.State != "failed" || got.Reason != "stale" {
		t.Fatalf("the next round: %+v", got)
	}
}

// TestStallCheck_ReconcilesLostDeadlineJobs (issue 1048): without their jobs a queued run past
// run.queued_max_age fails agent_unavailable, a due at wake-up of a free thread fires and a
// wake-up past its deadline expires.
func TestStallCheck_ReconcilesLostDeadlineJobs(t *testing.T) {
	t.Parallel()
	w := newWakeWorld(t, wakeCfg)
	q, _ := w.openRun()
	due := w.runOfPerson("owner")
	dueWake := w.atWake(due.ID, "Check the build")
	w.wantOK(w.finish("lotse", due.ID, `"state":"completed"`))
	w.clk.Advance(wakeCfg.MinDelay + time.Second)
	must(t, w.runs.StallCheck(context.Background()))
	if got := w.wake(dueWake); got.State != "fired" || got.FiredRun == "" {
		t.Fatalf("the due wake-up: %+v", got)
	}
	expiring := w.runOfPerson("owner")
	late := w.atWake(expiring.ID, "Look again")
	w.clk.Advance(wakeCfg.MaxWait + time.Second)
	must(t, w.runs.StallCheck(context.Background()))
	if got := w.wake(late); got.State != "expired" {
		t.Fatalf("the wake-up past its deadline: %+v", got)
	}
	if got := w.lifecycle(q.ID); got.State != "failed" || got.Reason != "agent_unavailable" {
		t.Fatalf("the queued run past run.queued_max_age: %+v", got)
	}
}

// TestWakeDue_JobOfAnEarlierWindow (issue 1048): after a repeated outage moved the wake-up, the job
// of the earlier not_before schedules nothing; a job of the current not_before that runs early
// schedules itself again once.
func TestWakeDue_JobOfAnEarlierWindow(t *testing.T) {
	t.Parallel()
	w := newWakeWorld(t, wakeCfg)
	r := w.runOfPerson("owner")
	reset := w.clk.Now().Add(24 * time.Hour)
	body := func(at time.Time) string {
		return `{"kind":"at","reason":"usage_limit","outage":1,"not_before":"` + at.Format(time.RFC3339) + `"}`
	}
	id := w.want(w.createWake("lotse", r.ID, body(reset)), http.StatusCreated, "")["id"].(string)
	later := reset.Add(2 * time.Hour)
	w.want(w.createWake("lotse", r.ID, body(later)), http.StatusOK, "")
	jobs := len(w.jobs.of(id))
	w.clk.Set(reset)
	must(t, w.runs.WakeDue(context.Background(), ids.MustParse(id), reset))
	if n := len(w.jobs.of(id)); n != jobs {
		t.Fatalf("the job of the earlier window scheduled %d more", n-jobs)
	}
	stored := w.wake(id).NotBefore
	must(t, w.runs.WakeDue(context.Background(), ids.MustParse(id), stored))
	if got := w.jobs.of(id); len(got) != jobs+1 || !got[len(got)-1].Equal(stored) {
		t.Fatalf("the early job of the current window: %d jobs %v, want one more at %v", len(got)-jobs, got, stored)
	}
	if st := w.wake(id).State; st != "pending" {
		t.Fatalf("state %s, want pending", st)
	}
}
