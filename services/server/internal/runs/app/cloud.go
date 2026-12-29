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
	// AgentSessionID is the session row the run is attached to; zero for none.
	AgentSessionID ids.ID
}

// PlaceFacts reads the facts of runID for the cloud module, which binds it through internal/wire;
// found is false for an unknown run. Errors: those of the repository.
func (s *runLifecycle) PlaceFacts(ctx context.Context, runID ids.ID) (PlaceFacts, bool, error) {
	row, found, err := s.d.Repo.Run(ctx, runID)
	if err != nil || !found {
		return PlaceFacts{}, found, err
	}
	return PlaceFacts{ThreadID: row.ThreadID, AgentID: row.AgentID, TriggeredBy: row.TriggeredBy, AgentSessionID: row.AgentSessionID}, true, nil
}
