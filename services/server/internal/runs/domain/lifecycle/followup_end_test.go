// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// planEnds are the ends of TestPlanRunEnd and the seeds of FuzzPlanRunEnd.
var planEnds = []lifecycle.RunEnd{
	{State: lifecycle.StateCompleted},
	{State: lifecycle.StateFailed, Reason: "stale"},
	{State: lifecycle.StateFailed, Reason: "interrupted"},
	{State: lifecycle.StateFailed, Reason: "runtime_error"},
	{State: lifecycle.StateFailed, Reason: "agent_unavailable"},
	{State: lifecycle.StateCancelled, Reason: "user_cancelled"},
	{State: lifecycle.StateCancelled, Reason: "cancel_timeout"},
	{State: lifecycle.StateCancelled, Reason: "access_revoked"},
	{State: lifecycle.StateCancelled, Reason: "agent_disabled"},
	{State: lifecycle.StateCancelled, Reason: "channel_read_only"},
	{State: lifecycle.StateCancelled, Reason: "user_disabled"},
}

// openSet returns four open follow-ups in shuffled order: queued and delivered rows, one of them
// with a deleted message.
func openSet() (open []lifecycle.OpenFollowup, deleted ids.ID, alive []ids.ID) {
	a, b, c, d := ids.New(), ids.New(), ids.New(), ids.New()
	open = []lifecycle.OpenFollowup{
		{MessageID: c, ThreadSeq: 30, State: lifecycle.FollowupDelivered},
		{MessageID: a, ThreadSeq: 10, State: lifecycle.FollowupQueued},
		{MessageID: d, ThreadSeq: 40, State: lifecycle.FollowupQueued, Deleted: true},
		{MessageID: b, ThreadSeq: 20, State: lifecycle.FollowupQueued},
	}
	return open, d, []ids.ID{a, b, c}
}

// TestPlanRunEnd: the deleted follow-up is always in Deleted; user_cancelled puts all others into
// Stopped; every other end puts them into Candidates by ascending thread_seq; an empty set gives
// an empty plan; a state that is no end is an error.
func TestPlanRunEnd(t *testing.T) {
	t.Parallel()
	for _, end := range planEnds {
		open, deleted, alive := openSet()
		plan, err := lifecycle.PlanRunEnd(end, open)
		if err != nil {
			t.Fatalf("%v: %v", end, err)
		}
		if !slices.Equal(plan.Deleted, []ids.ID{deleted}) {
			t.Errorf("%v: Deleted %v", end, plan.Deleted)
		}
		if end.State == lifecycle.StateCancelled && end.Reason == "user_cancelled" {
			if len(plan.Candidates) != 0 || len(plan.Stopped) != 3 {
				t.Errorf("%v: plan %+v", end, plan)
			}
			continue
		}
		if len(plan.Stopped) != 0 || !slices.Equal(plan.Candidates, alive) {
			t.Errorf("%v: plan %+v, want candidates %v", end, plan, alive)
		}
	}
	plan, err := lifecycle.PlanRunEnd(lifecycle.RunEnd{State: lifecycle.StateCompleted}, nil)
	if err != nil || len(plan.Deleted)+len(plan.Stopped)+len(plan.Candidates) != 0 {
		t.Fatalf("empty set: %+v %v", plan, err)
	}
	for _, st := range []lifecycle.State{lifecycle.StateQueued, lifecycle.StateRunning, lifecycle.StateWaitingInput, "unknown"} {
		if _, err := lifecycle.PlanRunEnd(lifecycle.RunEnd{State: st}, nil); err == nil {
			t.Errorf("state %s: no error", st)
		}
	}
}
