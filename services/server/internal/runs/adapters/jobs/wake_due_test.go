// SPDX-License-Identifier: Apache-2.0

package jobs_test

import (
	"context"
	"reflect"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
	runsjobs "github.com/OWNER/bothy/services/server/internal/runs/adapters/jobs"
)

// wakeDuer records the wake-ups it was asked for and the times of their jobs.
type wakeDuer struct {
	got []ids.ID
	at  []time.Time
}

func (d *wakeDuer) WakeDue(_ context.Context, id ids.ID, at time.Time) error {
	d.got = append(d.got, id)
	d.at = append(d.at, at)
	return nil
}

// TestWakeDueJob: the kind runs.wake_due on the queue default with only the wake-up as argument
// (02 12.1); the handler runs the use case of its wake-up; an unbound scheduler refuses (AR-04).
func TestWakeDueJob(t *testing.T) {
	t.Parallel()
	reg := jobs.NewRegistry()
	d := &wakeDuer{}
	if err := runsjobs.RegisterWakeDue(reg, d); err != nil {
		t.Fatal(err)
	}
	if q, ok := reg.Queue(runsjobs.KindWakeDue); !ok || q != jobs.QueueDefault {
		t.Fatalf("queue %q %v", q, ok)
	}
	if err := jobs.ValidateArgsType(reflect.TypeFor[runsjobs.WakeDue]()); err != nil {
		t.Fatal(err)
	}
	wake, at := ids.New(), time.Date(2026, 11, 28, 9, 0, 0, 0, time.UTC)
	if err := (runsjobs.WakeDueHandler{Duer: d}).Work(context.Background(), jobs.Job[runsjobs.WakeDue]{Args: runsjobs.WakeDue{WakeID: wake, AtMicros: at.UnixMicro()}}); err != nil ||
		len(d.got) != 1 || d.got[0] != wake || !d.at[0].Equal(at) {
		t.Fatalf("Work: %v %v %v", err, d.got, d.at)
	}
	if err := (runsjobs.WakeDueHandler{Duer: d}).Work(context.Background(), jobs.Job[runsjobs.WakeDue]{Args: runsjobs.WakeDue{WakeID: wake}}); err != nil ||
		!d.at[1].IsZero() {
		t.Fatalf("Work of a job without a time: %v %v", err, d.at)
	}
	var s runsjobs.WakeScheduler
	if err := s.ScheduleWakeDue(context.Background(), wake, time.Now()); errs.KindOf(err) != errs.KindInternal {
		t.Fatalf("unbound scheduler: %v", err)
	}
}
