// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/instance"
	"github.com/OWNER/bothy/services/server/internal/terminal/app"
)

// boundMetrics is a real binding of the relay metrics (it only embeds the substitute).
type boundMetrics struct{ app.NoMetrics }

// noKeys is a bound key source without keys.
type noKeys struct{}

func (noKeys) PublicKeys(context.Context, instance.Purpose) ([]instance.PublicKey, error) {
	return nil, nil
}

// TestCheckAPIBindings (srv-terminal-9): an api process whose wiring forgot a late binding fails
// its start with the names of the missing ports instead of running on NoRelay, NoLinks or
// NoMetrics; binding the substitute itself counts as missing; with every port bound the check
// passes.
func TestCheckAPIBindings(t *testing.T) {
	t.Parallel()
	w := newSWorld(t, nil) // the signer comes with the deps, the control connections are bound
	err := w.svc.CheckAPIBindings()
	if err == nil {
		t.Fatal("no error without the relay, its metrics and the keys")
	}
	for _, want := range []string{"BindRelay", "BindMetrics", "BindKeys"} {
		if !strings.Contains(err.Error(), want) {
			t.Errorf("error %q does not name %s", err, want)
		}
	}
	if strings.Contains(err.Error(), "BindControl") || strings.Contains(err.Error(), "BindSigner") {
		t.Errorf("error %q names a bound port", err)
	}
	w.svc.BindRelay(&recRelay{})
	w.svc.BindMetrics(boundMetrics{})
	w.svc.BindKeys(noKeys{})
	if err := w.svc.CheckAPIBindings(); err != nil {
		t.Fatalf("every port bound: %v", err)
	}
	w.svc.BindControl(app.NoLinks{})
	if err := w.svc.CheckAPIBindings(); err == nil || !strings.Contains(err.Error(), "BindControl") {
		t.Fatalf("NoLinks bound as the control connections: %v", err)
	}
}
