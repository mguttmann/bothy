// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// TestRepository_PatchStepsBounded (V3-80): the step facts of a run count its steps and name its
// highest ordinal; PatchStepsByID reads only the named steps of the run, in ordinal order, never
// a step of another run, with the detail only for the summary step; both need a unit of work.
func TestRepository_PatchStepsBounded(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	w := e.world(t)
	ctx := context.Background()
	t0 := time.Date(2026, 12, 3, 9, 0, 0, 0, time.UTC)
	a, b := newRun(w, w.thread, w.robin, t0), newRun(w, w.other, w.sam, t0)
	e.insert(t, a, true)
	e.insert(t, b, true)
	var stepIDs []ids.ID
	other := ids.New()
	e.do(t, func(ctx context.Context) error {
		stepIDs = stepIDs[:0] // a retried unit starts the list again
		for i := range 50 {
			id := ids.New()
			stepIDs = append(stepIDs, id)
			if _, err := e.repo.AppendStep(ctx, app.StepRow{ID: id, RunID: a.ID, Kind: "tool_call", Name: "read", Status: "running",
				Detail: []byte(`{"n":1}`), StartedAt: t0.Add(time.Duration(i) * time.Second)}); err != nil {
				return err
			}
		}
		_, err := e.repo.AppendStep(ctx, app.StepRow{ID: other, RunID: b.ID, Kind: "tool_call", Name: "read", Status: "running", StartedAt: t0})
		return err
	})
	if _, err := e.repo.PatchStepFacts(ctx, a.ID); err == nil {
		t.Fatal("PatchStepFacts outside a unit of work")
	}
	e.do(t, func(ctx context.Context) error {
		f, err := e.repo.PatchStepFacts(ctx, a.ID)
		if err != nil {
			return err
		}
		if f.Count != 50 || f.MaxOrdinal != 50 {
			t.Errorf("facts %+v", f)
		}
		if f, err := e.repo.PatchStepFacts(ctx, ids.New()); err != nil || f != (app.StepFacts{}) {
			t.Errorf("facts of a run without steps %+v %v", f, err)
		}
		rows, err := e.repo.PatchStepsByID(ctx, a.ID, []ids.ID{stepIDs[40], stepIDs[3], other, ids.New()})
		if err != nil {
			return err
		}
		if len(rows) != 2 || rows[0].ID != stepIDs[3] || rows[1].ID != stepIDs[40] || rows[0].Detail != nil {
			t.Errorf("named steps %+v", rows)
		}
		none, err := e.repo.PatchStepsByID(ctx, a.ID, nil)
		if err == nil && len(none) != 0 {
			t.Errorf("no ids read %d rows", len(none))
		}
		return err
	})
}

// TestRepository_PatchStepsErrors (V3-80): PatchStepsByID refuses to run outside a unit of work,
// the step reads of a patch return the error of a failed statement instead of a result, and the
// page read of DisableAuthoredPage refuses a page without a valid limit.
func TestRepository_PatchStepsErrors(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	run := ids.New()
	named := []ids.ID{ids.New()}
	if _, err := e.repo.PatchStepsByID(context.Background(), run, named); errs.KindOf(err) != errs.KindInternal {
		t.Errorf("PatchStepsByID outside a unit of work: %v", err)
	}
	reads := map[string]func(ctx context.Context) error{
		"PatchStepFacts": func(ctx context.Context) error {
			_, err := e.repo.PatchStepFacts(ctx, run)
			return err
		},
		"PatchStepsByID": func(ctx context.Context) error {
			_, err := e.repo.PatchStepsByID(ctx, run, named)
			return err
		},
	}
	for name, f := range reads {
		var got error
		// The unit's own statements fail too once its context is cancelled; only the method's
		// error counts here.
		_ = e.uow.Do(context.Background(), func(ctx context.Context) error {
			ctx, cancel := context.WithCancel(ctx)
			cancel()
			got = f(ctx)
			return got
		})
		if errs.KindOf(got) != errs.KindInternal {
			t.Errorf("%s with a failed statement: %v, want internal_error", name, got)
		}
	}
	for _, limit := range []int{0, -1} {
		if cards, err := e.repo.ActiveUnboundComponentMessages(context.Background(), ids.ID{}, ids.New(), limit); errs.KindOf(err) != errs.KindInternal || cards != nil {
			t.Errorf("ActiveUnboundComponentMessages with limit %d: %v %v", limit, cards, err)
		}
	}
}
