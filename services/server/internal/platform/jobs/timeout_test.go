// SPDX-License-Identifier: Apache-2.0

package jobs_test

import (
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs/internal/fakemodule"
)

// TestHandlerOptionsTimeout: zero keeps River's client default (0), a positive Timeout is the job
// timeout of the kind, and a SelfBound becomes that bound plus RescueHorizon; no option gives
// River's -1, which its rescuer skips (#1179).
func TestHandlerOptionsTimeout(t *testing.T) {
	t.Parallel()
	for _, c := range []struct {
		o    jobs.HandlerOptions
		want time.Duration
	}{
		{jobs.HandlerOptions{}, 0},
		{jobs.HandlerOptions{Timeout: 3 * time.Minute}, 3 * time.Minute},
		{jobs.HandlerOptions{SelfBound: 2 * time.Minute}, 2*time.Minute + jobs.RescueHorizon},
	} {
		if got := jobs.WorkerTimeoutForTest(c.o); got != c.want {
			t.Errorf("%+v gives %v, want %v", c.o, got, c.want)
		}
	}
}

// TestRegister_RejectsNegativeOrDoubleTimeout: a negative Timeout or SelfBound, or both set, fail
// Register, so no kind can ask River for "never time out".
func TestRegister_RejectsNegativeOrDoubleTimeout(t *testing.T) {
	t.Parallel()
	for _, o := range []jobs.HandlerOptions{
		{Timeout: -1},
		{SelfBound: -time.Second},
		{Timeout: time.Minute, SelfBound: time.Minute},
	} {
		if err := jobs.Register(jobs.NewRegistry(), noop[fakemodule.Echo](), o); err == nil {
			t.Errorf("Register with %+v succeeded", o)
		}
	}
}
