// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"encoding/json"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// TestSessionMode is the mode table of 09 9.1 (M2-12 design note 9): a guest run gives no
// session fields; no row gives new without agent_session; an unstarted row gives new with the
// row; a started row some run used gives resume; a started row no run used gives bind.
func TestSessionMode(t *testing.T) {
	t.Parallel()
	row := json.RawMessage(`{"id":"r"}`)
	for _, c := range []struct {
		name     string
		operator bool
		row      *lifecycle.SessionRow
		mode     lifecycle.SessionMode
		withRow  bool
	}{
		{"guest run", false, nil, lifecycle.SessionGuest, false},
		{"guest run with a row of the operator", false, &lifecycle.SessionRow{JSON: row, Started: true, Used: true}, lifecycle.SessionGuest, false},
		{"no row", true, nil, lifecycle.SessionNew, false},
		{"unstarted row", true, &lifecycle.SessionRow{JSON: row}, lifecycle.SessionNew, true},
		{"unstarted row a run used", true, &lifecycle.SessionRow{JSON: row, Used: true}, lifecycle.SessionNew, true},
		{"started and used", true, &lifecycle.SessionRow{JSON: row, Started: true, Used: true}, lifecycle.SessionResume, true},
		{"started and unused", true, &lifecycle.SessionRow{JSON: row, Started: true}, lifecycle.SessionBind, true},
	} {
		d := lifecycle.DecideSession(c.operator, c.row)
		if d.Mode != c.mode || (d.Row != nil) != c.withRow {
			t.Errorf("%s: %+v, want mode %s with row %v", c.name, d, c.mode, c.withRow)
		}
		if c.withRow && string(d.Row) != string(row) {
			t.Errorf("%s: row %s", c.name, d.Row)
		}
	}
}
