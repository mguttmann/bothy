// SPDX-License-Identifier: Apache-2.0

package presence

import (
	"context"
	"encoding/json"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/kit"
	"github.com/OWNER/bothy/services/server/internal/agents/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Heartbeat implements agents.Presence, the use case of brief M2-20 note 2, in this order (the
// rate limit rl.agent_runtime ran before, in the chain or the gateway):
//
//  1. authorize(actor, agent.heartbeat, the actor's own agent): people and apps get forbidden
//     subject_kind_not_allowed from AgentSelf, audited by authz; the body carries no agent id, so
//     an agent reports only for itself;
//  2. decode and validate (domain.DecodeHeartbeat): one validation_failed with every field error;
//  3. read the configured and stored values, every heartbeat, so a value changed in another
//     process counts at once;
//  4. the reports of the runner (Deps.Reports, package reports): project readiness and the folder
//     moves through chat, the project folders and the wait reasons of its queued runs, each only
//     when its list changed since this process applied it (D-M2-20-10);
//  5. a change of the reported mode or class: lock the row, compare again, store at once and
//     audit agent.heartbeat in the same transaction (D-M2-20-3);
//  6. update the entry (dirty unless step 5 wrote it), reassess, re-arm the deadline;
//  7. publish agent.presence_changed when state or reported mode changed (D-M2-20-4).
//
// It writes no agents.version, no agent.updated, no permission_version and no event_log row.
//
// Locks (docs/DECISIONS.md D-M2-21-11): the heartbeats of one agent run one after the other under
// the entry's beat lock, which only Heartbeat takes and never inside a unit of work (the route is
// exempt from Idempotency-Key). Steps 3 to 5 wait for the database, so they run under the beat
// lock only; the entry lock guards the fields and is never held across a database call, because
// its other holders (reads for agent.updated, Changed, the gauges, the flush, the timer) may run
// in a unit that holds the agents or a channel row a heartbeat waits for.
func (t *Tracker) Heartbeat(ctx context.Context, body json.RawMessage) (agents.PresenceStatus, error) {
	a, ok := actor.FromContext(ctx)
	if !ok {
		a = actor.Anonymous()
	}
	d, err := t.d.Authorizer.Authorize(ctx, a, authorize.ActionAgentHeartbeat, kit.AgentResource(a.ID))
	if err != nil {
		return agents.PresenceStatus{}, err
	}
	if err := d.Err(); err != nil {
		return agents.PresenceStatus{}, err
	}
	report, fes := domain.DecodeHeartbeat(body)
	if len(fes) > 0 {
		return agents.PresenceStatus{}, errs.New(errs.CodeValidationFailed, "The heartbeat is not valid.").WithFields(fes...)
	}
	e, err := t.lookup(ctx, a.ID)
	if err != nil {
		return agents.PresenceStatus{}, kit.Internal(err, "agents: the principal of a heartbeat")
	}
	e.beat.Lock()
	defer e.beat.Unlock()
	e.mu.Lock()
	changes := e.changes
	e.mu.Unlock()
	row, err := t.presenceRow(ctx, a.ID, report)
	if err != nil {
		return agents.PresenceStatus{}, err
	}
	now := t.d.Clock.Now()
	takeover := t.takeover(e, row, now)
	trash, err := t.d.Reports.Apply(ctx, a.ID, report, now)
	if err != nil {
		return agents.PresenceStatus{}, err
	}
	wrote, err := t.store(ctx, a.ID, row, report, now, takeover)
	if err != nil {
		return agents.PresenceStatus{}, err
	}
	e.mu.Lock()
	// A Changed that ran since the read above took newer configured values.
	if e.changes == changes {
		e.target = row.Target
	}
	e.report, e.last, e.state = report, now, report.State
	e.fed, e.elsewhere = true, false
	e.dirty = !wrote
	if takeover {
		// Another node may have announced the agent offline meanwhile: announce this state again.
		e.pubState = ""
	}
	e.deadline = now.Add(t.cfg.PresenceTimeout)
	t.reassess(e, now)
	if !t.stopped.Load() {
		t.arm(e, now)
	}
	by := a.ID
	ev, publish := t.presenceEvent(e, &by)
	st := t.status(e, now)
	e.mu.Unlock()
	if publish {
		t.send(ctx, e.id, ev)
	}
	st.ProjectTrash = trash
	return st, nil
}

// takeover fills an unloaded entry from row and reports whether this heartbeat takes the agent
// over on this node: the entry was not fed here since it was filled, the row holds a newer
// heartbeat of another node, or the agent comes back from offline or unknown (D-M7-17-10).
func (t *Tracker) takeover(e *entry, row domain.PresenceRow, now time.Time) bool {
	e.mu.Lock()
	defer e.mu.Unlock()
	over := !e.loaded || !e.fed || row.LastHeartbeatAt.After(e.last) || !e.state.Present()
	if !e.loaded {
		t.fill(e, row, now)
	}
	return over
}

// store writes a change of the reported mode or class (storeChange) and otherwise, on a takeover
// or a change of the ceiling hosts_agents, the heartbeat at once with the monotone
// PersistHeartbeat, so the node the agent left sees it before its own deadline (D-M7-17-10) and
// the hosting rules read the runner's current ceiling (A1-03, 26 3.1 item 3). wrote is false when
// the heartbeat waits for the flush.
func (t *Tracker) store(ctx context.Context, id ids.ID, row domain.PresenceRow, r domain.Report, now time.Time, takeover bool) (bool, error) {
	wrote, err := t.storeChange(ctx, id, row, r, now)
	hostsChanged := row.Stored.Reported().HostsAgents != r.Reported().HostsAgents
	if err != nil || wrote || (!takeover && !hostsChanged) {
		return wrote, err
	}
	err = t.d.UoW.Do(ctx, func(ctx context.Context) error {
		_, err := t.d.Store.PersistHeartbeat(ctx, Write{ID: id, State: r.State, Report: r, LastHeartbeatAt: now})
		return err
	})
	if err != nil {
		return false, kit.Internal(err, "agents: storing the first heartbeat on this node")
	}
	return true, nil
}

// presenceRow reads the stored row of the agent id for its heartbeat r and refuses a capability
// the agent may not report (hostsAgentsAllowed). Errors: internal_error; validation_failed.
func (t *Tracker) presenceRow(ctx context.Context, id ids.ID, r domain.Report) (domain.PresenceRow, error) {
	row, found, err := t.d.Store.GetPresenceRow(ctx, id)
	if err != nil || !found {
		return domain.PresenceRow{}, kit.Internal(err, "agents: the record of a heartbeat")
	}
	return row, hostsAgentsAllowed(row, r)
}

// hostsAgentsAllowed refuses the capability hosts_agents in the heartbeat of a built-in agent: its
// runner sends the hosted agent's heartbeat with the runner's capabilities except hosts_agents
// (26 3.2 item 2), and a hosted agent never hosts. Errors: validation_failed on
// /details/capabilities/hosts_agents with not_allowed.
func hostsAgentsAllowed(row domain.PresenceRow, r domain.Report) error {
	c := r.Details.Capabilities
	if row.AdapterKind != domain.AdapterClaudeAgent || c == nil || c.HostsAgents == "" {
		return nil
	}
	const pointer = "/details/capabilities/hosts_agents"
	return errs.New(errs.CodeValidationFailed, "The heartbeat is not valid.").
		WithFields(errs.FieldError{Pointer: pointer, Code: domain.FieldNotAllowed, Detail: "a built-in agent does not host agents"})
}

// storeChange stores and audits a change of the reported mode or class at once (D-M2-20-3): one
// unit of work locks the row, compares again and, when still different, writes both columns with
// the whole reported state and records agent.heartbeat allow with the old and new values. wrote
// is false when nothing changed or another process stored the same values first.
func (t *Tracker) storeChange(ctx context.Context, id ids.ID, row domain.PresenceRow, r domain.Report, now time.Time) (bool, error) {
	if _, changed := domain.ReportedChange(row.Stored.Reported(), r.Reported()); !changed {
		return false, nil
	}
	wrote := false
	err := t.d.UoW.Do(ctx, func(ctx context.Context) error {
		wrote = false
		locked, found, err := t.d.Store.LockPresenceRow(ctx, id)
		if err != nil || !found {
			return kit.Internal(err, "agents: locking the record of a heartbeat")
		}
		details, changed := domain.ReportedChange(locked.Stored.Reported(), r.Reported())
		if !changed {
			return nil
		}
		if err := t.d.Store.WriteReportedChange(ctx, Write{ID: id, State: r.State, Report: r, LastHeartbeatAt: now}); err != nil {
			return err
		}
		wrote = true
		return t.d.Audit.Record(ctx, auditing.Entry{Action: string(authorize.ActionAgentHeartbeat), Decision: auditing.DecisionAllow,
			ResourceKind: kit.ResourceAgent, ResourceID: id, Attrs: auditAttrs(details)})
	})
	if err != nil {
		return false, kit.Internal(err, "agents: storing a change of the reported mode")
	}
	return wrote, nil
}

// auditAttrs converts the details of a reported change; every value is a code (SEC-AUD-5).
func auditAttrs(d domain.AuditDetails) auditing.Attrs {
	attrs := auditing.Attrs{}
	for k, v := range d.Map() {
		attrs[k] = auditing.Code(v)
	}
	return attrs
}
