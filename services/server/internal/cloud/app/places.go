// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// The attributes of the audit entries and the names of the lists.
const (
	attrPlace        = "place"
	attrPaused       = "paused"
	attrStartsPaused = "starts_paused"
	attrDefaultPlace = "default_place"

	listPlaces   = "cloud_places"
	listSessions = "cloud_sessions"
	listLog      = "cloud_log"
)

// Place implements cloud.Places.
func (s *Service) Place(ctx context.Context, t cloud.Target) (cloud.Place, error) {
	if err := s.check(ctx, authorize.ActionCloudPlaceRead, resourceOf(t)); err != nil {
		return cloud.Place{}, err
	}
	return s.place(ctx, t)
}

// SetPlace implements cloud.Places. The switch is read when a session starts, so nothing else
// changes here: an existing session keeps its place through RunPlace.
func (s *Service) SetPlace(ctx context.Context, t cloud.Target, place, reason string) (cloud.Place, error) {
	var out cloud.Place
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		r := resourceOf(t)
		if err := s.check(ctx, authorize.ActionCloudPlaceSet, r); err != nil {
			return err
		}
		if _, err := s.channelOf(ctx, t); err != nil {
			return err
		}
		var err error
		switch place {
		case cloud.PlaceInherit:
			err = s.d.Repo.DeletePlace(ctx, t)
		case cloud.PlaceCloud, cloud.PlaceLocal:
			err = s.d.Repo.PutPlace(ctx, cloud.PlaceSetting{ID: ids.New(), Target: t, Place: place, Reason: reason, UpdatedAt: s.d.Clock.Now()})
		default:
			err = invalid("/place", "unknown place")
		}
		if err != nil {
			return err
		}
		if err := s.record(ctx, authorize.ActionCloudPlaceSet, r, auditing.Attrs{attrPlace: auditing.Code(place)}); err != nil {
			return err
		}
		out, err = s.place(ctx, t)
		return err
	})
	return out, err
}

// ListPlaces implements cloud.Places.
func (s *Service) ListPlaces(ctx context.Context, p cloud.Page) (cloud.PlacePage, error) {
	if err := s.check(ctx, authorize.ActionCloudPlaceRead, instance); err != nil {
		return cloud.PlacePage{}, err
	}
	pos, err := s.position(ctx, listPlaces, "", p.Cursor)
	if err != nil {
		return cloud.PlacePage{}, err
	}
	set, err := s.d.Repo.Settings(ctx)
	if err != nil {
		return cloud.PlacePage{}, err
	}
	limit := s.pageSize(p.Limit)
	items, err := s.d.Repo.Places(ctx, pos.ID, limit+1)
	if err != nil {
		return cloud.PlacePage{}, err
	}
	out := cloud.PlacePage{Default: set.DefaultPlace, Items: items}
	if len(items) > limit {
		out.Items = items[:limit]
		out.NextCursor, err = s.next(ctx, listPlaces, "", Position{ID: out.Items[limit-1].ID})
	}
	return out, err
}

// RunPlace implements cloud.Places (28 section 16.3): an existing session keeps its place, a run
// that no active owner triggered stays local (I1), otherwise the switches decide.
func (s *Service) RunPlace(ctx context.Context, runID ids.ID) (cloud.RunPlace, error) {
	run, found, err := s.d.Runs.CloudRun(ctx, runID)
	if err != nil {
		return cloud.RunPlace{}, err
	}
	r := authorize.Resource{Kind: authorize.ResourceRun, ID: runID, ThreadID: run.ThreadID, OwnerID: run.AgentID}
	if !found {
		r.ThreadID = runID
	}
	if err := s.check(ctx, authorize.ActionCloudRunPlaceRead, r); err != nil {
		return cloud.RunPlace{}, err
	}
	switch {
	case !found:
		return cloud.RunPlace{}, notFound()
	case run.SessionRef != "":
		return cloud.RunPlace{Place: domain.PlaceOfSession(run.SessionRef), Source: cloud.SourceSession}, nil
	case !run.OwnerTriggered:
		return cloud.RunPlace{Place: cloud.PlaceLocal, Source: cloud.SourceRun}, nil
	}
	th, found, err := s.d.Structure.Thread(ctx, run.ThreadID)
	if err != nil {
		return cloud.RunPlace{}, err
	}
	if !found {
		return cloud.RunPlace{}, notFound()
	}
	_, place, source, err := s.resolve(ctx, cloud.Target{Level: cloud.LevelThread, ID: run.ThreadID}, th.ChannelID)
	return cloud.RunPlace{Place: place, Source: source}, err
}

// place reads the switch of a known target and what applies.
func (s *Service) place(ctx context.Context, t cloud.Target) (cloud.Place, error) {
	channel, err := s.channelOf(ctx, t)
	if err != nil {
		return cloud.Place{}, err
	}
	own, place, source, err := s.resolve(ctx, t, channel)
	if err != nil {
		return cloud.Place{}, err
	}
	out := cloud.Place{Target: t, Choice: own.Place, Reason: own.Reason, Effective: place, Source: source, UpdatedAt: own.UpdatedAt}
	if own.Place == "" {
		out.Choice = cloud.PlaceInherit
	}
	return out, nil
}

// resolve reads the switches of t and of its channel and applies the inheritance.
func (s *Service) resolve(ctx context.Context, t cloud.Target, channel ids.ID) (own cloud.PlaceSetting, place, source string, err error) {
	if own, _, err = s.d.Repo.Place(ctx, t); err != nil {
		return own, "", "", err
	}
	set, err := s.d.Repo.Settings(ctx)
	if err != nil {
		return own, "", "", err
	}
	if t.Level == cloud.LevelChannel {
		place, source = domain.Resolve("", own.Place, set.DefaultPlace)
		return own, place, source, nil
	}
	ch, _, err := s.d.Repo.Place(ctx, cloud.Target{Level: cloud.LevelChannel, ID: channel})
	if err != nil {
		return own, "", "", err
	}
	place, source = domain.Resolve(own.Place, ch.Place, set.DefaultPlace)
	return own, place, source, nil
}

// channelOf returns the channel of a target that has a switch; not_found otherwise.
func (s *Service) channelOf(ctx context.Context, t cloud.Target) (ids.ID, error) {
	if t.Level == cloud.LevelChannel {
		ok, err := s.d.Structure.ChannelHasSwitch(ctx, t.ID)
		if err == nil && !ok {
			err = notFound()
		}
		return t.ID, err
	}
	th, found, err := s.d.Structure.Thread(ctx, t.ID)
	if err == nil && (!found || !th.HasSwitch) {
		err = notFound()
	}
	return th.ChannelID, err
}

func resourceOf(t cloud.Target) authorize.Resource {
	if t.Level == cloud.LevelChannel {
		return authorize.Resource{Kind: authorize.ResourceChannel, ID: t.ID}
	}
	return authorize.Resource{Kind: authorize.ResourceThread, ID: t.ID}
}
