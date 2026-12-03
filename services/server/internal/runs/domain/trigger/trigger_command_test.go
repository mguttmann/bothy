// SPDX-License-Identifier: Apache-2.0

package trigger_test

import (
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// TestDecideCommand is 09 10.4: a control command goes to the agent at once, a model command
// during a run is rejected with run_active.
func TestDecideCommand(t *testing.T) {
	base := func() trigger.CommandTrigger {
		return trigger.CommandTrigger{CommandID: commandID, ThreadID: threadT, Owner: lotse()}
	}
	for name, run := range map[string]*trigger.ActiveRun{
		"no run":             nil,
		"run of the owner":   {RunID: runR, AgentID: lotseID},
		"run of other agent": {RunID: runR, AgentID: texterID},
	} {
		t.Run("control/"+name, func(t *testing.T) {
			in := base()
			in.Control, in.ActiveRun = true, run
			d, err := trigger.DecideCommand(in)
			if err != nil {
				t.Fatal(err)
			}
			if d.Outcome != trigger.OutcomeControl || d.Check != trigger.CheckInvoke || d.Step != trigger.StepCommand ||
				d.Agent == nil || d.Agent.ID != lotseID || !d.RunID.IsZero() || d.CommandID != commandID ||
				d.TriggerKind != trigger.TriggerKindCommand {
				t.Fatalf("got %+v, want control with CheckInvoke and no follow-up", d)
			}
		})
		t.Run("model/"+name, func(t *testing.T) {
			in := base()
			in.ActiveRun = run
			d, err := trigger.DecideCommand(in)
			if err != nil {
				t.Fatal(err)
			}
			if run != nil {
				if d.Outcome != trigger.OutcomeReject || d.Reason != trigger.ReasonRunActive || d.Check != trigger.CheckNone || d.Agent != nil {
					t.Fatalf("got %+v, want reject run_active", d)
				}
				return
			}
			if d.Outcome != trigger.OutcomeInvoke || d.Check != trigger.CheckInvoke || d.TriggerKind != "command" ||
				d.CommandID != commandID || d.Agent == nil || d.Agent.ID != lotseID || !d.TriggerMessageID.IsZero() {
				t.Fatalf("got %+v, want invoke of the command", d)
			}
		})
	}
	invalid := map[string]func(*trigger.CommandTrigger){
		"zero command":    func(in *trigger.CommandTrigger) { in.CommandID = ids.ID{} },
		"zero thread":     func(in *trigger.CommandTrigger) { in.ThreadID = ids.ID{} },
		"zero owner":      func(in *trigger.CommandTrigger) { in.Owner.ID = ids.ID{} },
		"unknown billing": func(in *trigger.CommandTrigger) { in.Owner.BillingMode = "" },
		"zero run id":     func(in *trigger.CommandTrigger) { in.ActiveRun = &trigger.ActiveRun{AgentID: lotseID} },
	}
	for name, mod := range invalid {
		t.Run("invalid/"+name, func(t *testing.T) {
			in := base()
			in.Control = true
			mod(&in)
			d, err := trigger.DecideCommand(in)
			wantInternal(t, err)
			if d != (trigger.Decision{}) {
				t.Fatalf("decision with error = %+v, want zero", d)
			}
		})
	}
}
