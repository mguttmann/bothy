// SPDX-License-Identifier: Apache-2.0

package reports

import (
	"context"
	"errors"
	"slices"
	gosync "sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/kit"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/late"
	"github.com/OWNER/bothy/services/server/internal/agents/domain"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
)

// Config holds the configuration of the reports, bound in internal/wire with the presence keys.
type Config struct {
	// PersistInterval is agent.heartbeat_persist_interval: an unchanged readiness or wait list is
	// applied again once the last application is this old, so another node's list is replaced.
	PersistInterval time.Duration `config:"agent.heartbeat_persist_interval"`
}

// Readiness is the part of chat.ProjectBindings the heartbeat applies project readiness with
// (M2-03 note 7).
type Readiness interface {
	ApplyProjectReadiness(ctx context.Context, agentID ids.ID, reports []chat.ProjectReadiness) error
	// BoundProjectFolders returns the entries of names that the workspace_ref of a binding
	// names, compared without case (M4-44).
	BoundProjectFolders(ctx context.Context, names []string) ([]string, error)
	// ProjectTrashRequests and ApplyProjectTrashResults are chat.ProjectTrash: the folder moves
	// of deleted forums the runner owes, and the outcomes it reports (09 18.15, D-DEL-11).
	ProjectTrashRequests(ctx context.Context, agentID ids.ID) ([]chat.ProjectTrashRequest, error)
	ApplyProjectTrashResults(ctx context.Context, agentID ids.ID, results []chat.ProjectTrashResult) error
}

// RunWaits is the port of runs the heartbeat applies waiting_runs with (09 4.8 and 5.2.1,
// F-WARTESCHLANGE-GRUND): every listed queued run of the agent gets its wait reason, and a queued
// run of the agent with a runner reason that is not listed gets none.
type RunWaits interface {
	ApplyRunWaits(ctx context.Context, agentID ids.ID, waits []agents.RunWait) error
}

// FolderStore is the outgoing port over agents.reported_project_folders (implemented by
// adapters/postgres, M4-44). The write runs only inside a unit of work.
type FolderStore interface {
	// WriteProjectFolders stores names as reported_project_folders of id (M4-44); an empty list
	// is stored as an empty array, never NULL. It changes no other column and not the version.
	WriteProjectFolders(ctx context.Context, id ids.ID, names []string) error
	// GetProjectFolders returns reported_project_folders of id; reported is false while the
	// column is NULL, found is false for an unknown id.
	GetProjectFolders(ctx context.Context, id ids.ID) (names []string, reported, found bool, err error)
}

// Deps are the collaborators of the reports. Readiness and RunWaits exist only after the agents
// step (chat and runs start later); internal/wire binds them with BindReadiness and BindRunWaits
// and the start fails while one is unbound (CheckBound).
type Deps struct {
	Store FolderStore
	// UoW runs the write of the project folders; internal/wire passes it exempt from the
	// maintenance mode, like the stored presence (D-M7-08-9).
	UoW        txn.UnitOfWork
	Authorizer authorize.Authorizer
}

// Service applies the members of a heartbeat that belong to the projects of a runner or to
// another module (V3-74): project readiness and the folder moves through chat, the reported
// project folders, and the wait reasons of the queued runs through runs; and it answers
// listAgentProjectFolders. It keeps per agent the last list this process applied, so an unchanged
// list is not applied again. It implements presence.Reports and agents.ProjectFolderList and is
// safe for concurrent use.
type Service struct {
	cfg       Config
	d         Deps
	readiness *late.Port[Readiness]
	runWaits  *late.Port[RunWaits]

	mu     gosync.Mutex
	agents map[ids.ID]*applied
}

// Compile-time check: the incoming port of listAgentProjectFolders.
var _ agents.ProjectFolderList = (*Service)(nil)

// applied is what this process last applied for one agent. mu runs the reports of the agent one
// after the other; the tracker calls Apply under the beat lock of the agent anyway.
type applied struct {
	mu gosync.Mutex
	// readiness is the last project readiness list this process applied at readinessAt;
	// readinessSet tells an applied empty list from none.
	readiness    []domain.Readiness
	readinessSet bool
	readinessAt  time.Time
	// waits is the last waiting_runs list this process applied at waitsAt; waitsSet tells an
	// applied empty list from none (F-WARTESCHLANGE-GRUND).
	waits    []domain.WaitingRun
	waitsSet bool
	waitsAt  time.Time
	// folders is the last project folder list this process wrote; foldersSet tells a written
	// empty list from none (M4-44).
	folders    []string
	foldersSet bool
}

// New returns the reports. Errors: a missing collaborator or a persist interval that is not
// positive.
func New(cfg Config, d Deps) (*Service, error) {
	if d.Store == nil || d.UoW == nil || d.Authorizer == nil {
		return nil, errors.New("agents: the reports need the folder store, a unit of work and the Authorizer")
	}
	if cfg.PersistInterval <= 0 {
		return nil, errors.New("agents: agent.heartbeat_persist_interval must be positive")
	}
	return &Service{
		cfg: cfg, d: d, agents: map[ids.ID]*applied{},
		readiness: late.New[Readiness]("agents reports readiness (chat)"),
		runWaits:  late.New[RunWaits]("agents reports run waits (runs)"),
	}, nil
}

// BindReadiness binds the readiness port of chat (M2-03).
func (s *Service) BindReadiness(r Readiness) { s.readiness.Bind(r) }

// BindRunWaits binds the run waits port of runs (F-WARTESCHLANGE-GRUND); without it a heartbeat
// applies no waiting_runs.
func (s *Service) BindRunWaits(w RunWaits) { s.runWaits.Bind(w) }

// CheckBound returns an error naming every port internal/wire has not bound yet; the start
// fails with it (V3-74).
func (s *Service) CheckBound() error { return late.Check(s.readiness, s.runWaits) }

// of returns the applied lists of agentID, creating them.
func (s *Service) of(agentID ids.ID) *applied {
	s.mu.Lock()
	defer s.mu.Unlock()
	a, ok := s.agents[agentID]
	if !ok {
		a = &applied{}
		s.agents[agentID] = a
	}
	return a
}

// Apply implements presence.Reports, in this order: project readiness, the project folders, the
// waiting runs and the folder moves; it returns the moves the runner still owes for
// HeartbeatAck.project_trash. Any error fails the heartbeat with internal_error, except the
// validation error of a duplicate channel of chat.
func (s *Service) Apply(ctx context.Context, agentID ids.ID, r domain.Report, now time.Time) ([]agents.ProjectTrashRequest, error) {
	a := s.of(agentID)
	a.mu.Lock()
	defer a.mu.Unlock()
	if err := s.applyReadiness(ctx, agentID, a, r, now); err != nil {
		return nil, err
	}
	if err := s.applyFolders(ctx, agentID, a, r); err != nil {
		return nil, err
	}
	if err := s.applyWaits(ctx, agentID, a, r, now); err != nil {
		return nil, err
	}
	return s.applyTrash(ctx, agentID, r)
}

// applyTrash hands the folder move outcomes of r to chat, which stores each once and audits it
// as channel.project.trash (09 18.15, D-DEL-11), and returns the moves the runner still owes for
// HeartbeatAck.project_trash. Any error of the port fails the heartbeat with internal_error.
func (s *Service) applyTrash(ctx context.Context, agentID ids.ID, r domain.Report) ([]agents.ProjectTrashRequest, error) {
	port, ok := s.readiness.Get()
	if !ok {
		// Reports without chat (a second node in a test, or before the chat step) owe nothing;
		// results they cannot hand on fail the heartbeat.
		if len(r.TrashResults) > 0 {
			return nil, errs.New(errs.CodeInternalError, "agents: no readiness port bound")
		}
		return nil, nil
	}
	if len(r.TrashResults) > 0 {
		results := make([]chat.ProjectTrashResult, 0, len(r.TrashResults))
		for _, tr := range r.TrashResults {
			results = append(results, chat.ProjectTrashResult{ChannelID: tr.ChannelID, Result: tr.Result, Reason: tr.Reason})
		}
		if err := port.ApplyProjectTrashResults(ctx, agentID, results); err != nil {
			return nil, kit.Internal(err, "agents: applying folder move outcomes")
		}
	}
	reqs, err := port.ProjectTrashRequests(ctx, agentID)
	if err != nil {
		return nil, kit.Internal(err, "agents: reading the folder moves")
	}
	if len(reqs) == 0 {
		return nil, nil
	}
	out := make([]agents.ProjectTrashRequest, 0, len(reqs))
	for _, req := range reqs {
		out = append(out, agents.ProjectTrashRequest{ChannelID: req.ChannelID, WorkspaceRef: req.WorkspaceRef})
	}
	return out, nil
}

// applyReadiness applies project_readiness of r through chat when the member is present and the
// list differs from the last one this process applied for the agent, or that application is at
// least PersistInterval old: a binding change resets the stored readiness (09 section 4.8), and a
// runner that keeps its list must still reach it, also through another node. Any error of the
// port fails the heartbeat with internal_error, except the validation error of a duplicate
// channel, which domain.DecodeHeartbeat already refuses.
func (s *Service) applyReadiness(ctx context.Context, agentID ids.ID, a *applied, r domain.Report, now time.Time) error {
	if !r.ReadinessGiven || (a.readinessSet && slices.Equal(a.readiness, r.Readiness) && now.Sub(a.readinessAt) < s.cfg.PersistInterval) {
		return nil
	}
	port, ok := s.readiness.Get()
	if !ok {
		return errs.New(errs.CodeInternalError, "agents: no readiness port bound")
	}
	reports := make([]chat.ProjectReadiness, 0, len(r.Readiness))
	for _, rd := range r.Readiness {
		pr := chat.ProjectReadiness{ChannelID: rd.ChannelID, Ready: rd.Ready, Reason: rd.Reason}
		if rd.TrashGiven {
			pr.TrashCheck = &chat.ProjectTrashCheckReport{OK: rd.TrashOK, Reason: rd.TrashReason}
		}
		reports = append(reports, pr)
	}
	if err := port.ApplyProjectReadiness(ctx, agentID, reports); err != nil {
		if errs.KindOf(err) == errs.KindBadRequest {
			return err
		}
		return kit.Internal(err, "agents: applying project readiness")
	}
	a.readiness, a.readinessSet, a.readinessAt = slices.Clone(r.Readiness), true, now
	return nil
}

// applyWaits hands waiting_runs of r to runs when the list (absent counts as empty) differs from
// the last one this process applied for the agent, or that application is at least
// PersistInterval old: another node may have applied another list meanwhile (09 4.8, 5.2.1;
// F-WARTESCHLANGE-GRUND). Without a bound port nothing is applied. Any error of the port fails the
// heartbeat with internal_error.
func (s *Service) applyWaits(ctx context.Context, agentID ids.ID, a *applied, r domain.Report, now time.Time) error {
	port, ok := s.runWaits.Get()
	if !ok {
		return nil
	}
	list := r.Waiting
	if list == nil {
		list = []domain.WaitingRun{}
	}
	if a.waitsSet && slices.Equal(a.waits, list) && now.Sub(a.waitsAt) < s.cfg.PersistInterval {
		return nil
	}
	waits := make([]agents.RunWait, 0, len(list))
	for _, w := range list {
		waits = append(waits, agents.RunWait{RunID: w.RunID, Reason: w.Reason})
	}
	if err := port.ApplyRunWaits(ctx, agentID, waits); err != nil {
		return kit.Internal(err, "agents: applying the waiting runs")
	}
	a.waits, a.waitsSet, a.waitsAt = slices.Clone(list), true, now
	return nil
}

// applyFolders writes project_folders of r as agents.reported_project_folders when the member is
// present and the list differs from the last one this process wrote for the agent (09 section
// 4.8, M4-44), in its own unit of work. Any error fails the heartbeat with internal_error.
func (s *Service) applyFolders(ctx context.Context, agentID ids.ID, a *applied, r domain.Report) error {
	if !r.FoldersGiven || (a.foldersSet && slices.Equal(a.folders, r.Folders)) {
		return nil
	}
	names := slices.Clone(r.Folders)
	if names == nil {
		names = []string{}
	}
	err := s.d.UoW.Do(ctx, func(ctx context.Context) error {
		return s.d.Store.WriteProjectFolders(ctx, agentID, names)
	})
	if err != nil {
		return kit.Internal(err, "agents: storing the project folders")
	}
	a.folders, a.foldersSet = names, true
	return nil
}
