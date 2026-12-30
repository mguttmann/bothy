// SPDX-License-Identifier: Apache-2.0

// Package domain holds the rules of the cloud agents without storage: the states of a cloud
// session (docs/spec/28-cloud-agents.md section 10) and the resolution of a place (section 16).
package domain

// The run states and actors a state of a cloud session can have.
const (
	runQueued    = "queued"
	runRunning   = "running"
	runCompleted = "completed"
	runFailed    = "failed"
	runCancelled = "cancelled"

	ActorNobody = "nobody"
	ActorOwner  = "owner"
)

// State is one row of the table of 28 section 10.
type State struct {
	Name, RunState, Actor string
}

// Open reports whether the run of the state has not ended.
func (s State) Open() bool { return s.RunState == runQueued || s.RunState == runRunning }

// states is the table of 28 section 10, in its order, and StateUnknown at the end;
// TestStates_MatchTheChapter holds it, the contract and the check of the table together.
var states = []State{
	{"waiting_place", runQueued, ActorNobody},
	{"waiting_account", runQueued, ActorNobody},
	{"account_blocked", runQueued, ActorOwner},
	{"clock_unknown", runQueued, ActorOwner},
	{"starts_paused", runQueued, ActorOwner},
	{"not_prepared", runFailed, ActorOwner},
	{"launching", runRunning, ActorNobody},
	{"launch_failed", runFailed, ActorOwner},
	{"unknown_dialog", runFailed, ActorOwner},
	{"starting", runRunning, ActorNobody},
	{"working", runRunning, ActorNobody},
	{"sending", runRunning, ActorNobody},
	{"message_unclear", runRunning, ActorOwner},
	{"unreadable", runRunning, ActorNobody},
	{"settling", runRunning, ActorNobody},
	{"importing", runRunning, ActorNobody},
	{"waiting_agent", runRunning, ActorNobody},
	{"client_missing", runRunning, ActorOwner},
	{"limit_reached", runRunning, ActorNobody},
	{"login_expired", runRunning, ActorOwner},
	{"paid_usage_on", runRunning, ActorOwner},
	{"machine_lost", runRunning, ActorNobody},
	{"finished", runCompleted, ActorNobody},
	{"finished_without_marker", runCompleted, ActorNobody},
	{"import_failed", runFailed, ActorOwner},
	{"limit_too_long", runFailed, ActorOwner},
	{"records_broken", runFailed, ActorOwner},
	{"result_refused", runFailed, ActorOwner},
	{"stopping", runCancelled, ActorNobody},
	{"stopped", runCancelled, ActorNobody},
	{"platform_tools", runFailed, ActorOwner},
	{"out_of_time", runFailed, ActorOwner},
	{StateUnknown, runRunning, ActorNobody},
}

const (
	// StateMessageUnclear is the state in which the owner decides about a message.
	StateMessageUnclear = "message_unclear"
	// StateUnknown stands for a state of a newer service that this server does not know.
	StateUnknown = "unknown"
)

// StateOf returns the state with this name; ok is false for an unknown one.
func StateOf(name string) (s State, ok bool) {
	for _, s := range states {
		if s.Name == name {
			return s, true
		}
	}
	return State{}, false
}

// StatesWhere returns the names of the states that match; a nil open and an empty actor match all.
func StatesWhere(open *bool, actor string) []string {
	out := []string{}
	for _, s := range states {
		if (open == nil || s.Open() == *open) && (actor == "" || s.Actor == actor) {
			out = append(out, s.Name)
		}
	}
	return out
}
