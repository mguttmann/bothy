// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"errors"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/messaging"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// The answer of a refused run_id (M2-19). runMismatchDetail equals
// messaging/domain.RunMismatchDetail, so a person's run_id and every refused run of an agent
// answer with the same body; the integration test TestAnswer_RunIDMismatch holds both equal.
const (
	runMismatchPointer = "/run_id"
	runMismatchCode    = "run_mismatch"
	runMismatchDetail  = "run_id does not name an active run of the calling agent in this thread"
	reasonRunNotActive = "run_not_active"
)

// The answers of a refused result_of_run_id (CA-TEAM-RESULT); resultMismatchDetail equals
// messaging/domain.ResultMismatchDetail.
const (
	resultMismatchPointer = "/result_of_run_id"
	resultMismatchDetail  = "result_of_run_id does not name the ended run of the calling agent in this thread whose invocation token the request carries"
	reasonResultRefused   = "run_result_refused"
)

// checkResult checks the ended run whose result an agent's message brings (result_of_run_id) inside
// the unit of work of the message, like checkAnswer: the run row under a shared lock, then
// lifecycle.ResultVerdict. Errors: 400 validation_failed on /result_of_run_id with run_mismatch, 409
// conflict with reason run_result_refused; the error of the repository otherwise.
func (s *runLifecycle) checkResult(ctx context.Context, ev messaging.MessagePosted) error {
	run, found, err := s.d.Repo.LockRunForAnswer(ctx, *ev.ResultOfRunID)
	if err != nil {
		return err
	}
	switch err := lifecycle.ResultVerdict(run, found, ev.AuthorID, ev.ThreadID, ev.EndedRunID, s.now()); {
	case err == nil:
		return nil
	case errors.Is(err, lifecycle.ErrResultRefused):
		return errs.New(errs.CodeConflict, "the run of result_of_run_id is active, was stopped or ended too long ago").WithReason(reasonResultRefused)
	default:
		return errs.New(errs.CodeValidationFailed, resultMismatchDetail).
			WithFields(errs.FieldError{Pointer: resultMismatchPointer, Code: runMismatchCode, Detail: resultMismatchDetail})
	}
}

// checkAnswer checks the run an agent's message names in run_id (M2-19) inside the
// unit of work of the message: the run row under a shared lock (LockRunForAnswer),
// then lifecycle.AnswerVerdict. It changes nothing on the run and writes no audit entry; the
// authorization of the message itself (message.create) already ran. Errors: 400
// validation_failed on /run_id with run_mismatch for an unknown run, a run of another thread or
// of another agent; 409 conflict with reason run_not_active for an ended own run; the error of
// the repository otherwise. Each error vetoes the unit, so nothing of the message is stored.
func (s *runLifecycle) checkAnswer(ctx context.Context, ev messaging.MessagePosted) error {
	run, found, err := s.d.Repo.LockRunForAnswer(ctx, *ev.RunID)
	if err != nil {
		return err
	}
	return answerError(lifecycle.AnswerVerdict(run, found, ev.AuthorID, ev.ThreadID))
}

// answerError maps the verdict of lifecycle.AnswerVerdict to the answer of run_id; the card check
// of AttachCard (M2-15) uses it too, so a card and a text answer refuse a run_id alike.
func answerError(verdict error) error {
	switch err := verdict; {
	case err == nil:
		return nil
	case errors.Is(err, lifecycle.ErrAnswerRunMismatch):
		return errs.New(errs.CodeValidationFailed, runMismatchDetail).
			WithFields(errs.FieldError{Pointer: runMismatchPointer, Code: runMismatchCode, Detail: runMismatchDetail})
	case errors.Is(err, lifecycle.ErrAnswerRunNotActive):
		return errs.New(errs.CodeConflict, "the run of run_id has ended").WithReason(reasonRunNotActive)
	default:
		return errs.New(errs.CodeInternalError, "runs: an unknown verdict of the answer check")
	}
}
