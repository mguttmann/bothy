// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain"
)

// TestInsertWake_ConflictTargets: a repeated request under an idempotency key of 03 run_wakes (an
// outage, a recovery) stores nothing and is inserted false without an error; a colliding id is an
// error, also for a wake-up under a key.
func TestInsertWake_ConflictTargets(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	w := e.world(t)
	t0 := time.Date(2026, 11, 28, 9, 0, 0, 0, time.UTC)
	run := e.insert(t, newRun(w, w.thread, w.robin, t0), true)
	wake := func(reason domain.WakeReason, outage int) app.NewWake {
		return app.NewWake{
			ID: ids.New(), AgentID: w.robin, ThreadID: w.thread, SourceRunID: run.ID, TriggeredBy: w.alex, Kind: domain.WakeAt,
			Reason: reason, State: domain.WakePending, Condition: []byte(`{}`), Label: "later", Outage: outage,
			NotBefore: t0.Add(time.Hour), Deadline: t0.Add(2 * time.Hour), CreatedAt: t0,
		}
	}
	insert := func(nw app.NewWake) (bool, error) {
		var inserted bool
		err := e.uow.Do(context.Background(), func(ctx context.Context) error {
			var err error
			_, inserted, err = e.repo.InsertWake(ctx, nw)
			return err
		})
		return inserted, err
	}
	for name, first := range map[string]app.NewWake{
		"outage":   wake(domain.WakeReasonUsageLimit, 7),
		"recovery": wake(domain.WakeReasonRecovery, 0),
	} {
		if ok, err := insert(first); err != nil || !ok {
			t.Fatalf("%s: first insert %v %v", name, ok, err)
		}
		again := first
		again.ID = ids.New()
		if ok, err := insert(again); err != nil || ok {
			t.Errorf("%s: repeated key inserted %v, %v; want false without an error", name, ok, err)
		}
		other := wake(first.Reason, first.Outage+1)
		other.ID = first.ID
		if first.Reason == domain.WakeReasonRecovery {
			other.Reason = domain.WakeReasonAgent
		}
		if ok, err := insert(other); err == nil {
			t.Errorf("%s: a colliding id inserted %v without an error", name, ok)
		}
	}
	agent := wake(domain.WakeReasonAgent, 0)
	if ok, err := insert(agent); err != nil || !ok {
		t.Fatalf("agent: first insert %v %v", ok, err)
	}
	if ok, err := insert(agent); err == nil {
		t.Errorf("agent: the same id again inserted %v without an error", ok)
	}
}
