// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/notify"
	"github.com/OWNER/bothy/services/server/internal/notify/domain"
)

// ReasonTargetArchived is the problem reason of a preference on an archived target (brief M3-18
// note 4 c, docs/DECISIONS.md D-M3-18-2).
const ReasonTargetArchived = "target_archived"

// prefsList is the list name of the cursors of listMyNotificationPreferences.
const prefsList = "notification_preferences"

// prefsCursor is the keyset position of a page: the target of its last row.
type prefsCursor struct {
	Kind string `json:"kind"`
	ID   ids.ID `json:"id"`
}

// List implements notify.Preferences (brief M3-18 note 5 b): settings.read on the caller, then
// one page of the own rows whose target the caller can still read (filter mode, no denial audit),
// ordered by target kind, then target id (AUD-PKG-Q11-server-contract-api). The rows come from
// the store in batches of the page size plus one until one more than the page size is readable or
// the rows end, so a page reads its own rows and the rows the caller cannot read before them, not
// every row of the person. Rows of targets the caller lost stay stored and appear again when the
// right returns (04 section 14). The cursor is bound to the caller.
//
// Errors: unauthenticated, forbidden, cursor_invalid, and those of the store, chat and authorize.
func (s Prefs) List(ctx context.Context, p notify.Page) (notify.PreferencePage, error) {
	a := caller(ctx)
	if err := s.check(ctx, a, authorize.ActionSettingsRead, self(a.ID)); err != nil {
		return notify.PreferencePage{}, err
	}
	binding := []byte(a.ID.String() + "\x00" + prefsList)
	after, err := s.prefsAfter(binding, p.Cursor)
	if err != nil {
		return notify.PreferencePage{}, err
	}
	limit := p.Limit
	if limit < 1 {
		limit = s.cfg.PageSizeDefault
	}
	limit = min(limit, s.cfg.PageSizeMax)
	visible, err := s.visiblePrefs(ctx, a, after, limit+1)
	if err != nil {
		return notify.PreferencePage{}, err
	}
	out := notify.PreferencePage{Items: visible[:min(len(visible), limit)]}
	if len(visible) <= limit {
		return out, nil
	}
	if s.d.Cursors == nil {
		return notify.PreferencePage{}, errs.New(errs.CodeInternalError, "notify: no cursor codec")
	}
	last := out.Items[limit-1].Target
	if out.NextCursor, err = s.d.Cursors.Encode(prefsList, binding, prefsCursor{Kind: last.Kind, ID: last.ID}); err != nil {
		return notify.PreferencePage{}, errs.Wrap(errs.CodeInternalError, err, "notify: list cursor")
	}
	return out, nil
}

// prefsAfter decodes the keyset position of cursor; "" is the first page (an empty target).
// Errors: cursor_invalid.
func (s Prefs) prefsAfter(binding []byte, cursor string) (notify.Target, error) {
	if cursor == "" {
		return notify.Target{}, nil
	}
	if s.d.Cursors == nil {
		return notify.Target{}, errs.New(errs.CodeInternalError, "notify: no cursor codec")
	}
	var k prefsCursor
	if err := s.d.Cursors.Decode(prefsList, binding, cursor, &k); err != nil {
		return notify.Target{}, err
	}
	if !domain.TargetKind(k.Kind).Valid() || k.ID.IsZero() {
		return notify.Target{}, errs.New(errs.CodeCursorInvalid, "")
	}
	return notify.Target{Kind: k.Kind, ID: k.ID}, nil
}

// visiblePrefs returns up to want own rows of a after the target after whose target a can read,
// reading the store in batches of want rows.
func (s Prefs) visiblePrefs(ctx context.Context, a actor.Actor, after notify.Target, want int) ([]notify.Preference, error) {
	fctx := authorize.Filter(ctx)
	out := make([]notify.Preference, 0, want)
	for len(out) < want {
		batch, err := s.d.Store.PreferencesAfter(ctx, a.ID, after, want)
		if err != nil {
			return nil, err
		}
		if out, err = s.readablePrefs(fctx, a, batch, out, want); err != nil {
			return nil, err
		}
		if len(batch) < want {
			break
		}
		after = batch[len(batch)-1].Target
	}
	return out, nil
}

// readablePrefs appends to out the rows of batch whose target a can read, up to want in total.
func (s Prefs) readablePrefs(fctx context.Context, a actor.Actor, batch, out []notify.Preference, want int) ([]notify.Preference, error) {
	for _, p := range batch {
		if len(out) == want {
			break
		}
		ok, err := s.readable(fctx, a, p.Target)
		if err != nil {
			return nil, err
		}
		if ok {
			out = append(out, p)
		}
	}
	return out, nil
}

// readActions are the read actions of the target kinds of the list.
var readActions = map[string]authorize.Action{
	chat.TargetSpace: authorize.ActionSpaceRead, chat.TargetChannel: authorize.ActionChannelRead, chat.TargetThread: authorize.ActionThreadRead,
}

// readable reports whether a may read target; a target that no longer resolves is not readable.
func (s Prefs) readable(ctx context.Context, a actor.Actor, t notify.Target) (bool, error) {
	path, err := s.d.Paths.NotificationPath(ctx, t.Kind, t.ID)
	if errs.KindOf(err) == errs.KindNotFound {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	d, err := s.d.Authorizer.Authorize(ctx, a, readActions[t.Kind], resourceOf(path, t.ID, ids.ID{}))
	if err != nil {
		return false, err
	}
	return d.Allowed(), nil
}

// Put implements notify.Preferences (brief M3-18 note 4): lock the path, authorize
// notification_pref.update, refuse an archived target with conflict target_archived, then the
// single write path upsertPreference.
func (s Prefs) Put(ctx context.Context, cmd notify.PutPreference) (notify.Preference, error) {
	a := caller(ctx)
	if !domain.Level(cmd.Level).Valid() {
		return notify.Preference{}, errs.New(errs.CodeValidationFailed, "level").WithFields(errs.FieldError{
			Pointer: "/level", Code: "invalid", Detail: "level is all, mentions or mute",
		})
	}
	var out notify.Preference
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		path, err := s.lockTarget(ctx, a, cmd.Target)
		if err != nil {
			return err
		}
		if path.Archived {
			return errs.New(errs.CodeConflict, "the target is archived").WithReason(ReasonTargetArchived)
		}
		out, err = s.upsertPreference(ctx, a.ID, cmd.Target, cmd.Level, cmd.MutedUntil)
		return err
	})
	return out, err
}

// Delete implements notify.Preferences (brief M3-18 note 5 a): the path lock and authorize of
// Put (an archived target is allowed), then the delete; a removed row writes
// notification_pref.updated with the last version plus one and deleted, no row writes nothing. A
// later Put starts again at version 1 (docs/DECISIONS.md D-M3-18-4).
func (s Prefs) Delete(ctx context.Context, target notify.Target) error {
	a := caller(ctx)
	return s.d.UoW.Do(ctx, func(ctx context.Context) error {
		if _, err := s.lockTarget(ctx, a, target); err != nil {
			return err
		}
		old, found, err := s.d.Store.DeletePreference(ctx, a.ID, target)
		if err != nil || !found {
			return err
		}
		old.Version++
		e, err := prefEvent(ctx, a.ID, old, true)
		if err != nil {
			return err
		}
		return s.d.Events.Append(ctx, e)
	})
}

// lockTarget resolves the target with FOR SHARE on space, channel and thread (in that order, the
// lock order of 03 section 6.3 that replaced the order of D-M3-18-1, audit srv-chat-7) and
// authorizes notification_pref.update on it. An unknown kind or id, an id of another kind and a
// target without read right give the same not_found (AZ-P4); an agent or app gets forbidden
// subject_kind_not_allowed from authorize.
func (s Prefs) lockTarget(ctx context.Context, a actor.Actor, t notify.Target) (chat.NotificationPath, error) {
	if !domain.TargetKind(t.Kind).Valid() {
		return chat.NotificationPath{}, notFound()
	}
	path, err := s.d.Paths.LockNotificationPath(ctx, t.Kind, t.ID)
	if err != nil {
		return chat.NotificationPath{}, err
	}
	if err := s.check(ctx, a, authorize.ActionNotificationPrefUpdate, resourceOf(path, t.ID, a.ID)); err != nil {
		return chat.NotificationPath{}, err
	}
	return path, nil
}

// resourceOf is the authorize resource of the target id at path, owned by owner.
func resourceOf(p chat.NotificationPath, id, owner ids.ID) authorize.Resource {
	r := authorize.Resource{ID: id, SpaceID: p.SpaceID, OwnerID: owner}
	switch p.Kind {
	case chat.TargetSpace:
		r.Kind = authorize.ResourceSpace
	case chat.TargetChannel:
		r.Kind = authorize.ResourceChannel
	default:
		r.Kind, r.ChannelID = authorize.ResourceThread, p.ChannelID
	}
	return r
}

// upsertPreference is one of the two write paths of notification_preferences (brief M3-18 note
// 6; the other is insertPreferenceIfAbsent of the automatic following, M3-19):
// it cuts mutedUntil to whole microseconds, stores it as given (also when it has passed,
// docs/DECISIONS.md D-M3-18-3), writes with one statement and appends notification_pref.updated
// on a change. Equal stored values answer the stored row without event and without a new
// version. It neither authorizes nor locks the path: its caller Put does. It needs a unit of
// work.
func (s *Service) upsertPreference(ctx context.Context, user ids.ID, target notify.Target, level string, mutedUntil time.Time) (notify.Preference, error) {
	in := notify.Preference{Target: target, Level: level, MutedUntil: domain.TruncateMicro(mutedUntil).UTC()}
	if mutedUntil.IsZero() {
		in.MutedUntil = time.Time{}
	}
	row, changed, err := s.d.Store.UpsertPreference(ctx, user, in, s.d.Clock.Now().UTC())
	if err != nil {
		return notify.Preference{}, err
	}
	if !changed {
		stored, found, err := s.d.Store.Preference(ctx, user, target)
		if err != nil {
			return notify.Preference{}, err
		}
		if !found {
			return notify.Preference{}, errs.New(errs.CodeInternalError, "notify: a preference vanished inside its unit of work")
		}
		return stored, nil
	}
	e, err := prefEvent(ctx, user, row, false)
	if err != nil {
		return notify.Preference{}, err
	}
	return row, s.d.Events.Append(ctx, e)
}

// insertPreferenceIfAbsent is the second write path of notification_preferences (13 3.2, brief
// M3-19 design note 17, D-M3-19-14): it inserts level for user on target with version 1 at at
// only when the person has no own row on that target, and appends notification_pref.updated
// through events only for an inserted row. An upsert would overwrite an own mute or mentions,
// which 13 3.2 forbids ("no own setting for this thread yet"). It neither authorizes nor locks
// the path: the automatic following calls it in the unit of work of the message the person
// wrote. inserted is false when a row existed.
func insertPreferenceIfAbsent(ctx context.Context, store Store, events eventlog.Appender, at time.Time, user ids.ID, target notify.Target,
	level string) (notify.Preference, bool, error) {
	row, inserted, err := store.InsertPreferenceIfAbsent(ctx, user, notify.Preference{Target: target, Level: level}, at.UTC())
	if err != nil || !inserted {
		return notify.Preference{}, false, err
	}
	e, err := prefEvent(ctx, user, row, false)
	if err != nil {
		return notify.Preference{}, false, err
	}
	return row, true, events.Append(ctx, e)
}
