// SPDX-License-Identifier: Apache-2.0

package sessions

import (
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/kit"
	"github.com/OWNER/bothy/services/server/internal/agents/domain"
	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
)

// Config holds the configuration of the session use cases, bound in internal/wire
// (wire.SessionsConfig).
type Config struct {
	// SessionRefMaxBytes is agent.session_ref_max_bytes, the longest external session reference
	// in bytes (M2-12 design note 13).
	SessionRefMaxBytes int `config:"agent.session_ref_max_bytes"`
}

// ThreadInfos is the part of chat.Threads the sessions read: the routing data of a thread without
// an authorization (unknown gives not_found).
type ThreadInfos interface {
	Info(ctx context.Context, threadID ids.ID) (chat.ThreadInfo, error)
}

// Deps are the collaborators of the session use cases.
type Deps struct {
	// Store reads and writes agent_sessions.
	Store Store
	// Threads gives the routing data of a thread (chat).
	Threads ThreadInfos
	// Channels gives the effective operator of a channel (chat, 03 R-DM-21).
	Channels chat.TriggerFacts
	// Runs is the declared source of the active run of a thread (runs implements it); nil is the
	// empty source, which answers "no run" (02 section 4.4).
	Runs agents.RunSource
	// UoW runs every operation; the calls of runs join the caller's unit of work.
	UoW txn.UnitOfWork
	// Authorizer decides the four actions agent_session.*.
	Authorizer authorize.Authorizer
	// Audit writes the allow entry of agent_session.bind.
	Audit auditing.Recorder
	// Events appends agent_session.changed.
	Events eventlog.Appender
	// Clock gives the times of the rows; nil means clock.System().
	Clock clock.Clock
	// Log receives the line of a start whose reference could not be attached; nil means
	// slog.Default().
	Log *slog.Logger
}

// Service implements agents.Sessions (M2-12, docs/spec/09-agents.md section 9). It is
// safe for concurrent use.
type Service struct {
	cfg Config
	d   Deps
}

// Compile-time check: the incoming port.
var _ agents.Sessions = (*Service)(nil)

// Compile-time check: Service is the read of the run context (M2-13).
var _ agents.RunSessions = (*Service)(nil)

// RunSession implements agents.RunSessions (M2-13 design note 5): the row sessionID among the
// sessions of the thread (ThreadSessions, the history of one thread), without authorization and
// without a lock; runs authorized run.context.read first. A zero id is no row.
func (s *Service) RunSession(ctx context.Context, threadID, sessionID ids.ID) (agents.Session, bool, error) {
	if sessionID.IsZero() {
		return agents.Session{}, false, nil
	}
	rows, err := s.d.Store.ThreadSessions(ctx, threadID)
	if err != nil {
		return agents.Session{}, false, err
	}
	for _, r := range rows {
		if r.ID == sessionID {
			return r, true, nil
		}
	}
	return agents.Session{}, false, nil
}

// SessionRef returns the external reference of the row sessionID of the thread, or, for a zero
// sessionID, of the current session of agentID in the thread; "" for none. Like RunSession it
// neither authorizes nor locks: the cloud module reads it for the place of a run (CA-17,
// docs/spec/28-cloud-agents.md 16.3).
func (s *Service) SessionRef(ctx context.Context, threadID, agentID, sessionID ids.ID) (string, error) {
	rows, err := s.d.Store.ThreadSessions(ctx, threadID)
	if err != nil {
		return "", err
	}
	for _, r := range rows {
		if r.ID == sessionID || sessionID.IsZero() && r.IsCurrent && r.AgentID == agentID {
			return r.ExternalSessionRef, nil
		}
	}
	return "", nil
}

// New returns the session use cases. Errors: a missing collaborator or
// agent.session_ref_max_bytes below 1.
//
// Example:
//
//	svc, err := app.New(app.Config{SessionRefMaxBytes: max}, app.Deps{Store: store, ...})
func New(cfg Config, d Deps) (*Service, error) {
	if d.Store == nil || d.Threads == nil || d.Channels == nil || d.UoW == nil || d.Authorizer == nil || d.Audit == nil || d.Events == nil {
		return nil, errors.New("agents: New needs every collaborator")
	}
	if cfg.SessionRefMaxBytes < 1 {
		return nil, errors.New("agents: agent.session_ref_max_bytes must be at least 1")
	}
	if d.Clock == nil {
		d.Clock = clock.System()
	}
	if d.Log == nil {
		d.Log = slog.Default()
	}
	return &Service{cfg: cfg, d: d}, nil
}

// Values of the events, the audit entries and the descriptors of the sessions (05 sections 4.6
// and 6; M2-12 design note 15).
const (
	eventSessionChanged = "agent_session.changed"
	resourceThread      = "thread"
	receiveThreadRead   = "thread.read"
	stateRunning        = "running"
	stateWaitingInput   = "waiting_input"
	threadKindThread    = "thread"
	originHuman         = "human"

	attrSessionID         = "session_id"
	attrEndedSessionID    = "ended_session_id"
	attrTakenOverSession  = "taken_over_session_id"
	attrTakenOverThread   = "taken_over_thread_id"
	attrTakeOver          = "take_over"
	attrCause             = "cause"
	causeBind             = "bind"
	causeImport           = "import"
	logAttachSkipped      = "agents: the session reference of a run start was not attached; the thread or the reference has another current session"
	logKeyRunID           = "bothy.run_id"
	logKeyThreadID        = "bothy.thread_id"
	maxLockAttempts       = 3
	errMsgLockedRowsDrift = "agents: the session rows kept changing while they were locked"
)

// invokeDenials are the reasons of the agent.invoke guard that a session switch answers with 403
// agent_invocation_denied, as M2-09 maps the agent.invoke denials of run.token.renew (AG-29;
// M2-12 design note 5). Every other denial keeps the code of its outcome.
var invokeDenials = map[authorize.Reason]bool{
	"agent_not_reachable": true, "billing_mode_personal_not_holder": true, "tool_class_owner_only": true,
	"project_not_ready": true, "dev_environment_not_ready": true, "run_active_other_agent": true,
	"operator_cannot_serve_project": true,
}

// now is the clock time in the precision of the columns.
func (s *Service) now() time.Time { return s.d.Clock.Now().UTC().Truncate(time.Microsecond) }

// thread loads the routing data of threadID; unknown gives not_found.
func (s *Service) thread(ctx context.Context, threadID ids.ID) (chat.ThreadInfo, error) {
	if threadID.IsZero() {
		return chat.ThreadInfo{}, kit.Invisible()
	}
	return s.d.Threads.Info(ctx, threadID)
}

// operator returns the operator of the thread: the fixed operator of a thread of kind thread
// (R-DM-12), the effective operator of the channel for a main thread (R-DM-21); zero for none.
func (s *Service) operator(ctx context.Context, info chat.ThreadInfo) (ids.ID, error) {
	if info.Kind == threadKindThread {
		return info.OperatorAgentID, nil
	}
	ch, err := s.d.Channels.TriggerChannel(ctx, info.ChannelID)
	if err != nil {
		return ids.ID{}, err
	}
	return ch.EffectiveOperatorID, nil
}

// threadResource describes the thread info for a session action; invoke adds the facts of the
// agent.invoke guard of a session switch (M2-12 design note 5).
func threadResource(info chat.ThreadInfo, invoke *authorize.InvokeFacts) authorize.Resource {
	return authorize.Resource{
		Kind: authorize.ResourceThread, ID: info.ID, ChannelID: info.ChannelID, SpaceID: info.SpaceID, OwnerID: info.CreatedBy,
		Invoke: invoke,
	}
}

// switchFacts are the agent.invoke facts of a session switch: the operator addressed explicitly
// (the mention rule counts as met), a human trigger, no active run (point 8 does not apply).
func switchFacts(op ids.ID) *authorize.InvokeFacts {
	return &authorize.InvokeFacts{AgentID: op, TriggerOrigin: originHuman, MentionsAgent: true}
}

// authorize decides act on r; a guard reason of agent.invoke becomes 403 agent_invocation_denied
// with that reason, every other denial its own problem. authz audits every denial (R-AZ-04).
func (s *Service) authorize(ctx context.Context, a actor.Actor, act authorize.Action, r authorize.Resource) error {
	d, err := s.d.Authorizer.Authorize(ctx, a, act, r)
	if err != nil {
		return err
	}
	if d.Allowed() {
		return nil
	}
	if d.Outcome == authorize.OutcomeForbidden && invokeDenials[d.Reason] {
		return errs.New(errs.CodeAgentInvocationDenied, "").WithReason(string(d.Reason))
	}
	return d.Err()
}

// List implements agents.Sessions (listAgentSessions, agent_session.read): every row of the
// thread newest first; no audit (05 4.6).
func (s *Service) List(ctx context.Context, a actor.Actor, threadID ids.ID) ([]agents.Session, error) {
	ctx, err := kit.WithCaller(ctx, a)
	if err != nil {
		return nil, err
	}
	var out []agents.Session
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		info, err := s.thread(ctx, threadID)
		if err != nil {
			return err
		}
		if err := s.authorize(ctx, a, authorize.ActionAgentSessionRead, threadResource(info, nil)); err != nil {
			return err
		}
		out, err = s.d.Store.ThreadSessions(ctx, info.ID)
		return err
	})
	if err != nil {
		return nil, err
	}
	if out == nil {
		out = []agents.Session{}
	}
	return out, nil
}

// Reset implements agents.Sessions (resetAgentSession, agent_session.reset; 09 9.2, M2-12 design
// note 7): the current row ends with reset, agent_session.changed follows, and the ended row is
// the answer. A run in progress keeps its row. No allow audit (05 4.6).
func (s *Service) Reset(ctx context.Context, a actor.Actor, threadID ids.ID) (agents.Session, error) {
	ctx, err := kit.WithCaller(ctx, a)
	if err != nil {
		return agents.Session{}, err
	}
	var out agents.Session
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		info, err := s.thread(ctx, threadID)
		if err != nil {
			return err
		}
		op, err := s.operator(ctx, info)
		if err != nil {
			return err
		}
		if err := s.authorize(ctx, a, authorize.ActionAgentSessionReset, threadResource(info, switchFacts(op))); err != nil {
			return err
		}
		cur, found, err := s.lockCurrent(ctx, info.ID)
		if err != nil {
			return err
		}
		if !found {
			return errs.New(errs.CodeConflict, "the thread has no current session").WithReason(agents.ReasonNoCurrentSession)
		}
		out, err = s.end(ctx, cur, domain.EndReset)
		if err != nil {
			return err
		}
		return s.emitChanged(ctx, info, out)
	})
	return out, err
}

// lockCurrent locks the current row of thread. Under READ COMMITTED the locking read skips a row
// that a concurrent change ended while the read waited on its lock, and the row that replaced it
// is not in the read's snapshot; a fresh read then tells whether a row is current, and the lock is
// tried again (design note 7 b: 409 no_current_session only when no row is current).
func (s *Service) lockCurrent(ctx context.Context, thread ids.ID) (agents.Session, bool, error) {
	for range maxLockAttempts {
		cur, found, err := s.d.Store.LockCurrentSession(ctx, thread)
		if err != nil || found {
			return cur, found, err
		}
		if _, again, err := s.d.Store.CurrentSession(ctx, thread); err != nil || !again {
			return agents.Session{}, false, err
		}
	}
	return agents.Session{}, false, errs.New(errs.CodeUnavailable, errMsgLockedRowsDrift)
}

// end ends the locked current row cur with reason.
func (s *Service) end(ctx context.Context, cur agents.Session, reason string) (agents.Session, error) {
	ended, err := domain.EndSession(toDomain(cur), reason, s.now())
	if err != nil {
		return agents.Session{}, errs.Wrap(errs.CodeInternalError, err, "agents: ending a session")
	}
	row, changed, err := s.d.Store.EndSession(ctx, SessionEnd{ID: cur.ID, Version: cur.Version, Reason: reason, At: ended.EndedAt})
	if err != nil {
		return agents.Session{}, err
	}
	if !changed {
		return agents.Session{}, errs.New(errs.CodeInternalError, "agents: a locked session row changed")
	}
	return row, nil
}

// Bind implements agents.Sessions (bindAgentSession, agent_session.bind; 09 9.4, M2-12 design
// note 8).
func (s *Service) Bind(ctx context.Context, a actor.Actor, threadID ids.ID, cmd agents.BindCmd) (agents.Session, error) {
	ctx, err := kit.WithCaller(ctx, a)
	if err != nil {
		return agents.Session{}, err
	}
	var out agents.Session
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		var err error
		out, err = s.bind(ctx, a, threadID, cmd)
		return err
	})
	return out, err
}

// bindTarget is the thread in which the reference of a bind is current, if any.
type bindTarget struct {
	row  agents.Session
	info chat.ThreadInfo
	set  bool
}

// bind is Bind inside its unit of work, in the order of design note 8.
func (s *Service) bind(ctx context.Context, a actor.Actor, threadID ids.ID, cmd agents.BindCmd) (agents.Session, error) {
	info, err := s.thread(ctx, threadID)
	if err != nil {
		return agents.Session{}, err
	}
	op, err := s.operator(ctx, info)
	if err != nil {
		return agents.Session{}, err
	}
	// A reference that fails the validation is current nowhere and never reaches the database
	// before the permission is decided (a NUL would fail the query, R-AZ-01); step d refuses it.
	refErr := domain.CheckExternalSessionRef(cmd.ExternalSessionRef, s.cfg.SessionRefMaxBytes)
	var target bindTarget
	if !op.IsZero() && refErr == nil {
		if target, err = s.boundElsewhere(ctx, op, cmd.ExternalSessionRef, info.ID); err != nil {
			return agents.Session{}, err
		}
	}
	res := threadResource(info, switchFacts(op))
	if target.set {
		res.TargetThreadID = target.row.ThreadID
	}
	if err := s.authorize(ctx, a, authorize.ActionAgentSessionBind, res); err != nil {
		return agents.Session{}, err
	}
	if refErr != nil {
		return agents.Session{}, refErr
	}
	if target.set && !cmd.TakeOver {
		return agents.Session{}, boundElsewhere()
	}
	cur, other, err := s.lockForBind(ctx, info.ID, target)
	if err != nil {
		return agents.Session{}, err
	}
	if cur.ID != cmd.ExpectedCurrentSessionID {
		return agents.Session{}, changedSession()
	}
	return s.rebind(ctx, info, op, cmd, cur, other)
}

// boundElsewhere finds the row in which (op, ref) is current in a thread other than thread.
func (s *Service) boundElsewhere(ctx context.Context, op ids.ID, ref string, thread ids.ID) (bindTarget, error) {
	row, found, err := s.d.Store.CurrentByRef(ctx, op, ref)
	if err != nil || !found || row.ThreadID == thread {
		return bindTarget{}, err
	}
	info, err := s.thread(ctx, row.ThreadID)
	if err != nil {
		return bindTarget{}, err
	}
	return bindTarget{row: row, info: info, set: true}, nil
}

// lockForBind locks the current row of thread and, when taking over, the row of the target, in
// ascending id (03 6.3), and returns them as they are under the locks: the current row of thread
// (zero ID for none) and the target row, nil when it is no longer current (the bind continues
// without a take-over). A current row that changes between the read and the lock is read again.
func (s *Service) lockForBind(ctx context.Context, thread ids.ID, target bindTarget) (agents.Session, *agents.Session, error) {
	for range maxLockAttempts {
		cur, other, stable, err := s.lockOnce(ctx, thread, target)
		if err != nil || stable {
			return cur, other, err
		}
	}
	return agents.Session{}, nil, errs.New(errs.CodeUnavailable, errMsgLockedRowsDrift)
}

// lockOnce is one attempt of lockForBind; stable is false when the current row of thread changed
// between the read and the lock.
func (s *Service) lockOnce(ctx context.Context, thread ids.ID, target bindTarget) (agents.Session, *agents.Session, bool, error) {
	cur, found, err := s.d.Store.CurrentSession(ctx, thread)
	if err != nil {
		return agents.Session{}, nil, false, err
	}
	var want []ids.ID
	if found {
		want = append(want, cur.ID)
	}
	if target.set {
		want = append(want, target.row.ID)
	}
	locked, err := s.d.Store.LockSessions(ctx, want)
	if err != nil {
		return agents.Session{}, nil, false, err
	}
	again, foundAgain, err := s.d.Store.CurrentSession(ctx, thread)
	if err != nil {
		return agents.Session{}, nil, false, err
	}
	if foundAgain != found || (found && again.ID != cur.ID) {
		return agents.Session{}, nil, false, nil
	}
	curRow, other := pickLocked(locked, cur.ID, target)
	return curRow, other, true, nil
}

// pickLocked returns the locked row curID (zero Session when curID is zero) and the locked target
// row while it is still current.
func pickLocked(locked []agents.Session, curID ids.ID, target bindTarget) (agents.Session, *agents.Session) {
	var curRow agents.Session
	var other *agents.Session
	for i := range locked {
		switch {
		case !curID.IsZero() && locked[i].ID == curID:
			curRow = locked[i]
		case target.set && locked[i].ID == target.row.ID && locked[i].IsCurrent:
			o := locked[i]
			other = &o
		}
	}
	return curRow, other
}

// endedRow is a row a bind ended, with the routing data of its thread for the event.
type endedRow struct {
	row  agents.Session
	info chat.ThreadInfo
}

// rebind ends the current row of the thread and, when taking over, the row of the other thread
// with rebind, inserts the new current row with started true and the cost baseline of design
// note 14, and writes the events and the allow audit entry.
func (s *Service) rebind(ctx context.Context, info chat.ThreadInfo, op ids.ID, cmd agents.BindCmd, cur agents.Session,
	other *agents.Session) (agents.Session, error) {
	baseline, currency, err := s.bindBaseline(ctx, op, cmd.ExternalSessionRef)
	if err != nil {
		return agents.Session{}, err
	}
	ended, err := s.endForBind(ctx, info, cur, other)
	if err != nil {
		return agents.Session{}, err
	}
	row, inserted, err := s.d.Store.InsertSession(ctx, NewSession{
		ID: ids.New(), ThreadID: info.ID, AgentID: op, ExternalSessionRef: cmd.ExternalSessionRef, Started: true, IsCurrent: true,
		CostBaselineMicros: baseline, Currency: currency, CreatedAt: s.now(),
	})
	if err != nil {
		return agents.Session{}, err
	}
	if !inserted {
		return agents.Session{}, s.insertConflict(ctx, info.ID)
	}
	slices.SortFunc(ended, func(x, y endedRow) int { return compareIDs(x.row.ID, y.row.ID) })
	for _, e := range ended {
		if err := s.emitChanged(ctx, e.info, e.row); err != nil {
			return agents.Session{}, err
		}
	}
	if err := s.emitChanged(ctx, info, row); err != nil {
		return agents.Session{}, err
	}
	return row, s.recordBind(ctx, info.ID, bindAttrs(row, cur, other, cmd.TakeOver))
}

// bindBaseline is the cost baseline of a bound row: from the most recent row of op and ref in any
// thread (design note 14).
func (s *Service) bindBaseline(ctx context.Context, op ids.ID, ref string) (int64, string, error) {
	prev, found, err := s.d.Store.LatestByRef(ctx, op, ref)
	if err != nil {
		return 0, "", err
	}
	if !found {
		micros, currency := domain.CostBaseline(nil)
		return micros, currency, nil
	}
	d := toDomain(prev)
	micros, currency := domain.CostBaseline(&d)
	return micros, currency, nil
}

// endForBind ends the current row of the thread and the taken-over row with rebind.
func (s *Service) endForBind(ctx context.Context, info chat.ThreadInfo, cur agents.Session, other *agents.Session) ([]endedRow, error) {
	var ended []endedRow
	if !cur.ID.IsZero() {
		row, err := s.end(ctx, cur, domain.EndRebind)
		if err != nil {
			return nil, err
		}
		ended = append(ended, endedRow{row: row, info: info})
	}
	if other != nil {
		row, err := s.end(ctx, *other, domain.EndRebind)
		if err != nil {
			return nil, err
		}
		otherInfo, err := s.thread(ctx, other.ThreadID)
		if err != nil {
			return nil, err
		}
		ended = append(ended, endedRow{row: row, info: otherInfo})
	}
	return ended, nil
}

// bindAttrs are the details of the allow entry of a bind (SEC-AUD-5: IDs and codes only).
func bindAttrs(row, cur agents.Session, other *agents.Session, takeOver bool) auditing.Attrs {
	attrs := auditing.Attrs{attrSessionID: auditing.ID(row.ID), attrTakeOver: auditing.Bool(takeOver), attrCause: auditing.Code(causeBind)}
	if !cur.ID.IsZero() {
		attrs[attrEndedSessionID] = auditing.ID(cur.ID)
	}
	if other != nil {
		attrs[attrTakenOverSession], attrs[attrTakenOverThread] = auditing.ID(other.ID), auditing.ID(other.ThreadID)
	}
	return attrs
}

// insertConflict tells why an insert of a current row did nothing: the thread got another
// current row (session_changed) or the reference became current in another thread
// (session_bound_elsewhere).
func (s *Service) insertConflict(ctx context.Context, thread ids.ID) error {
	_, found, err := s.d.Store.CurrentSession(ctx, thread)
	if err != nil {
		return err
	}
	if found {
		return changedSession()
	}
	return boundElsewhere()
}

// recordBind writes the allow entry of agent_session.bind on the thread (SEC-AUD-5: IDs and
// codes only, never the reference).
func (s *Service) recordBind(ctx context.Context, thread ids.ID, attrs auditing.Attrs) error {
	return s.d.Audit.Record(ctx, auditing.Entry{
		Action: string(authorize.ActionAgentSessionBind), Decision: auditing.DecisionAllow, ResourceKind: resourceThread,
		ResourceID: thread, Attrs: attrs,
	})
}

// changedSession is the 409 conflict with reason session_changed.
func changedSession() error {
	return errs.New(errs.CodeConflict, "the current session of the thread changed").WithReason(agents.ReasonSessionChanged)
}

// boundElsewhere is the 409 conflict with reason session_bound_elsewhere.
func boundElsewhere() error {
	return errs.New(errs.CodeConflict, "the session is current in another thread").WithReason(agents.ReasonSessionBoundElsewhere)
}

// Report implements agents.Sessions (reportAgentSession, agent_session.report; M2-12 design notes
// 11 and 12).
func (s *Service) Report(ctx context.Context, a actor.Actor, threadID ids.ID, cmd agents.ReportCmd) (agents.Session, error) {
	ctx, err := kit.WithCaller(ctx, a)
	if err != nil {
		return agents.Session{}, err
	}
	var out agents.Session
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		var err error
		out, err = s.report(ctx, a, threadID, cmd)
		return err
	})
	return out, err
}

// report is Report inside its unit of work.
func (s *Service) report(ctx context.Context, a actor.Actor, threadID ids.ID, cmd agents.ReportCmd) (agents.Session, error) {
	info, err := s.thread(ctx, threadID)
	if err != nil {
		return agents.Session{}, err
	}
	run, err := s.reportingRun(ctx, a, info)
	if err != nil {
		return agents.Session{}, err
	}
	res := authorize.Resource{Kind: authorize.ResourceAgentSession, ID: run.SessionID, ThreadID: info.ID, OwnerID: run.AgentID}
	if err := s.authorize(ctx, a, authorize.ActionAgentSessionReport, res); err != nil {
		return agents.Session{}, err
	}
	if err := checkReport(cmd, s.cfg.SessionRefMaxBytes); err != nil {
		return agents.Session{}, err
	}
	r := domain.SessionReport{ExternalSessionRef: cmd.ExternalSessionRef, Model: cmd.Model, Started: cmd.Started, BindFailed: cmd.BindFailed}
	if !run.SessionID.IsZero() {
		locked, err := s.d.Store.LockSessions(ctx, []ids.ID{run.SessionID})
		if err != nil {
			return agents.Session{}, err
		}
		if len(locked) == 1 {
			return s.reportOn(ctx, info, run, locked[0], r, cmd.IfMatch)
		}
	}
	return s.firstReport(ctx, info, run, r, cmd.IfMatch)
}

// reportingRun reads the active run of the thread with its row lock and checks that it is a
// started run of the caller that operates the thread (a guest run has no session); anything else
// is the not_found of an unknown thread (design note 11 a).
func (s *Service) reportingRun(ctx context.Context, a actor.Actor, info chat.ThreadInfo) (agents.ActiveRun, error) {
	if s.d.Runs == nil {
		return agents.ActiveRun{}, kit.Invisible()
	}
	run, found, err := s.d.Runs.ActiveRun(ctx, info.ID)
	if err != nil {
		return agents.ActiveRun{}, err
	}
	if !found || run.AgentID != a.ID || (run.State != stateRunning && run.State != stateWaitingInput) {
		return agents.ActiveRun{}, kit.Invisible()
	}
	op, err := s.operator(ctx, info)
	if err != nil {
		return agents.ActiveRun{}, err
	}
	if op != run.AgentID {
		return agents.ActiveRun{}, kit.Invisible()
	}
	return run, nil
}

// checkReport validates the body of a report (design note 13).
func checkReport(cmd agents.ReportCmd, maxBytes int) error {
	if err := domain.CheckExternalSessionRef(cmd.ExternalSessionRef, maxBytes); err != nil {
		return err
	}
	if err := domain.CheckModel(cmd.Model, maxBytes); err != nil {
		return err
	}
	return domain.CheckBindFailed(cmd.BindFailed)
}

// reportOn applies a report to R, the locked row of runs.agent_session_id: If-Match must name
// its version (a missing header is a version conflict too, design note 11), then the outcome of
// domain.ApplyReport.
func (s *Service) reportOn(ctx context.Context, info chat.ThreadInfo, run agents.ActiveRun, row agents.Session,
	r domain.SessionReport, im agents.Precondition) (agents.Session, error) {
	if !im.Present || !im.Valid || im.Version != row.Version {
		return agents.Session{}, sessionVersionConflict(row)
	}
	out, err := domain.ApplyReport(toDomain(row), r)
	if err != nil {
		return agents.Session{}, err
	}
	switch out.Kind {
	case domain.ReportUnchanged:
		return row, nil
	case domain.ReportBindFailed:
		return s.bindFailed(ctx, info, run, row, r)
	case domain.ReportChanged:
	}
	if out.RefChanged && row.IsCurrent {
		if other, found, err := s.d.Store.CurrentByRef(ctx, row.AgentID, out.ExternalSessionRef); err != nil {
			return agents.Session{}, err
		} else if found && other.ID != row.ID {
			return agents.Session{}, boundElsewhere()
		}
	}
	updated, changed, err := s.d.Store.UpdateSession(ctx, SessionChange{
		ID: row.ID, Version: row.Version, ExternalSessionRef: out.ExternalSessionRef, Model: out.Model, Started: out.Started,
	})
	if errors.Is(err, ErrSessionRefTaken) {
		return agents.Session{}, boundElsewhere()
	}
	if err != nil {
		return agents.Session{}, err
	}
	if !changed {
		return agents.Session{}, errs.New(errs.CodeInternalError, "agents: a locked session row changed")
	}
	return updated, s.emitChanged(ctx, info, updated)
}

// sessionVersionConflict is 412 version_conflict with the current row as current.
func sessionVersionConflict(row agents.Session) error {
	raw, err := agents.SessionJSON(row)
	if err != nil {
		return errs.Wrap(errs.CodeInternalError, err, "agents: the current session")
	}
	return errs.VersionConflict(json.RawMessage(raw))
}

// bindFailed is the fail open of 09 9.5 item 4 (design note 12): R ends with rebind when it is
// still current, otherwise the new row N is created already ended with R's end_reason, so a reset
// or bind during the run stays in force. N starts above R's version, so a concurrent duplicate
// with R's If-Match fails. runs attaches N and writes the one system line (SessionAttached).
func (s *Service) bindFailed(ctx context.Context, info chat.ThreadInfo, run agents.ActiveRun, r agents.Session,
	rep domain.SessionReport) (agents.Session, error) {
	now := s.now()
	n := NewSession{
		ID: ids.New(), ThreadID: info.ID, AgentID: run.AgentID, ExternalSessionRef: rep.ExternalSessionRef, Model: rep.Model,
		Started: rep.Started, IsCurrent: true, CreatedAt: now, Version: r.Version + 1,
	}
	var ended *agents.Session
	if r.IsCurrent {
		row, err := s.end(ctx, r, domain.EndRebind)
		if err != nil {
			return agents.Session{}, err
		}
		ended = &row
	} else {
		n.IsCurrent, n.EndedAt, n.EndReason = false, now, r.EndReason
	}
	row, inserted, err := s.d.Store.InsertSession(ctx, n)
	if err != nil {
		return agents.Session{}, err
	}
	if !inserted {
		return agents.Session{}, s.insertConflict(ctx, info.ID)
	}
	if ended != nil {
		if err := s.emitChanged(ctx, info, *ended); err != nil {
			return agents.Session{}, err
		}
	}
	if err := s.emitChanged(ctx, info, row); err != nil {
		return agents.Session{}, err
	}
	return row, txn.Publish(ctx, agents.SessionAttached{
		ThreadID: info.ID, RunID: run.RunID, AgentID: run.AgentID, SessionID: row.ID, ReplacedSessionID: r.ID, BindFailed: true,
	})
}

// firstReport creates the session row of a run that has none (09 9.1, 04 15.3 step 4): If-Match
// must be absent, bind_failed is refused, then a current row with the reported values.
func (s *Service) firstReport(ctx context.Context, info chat.ThreadInfo, run agents.ActiveRun, r domain.SessionReport,
	im agents.Precondition) (agents.Session, error) {
	if im.Present {
		return agents.Session{}, errs.VersionConflict(nil)
	}
	if r.BindFailed != "" {
		return agents.Session{}, domain.NotBound()
	}
	row, inserted, err := s.d.Store.InsertSession(ctx, NewSession{
		ID: ids.New(), ThreadID: info.ID, AgentID: run.AgentID, ExternalSessionRef: r.ExternalSessionRef, Model: r.Model,
		Started: r.Started, IsCurrent: true, CreatedAt: s.now(),
	})
	if err != nil {
		return agents.Session{}, err
	}
	if !inserted {
		return agents.Session{}, s.insertConflict(ctx, info.ID)
	}
	if err := s.emitChanged(ctx, info, row); err != nil {
		return agents.Session{}, err
	}
	return row, txn.Publish(ctx, agents.SessionAttached{ThreadID: info.ID, RunID: run.RunID, AgentID: run.AgentID, SessionID: row.ID})
}

// ForInvocation implements agents.Sessions (M2-12 design note 9 a to e) in the caller's unit of
// work. It never authorizes: runs decided agent.invoke.
func (s *Service) ForInvocation(ctx context.Context, q agents.InvocationSessionQuery) (agents.InvocationSession, error) {
	if !txn.InUnit(ctx) {
		return agents.InvocationSession{}, errs.New(errs.CodeInternalError, "agents: ForInvocation outside a unit of work")
	}
	if _, ok := actor.FromContext(ctx); !ok && !q.TriggeredBy.IsZero() {
		ctx = actor.WithActor(ctx, actor.Actor{ID: q.TriggeredBy, Kind: actor.KindUser})
	}
	info, err := s.thread(ctx, q.ThreadID)
	if err != nil {
		return agents.InvocationSession{}, err
	}
	cur, found, err := s.lockCurrent(ctx, info.ID)
	if err != nil {
		return agents.InvocationSession{}, err
	}
	if found && cur.AgentID != q.AgentID {
		ended, err := s.end(ctx, cur, domain.EndAgentChanged)
		if err != nil {
			return agents.InvocationSession{}, err
		}
		if err := s.emitChanged(ctx, info, ended); err != nil {
			return agents.InvocationSession{}, err
		}
		found = false
	}
	if found {
		return agents.InvocationSession{Row: &cur}, nil
	}
	return s.importBinding(ctx, info, q)
}

// importBinding binds the newest import row of the operator exactly once (09 9.5, 22 section 9
// steps 2 and 3): only while the thread has no row other than import rows; the partial unique
// indexes decide between concurrent first triggers.
func (s *Service) importBinding(ctx context.Context, info chat.ThreadInfo, q agents.InvocationSessionQuery) (agents.InvocationSession, error) {
	rows, err := s.d.Store.ThreadSessions(ctx, info.ID)
	if err != nil {
		return agents.InvocationSession{}, err
	}
	history := make([]domain.Session, 0, len(rows))
	for _, r := range rows {
		if r.IsCurrent {
			// A concurrent first trigger committed its row after the lock found none (READ
			// COMMITTED): that row is the session of this run when it is the operator's.
			if r.AgentID == q.AgentID {
				return agents.InvocationSession{Row: &r}, nil
			}
			return agents.InvocationSession{}, nil
		}
		history = append(history, toDomain(r))
	}
	cand, ok := domain.ImportBindingCandidate(history, q.AgentID)
	if !ok {
		return agents.InvocationSession{}, nil
	}
	row, inserted, err := s.d.Store.InsertSession(ctx, NewSession{
		ID: ids.New(), ThreadID: info.ID, AgentID: q.AgentID, ExternalSessionRef: cand.ExternalSessionRef, Model: cand.Model,
		Started: true, IsCurrent: true, CostBaselineMicros: cand.CostBaselineMicros, Currency: cand.Currency, CreatedAt: s.now(),
	})
	if err != nil {
		return agents.InvocationSession{}, err
	}
	if !inserted {
		// Either a concurrent first trigger bound it (take that row) or the reference is current
		// in another thread (fail open: no session, 22 section 9 steps 3 and 5).
		cur, found, err := s.d.Store.CurrentSession(ctx, info.ID)
		if err != nil || !found || cur.AgentID != q.AgentID {
			return agents.InvocationSession{}, err
		}
		return agents.InvocationSession{Row: &cur}, nil
	}
	if err := s.recordBind(ctx, info.ID, auditing.Attrs{
		attrSessionID: auditing.ID(row.ID), attrTakeOver: auditing.Bool(false), attrCause: auditing.Code(causeImport),
	}); err != nil {
		return agents.InvocationSession{}, err
	}
	if err := s.emitChanged(ctx, info, row); err != nil {
		return agents.InvocationSession{}, err
	}
	return agents.InvocationSession{Row: &row}, nil
}

// AttachOnStart implements agents.Sessions (M2-12 design note 10) in the caller's unit of work.
// It never changes an existing row, so the version the adapter got with the payload stays valid
// for its first If-Match.
func (s *Service) AttachOnStart(ctx context.Context, cmd agents.AttachOnStartCmd) (ids.ID, error) {
	if !txn.InUnit(ctx) {
		return ids.ID{}, errs.New(errs.CodeInternalError, "agents: AttachOnStart outside a unit of work")
	}
	info, err := s.thread(ctx, cmd.ThreadID)
	if err != nil {
		return ids.ID{}, err
	}
	op, err := s.operator(ctx, info)
	if err != nil {
		return ids.ID{}, err
	}
	if op.IsZero() || op != cmd.AgentID {
		// A guest run has no session; its reference is ignored (09 3.6, R-AG-04).
		return ids.ID{}, nil
	}
	if err := s.checkStart(cmd); err != nil {
		return ids.ID{}, err
	}
	if !cmd.SessionID.IsZero() {
		// The run keeps the row it was invoked with, also when a reset or a bind ended it while
		// the run was queued: a session switch during an active run leaves that run on its row
		// (09 9.2, 9.4; design note 8 h), and the next run gets the new mode.
		return cmd.SessionID, nil
	}
	if cmd.ExternalSessionRef == "" {
		return ids.ID{}, nil
	}
	return s.createOnStart(ctx, info, cmd)
}

// CheckStartModel implements agents.Sessions.
func (s *Service) CheckStartModel(model string) error {
	return domain.CheckModel(model, s.cfg.SessionRefMaxBytes)
}

// checkStart validates the reference and the model of run.start when a reference is given.
func (s *Service) checkStart(cmd agents.AttachOnStartCmd) error {
	if cmd.ExternalSessionRef == "" {
		return nil
	}
	if err := domain.CheckExternalSessionRef(cmd.ExternalSessionRef, s.cfg.SessionRefMaxBytes); err != nil {
		return err
	}
	return domain.CheckModel(cmd.Model, s.cfg.SessionRefMaxBytes)
}

// createOnStart attaches the most recent row of the reference in the thread or creates the
// current row of run.start (design note 10).
func (s *Service) createOnStart(ctx context.Context, info chat.ThreadInfo, cmd agents.AttachOnStartCmd) (ids.ID, error) {
	// A reset or bind ended the row after the run was queued: the run keeps the row it was
	// invoked with.
	prev, found, err := s.d.Store.LatestInThreadByRef(ctx, info.ID, cmd.AgentID, cmd.ExternalSessionRef)
	if err != nil {
		return ids.ID{}, err
	}
	if found {
		return prev.ID, nil
	}
	row, inserted, err := s.d.Store.InsertSession(ctx, NewSession{
		ID: ids.New(), ThreadID: info.ID, AgentID: cmd.AgentID, ExternalSessionRef: cmd.ExternalSessionRef, Model: cmd.Model,
		IsCurrent: true, CreatedAt: s.now(),
	})
	if err != nil {
		return ids.ID{}, err
	}
	if !inserted {
		s.d.Log.LogAttrs(ctx, slog.LevelWarn, logAttachSkipped,
			slog.String(logKeyRunID, cmd.RunID.String()), slog.String(logKeyThreadID, info.ID.String()))
		return ids.ID{}, nil
	}
	return row.ID, s.emitChanged(ctx, info, row)
}

// emitChanged appends agent_session.changed for row (05 section 6, 04 9 point 3; design note 15):
// scope of the row's thread, resource the thread without version, receive action thread.read,
// the actor of the request, payload AgentSessionChangedPayload.
func (s *Service) emitChanged(ctx context.Context, info chat.ThreadInfo, row agents.Session) error {
	session, err := agents.SessionJSON(row)
	if err != nil {
		return errs.Wrap(errs.CodeInternalError, err, "agents: agent_session.changed payload")
	}
	payload, err := json.Marshal(struct {
		ThreadID     string          `json:"thread_id"`
		AgentSession json.RawMessage `json:"agent_session"`
	}{ThreadID: row.ThreadID.String(), AgentSession: session})
	if err != nil {
		return errs.Wrap(errs.CodeInternalError, err, "agents: agent_session.changed payload")
	}
	kind, id := kit.EventActor(ctx)
	return s.d.Events.Append(ctx, eventlog.Event{
		Type: eventSessionChanged, SchemaVersion: 1, ActorKind: kind, ActorPrincipalID: id,
		SpaceID: info.SpaceID, ChannelID: info.ChannelID, ThreadID: info.ID,
		ResourceKind: resourceThread, ResourceID: info.ID, ReceiveAction: receiveThreadRead, Payload: payload,
	})
}

// compareIDs orders two IDs ascending by their bytes (UUIDv7 order).
func compareIDs(x, y ids.ID) int {
	for i := range x {
		if x[i] != y[i] {
			if x[i] < y[i] {
				return -1
			}
			return 1
		}
	}
	return 0
}

// toDomain converts a port row into the row of the rules.
func toDomain(s agents.Session) domain.Session {
	return domain.Session{
		ID: s.ID, ThreadID: s.ThreadID, AgentID: s.AgentID, ExternalSessionRef: s.ExternalSessionRef, IsCurrent: s.IsCurrent,
		Started: s.Started, Model: s.Model, CumulativeCostMicros: s.CumulativeCostMicros, CostBaselineMicros: s.CostBaselineMicros,
		Currency: s.Currency, CostIsEstimate: s.CostIsEstimate, CreatedAt: s.CreatedAt, EndedAt: s.EndedAt, EndReason: s.EndReason,
		Version: s.Version,
	}
}
