// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"errors"
	"testing"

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
