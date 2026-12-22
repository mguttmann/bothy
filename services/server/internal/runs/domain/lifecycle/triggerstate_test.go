// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"go/ast"
	"go/parser"
	"go/token"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// TestTriggerStateMapping checks the mapping of 09 6 (brief note 4) for every pair of states:
// the run events that move trigger_state and the ones that leave it unchanged.
func TestTriggerStateMapping(t *testing.T) {
	if got := lifecycle.TriggerOnOpen(); got != (lifecycle.TriggerChange{State: trigger.TriggerStateReceived}) {
		t.Errorf("TriggerOnOpen() = %v, want received without reason", got)
	}
	q, r, w := lifecycle.StateQueued, lifecycle.StateRunning, lifecycle.StateWaitingInput
	c, f, x := lifecycle.StateCompleted, lifecycle.StateFailed, lifecycle.StateCancelled
	working := lifecycle.TriggerChange{State: trigger.TriggerStateWorking}
	done := lifecycle.TriggerChange{State: trigger.TriggerStateDone}
	failed := lifecycle.TriggerChange{State: trigger.TriggerStateFailed, Reason: "stale"}
	cancelled := lifecycle.TriggerChange{State: trigger.TriggerStateCancelled, Reason: "stale"}
	want := map[[2]lifecycle.State]lifecycle.TriggerChange{
		{q, r}: working, {w, r}: working,
		{r, c}: done, {w, c}: done,
		{q, f}: failed, {r, f}: failed, {w, f}: failed,
		{q, x}: cancelled, {r, x}: cancelled, {w, x}: cancelled,
	}
	for _, from := range lifecycle.States() {
		for _, to := range lifecycle.States() {
			got, ok := lifecycle.TriggerOnTransition(from, to, "stale")
			exp, wantOK := want[[2]lifecycle.State{from, to}]
			if ok != wantOK || got != exp {
				t.Errorf("TriggerOnTransition(%s, %s) = %v, %v; want %v, %v", from, to, got, ok, exp, wantOK)
			}
		}
	}
	// running -> waiting_input is allowed but leaves trigger_state at working.
	if !lifecycle.CanTransition(r, w) {
		t.Fatal("running -> waiting_input must be an allowed transition")
	}
	// Without a reason the change to working or done carries none, whatever the caller passes.
	if got, _ := lifecycle.TriggerOnTransition(q, r, ""); got != working {
		t.Errorf("queued -> running without reason = %v", got)
	}
}

// triggerStateConstants parses the file of the trigger package that declares the trigger.State
// constants and returns their non-empty values, so a constant added without a row in 09 6 fails the
// test.
func triggerStateConstants(t *testing.T) []string {
	t.Helper()
	var out []string
	for _, name := range []string{filepath.Join("..", "trigger", "trigger_reasons.go")} {
		file, err := parser.ParseFile(token.NewFileSet(), name, nil, 0)
		if err != nil {
			t.Fatal(err)
		}
		for _, decl := range file.Decls {
			gen, ok := decl.(*ast.GenDecl)
			if !ok || gen.Tok != token.CONST {
				continue
			}
			for _, spec := range gen.Specs {
				vs := spec.(*ast.ValueSpec)
				if id, ok := vs.Type.(*ast.Ident); !ok || id.Name != "State" {
					continue
				}
				for _, v := range vs.Values {
					s, err := strconv.Unquote(v.(*ast.BasicLit).Value)
					if err != nil {
						t.Fatal(err)
					}
					if s != "" {
						out = append(out, s)
					}
				}
			}
		}
	}
	return out
}

// TestTriggerStatesMatchSpec compares the TriggerState constants with the rows of the table of
// 09 6 of this repository: every constant is a row and every row is a constant.
func TestTriggerStatesMatchSpec(t *testing.T) {
	var spec []string
	for _, cells := range specTable(t, "## 6. ") {
		spec = append(spec, cells[0])
	}
	consts := triggerStateConstants(t)
	sort.Strings(spec)
	sort.Strings(consts)
	if strings.Join(spec, ",") != strings.Join(consts, ",") {
		t.Fatalf("09 6 states %v differ from the TriggerState constants %v", spec, consts)
	}
}
