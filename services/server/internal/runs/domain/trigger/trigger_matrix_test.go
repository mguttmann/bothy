// SPDX-License-Identifier: Apache-2.0

package trigger_test

import (
	"fmt"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// TestDecide_AG02_SwitchMatrix is AG-02: every combination of the five switches of 09 3.3 x main
// thread and thread x the mention variants gives exactly the candidate of 09 3.4. The expected
// result is an oracle written here from the 03 channels "Mention rule" and the part of the guest
// rule of 09 3.6 that runs decides (allowed, organization; the agent's write is agent.invoke's) as
// plain boolean expressions; it calls no production helper.
func TestDecide_AG02_SwitchMatrix(t *testing.T) {
	variants := []struct {
		name     string
		mentions []trigger.AgentFacts
	}{
		{"none", nil},
		{"operator", []trigger.AgentFacts{lotse()}},
		{"eligible guest", []trigger.AgentFacts{texter()}},
		{"personal guest with write", []trigger.AgentFacts{assistent()}},
		{"two agents", []trigger.AgentFacts{lotse(), texter()}},
	}
	type expect struct {
		outcome   trigger.Outcome
		agent     ids.ID
		guest     bool
		mentioned bool
		reason    trigger.Reason
		newThread bool
	}
	count := 0
	for bits := 0; bits < 32; bits++ {
		sw := trigger.Switches{
			RequireMention:       bits&1 != 0,
			ThreadRequireMention: bits&2 != 0,
			FreeResponse:         bits&4 != 0,
			AutoThread:           bits&8 != 0,
			AllowMentionedAgents: bits&16 != 0,
		}
		for _, main := range []bool{true, false} {
			for _, v := range variants {
				// The oracle.
				var want expect
				ruleMet := sw.FreeResponse || (main && !sw.RequireMention) || (!main && !sw.ThreadRequireMention)
				switch v.name {
				case "none":
					if ruleMet {
						want = expect{outcome: trigger.OutcomeInvoke, agent: lotseID}
					}
				case "operator":
					want = expect{outcome: trigger.OutcomeInvoke, agent: lotseID, mentioned: true}
				case "eligible guest":
					if sw.AllowMentionedAgents {
						want = expect{outcome: trigger.OutcomeInvoke, agent: texterID, mentioned: true, guest: true}
					} else {
						want = expect{outcome: trigger.OutcomeReject, reason: trigger.ReasonAgentNotAllowedHere}
					}
				case "personal guest with write":
					want = expect{outcome: trigger.OutcomeReject, reason: trigger.ReasonAgentNotAllowedHere}
				case "two agents":
					want = expect{outcome: trigger.OutcomeReject, reason: trigger.ReasonMultipleAgentsMentioned}
				}
				want.newThread = want.outcome == trigger.OutcomeInvoke && main && sw.AutoThread

				name := fmt.Sprintf("%+v/main=%v/%s", sw, main, v.name)
				t.Run(name, func(t *testing.T) {
					in := mainMsg()
					if !main {
						in = threadMsg()
					}
					in.Switches = sw
					in.Mentioned = v.mentions
					d := mustDecide(t, in)
					got := expect{outcome: d.Outcome, guest: d.Guest, mentioned: d.Mentioned, reason: d.Reason, newThread: d.NewThread != nil}
					if d.Agent != nil {
						got.agent = d.Agent.ID
					}
					if got != want {
						t.Fatalf("got %+v, want %+v", got, want)
					}
					if want.outcome == trigger.OutcomeInvoke && d.Check != trigger.CheckInvoke {
						t.Fatalf("invoke without CheckInvoke: %+v", d)
					}
				})
				count++
			}
		}
	}
	if count != 32*2*len(variants) {
		t.Fatalf("matrix covered %d cases", count)
	}
}
