// SPDX-License-Identifier: Apache-2.0

package token_test

import (
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// TestActingForVerdict covers Design note 3 b to d of M2-14: every binding that does not match
// the token is invalid with zero IDs, an active run is bound and an ended run is run_inactive,
// both naming the triggering person, the run, its thread and the jti.
func TestActingForVerdict(t *testing.T) {
	t.Parallel()
	agent, alex, run, thread, jti := ids.New(), ids.New(), ids.New(), ids.New(), ids.New()
	claims := token.InvocationClaims{Aud: agent.String(), Sub: alex.String(), Jti: jti.String(),
		TriggerKind: string(trigger.TriggerMessage), RunID: run.String(), MessageID: ids.New().String(), ThreadID: thread.String()}
	binding := token.RunBinding{ID: run, AgentID: agent, TriggeredBy: alex, ThreadID: thread, State: string(lifecycle.StateRunning)}
	bound := func(s token.ActingForStatus) token.ActingForResult {
		return token.ActingForResult{Status: s, UserID: alex, RunID: run, ThreadID: thread, JTI: jti.String()}
	}
	invalid := token.ActingForResult{Status: token.ActingForInvalid}

	type tc struct {
		claims  token.InvocationClaims
		binding token.RunBinding
		found   bool
		want    token.ActingForResult
	}
	with := func(f func(*token.InvocationClaims, *token.RunBinding)) (token.InvocationClaims, token.RunBinding) {
		c, b := claims, binding
		f(&c, &b)
		return c, b
	}
	cases := map[string]tc{}
	add := func(name string, found bool, want token.ActingForResult, f func(*token.InvocationClaims, *token.RunBinding)) {
		c, b := with(f)
		cases[name] = tc{claims: c, binding: b, found: found, want: want}
	}
	add("no run", false, invalid, func(_ *token.InvocationClaims, b *token.RunBinding) { *b = token.RunBinding{} })
	add("no run with a row", false, invalid, func(*token.InvocationClaims, *token.RunBinding) {})
	add("other agent", true, invalid, func(_ *token.InvocationClaims, b *token.RunBinding) { b.AgentID = ids.New() })
	add("sub not triggered_by", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) { c.Sub = ids.New().String() })
	add("command sub not triggered_by", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) {
		c.TriggerKind, c.MessageID, c.CommandID, c.Sub = string(trigger.TriggerCommand), "", ids.New().String(), ids.New().String()
	})
	// An interaction or a follow-up of another person in the run names that person in sub; the
	// binding stays the run's triggering person (D-M2-15-30).
	add("interaction of another person", true, bound(token.ActingForBound), func(c *token.InvocationClaims, _ *token.RunBinding) {
		c.TriggerKind, c.MessageID, c.InteractionID, c.Sub = string(trigger.TriggerInteraction), "", ids.New().String(), ids.New().String()
	})
	add("follow-up of another person", true, bound(token.ActingForBound), func(c *token.InvocationClaims, _ *token.RunBinding) {
		c.TriggerKind, c.Sub = string(trigger.TriggerFollowup), ids.New().String()
	})
	add("interaction sub not canonical", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) {
		c.TriggerKind, c.MessageID, c.InteractionID, c.Sub = string(trigger.TriggerInteraction), "", ids.New().String(), "x"
	})
	add("other thread_id", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) { c.ThreadID = ids.New().String() })
	add("claims without run_id", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) {
		c.RunID, c.MessageID, c.CommandID, c.TriggerKind = "", "", ids.New().String(), string(trigger.TriggerAutocomplete)
	})
	add("run_id of another run", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) { c.RunID = ids.New().String() })
	add("run_id not canonical", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) { c.RunID = "not-a-uuid" })
	add("sub not canonical", true, invalid, func(c *token.InvocationClaims, _ *token.RunBinding) { c.Sub = "" })
	add("unknown state", true, invalid, func(_ *token.InvocationClaims, b *token.RunBinding) { b.State = "paused" })
	add("empty state", true, invalid, func(_ *token.InvocationClaims, b *token.RunBinding) { b.State = "" })
	add("zero agent", true, invalid, func(_ *token.InvocationClaims, b *token.RunBinding) { b.AgentID = ids.ID{} })
	for _, s := range []lifecycle.State{lifecycle.StateQueued, lifecycle.StateRunning, lifecycle.StateWaitingInput} {
		add(string(s), true, bound(token.ActingForBound), func(_ *token.InvocationClaims, b *token.RunBinding) { b.State = string(s) })
	}
	for _, s := range []lifecycle.State{lifecycle.StateCompleted, lifecycle.StateFailed, lifecycle.StateCancelled} {
		add(string(s), true, bound(token.ActingForRunInactive), func(_ *token.InvocationClaims, b *token.RunBinding) { b.State = string(s) })
	}
	for name, c := range cases {
		got := token.ActingForVerdict(c.claims, c.binding, c.found, agent)
		if got != c.want {
			t.Errorf("%s: ActingForVerdict = %+v, want %+v", name, got, c.want)
		}
	}
	if got := token.ActingForVerdict(claims, binding, true, ids.ID{}); got != invalid {
		t.Errorf("zero agent of the request: %+v, want invalid", got)
	}
}

// TestActingForStatus_Values pins the three values to those of kernel/actor (Design note 2).
func TestActingForStatus_Values(t *testing.T) {
	t.Parallel()
	for got, want := range map[token.ActingForStatus]string{
		token.ActingForBound: "bound", token.ActingForRunInactive: "run_inactive", token.ActingForInvalid: "invalid",
	} {
		if string(got) != want {
			t.Errorf("status %q, want %q", got, want)
		}
	}
}
