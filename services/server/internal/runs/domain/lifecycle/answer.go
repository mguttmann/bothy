// SPDX-License-Identifier: Apache-2.0

package lifecycle

import (
	"errors"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// AnswerRun is the part of a runs row the answer check reads (M2-19): the run an
// agent names in MessageCreate.run_id.
type AnswerRun struct {
	ID, ThreadID, AgentID ids.ID
	State                 State
	// Reason is runs.state_reason and FinishedAt runs.finished_at; CancelRequested reports a stored
	// cancel request (runs.cancel_requested_at). Only ResultVerdict reads them.
	Reason          string
	FinishedAt      time.Time
	CancelRequested bool
}

// The verdicts of AnswerVerdict other than nil.
var (
	// ErrAnswerRunMismatch: the run is unknown, belongs to another thread or to another agent.
	// The caller answers 400 validation_failed with pointer /run_id and errors[].code
	// run_mismatch, with one detail for every case, so run_id cannot probe runs outside the
	// authorized thread (05 rule 1.2).
	ErrAnswerRunMismatch = errors.New("runs: run_id does not name a run of the calling agent in this thread")
	// ErrAnswerRunNotActive: the own run of this thread is in an end state; the caller answers
	// 409 conflict with reason run_not_active.
	ErrAnswerRunNotActive = errors.New("runs: the run of run_id has ended")
	// ErrResultRefused: the own run of this thread may not speak through a result (now); the caller
	// answers 409 conflict with reason run_result_refused.
	ErrResultRefused = errors.New("runs: the run of result_of_run_id is active, was stopped or ended too long ago")
)

// ResultMaxAge is how long after the end of a run its result is accepted, and so its invocation
// token (CA-TEAM-RESULT): what a cloud order needs at most with the limits of 28 section 12, that
// is 8 days of waiting for its account (cloud.limit_wait_longest), four steps of 4 hours
// (cloud.order_stop_after for preparing, launching, working and importing) and twice an hour for
// the stop (cloud.stop_longest), rounded up to whole days.
const ResultMaxAge = 9 * 24 * time.Hour

// resultReasons are the reasons of 09 5.2 with which a run ended although nobody and no rule stopped
// it: an error of the work, or the adapter or its connection went away. Every other reason, also one
// added later, refuses a result.
var resultReasons = []string{
	RunReasonInterrupted, RunReasonStale, RunReasonRuntimeError, RunReasonAdapterError, RunReasonRuntimeNotAuthenticated,
	RunReasonAdapterStopped, RunReasonUsageLimited,
}

// ResultVerdict decides whether a message of agentID in threadID may bring the result of run
// (MessageCreate.result_of_run_id, CA-TEAM-RESULT). tokenRun is the ended run whose invocation
// token the request carried, nil for none. Run, token, agent and thread come first
// (ErrAnswerRunMismatch); a run of the agent that is active, had a cancel request, ended for a
// reason outside resultReasons or more than ResultMaxAge before now is ErrResultRefused.
func ResultVerdict(run AnswerRun, found bool, agentID, threadID ids.ID, tokenRun *ids.ID, now time.Time) error {
	if !found || run.ThreadID != threadID || run.AgentID != agentID {
		return ErrAnswerRunMismatch
	}
	if !run.State.Ended() {
		return ErrResultRefused
	}
	if tokenRun == nil || *tokenRun != run.ID {
		return ErrAnswerRunMismatch
	}
	if run.CancelRequested || (run.State != StateCompleted && !slices.Contains(resultReasons, run.Reason)) ||
		now.Sub(run.FinishedAt) > ResultMaxAge {
		return ErrResultRefused
	}
	return nil
}

// AnswerVerdict decides whether an agent message of agentID in threadID may name run (found is
// false for an unknown id). Ownership and thread come first, the state second: only the own run
// of this thread can be ErrAnswerRunNotActive. Active means queued, running or waiting_input
// (State.Active, R-DM-14). It returns nil for an own active run.
//
// Example:
//
//	AnswerVerdict(run, true, run.AgentID, run.ThreadID) // nil while run.State is running
func AnswerVerdict(run AnswerRun, found bool, agentID, threadID ids.ID) error {
	if !found || run.ThreadID != threadID || run.AgentID != agentID {
		return ErrAnswerRunMismatch
	}
	if !run.State.Active() {
		return ErrAnswerRunNotActive
	}
	return nil
}
