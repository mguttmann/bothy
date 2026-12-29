// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"fmt"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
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
		if err := s.store(ctx, r); err != nil {
			return err
		}
		var err error
		if out.Settings, err = s.d.Repo.Settings(ctx); err != nil {
			return err
		}
		out.PausedAccounts, err = s.d.Repo.PausedAccounts(ctx)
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

// store writes the parts of a report inside the unit of work of Report. Reports that change
// something run one after the other through the lock of the wishes: two that name the same rows in
// another order, or move the active login, would lock each other out otherwise.
func (s *Service) store(ctx context.Context, r cloud.Report) error {
	if len(r.Accounts)+len(r.RemovedAccounts)+len(r.Sessions)+len(r.Log) == 0 {
		return nil
	}
	now := s.d.Clock.Now()
	if err := checkReport(r, now); err != nil {
		return err
	}
	if err := s.d.Repo.LockSettings(ctx); err != nil {
		return err
	}
	for _, id := range r.RemovedAccounts {
		if err := s.d.Repo.RemoveAccount(ctx, id, now); err != nil {
			return err
		}
	}
	for _, a := range r.Accounts {
		if err := s.reportAccount(ctx, a, now); err != nil {
			return err
		}
	}
	for i, c := range r.Sessions {
		if err := s.reportSession(ctx, i, c, now); err != nil {
			return err
		}
	}
	for _, e := range r.Log {
		e.OccurredAt = notAfter(e.OccurredAt, now)
		if err := s.d.Repo.AddLog(ctx, e); err != nil {
			return err
		}
	}
	return nil
}

// reportAccount stores the state of an account and its reading in the usage history.
func (s *Service) reportAccount(ctx context.Context, a cloud.Account, now time.Time) error {
	a.ReportedAt = now
	if !a.Usage.ReadAt.IsZero() {
		a.Usage.ReadAt = notAfter(a.Usage.ReadAt, now)
	}
	if a.LocalLogin == cloud.LoginActive {
		if err := s.d.Repo.EndActiveLogin(ctx, a.ID); err != nil {
			return err
		}
	}
	if err := s.d.Repo.PutAccount(ctx, a); err != nil {
		return err
	}
	if a.Usage.FiveHour.Percent == nil && a.Usage.SevenDay.Percent == nil {
		return nil
	}
	return s.d.Repo.AddUsage(ctx, a.ID, cloud.UsageHour{Hour: a.Usage.ReadAt.UTC().Truncate(time.Hour),
		FiveHour: a.Usage.FiveHour.Percent, SevenDay: a.Usage.SevenDay.Percent})
}

// reportSession stores the state of the session at index i of the report.
func (s *Service) reportSession(ctx context.Context, i int, c cloud.SessionReport, now time.Time) error {
	if c.ThreadID != (ids.ID{}) {
		_, found, err := s.d.Structure.Thread(ctx, c.ThreadID)
		if err != nil {
			return err
		}
		if !found {
			return invalid(fmt.Sprintf("/sessions/%d/thread_id", i), "unknown thread")
		}
	}
	c.ChangedAt = notAfter(c.ChangedAt, now)
	return s.d.Repo.PutSession(ctx, c, now)
}

// notAfter returns t, or now when t lies after it.
func notAfter(t, now time.Time) time.Time {
	if t.After(now) {
		return now
	}
	return t
}
