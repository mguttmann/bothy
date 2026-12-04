// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// ComputerRunFacts are the facts of a run that the guard rule SR13 of computer use reads (07,
// docs/spec/27-computer-use.md 5.1 step 5, CU-04): the run, its thread and agent, the triggering
// person, whether it is active, the tool class and handle of its agent, the trigger with the
// origin and author of a triggering message, the triggering command, and every row of run_feeders.
type ComputerRunFacts struct {
	RunID, ThreadID, AgentID, TriggeredBy ids.ID
	Active                                bool
	ToolClass, AgentHandle                string
	TriggerKind, TriggerOrigin            string
	TriggerAuthorID                       ids.ID
	TriggeringCommand                     bool
	Feeders                               []Feeder
}

// ComputerFacts reads the facts of runID for SR13 (the read port terminal binds through
// internal/wire; CU-04), in the ambient transaction of ctx when there is one. found
// is false for an unknown run. A message run whose triggering message cannot be read keeps an
// empty origin, which SR13 refuses. Errors: those of the repository, the messages and the agents.
//
// Example:
//
//	f, found, err := runsSvc.ComputerFacts(ctx, runID)
func (s *runLifecycle) ComputerFacts(ctx context.Context, runID ids.ID) (ComputerRunFacts, bool, error) {
	row, found, err := s.d.Repo.Run(ctx, runID)
	if err != nil || !found {
		return ComputerRunFacts{}, found, err
	}
	f := ComputerRunFacts{RunID: row.ID, ThreadID: row.ThreadID, AgentID: row.AgentID, TriggeredBy: row.TriggeredBy, Active: row.State.Active(),
		TriggerKind: row.TriggerKind, TriggeringCommand: !row.TriggeringCommandID.IsZero()}
	if (row.TriggerKind == string(trigger.TriggerMessage) || row.TriggerKind == string(trigger.TriggerTeam)) && !row.TriggeringMessageID.IsZero() {
		m, err := s.d.Messages.TriggerMessageOf(ctx, row.TriggeringMessageID)
		if err != nil {
			return ComputerRunFacts{}, false, err
		}
		if !m.Deleted {
			f.TriggerOrigin, f.TriggerAuthorID = m.Origin, m.Author.ID
		}
	}
	facts, err := s.d.Agents.RunFacts(ctx, []ids.ID{row.AgentID})
	if err != nil {
		return ComputerRunFacts{}, false, err
	}
	if a, ok := facts[row.AgentID]; ok {
		f.ToolClass, f.AgentHandle = a.ToolClass, a.Handle
	}
	if f.Feeders, err = s.d.Repo.Feeders(ctx, row.ID); err != nil {
		return ComputerRunFacts{}, false, err
	}
	if row.TriggerKind == string(trigger.TriggerTeam) {
		if f.Feeders, err = s.withMemberFeeders(ctx, row.ID, f.Feeders); err != nil {
			return ComputerRunFacts{}, false, err
		}
	}
	return f, true, nil
}

// withMemberFeeders appends to feeders one feeder without a person per follow-up of the team run
// runID whose input is another member's reply (memberFollowups).
func (s *runLifecycle) withMemberFeeders(ctx context.Context, runID ids.ID, feeders []Feeder) ([]Feeder, error) {
	member, err := s.memberFollowups(ctx, runID)
	if err != nil {
		return nil, err
	}
	for range member {
		feeders = append(feeders, Feeder{Source: feedFollowup})
	}
	return feeders, nil
}

// feedFollowup is the run_feeders source of a follow-up.
const feedFollowup = "followup"

// memberFollowups returns the follow-ups of the team run runID whose input is another member's
// reply (team_inputs.source member). run_feeders records such an input with the authority of the
// team, so ComputerFacts adds one feeder without a person for each: an agent's input fails SR13
// item 5 (red team finding of 2026-12-04). Without bound team channels or follow-up rows the run
// counts as fed by a member (fail closed).
func (s *runLifecycle) memberFollowups(ctx context.Context, runID ids.ID) ([]ids.ID, error) {
	b := s.teams.Load()
	if b == nil || s.fu == nil || s.fu.rows == nil {
		return []ids.ID{runID}, nil
	}
	rows, err := s.fu.rows.RunFollowups(ctx, runID)
	if err != nil {
		return nil, err
	}
	var out []ids.ID
	for _, r := range rows {
		in, found, err := b.d.Repo.TeamInput(ctx, r.MessageID)
		if err != nil {
			return nil, err
		}
		if found && in.Source == wake.TeamSourceMember {
			out = append(out, r.MessageID)
		}
	}
	return out, nil
}
