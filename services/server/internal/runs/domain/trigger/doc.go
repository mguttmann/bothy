// SPDX-License-Identifier: Apache-2.0

// Package trigger holds the rules of docs/spec/09-agents.md section 3 "Operator and trigger rules"
// as pure functions:
//
//   - Decide applies steps 1 to 6 of 09 3.4 and the voice rule of 09 13 to one new message and
//     returns exactly one outcome: no trigger, a rejection at acceptance with a reason code of
//     09 3.5, an invocation of one candidate (operator or guest, in the thread of the message or
//     in a new auto thread) or a follow-up to the active run of the thread.
//   - DecideCommand applies 09 10.4 to a command owned by an agent.
//   - Settle applies step 7: it turns the verdict of the agent.invoke (or run.followup.create)
//     check into the trigger state and its reason.
//
// It also names the vocabulary every other part of a run uses: the trigger kinds of 05 section 5
// (Kind), the rejection reasons of 09 3.5 (Reason) and the trigger states of 09 6 (State).
//
// Every permission fact is an input that the application layer gathers from authz, so the authz
// guard of agent.invoke stays the only place that decides permissions; these functions only
// choose the candidate and the reason a person sees. The package imports only the standard
// library and kernel-core; it has no I/O, no clock, no randomness, no context and never calls
// authorize (ADR 0017). The functions never mutate their input.
//
// Example:
//
//	d, err := trigger.Decide(in)
//	if err != nil {
//		return err // broken input: fail closed, nothing is invoked
//	}
//	if d.Check != trigger.CheckNone {
//		v := trigger.Verdict{Allowed: allowed, Reason: denyReason} // from authorize
//		s, err := trigger.Settle(d, v)
//		// s.State and s.Reason go to messages.trigger_state and trigger_state_reason
//	}
package trigger
