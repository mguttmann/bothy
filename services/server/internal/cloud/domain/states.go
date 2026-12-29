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

// states is the table of 28 section 10, in its order; TestStates_MatchTheChapter holds it.
var states = []State{
	{"waiting_place", runQueued, ActorNobody},
	{"waiting_account", runQueued, ActorNobody},
	{"starts_paused", runQueued, ActorOwner},
	{"launching", runRunning, ActorNobody},
	{"launch_failed", runFailed, ActorOwner},
	{"unknown_dialog", runFailed, ActorOwner},
	{"starting", runRunning, ActorNobody},
	{"working", runRunning, ActorNobody},
	{"sending", runRunning, ActorNobody},
	{"message_unclear", runRunning, ActorOwner},
	{"unreadable", runRunning, ActorNobody},
	{"settling", runRunning, ActorNobody},
	{"limit_reached", runRunning, ActorNobody},
	{"login_expired", runRunning, ActorOwner},
	{"machine_lost", runRunning, ActorNobody},
	{"finished", runCompleted, ActorNobody},
	{"finished_without_marker", runCompleted, ActorNobody},
	{"stopping", runCancelled, ActorNobody},
	{"stopped", runCancelled, ActorNobody},
	{"out_of_time", runFailed, ActorOwner},
}

// StateMessageUnclear is the state in which the owner decides about a message.
const StateMessageUnclear = "message_unclear"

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
