// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"fmt"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Report implements cloud.Reports. A time ahead of the server's clock counts as now, so a fast
// clock of a service cannot block its own later reports.
func (s *Service) Report(ctx context.Context, r cloud.Report) (cloud.Answer, error) {
	var out cloud.Answer
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, authorize.ActionCloudReportSubmit, instance); err != nil {
			return err
		}
		var err error
		if out.Skipped, err = s.store(ctx, r); err != nil {
			return err
		}
		if out.AccountTasks, err = s.openTasks(ctx); err != nil {
			return err
		}
		if out.Settings, err = s.d.Repo.Settings(ctx); err != nil {
			return err
		}
		if out.PausedAccounts, err = s.d.Repo.PausedAccounts(ctx); err != nil {
			return err
		}
		if out.StopSessions, err = s.d.Repo.SessionsToStop(ctx); err != nil {
			return err
		}
		out.MessageAnswers, err = s.d.Repo.MessageAnswers(ctx)
		return err
	})
	return out, err
}

// CheckRun implements cloud.Reports (28 section 17.6).
func (s *Service) CheckRun(ctx context.Context, id ids.ID) (cloud.RunCheck, error) {
	if err := s.check(ctx, authorize.ActionCloudRunRead, instance); err != nil {
		return cloud.RunCheck{}, err
	}
	run, found, err := s.d.Runs.CloudRun(ctx, id, cloud.RunInput{})
	if err != nil {
		return cloud.RunCheck{}, err
	}
	if !found || !run.OwnersOnly {
		return cloud.RunCheck{}, notFound()
	}
	th, found, err := s.d.Structure.Thread(ctx, run.ThreadID)
	if err != nil {
		return cloud.RunCheck{}, err
	}
	if !found || th.Deleted {
		return cloud.RunCheck{}, notFound()
	}
	return cloud.RunCheck{RunID: id, ThreadID: run.ThreadID, ChannelID: th.ChannelID, Active: run.Active}, nil
}

// skipped collects the parts of a report that were not stored.
type skipped []errs.FieldError

// take turns the refusal of one part into an entry of the list; any other error stays one.
func (k *skipped) take(err error) error {
	if e, ok := errs.As(err); ok && e.Code == errs.CodeValidationFailed {
		*k = append(*k, e.Fields...)
		return nil
	}
	return err
}

// name is take for a check, which has no other error. It reports whether the check refused.
func (k *skipped) name(err error) bool {
	_ = k.take(err)
	return err != nil
}

// store writes the parts of a report inside the unit of work of Report and returns the ones it
// refused: one bad part must not keep the others, nor the wishes of the owner from the service.
// Reports that change something run one after the other through the lock of the wishes: two that
// name the same rows in another order, or move the active login, would lock each other out
// otherwise.
func (s *Service) store(ctx context.Context, r cloud.Report) ([]errs.FieldError, error) {
	now := s.d.Clock.Now()
	if len(r.Accounts)+len(r.RemovedAccounts)+len(r.Sessions)+len(r.Log)+len(r.AccountTasks) == 0 {
		return s.storeService(ctx, r, now, nil)
	}
	if err := s.d.Repo.LockSettings(ctx); err != nil {
		return nil, err
	}
	var bad skipped
	if err := s.storeAccounts(ctx, r, now, &bad); err != nil {
		return nil, err
	}
	for i, c := range r.Sessions {
		if err := s.reportSession(ctx, fmt.Sprintf("/sessions/%d", i), c, now, &bad); err != nil {
			return nil, err
		}
	}
	for i, e := range r.Log {
		if err := bad.take(s.reportLog(ctx, fmt.Sprintf("/log/%d", i), e, now)); err != nil {
			return nil, err
		}
	}
	for i, t := range r.AccountTasks {
		if err := bad.take(s.reportTask(ctx, fmt.Sprintf("/account_tasks/%d", i), t, now)); err != nil {
			return nil, err
		}
	}
	return s.storeService(ctx, r, now, bad)
}

// storeService stores what the service says about itself and adds the parts it refused to bad.
func (s *Service) storeService(ctx context.Context, r cloud.Report, now time.Time, bad skipped) ([]errs.FieldError, error) {
	if r.Version != "" && !domain.ValidVersion(r.Version) {
		bad.name(invalid("/service/version", "no version"))
		r.Version = ""
	}
	if r.ReportInterval < 0 || r.ReportInterval > maxInterval {
		bad.name(invalid("/service/report_interval_seconds", "1 second to one day"))
		r.ReportInterval = 0
	}
	if r.Alerts != nil {
		kept := []cloud.Alert{}
		for i, a := range r.Alerts {
			if bad.name(checkAlert(fmt.Sprintf("/alerts/%d", i), a)) {
				continue
			}
			a.Since = notAfter(a.Since, now)
			kept = append(kept, a)
		}
		r.Alerts = kept
	}
	return bad, s.d.Repo.PutService(ctx, caller(ctx).ID, r, now)
}

// removeAccounts removes accounts. One that the report also names as present stays.
func (s *Service) removeAccounts(ctx context.Context, r cloud.Report, now time.Time, bad *skipped) error {
	present := map[ids.ID]bool{}
	for _, a := range r.Accounts {
		present[a.ID] = true
	}
	for i, id := range r.RemovedAccounts {
		err := invalid(fmt.Sprintf("/removed_account_ids/%d", i), "the same report names this account as present")
		if !present[id] {
			err = s.d.Repo.RemoveAccount(ctx, id, now)
		}
		if err := bad.take(err); err != nil {
			return err
		}
	}
	return nil
}

// storeAccounts removes and stores accounts. Of two active logins or next accounts the first counts.
func (s *Service) storeAccounts(ctx context.Context, r cloud.Report, now time.Time, bad *skipped) error {
	if err := s.removeAccounts(ctx, r, now, bad); err != nil {
		return err
	}
	active, next := false, false
	for i, a := range r.Accounts {
		at := fmt.Sprintf("/accounts/%d", i)
		isActive := cleanLogin(at, &a, active, bad)
		isNext := a.Next != nil && *a.Next
		if isNext && next {
			bad.name(invalid(at+"/next", "only one account can be the next one"))
			a.Next = nil
		}
		stored, err := s.reportAccount(ctx, at, a, now, bad)
		if err != nil {
			return err
		}
		active, next = active || (stored && isActive), next || (stored && isNext)
	}
	return nil
}

// reportAccount stores the state of an account and its reading in the usage history. Members that
// cannot be stored are left out; without an ID, or without a label that is or was valid, there is
// nothing to store.
func (s *Service) reportAccount(ctx context.Context, at string, a cloud.Account, now time.Time, bad *skipped) (bool, error) {
	if a.ID.IsZero() {
		return false, bad.take(invalid(at+"/id", noID))
	}
	known, err := s.d.Repo.Accounts(ctx)
	if err != nil {
		return false, err
	}
	if bad.name(checkLabel(at+"/label", a.Label)) {
		i := slices.IndexFunc(known, func(o cloud.Account) bool { return o.ID == a.ID })
		if i < 0 {
			return false, nil
		}
		a.Label = known[i].Label
	}
	cleanUsage(at, &a, now, bad)
	a.ReportedAt, a.LocalLoginSince = now, notAfter(a.LocalLoginSince, now)
	if !a.Usage.ReadAt.IsZero() {
		a.Usage.ReadAt = notAfter(a.Usage.ReadAt, now)
	}
	if err := s.moveLogin(ctx, &a, known); err != nil {
		return false, err
	}
	if a.Next != nil && *a.Next {
		if err := s.d.Repo.EndNextAccount(ctx, a.ID); err != nil {
			return false, err
		}
	}
	if err := s.d.Repo.PutAccount(ctx, a); err != nil {
		return false, err
	}
	if a.Usage.FiveHour.Percent == nil && a.Usage.SevenDay.Percent == nil {
		return true, nil
	}
	return true, s.d.Repo.AddUsage(ctx, a.ID, cloud.UsageHour{Hour: a.Usage.ReadAt.UTC().Truncate(time.Hour),
		FiveHour: a.Usage.FiveHour.Percent, SevenDay: a.Usage.SevenDay.Percent})
}

// moveLogin keeps a newer local login that is stored for a, and lets an active one end the active
// login of another account, unless that one is newer.
func (s *Service) moveLogin(ctx context.Context, a *cloud.Account, stored []cloud.Account) error {
	for _, o := range stored {
		if o.ID == a.ID && o.LocalLoginSince.After(a.LocalLoginSince) {
			a.LocalLogin, a.LocalLoginSince = o.LocalLogin, o.LocalLoginSince
			return nil
		}
	}
	if a.LocalLogin != cloud.LoginActive {
		return nil
	}
	for _, o := range stored {
		if o.ID != a.ID && o.LocalLogin == cloud.LoginActive && o.LocalLoginSince.After(a.LocalLoginSince) {
			a.LocalLogin = cloud.LoginAvailable
			return nil
		}
	}
	return s.d.Repo.EndActiveLogin(ctx, a.ID, a.LocalLoginSince)
}

// reportSession stores the state of a session, with unknown for one the server does not know. Only
// without an ID or the time of the change there is nothing to store; every other member that
// cannot be stored is left out, so a wish of the owner never outlives the end of its session.
func (s *Service) reportSession(ctx context.Context, at string, c cloud.SessionReport, now time.Time, bad *skipped) error {
	if c.ID.IsZero() {
		return bad.take(invalid(at+"/id", noID))
	}
	if err := checkPast(at+"/changed_at", c.ChangedAt); err != nil {
		return bad.take(err)
	}
	st, known := domain.StateOf(c.State)
	if !known {
		bad.name(invalid(at+"/state", "a state this server does not know, stored as unknown"))
		c.State, c.UnclearMessageID = domain.StateUnknown, ""
	}
	cleanSession(at, &c, bad)
	if c.ThreadID != nil {
		_, found, err := s.d.Structure.Thread(ctx, *c.ThreadID)
		if err != nil {
			return err
		}
		if !found {
			bad.name(invalid(at+"/thread_id", "unknown thread"))
			c.ThreadID = nil
		}
	}
	c.ChangedAt = notAfter(c.ChangedAt, now)
	return s.d.Repo.PutSession(ctx, c, known && !st.Open(), st.Actor == domain.ActorOwner, now)
}

func (s *Service) reportLog(ctx context.Context, at string, e cloud.LogEntry, now time.Time) error {
	if err := checkLog(at, e); err != nil {
		return err
	}
	e.OccurredAt = notAfter(e.OccurredAt, now)
	return s.d.Repo.AddLog(ctx, e)
}

// notAfter returns t, or now when t lies after it.
func notAfter(t, now time.Time) time.Time {
	if t.After(now) {
		return now
	}
	return t
}
