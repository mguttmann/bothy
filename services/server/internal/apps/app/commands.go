// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"log/slog"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/apps/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// The commands and components of an app across its lifecycle (docs/spec/11-extensions.md sections
// 4.1 to 4.3, brief M2-25 design note 11). The owner's action is audited by the use case with
// step-up; its details gain the command IDs and the number of disabled components. No
// command.register or command.remove entry of their own: the app did not act. No command.changed
// when only the reachability changes (suspend, resume, scopes): the rows do not change.

// registerOf converts a manifest command into the definition of agents: instance-wide, because a
// manifest names no target (11 section 4.1).
func registerOf(c domain.Command) agents.RegisterCommand {
	out := agents.RegisterCommand{Name: c.Name, Description: c.Description, RequiredLevel: c.RequiredLevel,
		Control: c.Control != nil && *c.Control}
	for _, o := range c.Options {
		opt := agents.CommandOption{Name: o.Name, Description: o.Description, Type: o.Type, Required: o.Required,
			Autocomplete: o.Autocomplete != nil && *o.Autocomplete}
		for _, ch := range o.Choices {
			opt.Choices = append(opt.Choices, agents.CommandChoice{Name: ch.Name, Value: ch.Value})
		}
		out.Options = append(out.Options, opt)
	}
	return out
}

// upsertCommands writes cmds for the app through agents and returns the IDs of the commands it
// changed (created or replaced).
func (s *Service) upsertCommands(ctx context.Context, appID ids.ID, cmds []domain.Command) ([]ids.ID, error) {
	var out []ids.ID
	for _, c := range cmds {
		got, changed, err := s.d.Commands.UpsertOwned(ctx, appID, registerOf(c))
		if err != nil {
			return nil, err
		}
		if changed {
			out = append(out, got.ID)
		}
	}
	return out, nil
}

// installCommands writes the commands of the manifest of a new installation (11 section 4.1: in
// the install transaction, before grants and tokens) and names them in attrs.
func (s *Service) installCommands(ctx context.Context, appID ids.ID, m domain.Manifest, attrs auditing.Attrs) error {
	added, err := s.upsertCommands(ctx, appID, m.Commands)
	if err != nil {
		return err
	}
	attrs[attrCommandsAdded] = idList(added)
	return nil
}

// upgradeCommands applies the difference of the commands of old and next (11 section 4.2): removed
// commands through RemoveOwned first, so they free their place under command.max_per_principal,
// then changed and added ones through UpsertOwned; commands the app registered through the API and
// that neither manifest names stay. It names the IDs in attrs.
func (s *Service) upgradeCommands(ctx context.Context, appID ids.ID, old, next domain.Manifest, attrs auditing.Attrs) error {
	d := domain.DiffCommands(old, next)
	removed, err := s.d.Commands.RemoveOwned(ctx, appID, d.Removed)
	if err != nil {
		return err
	}
	changed, err := s.upsertCommands(ctx, appID, d.Changed)
	if err != nil {
		return err
	}
	added, err := s.upsertCommands(ctx, appID, d.Added)
	if err != nil {
		return err
	}
	attrs[attrCommandsAdded] = idList(added)
	attrs[attrCommandsChanged] = idList(changed)
	attrs[attrCommandsRemoved] = idList(removed)
	return nil
}

// suspendParts stores a cards cutoff on the app and schedules the job apps.cards_disable with it in
// the unit of the transition (11 section 4.3, V3-80, V3-RUNS-BOUNDS/8). The cutoff is a new UUIDv7
// drawn here: IDs are ordered by time, so every card the app posted before the transition has a
// smaller message ID and every card it posts after a later app.resume a greater one. While
// apps.cards_cutoff_id is set, the app-owner guard of authz refuses a component of a card below
// it with component_inactive at both stages, whatever the installation state, so the cards stay
// unusable after a resume until the job disabled them and cleared the cutoff; the cutoff only
// grows (RaiseCardsCutoff). The commands are hidden through the same guard because the
// installation is not active. The audit entry records that the disabling is scheduled
// (components_disable_scheduled), not a count, which is unknown at the commit.
func (s *Service) suspendParts(ctx context.Context, appID ids.ID, attrs auditing.Attrs) error {
	cutoff := ids.New()
	if err := s.d.Repo.RaiseCardsCutoff(ctx, appID, cutoff); err != nil {
		return err
	}
	if err := s.d.CardsDisable.ScheduleCardsDisable(ctx, appID, cutoff); err != nil {
		return err
	}
	attrs[attrComponentsDisableScheduled] = auditing.Bool(true)
	return nil
}

// Log line and attributes of apps.cards_disable.
const (
	msgCardsDisabled      = "apps: cards of an app disabled"
	msgCardsDisableFailed = "apps: disabling the cards of an app failed"
	logKeyAppID           = "app_id"
	logKeyDisabled        = "disabled"
	logKeyError           = "error"
)

// DisableCards is the use case of the job apps.cards_disable (V3-80): it disables the active
// components of the app's cards whose message ID is below cutoffID, one page per unit of work
// (runs DisableAuthoredPage), until the last page, and then clears the app's cards cutoff in its
// own unit while it still equals cutoffID (ClearCardsCutoff), so the app may reactivate those
// cards with updateComponent (11 section 4.3); a later suspension keeps its greater cutoff. It
// never stops early, also not when the app is active again: until the cutoff is cleared the
// app-owner guard refuses the cards below it (V3-RUNS-BOUNDS/8). It authorizes nothing: the owner
// action that scheduled it was authorized. Each page commits on its own and only active components
// change, so a retry starts again and finds the disabled cards done. It logs one line with the app
// and the number of disabled components at the end, one error line on failure. Errors: those of
// the units of work; River retries the job.
func (s *Service) DisableCards(ctx context.Context, appID, cutoffID ids.ID) error {
	disabled, err := s.disableCards(ctx, appID, cutoffID)
	if err != nil {
		s.d.Logger.LogAttrs(ctx, slog.LevelError, msgCardsDisableFailed, slog.String(logKeyAppID, appID.String()),
			slog.Int(logKeyDisabled, disabled), slog.String(logKeyError, err.Error()))
		return err
	}
	s.d.Logger.LogAttrs(ctx, slog.LevelInfo, msgCardsDisabled, slog.String(logKeyAppID, appID.String()), slog.Int(logKeyDisabled, disabled))
	return nil
}

// disableCards runs the pages and clears the cutoff; it returns the number of disabled components.
func (s *Service) disableCards(ctx context.Context, appID, cutoffID ids.ID) (int, error) {
	var after ids.ID
	total := 0
	for {
		// The unit of work retries fn after a deadlock or lock timeout, also one hit after fn
		// returned (a phase before the commit): fn writes only its own attempt's results, and the
		// cursor and the count take them after the commit, so a retry starts from the cursor of
		// the last committed page and the rolled back attempt counts nothing.
		var (
			next ids.ID
			n    int
			last bool
		)
		err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
			var err error
			next, n, last, err = s.d.Components.DisableAuthoredPage(ctx, appID, after, cutoffID)
			return err
		})
		if err != nil {
			return total, err
		}
		after, total = next, total+n
		if last {
			break
		}
	}
	return total, s.d.UoW.Do(ctx, func(ctx context.Context) error { return s.d.Repo.ClearCardsCutoff(ctx, appID, cutoffID) })
}

// uninstallCommands removes every command of the app and disables the components of its cards (11
// section 4.3); its messages keep their author.
func (s *Service) uninstallCommands(ctx context.Context, appID ids.ID, attrs auditing.Attrs) error {
	removed, err := s.d.Commands.RemoveAllOwned(ctx, appID)
	if err != nil {
		return err
	}
	attrs[attrCommandsRemoved] = idList(removed)
	return s.suspendParts(ctx, appID, attrs)
}
