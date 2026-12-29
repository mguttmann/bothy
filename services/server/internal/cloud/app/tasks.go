// SPDX-License-Identifier: Apache-2.0

package app

import (
	"bytes"
	"context"
	"crypto/sha256"
	"slices"
	"strings"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// taskActions are the actions that start a task of each kind (28 section 17.8).
var taskActions = map[string]authorize.Action{
	cloud.TaskActivate: authorize.ActionCloudAccountActivate,
	cloud.TaskRemove:   authorize.ActionCloudAccountRemove,
	cloud.TaskSignIn:   authorize.ActionCloudAccountSignIn,
	cloud.TaskAdd:      authorize.ActionCloudAccountSignIn,
}

// maxAnswer is the longest code of the owner in bytes.
const maxAnswer = 2048

// StartAccountTask implements cloud.Overview.
func (s *Service) StartAccountTask(ctx context.Context, kind string, account ids.ID, label string) (cloud.AccountTask, error) {
	var out cloud.AccountTask
	act := taskActions[kind]
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, act, instance); err != nil {
			return err
		}
		if err := s.checkTarget(ctx, kind, account, label); err != nil {
			return err
		}
		if err := s.d.Repo.LockSettings(ctx); err != nil {
			return err
		}
		now := s.d.Clock.Now()
		if err := s.d.Repo.ReplaceAccountTask(ctx, kind, account, now); err != nil {
			return err
		}
		out = cloud.AccountTask{ID: ids.New(), Kind: kind, AccountID: account, Label: label, State: cloud.TaskWaiting,
			CreatedAt: now, ExpiresAt: now.Add(s.cfg.TaskMaxAge), UpdatedAt: now}
		if err := s.d.Repo.AddAccountTask(ctx, out); err != nil {
			return err
		}
		return s.recordTask(ctx, act, out)
	})
	return out, err
}

// checkTarget checks the account of a task, or the label of the one to add.
func (s *Service) checkTarget(ctx context.Context, kind string, account ids.ID, label string) error {
	if kind == cloud.TaskAdd {
		if strings.Contains(label, "@") {
			return invalid("/label", "a name and no address")
		}
		return checkText("/label", label)
	}
	_, found, err := s.d.Repo.Account(ctx, account)
	if err == nil && !found {
		err = notFound()
	}
	return err
}

// AccountTasks implements cloud.Overview.
func (s *Service) AccountTasks(ctx context.Context) ([]cloud.AccountTask, error) {
	if err := s.check(ctx, authorize.ActionCloudAccountRead, instance); err != nil {
		return nil, err
	}
	out, err := s.d.Repo.AccountTasks(ctx, s.pageSize(s.cfg.PageSizeMax))
	now := s.d.Clock.Now()
	for i := range out {
		s.present(&out[i], now)
	}
	return out, err
}

// AnswerAccountTask implements cloud.Overview. The code leaves this function only into s.answers.
func (s *Service) AnswerAccountTask(ctx context.Context, id ids.ID, answer string) (cloud.AccountTask, error) {
	var out cloud.AccountTask
	now := s.d.Clock.Now()
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, authorize.ActionCloudAccountTaskAnswer, instance); err != nil {
			return err
		}
		if !printable(answer) {
			return invalid("/answer", "only printable characters without spaces")
		}
		var err error
		if out, err = s.lockedTask(ctx, id, now); err != nil {
			return err
		}
		if err := waitsForAnswer(out, now); err != nil {
			return err
		}
		out.Answers++
		out.UpdatedAt = now
		if err := s.d.Repo.PutAccountTask(ctx, out); err != nil {
			return err
		}
		return s.recordTask(ctx, authorize.ActionCloudAccountTaskAnswer, out)
	})
	if err != nil {
		return cloud.AccountTask{}, err
	}
	until := slices.MinFunc([]time.Time{now.Add(s.cfg.AnswerMaxAge), out.LinkExpiresAt, out.ExpiresAt}, time.Time.Compare)
	s.answers.put(id, heldAnswer{link: out.Link, code: answer, until: until}, now)
	out.AnswerReady = true
	return out, nil
}

// waitsForAnswer refuses a code nobody could use now.
func waitsForAnswer(t cloud.AccountTask, now time.Time) error {
	if t.State != cloud.TaskLink || !now.Before(t.LinkExpiresAt) {
		return conflict(cloud.ReasonNoLink, "no link waits for an answer")
	}
	if t.AnswerReady {
		return conflict(cloud.ReasonAnswerGiven, "the answer waits for the service")
	}
	return nil
}

// TakeAnswer implements cloud.Reports.
func (s *Service) TakeAnswer(ctx context.Context, id ids.ID) (string, error) {
	var code string
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, authorize.ActionCloudAccountTaskTake, instance); err != nil {
			return err
		}
		now := s.d.Clock.Now()
		t, err := s.lockedTask(ctx, id, now)
		if err != nil {
			return err
		}
		if t.ServiceID != caller(ctx).ID {
			return notFound()
		}
		held, ok := s.answers.get(id, t.Link, now)
		if t.State != cloud.TaskLink || !ok {
			return conflict(cloud.ReasonNoAnswer, "no answer waits")
		}
		code = held
		t.UsedLinks = append(t.UsedLinks, linkHash(t.Link))
		t.State, t.Link, t.LinkExpiresAt, t.UpdatedAt = cloud.TaskChecking, "", time.Time{}, now
		if err := s.d.Repo.PutAccountTask(ctx, t); err != nil {
			return err
		}
		return s.recordTask(ctx, authorize.ActionCloudAccountTaskTake, t)
	})
	if err != nil {
		return "", err
	}
	s.answers.drop(id)
	return code, nil
}

// Services implements cloud.Overview.
func (s *Service) Services(ctx context.Context) ([]cloud.ServiceState, error) {
	if err := s.check(ctx, authorize.ActionCloudAccountRead, instance); err != nil {
		return nil, err
	}
	return s.d.Repo.Services(ctx)
}

// openTasks are the tasks the calling service can do, without their link.
func (s *Service) openTasks(ctx context.Context) ([]cloud.AccountTask, error) {
	now := s.d.Clock.Now()
	out, err := s.d.Repo.OpenAccountTasks(ctx, caller(ctx).ID, now)
	for i := range out {
		s.present(&out[i], now)
		out[i].Link = ""
	}
	return out, err
}

// reportTask stores what the calling service says about a task. The first report binds the task to
// the service; a repeated one and one that the end overtook change nothing.
func (s *Service) reportTask(ctx context.Context, at string, r cloud.AccountTaskReport, now time.Time) error {
	if err := checkTask(at, r, now); err != nil {
		return err
	}
	t, found, err := s.d.Repo.AccountTask(ctx, r.ID)
	if err != nil {
		return err
	}
	me := caller(ctx).ID
	if !found || (!t.ServiceID.IsZero() && t.ServiceID != me) {
		return invalid(at+"/id", "no task of this service")
	}
	if t.State == r.State && (r.State != cloud.TaskLink || r.Link == t.Link) {
		return nil
	}
	t.ServiceID, t.UpdatedAt = me, now
	if r.State == cloud.TaskLink {
		return s.linkTask(ctx, at, t, r, now)
	}
	if t.State == cloud.TaskDone || t.State == cloud.TaskRefused {
		return invalid(at+"/state", "the task is over")
	}
	if t.Kind == cloud.TaskAdd && !r.AccountID.IsZero() {
		t.AccountID = r.AccountID
	}
	t.State, t.Code, t.Link, t.LinkExpiresAt = r.State, "", "", time.Time{}
	if r.State == cloud.TaskRefused {
		t.Code = r.Code
	}
	return s.d.Repo.PutAccountTask(ctx, t)
}

// linkTask stores a new link of a sign-in. One whose code was taken changes nothing, one after the last allowed code ends the task.
func (s *Service) linkTask(ctx context.Context, at string, t cloud.AccountTask, r cloud.AccountTaskReport, now time.Time) error {
	if t.Kind != cloud.TaskSignIn && t.Kind != cloud.TaskAdd {
		return invalid(at+"/state", "this task has no link")
	}
	if s.present(&t, now); t.State == cloud.TaskDone || t.State == cloud.TaskRefused {
		return invalid(at+"/state", "the task is over")
	}
	if slices.ContainsFunc(t.UsedLinks, func(h []byte) bool { return bytes.Equal(h, linkHash(r.Link)) }) {
		return nil
	}
	t.State, t.Link, t.LinkExpiresAt = cloud.TaskLink, r.Link, r.LinkExpiresAt
	if t.Answers >= s.cfg.TaskAnswers {
		t.State, t.Code, t.Link, t.LinkExpiresAt = cloud.TaskRefused, cloud.CodeTooManyAnswers, "", time.Time{}
	}
	return s.d.Repo.PutAccountTask(ctx, t)
}

// linkHash stands for a link that is used up; the link itself is deleted.
func linkHash(link string) []byte {
	h := sha256.Sum256([]byte(link))
	return h[:]
}

// lockedTask reads a task as it is now, behind the lock of the wishes, which every change of a task
// holds.
func (s *Service) lockedTask(ctx context.Context, id ids.ID, now time.Time) (cloud.AccountTask, error) {
	if err := s.d.Repo.LockSettings(ctx); err != nil {
		return cloud.AccountTask{}, err
	}
	t, found, err := s.d.Repo.AccountTask(ctx, id)
	if err == nil && !found {
		err = notFound()
	}
	s.present(&t, now)
	return t, err
}

// present fills what the database does not know: a task past its time is refused as expired, and
// whether an answer waits.
func (s *Service) present(t *cloud.AccountTask, now time.Time) {
	if t.State != cloud.TaskDone && t.State != cloud.TaskRefused && !now.Before(t.ExpiresAt) {
		t.State, t.Code, t.Link, t.LinkExpiresAt = cloud.TaskRefused, cloud.CodeExpired, "", time.Time{}
	}
	if t.State == cloud.TaskLink {
		_, t.AnswerReady = s.answers.get(t.ID, t.Link, now)
	}
}

// recordTask audits a change of a task, never its link or an answer.
func (s *Service) recordTask(ctx context.Context, act authorize.Action, t cloud.AccountTask) error {
	attrs := auditing.Attrs{"account_task_id": auditing.ID(t.ID), "kind": auditing.Code(t.Kind)}
	if !t.AccountID.IsZero() {
		attrs["account_id"] = auditing.ID(t.AccountID)
	}
	return s.record(ctx, act, instance, attrs)
}

// conflict is a 409 with a reason.
func conflict(reason, detail string) error {
	return errs.New(errs.CodeConflict, detail).WithReason(reason)
}

// printable reports whether s is a code: printable ASCII without spaces.
func printable(s string) bool {
	return s != "" && len(s) <= maxAnswer && strings.IndexFunc(s, func(r rune) bool { return r <= ' ' || r > '~' }) < 0
}
