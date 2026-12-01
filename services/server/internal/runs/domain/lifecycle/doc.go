// SPDX-License-Identifier: Apache-2.0

// Package lifecycle holds the rules of a run between its opening and its end (09 sections 5 and 6):
//
//   - State and CanTransition are the run state machine of 03 runs: the allowed transitions, the
//     active states of the one-active-run-per-thread index and the end states.
//   - ReasonTable is the reason table of 09 5.2 plus user_disabled, with the state and the setter
//     of every code; ValidateServerReason checks a reason the server sets, NormalizeAdapterReason
//     turns a reason an adapter reports into the stored one.
//   - TriggerOnOpen and TriggerOnTransition map the opening and every transition of a run to the
//     trigger state of its triggering message (09 6).
//   - The decisions of a finish, a cancel request, the hold of an invocation, the stall check, the
//     wait reasons, an answer with run_id, the follow-ups of a run and their settlement at its end,
//     the session mode of an invocation and the plan of the run context.
//
// It builds on the trigger vocabulary (package trigger) and the field errors (package field) and
// imports nothing else of runs; like every domain package it has no I/O, no clock and no context.
package lifecycle
