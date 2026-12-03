// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"errors"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// stepsOf puts n running steps into run and returns their ids in ordinal order.
func (w *world) stepsOf(run ids.ID, n int) []ids.ID {
	w.repo.mu.Lock()
	defer w.repo.mu.Unlock()
	var out []ids.ID
	for i := range n {
		id := ids.New()
		w.repo.steps = append(w.repo.steps, app.StepRow{ID: id, RunID: run, Ordinal: i + 1, Kind: "tool_call", Name: "read_file", Status: "running"})
		out = append(out, id)
	}
	return out
}

// TestPatchReadsOnlyTheNamedSteps (V3-80): a patch that changes a member of one step reads that
// step only, not the steps of the run; a patch that adds a step below run.max_steps_persisted
// reads the count and the parent it names, and the new step gets the next ordinal after the
// highest one of the run; a patch whose adds pass the limit reads every step for the
// summarization.
func TestPatchReadsOnlyTheNamedSteps(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	run := w.runningRun()
	steps := w.stepsOf(run.ID, 2)
	agent := as(w.lotse, actor.KindAgent)

	if _, err := w.svc.Patch(agent, runs.PatchRun{RunID: run.ID, BaseVersion: 3,
		Ops: []runs.PatchOp{op("replace", "/steps/"+steps[1].String()+"/status", `"completed"`)}}); err != nil {
		t.Fatal(err)
	}
	if w.repo.fullStepReads != 0 || w.repo.stepFactReads != 0 || w.repo.namedStepRows != 1 {
		t.Fatalf("member patch read full %d facts %d named rows %d", w.repo.fullStepReads, w.repo.stepFactReads, w.repo.namedStepRows)
	}

	added := ids.New()
	if _, err := w.svc.Patch(agent, runs.PatchRun{RunID: run.ID, BaseVersion: 4,
		Ops: []runs.PatchOp{op("add", "/steps/"+added.String(), `{"kind":"tool_call","name":"grep","parent_step_id":"`+steps[0].String()+`"}`)}}); err != nil {
		t.Fatal(err)
	}
	if w.repo.fullStepReads != 0 || w.repo.stepFactReads != 1 || w.repo.namedStepRows != 2 {
		t.Fatalf("add patch read full %d facts %d named rows %d", w.repo.fullStepReads, w.repo.stepFactReads, w.repo.namedStepRows)
	}
	w.repo.mu.Lock()
	ordinal := -1
	for _, s := range w.repo.steps {
		if s.ID == added {
			ordinal = s.Ordinal
		}
	}
	w.repo.mu.Unlock()
	if ordinal != 3 {
		t.Fatalf("the added step has ordinal %d, want 3", ordinal)
	}

	// Three steps plus two adds pass run.max_steps_persisted (4 in the test world): every step is
	// read and the summarization keeps the run at the limit.
	if _, err := w.svc.Patch(agent, runs.PatchRun{RunID: run.ID, BaseVersion: 5, Ops: []runs.PatchOp{
		op("add", "/steps/"+ids.New().String(), `{"kind":"tool_call","name":"a","status":"completed"}`),
		op("add", "/steps/"+ids.New().String(), `{"kind":"tool_call","name":"b","status":"completed"}`),
	}}); err != nil {
		t.Fatal(err)
	}
	if w.repo.fullStepReads != 1 {
		t.Fatalf("the add over the limit read every step %d times", w.repo.fullStepReads)
	}
}

// TestPatchStepFactsFails (V3-80): a patch that adds a step and cannot read the step facts of the
// run fails with that error, reads no named step and writes no patch.
func TestPatchStepFactsFails(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	run := w.runningRun()
	w.stepsOf(run.ID, 1)
	w.repo.mu.Lock()
	w.repo.stepFactsErr = errInjected
	patches := w.repo.patches
	w.repo.mu.Unlock()
	_, err := w.svc.Patch(as(w.lotse, actor.KindAgent), runs.PatchRun{RunID: run.ID, BaseVersion: 3,
		Ops: []runs.PatchOp{op("add", "/steps/"+ids.New().String(), `{"kind":"tool_call","name":"grep"}`)}})
	if !errors.Is(err, errInjected) {
		t.Fatalf("Patch: %v, want %v", err, errInjected)
	}
	w.repo.mu.Lock()
	defer w.repo.mu.Unlock()
	if w.repo.stepFactReads != 1 || w.repo.namedStepRows != 0 || w.repo.fullStepReads != 0 || w.repo.patches != patches {
		t.Fatalf("facts %d named rows %d full %d patches %d (before %d)", w.repo.stepFactReads, w.repo.namedStepRows, w.repo.fullStepReads, w.repo.patches, patches)
	}
}
