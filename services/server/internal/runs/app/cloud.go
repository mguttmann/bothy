// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// PlaceFacts are the facts of a run that decide where its session works (CA-17,
// docs/spec/28-cloud-agents.md 16.3).
type PlaceFacts struct {
	ThreadID, AgentID, TriggeredBy ids.ID
	// InputBy is the person of the named input; zero without one.
	InputBy ids.ID
	// AgentSessionID is the session row the run is attached to; zero for none.
	AgentSessionID ids.ID
	// Active reports that the run has not ended.
	Active bool
}

// PlaceFacts reads the facts of runID for the cloud module, which binds it through internal/wire.
// message names a follow-up of the run and interaction an answer to a card of its thread; zero for
// none. found is false for an unknown run, and for an input that does not belong to the run, in
// which case the facts of the run are set. Errors: those of the repository and the messages.
func (s *runLifecycle) PlaceFacts(ctx context.Context, runID, message, interaction ids.ID) (PlaceFacts, bool, error) {
	row, found, err := s.d.Repo.Run(ctx, runID)
	if err != nil || !found {
		return PlaceFacts{}, found, err
	}
	f := PlaceFacts{ThreadID: row.ThreadID, AgentID: row.AgentID, TriggeredBy: row.TriggeredBy, AgentSessionID: row.AgentSessionID,
		Active: row.State.Active()}
	switch {
	case !message.IsZero():
		states, err := s.fu.States(ctx, runID, []ids.ID{message})
		if _, ok := states[message]; err != nil || !ok {
			return f, false, err
		}
		m, err := s.d.Messages.TriggerMessageOf(ctx, message)
		if err != nil {
			return f, false, err
		}
		f.InputBy = m.Author.ID
	case !interaction.IsZero():
		in, ok, err := s.crd.d.Components.Interaction(ctx, interaction)
		if err != nil || !ok {
			return f, false, err
		}
		card, err := s.d.Messages.TriggerMessageOf(ctx, in.MessageID)
		if err != nil || card.ThreadID != row.ThreadID || card.Author.ID != row.AgentID {
			return f, false, err
		}
		f.InputBy = in.PrincipalID
	}
	return f, true, nil
}
