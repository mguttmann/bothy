// SPDX-License-Identifier: Apache-2.0

package trigger_test

import (
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

func invokeDecision(t *testing.T, active bool) trigger.Decision {
	t.Helper()
	in := threadMsg()
	in.ThreadOperator.Active = active
	d := mustDecide(t, in)
	if d.Outcome != trigger.OutcomeInvoke {
		t.Fatalf("setup: %+v", d)
	}
	return d
}

// TestSettle is 09 3.4 step 7 and D-M2-04-3: allow gives received, a denial gives failed with the
// mapped reason, none and reject ignore the verdict, commands keep trigger_state NULL.
func TestSettle(t *testing.T) {
	settle := func(t *testing.T, d trigger.Decision, v trigger.Verdict) trigger.Settlement {
		t.Helper()
		s, err := trigger.Settle(d, v)
		if err != nil {
			t.Fatalf("Settle: %v", err)
		}
		return s
	}
	t.Run("allow", func(t *testing.T) {
		s := settle(t, invokeDecision(t, true), trigger.Verdict{Allowed: true})
		if s != (trigger.Settlement{Accepted: true, State: trigger.TriggerStateReceived}) {
			t.Fatalf("got %+v", s)
		}
	})
	t.Run("allow follow-up", func(t *testing.T) {
		in := threadMsg()
		in.ActiveRun = &trigger.ActiveRun{RunID: runR, AgentID: lotseID}
		s := settle(t, mustDecide(t, in), trigger.Verdict{Allowed: true})
		if s != (trigger.Settlement{Accepted: true, State: trigger.TriggerStateReceived}) {
			t.Fatalf("got %+v", s)
		}
	})
	mapping := []struct {
		deny   string
		active bool
		want   trigger.Reason
	}{
		{string(auditing.ReasonAgentNotReachable), false, trigger.ReasonAgentDisabled},
		{string(auditing.ReasonAgentNotReachable), true, trigger.ReasonAgentNotAllowedHere},
		{string(auditing.ReasonLevelInsufficient), true, trigger.ReasonNoTriggerRight},
		{string(auditing.ReasonNoGrant), true, trigger.ReasonNoTriggerRight},
		{string(auditing.ReasonBillingModePersonalNotHolder), true, trigger.ReasonBillingModePersonalNotHolder},
		{string(auditing.ReasonProjectNotReady), true, trigger.ReasonProjectNotReady},
		{string(auditing.ReasonRunActiveOtherAgent), true, trigger.ReasonRunActiveOtherAgent},
		{"tool_class_owner_only", true, "tool_class_owner_only"},
		{"dev_environment_not_ready", true, "dev_environment_not_ready"},
		{"channel_read_only", true, "channel_read_only"},
	}
	for _, m := range mapping {
		t.Run("deny/"+m.deny, func(t *testing.T) {
			s := settle(t, invokeDecision(t, m.active), trigger.Verdict{Reason: m.deny})
			if s != (trigger.Settlement{State: trigger.TriggerStateFailed, Reason: m.want}) {
				t.Fatalf("got %+v, want failed/%q", s, m.want)
			}
		})
	}
	t.Run("none ignores the verdict", func(t *testing.T) {
		in := mainMsg()
		in.Origin = trigger.OriginAgent
		for _, v := range []trigger.Verdict{{Allowed: true}, {Reason: "no_grant"}, {}} {
			if s := settle(t, mustDecide(t, in), v); s != (trigger.Settlement{}) {
				t.Fatalf("got %+v", s)
			}
		}
	})
	t.Run("reject ignores the verdict", func(t *testing.T) {
		in := mainMsg()
		in.Mentioned = []trigger.AgentFacts{lotse(), texter()}
		for _, v := range []trigger.Verdict{{Allowed: true}, {Reason: "no_grant"}, {}} {
			s := settle(t, mustDecide(t, in), v)
			if s != (trigger.Settlement{State: trigger.TriggerStateFailed, Reason: trigger.ReasonMultipleAgentsMentioned}) {
				t.Fatalf("got %+v", s)
			}
		}
	})
	t.Run("commands keep trigger_state NULL", func(t *testing.T) {
		cmd := trigger.CommandTrigger{CommandID: commandID, ThreadID: threadT, Owner: lotse()}
		d, err := trigger.DecideCommand(cmd)
		if err != nil {
			t.Fatal(err)
		}
		if s := settle(t, d, trigger.Verdict{Allowed: true}); s != (trigger.Settlement{Accepted: true}) {
			t.Fatalf("allow: %+v", s)
		}
		if s := settle(t, d, trigger.Verdict{Reason: "no_grant"}); s != (trigger.Settlement{Reason: trigger.ReasonNoTriggerRight}) {
			t.Fatalf("deny: %+v", s)
		}
		cmd.ActiveRun = &trigger.ActiveRun{RunID: runR, AgentID: lotseID}
		d, err = trigger.DecideCommand(cmd)
		if err != nil {
			t.Fatal(err)
		}
		if s := settle(t, d, trigger.Verdict{Allowed: true}); s != (trigger.Settlement{Reason: trigger.ReasonRunActive}) {
			t.Fatalf("run_active: %+v", s)
		}
	})
	t.Run("errors", func(t *testing.T) {
		bad := map[string]struct {
			d trigger.Decision
			v trigger.Verdict
		}{
			"denial without reason":    {invokeDecision(t, true), trigger.Verdict{}},
			"rejection without reason": {trigger.Decision{Outcome: trigger.OutcomeReject}, trigger.Verdict{}},
			"invoke without candidate": {trigger.Decision{Outcome: trigger.OutcomeInvoke, Check: trigger.CheckInvoke}, trigger.Verdict{Allowed: true}},
			"unknown outcome":          {trigger.Decision{Outcome: 99}, trigger.Verdict{Allowed: true}},
		}
		for name, b := range bad {
			t.Run(name, func(t *testing.T) {
				s, err := trigger.Settle(b.d, b.v)
				wantInternal(t, err)
				if s != (trigger.Settlement{}) {
					t.Fatalf("settlement with error = %+v", s)
				}
			})
		}
	})
}
