// SPDX-License-Identifier: Apache-2.0

package records

import (
	"context"
	"errors"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/kit"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
)

// TriggerSet implements agents.Triggerers (getAgentTriggerers) over the Authorizer of authz,
// which also answers the set. It is safe for concurrent use.
type TriggerSet struct {
	az  authorize.Authorizer
	set authorize.AgentTriggerers
}

// Compile-time check: the incoming port of getAgentTriggerers.
var _ agents.Triggerers = (*TriggerSet)(nil)

// NewTriggerSet returns the trigger set over az, which decides agent.triggerers.read, and set,
// which answers the allow list (both the Authorizer of authz in the process). Errors: a missing
// collaborator.
func NewTriggerSet(az authorize.Authorizer, set authorize.AgentTriggerers) (*TriggerSet, error) {
	if az == nil || set == nil {
		return nil, errors.New("agents: the trigger set needs the Authorizer and the set of authz")
	}
	return &TriggerSet{az: az, set: set}, nil
}

// Triggerers implements agents.Triggerers: agent.triggerers.read on the agent a itself (agent-self,
// 05 section 4.10), then the set of the authz module, so this module never derives a level.
func (s *TriggerSet) Triggerers(ctx context.Context, a actor.Actor) (authorize.TriggererSet, error) {
	d, err := s.az.Authorize(ctx, a, authorize.ActionAgentTriggerersRead, kit.AgentResource(a.ID))
	if err != nil {
		return authorize.TriggererSet{}, err
	}
	if err := d.Err(); err != nil {
		return authorize.TriggererSet{}, err
	}
	return s.set.Triggerers(ctx, a.ID)
}
