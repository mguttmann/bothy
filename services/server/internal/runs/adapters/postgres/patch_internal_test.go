// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/patch"
)

// TestStepUpdate_RefusesAnOrdinalOutOfRange: an updated step with an ordinal outside 1 to maxInt32
// is an internal error, as an inserted one, instead of keeping the old ordinal silently.
func TestStepUpdate_RefusesAnOrdinalOutOfRange(t *testing.T) {
	t.Parallel()
	for _, o := range []int{0, -1, maxInt32 + 1} {
		if _, err := stepUpdate(ids.New(), patch.StepUpdate{ID: ids.New(), Ordinal: &o}); errs.KindOf(err) != errs.KindInternal {
			t.Errorf("ordinal %d: %v, want internal", o, err)
		}
	}
	o := 3
	p, err := stepUpdate(ids.New(), patch.StepUpdate{ID: ids.New(), Ordinal: &o})
	if err != nil || !p.Ordinal.Valid || p.Ordinal.Int32 != 3 {
		t.Errorf("ordinal 3: %+v %v", p.Ordinal, err)
	}
	if p, err := stepUpdate(ids.New(), patch.StepUpdate{ID: ids.New()}); err != nil || p.Ordinal.Valid {
		t.Errorf("no ordinal: %+v %v", p.Ordinal, err)
	}
}
