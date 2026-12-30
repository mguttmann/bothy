// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"errors"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// TestAnswerVerdict: the verdict of a run named by an agent's answer (M2-19 design note 4):
// ownership and thread first, the state second.
func TestAnswerVerdict(t *testing.T) {
	t.Parallel()
	agent, other, thread, elsewhere := ids.New(), ids.New(), ids.New(), ids.New()
	own := func(s lifecycle.State) lifecycle.AnswerRun {
		return lifecycle.AnswerRun{ID: ids.New(), ThreadID: thread, AgentID: agent, State: s}
	}
	cases := []struct {
		name  string
		run   lifecycle.AnswerRun
		found bool
		want  error
	}{
		{"not found", lifecycle.AnswerRun{}, false, lifecycle.ErrAnswerRunMismatch},
		{"another thread", lifecycle.AnswerRun{ID: ids.New(), ThreadID: elsewhere, AgentID: agent, State: lifecycle.StateRunning}, true, lifecycle.ErrAnswerRunMismatch},
		{"another agent", lifecycle.AnswerRun{ID: ids.New(), ThreadID: thread, AgentID: other, State: lifecycle.StateRunning}, true, lifecycle.ErrAnswerRunMismatch},
		{"queued", own(lifecycle.StateQueued), true, nil},
		{"running", own(lifecycle.StateRunning), true, nil},
		{"waiting_input", own(lifecycle.StateWaitingInput), true, nil},
		{"completed", own(lifecycle.StateCompleted), true, lifecycle.ErrAnswerRunNotActive},
		{"failed", own(lifecycle.StateFailed), true, lifecycle.ErrAnswerRunNotActive},
		{"cancelled", own(lifecycle.StateCancelled), true, lifecycle.ErrAnswerRunNotActive},
		{"ended run of another agent", lifecycle.AnswerRun{ID: ids.New(), ThreadID: thread, AgentID: other, State: lifecycle.StateCompleted}, true,
			lifecycle.ErrAnswerRunMismatch},
		{"ended run in another thread", lifecycle.AnswerRun{ID: ids.New(), ThreadID: elsewhere, AgentID: agent, State: lifecycle.StateFailed}, true,
			lifecycle.ErrAnswerRunMismatch},
	}
	for _, c := range cases {
		if got := lifecycle.AnswerVerdict(c.run, c.found, agent, thread); !errors.Is(got, c.want) || (c.want == nil) != (got == nil) {
			t.Errorf("%s: verdict %v, want %v", c.name, got, c.want)
		}
	}
}

// TestResultVerdict: which ended run may still speak through a result (CA-TEAM-RESULT): run, agent,
// thread and token first, then the end.
func TestResultVerdict(t *testing.T) {
	t.Parallel()
	agent, other, thread, elsewhere, run := ids.New(), ids.New(), ids.New(), ids.New(), ids.New()
	end := time.Date(2026, 1, 2, 3, 4, 5, 0, time.UTC)
	ended := func(s lifecycle.State, reason string) lifecycle.AnswerRun {
		return lifecycle.AnswerRun{ID: run, ThreadID: thread, AgentID: agent, State: s, Reason: reason, FinishedAt: end}
	}
	check := func(name string, r lifecycle.AnswerRun, found bool, token *ids.ID, after time.Duration, want error) {
		t.Helper()
		if got := lifecycle.ResultVerdict(r, found, agent, thread, token, end.Add(after)); !errors.Is(got, want) || (want == nil) != (got == nil) {
			t.Errorf("%s: verdict %v, want %v", name, got, want)
		}
	}
	completed := ended(lifecycle.StateCompleted, "")
	check("completed", completed, true, &run, time.Hour, nil)
	check("at the limit", completed, true, &run, lifecycle.ResultMaxAge, nil)
	check("past the limit", completed, true, &run, lifecycle.ResultMaxAge+time.Second, lifecycle.ErrResultRefused)
	check("unknown", lifecycle.AnswerRun{}, false, &run, 0, lifecycle.ErrAnswerRunMismatch)
	check("no token", completed, true, nil, 0, lifecycle.ErrAnswerRunMismatch)
	check("token of another run", completed, true, &other, 0, lifecycle.ErrAnswerRunMismatch)
	r := completed
	r.AgentID = other
	check("run of another agent", r, true, &run, 0, lifecycle.ErrAnswerRunMismatch)
	r = completed
	r.ThreadID = elsewhere
	check("run of another thread", r, true, &run, 0, lifecycle.ErrAnswerRunMismatch)
	r = completed
	r.CancelRequested = true
	check("completed after a cancel request", r, true, &run, 0, lifecycle.ErrResultRefused)
	for _, s := range []lifecycle.State{lifecycle.StateQueued, lifecycle.StateRunning, lifecycle.StateWaitingInput} {
		check(string(s), ended(s, ""), true, nil, 0, lifecycle.ErrResultRefused)
	}
	speaks := map[string]bool{"interrupted": true, "stale": true, "runtime_error": true, "adapter_error": true,
		"runtime_not_authenticated": true, "adapter_stopped": true, "usage_limited": true}
	for _, reason := range []string{"interrupted", "stale", "runtime_error", "adapter_error", "runtime_not_authenticated",
		"adapter_stopped", "usage_limited", "user_cancelled", "access_revoked", "cancel_timeout", "agent_disabled", "user_disabled",
		"channel_read_only", "billing_mode_mismatch", "invalid_invocation_token", "agent_unavailable", "", "a_later_reason"} {
		want := lifecycle.ErrResultRefused
		if speaks[reason] {
			want = nil
		}
		check("failed "+reason, ended(lifecycle.StateFailed, reason), true, &run, 0, want)
		check("cancelled "+reason, ended(lifecycle.StateCancelled, reason), true, &run, 0, want)
	}
}
