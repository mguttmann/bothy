// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/platform/otel/metrics"
	"github.com/OWNER/bothy/services/server/internal/platform/otel/metrics/metricstest"
	syncapp "github.com/OWNER/bothy/services/server/internal/sync/app"
)

// fixedMaintainer returns res and err from every run.
type fixedMaintainer struct {
	res syncapp.MaintenanceResult
	err error
}

func (f *fixedMaintainer) Run(context.Context) (syncapp.MaintenanceResult, error) {
	return f.res, f.err
}

// TestHeadroomRecorder (#748): the job records the headroom the maintenance found in partitions of
// sync.event_log_partition_size, also when creating partitions failed afterwards; a run that could
// not read the head records nothing, and a size below 1 is refused.
func TestHeadroomRecorder(t *testing.T) {
	t.Parallel()
	mp, reader := metricstest.Provider(t)
	inner := &fixedMaintainer{res: syncapp.MaintenanceResult{Head: 10, Headroom: 2500, HeadroomRead: true, Created: 1}}
	g, err := metrics.NewGauge(mp, metrics.EventPartitionHeadroom, nil)
	if err != nil {
		t.Fatal(err)
	}
	h, err := newHeadroomRecorder(inner, 1000, g)
	if err != nil {
		t.Fatal(err)
	}
	if res, err := h.Run(context.Background()); err != nil || res != inner.res {
		t.Fatalf("Run = %+v, %v; want the result of the maintenance", res, err)
	}
	gauge := func() float64 {
		t.Helper()
		points := metricstest.Points(metricstest.Find(t, reader, "bothy.event.partition.headroom"))
		if len(points) != 1 {
			t.Fatalf("points = %+v, want one", points)
		}
		return points[0].Value
	}
	if v := gauge(); v != 2.5 {
		t.Fatalf("headroom = %v partitions, want 2.5", v)
	}
	boom := errors.New("out of disk")
	inner.res, inner.err = syncapp.MaintenanceResult{Head: 900, Headroom: 400, HeadroomRead: true}, boom
	if _, err := h.Run(context.Background()); !errors.Is(err, boom) {
		t.Fatalf("Run = %v, want the error of the maintenance", err)
	}
	if v := gauge(); v != 0.4 {
		t.Fatalf("headroom after a failed ensure = %v partitions, want 0.4", v)
	}
	inner.res = syncapp.MaintenanceResult{}
	if _, err := h.Run(context.Background()); !errors.Is(err, boom) {
		t.Fatalf("Run = %v, want the error of the maintenance", err)
	}
	if v := gauge(); v != 0.4 {
		t.Fatalf("headroom after a run without a read = %v, want the last value 0.4", v)
	}
	if _, err := newHeadroomRecorder(inner, 0, g); err == nil {
		t.Fatal("a partition size of 0 was accepted")
	}
}
