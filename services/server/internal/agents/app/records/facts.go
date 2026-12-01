// SPDX-License-Identifier: Apache-2.0

package records

import (
	"context"
	"errors"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/domain"
	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// FactStore is the part of Store the facts read.
type FactStore interface {
	// Agent returns the record id; found is false for an unknown id.
	Agent(ctx context.Context, id ids.ID) (a domain.Agent, found bool, err error)
	// Agents returns the records of list without a lock, ascending by id.
	Agents(ctx context.Context, list []ids.ID) ([]domain.Agent, error)
}

// Principals is the part of identity.Directory the facts read handle and status with.
type Principals interface {
	Principals(ctx context.Context, ids []ids.ID) (map[ids.ID]identity.PrincipalView, error)
}

// Facts answers the reads other modules make about agents without authorization (V3-74): the run
// facts of runs (agents.Facts, M2-05), the backend view of stats (agents.BackendSource, M6-14)
// and whether a principal is a built-in agent for identity (identity.HostedAgents, A1-03). It
// never authorizes and never writes. It is safe for concurrent use.
type Facts struct {
	store FactStore
	dir   Principals
}

// Compile-time checks: the read ports of runs, stats and identity.
var (
	_ agents.Facts          = (*Facts)(nil)
	_ agents.BackendSource  = (*Facts)(nil)
	_ identity.HostedAgents = (*Facts)(nil)
)

// NewFacts returns the facts over store (the agents postgres repository) and dir (the principal
// directory of identity). Errors: a missing collaborator.
func NewFacts(store FactStore, dir Principals) (*Facts, error) {
	if store == nil || dir == nil {
		return nil, errors.New("agents: the facts need the store and the principal directory")
	}
	return &Facts{store: store, dir: dir}, nil
}

// RunFacts implements agents.Facts: one read of the records and one Directory.Principals call,
// both in the ambient transaction of ctx and without a unit of work of their own, so runs sees
// the facts of its own transaction. It never authorizes, because runs decides with agent.invoke
// and never shows the facts. Ids without an agent record (people, apps, unknown ids) are absent;
// a record without its principal is an internal error, as in List.
func (s *Facts) RunFacts(ctx context.Context, agentIDs []ids.ID) (map[ids.ID]agents.RunFacts, error) {
	out := map[ids.ID]agents.RunFacts{}
	recs, err := s.store.Agents(ctx, agentIDs)
	if err != nil || len(recs) == 0 {
		return out, err
	}
	list := make([]ids.ID, 0, len(recs))
	for _, rec := range recs {
		list = append(list, rec.ID)
	}
	principals, err := s.dir.Principals(ctx, list)
	if err != nil {
		return nil, err
	}
	for _, rec := range recs {
		p, ok := principals[rec.ID]
		if !ok {
			return nil, errs.New(errs.CodeInternalError, "agents: a record without its principal")
		}
		out[rec.ID] = agents.RunFacts{
			ID: rec.ID, Handle: p.Handle, Status: string(p.Status), BillingMode: string(rec.Policy.Mode),
			CredentialHolderID: rec.Policy.HolderID, ToolClass: string(rec.ToolClass),
			ComponentsAllowed:  rec.Config.Allows(domain.CapabilityComponents),
			FollowupsPermitted: rec.Config.Permission(domain.CapabilityFollowups), FollowupsReported: rec.Reported.Followups,
			FilesOutPermitted: rec.Config.Permission(domain.CapabilityFilesOut),
			VoicePermitted:    rec.Config.Permission(domain.CapabilityVoice), VoiceReported: rec.Reported.VoiceInput,
		}
	}
	return out, nil
}

// IsHostedAgent implements identity.HostedAgents: whether principalID is an agent with the
// adapter kind claude_agent. createToken refuses a token for it (26 3.3 item 3).
func (s *Facts) IsHostedAgent(ctx context.Context, principalID ids.ID) (bool, error) {
	rec, found, err := s.store.Agent(ctx, principalID)
	if err != nil {
		return false, err
	}
	return found && rec.AdapterKind == domain.AdapterClaudeAgent, nil
}
