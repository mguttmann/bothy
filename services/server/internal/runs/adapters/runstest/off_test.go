// SPDX-License-Identifier: Apache-2.0

package runstest_test

import (
	"reflect"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/runs/adapters/runstest"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// TestOff_FillsEveryPartButTheCore: Off sets every collaborator outside the core and leaves the
// core ones nil, so app.New still names a core collaborator a world forgot.
func TestOff_FillsEveryPartButTheCore(t *testing.T) {
	t.Parallel()
	core := map[string]bool{"Repo": true, "UoW": true, "Authorizer": true, "Events": true, "Messages": true, "Threads": true,
		"Channels": true, "Agents": true, "Cursors": true, "Clock": true}
	v := reflect.ValueOf(runstest.Off(app.Deps{}))
	for i := range v.NumField() {
		name := v.Type().Field(i).Name
		if v.Field(i).IsNil() != core[name] {
			t.Errorf("Deps.%s: nil %v, want nil only for a core collaborator", name, v.Field(i).IsNil())
		}
	}
}
