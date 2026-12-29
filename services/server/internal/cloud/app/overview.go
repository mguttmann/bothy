// SPDX-License-Identifier: Apache-2.0

package app

import (
	"bytes"
	"context"
	"fmt"
	"maps"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Settings implements cloud.Overview.
func (s *Service) Settings(ctx context.Context) (cloud.Settings, error) {
	if err := s.check(ctx, authorize.ActionCloudSettingsRead, instance); err != nil {
		return cloud.Settings{}, err
	}
	return s.d.Repo.Settings(ctx)
}

// PutSettings implements cloud.Overview.
func (s *Service) PutSettings(ctx context.Context, w cloud.Wishes, version int64, ok bool) (cloud.Settings, error) {
	if w.MaxSessionsPerAccount == 0 {
		w.MaxSessionsPerAccount = cloud.DefaultSessionsPerAccount
	}
	var out cloud.Settings
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, authorize.ActionCloudSettingsSet, instance); err != nil {
			return err
		}
		if err := s.d.Repo.LockSettings(ctx); err != nil {
			return err
		}
		cur, err := s.d.Repo.Settings(ctx)
		if err != nil {
			return err
		}
		if !ok || version != cur.Version {
			return errs.VersionConflict(cur)
		}
		if err := s.d.Repo.PutSettings(ctx, w, s.d.Clock.Now()); err != nil {
			return err
		}
		if err := s.record(ctx, authorize.ActionCloudSettingsSet, instance, auditing.Attrs{
			attrStartsPaused: auditing.Bool(w.StartsPaused), attrDefaultPlace: auditing.Code(w.DefaultPlace)}); err != nil {
			return err
		}
		out, err = s.d.Repo.Settings(ctx)
		return err
	})
	return out, err
}

// Accounts implements cloud.Overview.
func (s *Service) Accounts(ctx context.Context) ([]cloud.Account, error) {
	if err := s.check(ctx, authorize.ActionCloudAccountRead, instance); err != nil {
		return nil, err
	}
	return s.d.Repo.Accounts(ctx)
}

// PauseAccount implements cloud.Overview.
func (s *Service) PauseAccount(ctx context.Context, id ids.ID, paused bool) (cloud.Account, error) {
	var out cloud.Account
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, authorize.ActionCloudAccountPause, instance); err != nil {
			return err
		}
		a, found, err := s.d.Repo.PauseAccount(ctx, id, paused)
		if err != nil {
			return err
		}
		if !found {
			return notFound()
		}
		out = a
		return s.record(ctx, authorize.ActionCloudAccountPause, instance, auditing.Attrs{
			"account_id": auditing.ID(id), attrPaused: auditing.Bool(paused)})
	})
	return out, err
}

// Usage implements cloud.Overview.
func (s *Service) Usage(ctx context.Context, id ids.ID, from, to time.Time) ([]cloud.UsageHour, error) {
	if err := s.check(ctx, authorize.ActionCloudAccountRead, instance); err != nil {
		return nil, err
	}
	if !from.Before(to) || to.Sub(from) > cloud.UsageRangeMax {
		return nil, invalid("/to", "the range is empty or longer than 31 days")
	}
	if _, found, err := s.d.Repo.Account(ctx, id); err != nil || !found {
		if err == nil {
			err = notFound()
		}
		return nil, err
	}
	return s.d.Repo.Usage(ctx, id, from, to)
}

// Sessions implements cloud.Overview.
func (s *Service) Sessions(ctx context.Context, f cloud.SessionFilter, p cloud.Page) (cloud.SessionPage, error) {
	if err := s.check(ctx, authorize.ActionCloudSessionRead, instance); err != nil {
		return cloud.SessionPage{}, err
	}
	open := "any"
	if f.Open != nil {
		open = fmt.Sprint(*f.Open)
	}
	filter := open + "\x00" + f.Actor + "\x00" + f.ThreadID.String()
	pos, err := s.position(ctx, listSessions, filter, p.Cursor)
	if err != nil {
		return cloud.SessionPage{}, err
	}
	limit := s.pageSize(p.Limit)
	dismissed := []string{}
	if f.Actor != domain.ActorOwner {
		dismissed = domain.StatesWhere(f.Open, "")
	}
	items, err := s.d.Repo.Sessions(ctx, domain.StatesWhere(f.Open, f.Actor), dismissed, f.ThreadID, pos, limit+1)
	if err != nil {
		return cloud.SessionPage{}, err
	}
	out := cloud.SessionPage{Items: items}
	if len(items) > limit {
		out.Items = items[:limit]
		last := out.Items[limit-1]
		out.NextCursor, err = s.next(ctx, listSessions, filter, Position{At: last.CreatedAt, ID: last.ID})
	}
	for i := range out.Items {
		withState(&out.Items[i])
	}
	return out, err
}

// Session implements cloud.Overview.
func (s *Service) Session(ctx context.Context, id ids.ID) (cloud.Session, error) {
	if err := s.check(ctx, authorize.ActionCloudSessionRead, instance); err != nil {
		return cloud.Session{}, err
	}
	out, found, err := s.d.Repo.Session(ctx, id)
	if err != nil {
		return cloud.Session{}, err
	}
	if !found {
		return cloud.Session{}, notFound()
	}
	withState(&out)
	return out, nil
}

// StopSession implements cloud.Overview.
func (s *Service) StopSession(ctx context.Context, id ids.ID) (cloud.Session, error) {
	open := true
	return s.wish(ctx, authorize.ActionCloudSessionStop, id, nil, func(ctx context.Context) error {
		return s.d.Repo.StopSession(ctx, id, domain.StatesWhere(&open, ""), s.d.Clock.Now())
	})
}

// DismissSession implements cloud.Overview.
func (s *Service) DismissSession(ctx context.Context, seen cloud.SeenSession) (cloud.Session, error) {
	return s.wish(ctx, authorize.ActionCloudSessionDismiss, seen.ID, nil, func(ctx context.Context) error {
		done, err := s.dismiss(ctx, seen)
		if err != nil || done {
			return err
		}
		cur, _, err := s.d.Repo.Session(ctx, seen.ID)
		if err != nil {
			return err
		}
		if st, _ := domain.StateOf(cur.State); st.Open() {
			return conflict(cloud.ReasonSessionOpen, "the session has not ended")
		}
		return conflict(cloud.ReasonStateChanged, "the session changed since the owner saw it")
	})
}

// DismissSessions implements cloud.Overview.
func (s *Service) DismissSessions(ctx context.Context, seen []cloud.SeenSession) ([]cloud.Session, error) {
	var out []cloud.Session
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, authorize.ActionCloudSessionDismiss, instance); err != nil {
			return err
		}
		// The lock that a report takes first too: both change many sessions, each in its own order.
		if err := s.d.Repo.LockSettings(ctx); err != nil {
			return err
		}
		seen = slices.Compact(slices.SortedFunc(slices.Values(seen), func(a, b cloud.SeenSession) int { return bytes.Compare(a.ID[:], b.ID[:]) }))
		for _, one := range seen {
			cur, done, err := s.dismissSeen(ctx, one)
			if err != nil {
				return err
			}
			if done {
				out = append(out, cur)
			}
		}
		return nil
	})
	return out, err
}

// dismissSeen dismisses one of several sessions and audits it; done is false for one that does not fit.
func (s *Service) dismissSeen(ctx context.Context, seen cloud.SeenSession) (out cloud.Session, done bool, err error) {
	if done, err = s.dismiss(ctx, seen); err != nil || !done {
		return cloud.Session{}, false, err
	}
	if out, _, err = s.d.Repo.Session(ctx, seen.ID); err != nil {
		return cloud.Session{}, false, err
	}
	withState(&out)
	return out, true, s.record(ctx, authorize.ActionCloudSessionDismiss, instance, auditing.Attrs{attrSession: auditing.ID(seen.ID)})
}

// dismiss marks a session that ended and did not change since the owner saw it.
func (s *Service) dismiss(ctx context.Context, seen cloud.SeenSession) (bool, error) {
	open := false
	return s.d.Repo.DismissSession(ctx, seen, domain.StatesWhere(&open, ""), s.d.Clock.Now())
}

// AnswerMessage implements cloud.Overview.
func (s *Service) AnswerMessage(ctx context.Context, a cloud.MessageAnswer) (cloud.Session, error) {
	attrs := auditing.Attrs{"send_again": auditing.Bool(a.SendAgain)}
	return s.wish(ctx, authorize.ActionCloudSessionAnswer, a.SessionID, attrs, func(ctx context.Context) error {
		found, err := s.d.Repo.AnswerMessage(ctx, a)
		if err == nil && !found {
			err = errs.New(errs.CodeConflict, "this message waits for no answer").WithReason(cloud.ReasonMessageNotUnclear)
		}
		return err
	})
}

// wish stores a wish of the owner about a session that exists, behind the lock that a report takes
// first, audits it and returns the session.
func (s *Service) wish(ctx context.Context, act authorize.Action, id ids.ID, attrs auditing.Attrs,
	store func(context.Context) error) (out cloud.Session, err error) {
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if err := s.check(ctx, act, instance); err != nil {
			return err
		}
		if err := s.d.Repo.LockSettings(ctx); err != nil {
			return err
		}
		if _, found, err := s.d.Repo.Session(ctx, id); err != nil || !found {
			if err == nil {
				err = notFound()
			}
			return err
		}
		if err := store(ctx); err != nil {
			return err
		}
		if out, _, err = s.d.Repo.Session(ctx, id); err != nil {
			return err
		}
		withState(&out)
		all := auditing.Attrs{attrSession: auditing.ID(id)}
		maps.Copy(all, attrs)
		return s.record(ctx, act, instance, all)
	})
	return out, err
}

// Log implements cloud.Overview.
func (s *Service) Log(ctx context.Context, subject ids.ID, p cloud.Page) (cloud.LogPage, error) {
	if err := s.check(ctx, authorize.ActionCloudLogRead, instance); err != nil {
		return cloud.LogPage{}, err
	}
	pos, err := s.position(ctx, listLog, subject.String(), p.Cursor)
	if err != nil {
		return cloud.LogPage{}, err
	}
	limit := s.pageSize(p.Limit)
	items, err := s.d.Repo.Log(ctx, subject, pos, limit+1)
	if err != nil {
		return cloud.LogPage{}, err
	}
	out := cloud.LogPage{Items: items}
	if len(items) > limit {
		out.Items = items[:limit]
		last := out.Items[limit-1]
		out.NextCursor, err = s.next(ctx, listLog, subject.String(), Position{At: last.OccurredAt, ID: last.ID})
	}
	return out, err
}

// withState fills what follows from the state and the mark of the owner; the database holds only known states.
func withState(s *cloud.Session) {
	st, _ := domain.StateOf(s.State)
	s.RunState, s.Actor = st.RunState, st.Actor
	if !s.DismissedAt.IsZero() {
		s.Actor = domain.ActorNobody
	}
}
