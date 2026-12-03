// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/authz"
	"github.com/OWNER/bothy/services/server/internal/authz/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// resolved is the place of a resource, read fresh from the structure (brief M1-28 "Resolution").
type resolved struct {
	path    domain.Path
	channel authz.ChannelFacts
	// grant is the stored grant of a grant resource; grantTarget its target kind.
	grant       *domain.Grant
	grantTarget domain.TargetKind
	// host are the facts of a host resource (M2-39); nil for every other kind.
	host *authz.HostFacts
	// threadDeleted reports a deleted thread on the path (07 4.5a).
	threadDeleted bool
}

// deletedThreadActions are the actions that still resolve a deleted thread (07 4.5a, D-DEL-3):
// thread.read for its deletion state and for the receivers of its events (the use case of
// getThread and the history answer 404 themselves), thread.delete for the answer without effect,
// thread.restore, and the agent-self actions with which the runner ends a run the deletion
// cancelled (run.update, run.finish, agent_session.report), so its state and costs arrive. Every
// other action on the thread, its messages and its runs is not_found.
var deletedThreadActions = map[authorize.Action]bool{
	authorize.ActionThreadRead: true, authorize.ActionThreadDelete: true, authorize.ActionThreadRestore: true,
	authorize.ActionRunUpdate: true, authorize.ActionRunFinish: true, authorize.ActionAgentSessionReport: true,
}

// pick returns the one id of a resource and its hint: both set and different is a contradiction.
func pick(id, hint ids.ID, what string) (ids.ID, error) {
	switch {
	case id.IsZero():
		return hint, nil
	case hint.IsZero() || hint == id:
		return id, nil
	}
	return ids.ID{}, internal("contradictory " + what + " hints")
}

// resolve returns the path of r; found is false when its thread, channel, space or grant does not
// exist (not_found no_grant). The structure decides the path; a hint that contradicts it is an
// internal error, except the channel and space hints of a thread, which a move makes stale
// (resolveChannel). act decides whether a revoked grant resolves (grant.revoke only).
func (a *Authorizer) resolve(ctx context.Context, act authorize.Action, r authorize.Resource) (resolved, bool, error) {
	kind := string(r.Kind)
	switch {
	case r.Kind == authorize.ResourceFile && !fileOnPath(r):
		// A file of another purpose, or an event row of kind file without any scope, has no channel
		// path; the visibility and requirement of kind file decide it by purpose or by its owner
		// (M3-03, brief M3-10 design notes 6 and 7).
		return resolved{path: domain.Path{Kind: domain.PathNone}}, true, nil
	case domain.IsChannelPathKind(kind):
		return a.resolveChannelPath(ctx, act, r)
	case r.Kind == authorize.ResourceSpace:
		id, err := pick(r.ID, r.SpaceID, "space")
		if err != nil {
			return resolved{}, false, err
		}
		return a.resolveSpace(ctx, id)
	case r.Kind == authorize.ResourceGrant:
		return a.resolveGrant(ctx, r.ID, act == authorize.ActionGrantRevoke)
	case r.Kind == authorize.ResourceHost:
		return a.resolveHost(ctx, r.ID)
	case r.Kind == authorize.ResourceTerminalSession:
		return a.resolveTerminalSession(ctx, r)
	case r.Kind == authorize.ResourceCommand:
		return a.resolveCommand(ctx, r)
	}
	return resolved{path: domain.Path{Kind: domain.PathInstance}}, true, nil
}

// resolveChannelPath resolves a resource on a channel path: its thread or channel and the space;
// a deleted thread is not found for every action but deletedThreadActions (07 4.5a).
func (a *Authorizer) resolveChannelPath(ctx context.Context, act authorize.Action, r authorize.Resource) (resolved, bool, error) {
	threadID, channelID := r.ThreadID, r.ChannelID
	var err error
	if r.Kind == authorize.ResourceThread {
		if threadID, err = pick(r.ID, r.ThreadID, "thread"); err != nil {
			return resolved{}, false, err
		}
	}
	if r.Kind == authorize.ResourceChannel {
		if channelID, err = pick(r.ID, r.ChannelID, "channel"); err != nil {
			return resolved{}, false, err
		}
	}
	res, found, err := a.resolveChannel(ctx, threadID, channelID, r.SpaceID)
	if found && res.threadDeleted && !deletedThreadActions[act] {
		return resolved{}, false, nil
	}
	return res, found, err
}

// resolveSpace resolves a space; an archived space caps every level at read (07 section 4.5).
func (a *Authorizer) resolveSpace(ctx context.Context, id ids.ID) (resolved, bool, error) {
	if id.IsZero() {
		return resolved{}, false, internal("space resource without an id")
	}
	ok, err := a.structure.Space(ctx, id)
	if err != nil || !ok {
		return resolved{}, false, wrapSource(err)
	}
	archived, err := a.structure.SpaceArchived(ctx, id)
	if err != nil {
		return resolved{}, false, sourceError("structure source", err)
	}
	return resolved{path: domain.Path{Kind: domain.PathSpace, SpaceID: id, Archived: archived}}, true, nil
}

// wrapSource wraps a structure source error; nil stays nil.
func wrapSource(err error) error {
	if err == nil {
		return nil
	}
	return sourceError("structure source", err)
}

// resolveChannel resolves a thread or channel and the channel's space. With a thread, the
// channel and space come from the thread alone; the hints are checked only for a channel.
func (a *Authorizer) resolveChannel(ctx context.Context, threadID, channelID, spaceHint ids.ID) (resolved, bool, error) {
	var th authz.ThreadFacts
	if !threadID.IsZero() {
		t, ok, err := a.thread(ctx, threadID)
		if err != nil {
			return resolved{}, false, sourceError("structure source", err)
		}
		if !ok {
			return resolved{}, false, nil
		}
		// The channel and space hints of a thread are a read of its place, which thread.move
		// changes at any time: a caller that read them before a concurrent move holds the old
		// place. The thread's current place decides, so these hints are not compared
		// (docs/DECISIONS.md PL/35).
		th, channelID, spaceHint = t, t.ChannelID, ids.ID{}
	}
	if channelID.IsZero() {
		return resolved{}, false, internal("resource without a thread or channel")
	}
	ch, ok, err := a.channel(ctx, channelID)
	if err != nil {
		return resolved{}, false, sourceError("structure source", err)
	}
	if !ok {
		return resolved{}, false, nil
	}
	if !spaceHint.IsZero() && spaceHint != ch.SpaceID {
		return resolved{}, false, internal("contradictory space hint")
	}
	path := channelPath(ch)
	if !th.ID.IsZero() {
		path.ThreadID, path.ThreadMain, path.ThreadOperatorID, path.ThreadCreatedBy = th.ID, th.Main, th.OperatorAgentID, th.CreatedBy
	}
	return resolved{path: path, channel: ch, threadDeleted: th.Deleted}, true, nil
}

// channelPath is the path of channel facts without a thread.
func channelPath(ch authz.ChannelFacts) domain.Path {
	return domain.Path{
		Kind: domain.PathChannel, SpaceID: ch.SpaceID, ChannelID: ch.ID, DM: ch.Kind == authz.ChannelDM,
		DMParticipants: ch.DMParticipants, ReadOnly: ch.ReadOnly, Archived: ch.Archived, ChannelOperatorID: ch.EffectiveOperatorID,
	}
}

// resolveGrant loads a grant and resolves the path of its target. An unknown grant is not found,
// a revoked one too unless revoked is set: grant.revoke of a revoked grant is a success without
// change (06 section 2 "No effect"), so it is judged like the revocation of the stored grant
// (docs/DECISIONS.md M1-29). A host target has no path (07 section 2.12).
func (a *Authorizer) resolveGrant(ctx context.Context, id ids.ID, revoked bool) (resolved, bool, error) {
	g, ok, err := a.store.GetGrant(ctx, id)
	if err != nil {
		return resolved{}, false, sourceError("grant store", err)
	}
	if !ok || (!g.RevokedAt.IsZero() && !revoked) {
		return resolved{}, false, nil
	}
	var res resolved
	switch g.Target.Kind {
	case domain.TargetInstance:
		res = resolved{path: domain.Path{Kind: domain.PathInstance}}
	case domain.TargetSpace:
		var found bool
		if res, found, err = a.resolveSpace(ctx, g.Target.SpaceID); err != nil || !found {
			return resolved{}, found, err
		}
	case domain.TargetChannel:
		var found bool
		if res, found, err = a.resolveChannel(ctx, ids.ID{}, g.Target.ChannelID, ids.ID{}); err != nil || !found {
			return resolved{}, found, err
		}
	case domain.TargetHost:
		res = resolved{path: domain.Path{Kind: domain.PathNone}}
	default:
		return resolved{}, false, internal("grant with an unknown target kind")
	}
	res.grant, res.grantTarget = &g, g.Target.Kind
	return res, true, nil
}

// tokenAndInvokeFacts adds the facts of token.create (the holder), of a requirement on the
// invocation token (run.start, run.token.renew) and of the actions with the agent.invoke guard
// (takesInvokeFacts) to in.
func (a *Authorizer) tokenAndInvokeFacts(ctx context.Context, s *actingPrincipal, spec domain.ActionSpec, req domain.Expr,
	r authorize.Resource, res resolved, t time.Time, in *domain.Input) error {
	if spec.ID == string(authorize.ActionTokenCreate) {
		pf, found, err := a.principal.Principal(ctx, r.ID)
		if err != nil {
			return sourceError("principal source", err)
		}
		in.Token = &domain.TokenFacts{HolderFound: found, HolderKind: string(pf.Kind)}
	}
	if req.Contains(domain.Token()) && r.Token != nil {
		in.Invocation = invocationFacts(r.Token)
	}
	if takesInvokeFacts(spec.ID) {
		// interaction.create carries the agent.invoke guard with the facts of the component
		// (brief M2-15 design note 8 b); agent.invoke carries them at stage deliver (note 8 c).
		if r.Invoke != nil {
			var err error
			if in.Invoke, err = a.invokeFacts(ctx, s, r.Invoke, res, t); err != nil {
				return err
			}
		}
		in.Interaction = interactionFacts(r.Interaction)
	}
	return nil
}

// gather builds the fact bundle of domain.Decide for one call: the effective rights on the path
// with the "view as" and acting-for intersections and the facts the action and the resource kind
// need (brief M1-28: decide.go stays pure).
func (a *Authorizer) gather(ctx context.Context, s *actingPrincipal, spec domain.ActionSpec, req domain.Expr,
	r authorize.Resource, res resolved, t time.Time) (domain.Input, error) {
	eff, base := s.rights(res.path)
	in := domain.Input{
		Action: spec.ID, Spec: spec, Req: req, Now: t, StepUpMaxAge: a.cfg.StepUpMaxAge,
		Principal: domain.Principal{
			ID: s.id, Kind: s.kind, HasSession: !s.ref.SessionID.IsZero(), StepUpAt: s.p.StepUpTime(),
			DeviceID: s.ref.DeviceID, GrantedScopes: s.p.AppGrantedScopes(), TokenScopes: s.p.AppTokenScopes(),
			HasToken: !s.ref.TokenID.IsZero(),
			ViewAs:   s.viewAs != nil, ActingFor: s.actingFor != nil,
		},
		Resource: domain.ResourceFacts{Kind: string(r.Kind), ID: r.ID, OwnerID: r.OwnerID,
			HasAttachments: r.HasAttachments, RestrictedTags: r.RestrictedTags, IssueTicket: r.IssueTicket,
			File: fileFacts(r.File)},
		Path: res.path, Eff: eff, BaseEff: base, GrantTarget: res.grantTarget,
	}
	in.Principal.Pending = pendingReason(s.liveness())
	if res.host != nil {
		in.Host = hostFacts(s, *res.host)
	}
	if err := a.terminalFacts(s, spec, r, &in); err != nil {
		return domain.Input{}, err
	}
	baseIn := in
	baseIn.Eff = base
	if err := a.kindFacts(ctx, s, req, r, res, &in, &baseIn); err != nil {
		return domain.Input{}, err
	}
	if err := a.grantFacts(spec.ID, r, res, &in); err != nil {
		return domain.Input{}, err
	}
	if err := a.tokenAndInvokeFacts(ctx, s, spec, req, r, res, t, &in); err != nil {
		return domain.Input{}, err
	}
	var err error
	if in.Command, err = a.commandFacts(ctx, s, spec, r, res, t); err != nil {
		return domain.Input{}, err
	}
	baseIn.Command = in.Command
	if in.AppOwner, err = a.appOwnerFacts(ctx, s, spec, r, res, t); err != nil {
		return domain.Input{}, err
	}
	baseIn.AppOwner = in.AppOwner
	if in.Principal.ActingFor {
		if in.BaseVisible, _, err = domain.Visible(baseIn); err != nil {
			return domain.Input{}, err
		}
	}
	return in, nil
}

// takesInvokeFacts reports the actions whose guard reads the invoke facts: agent.invoke,
// run.followup.create (M2-11), command.autocomplete, which applies the agent.invoke guard without a
// run (M2-17), interaction.create with the facts of the component (M2-15), and the session
// switches agent_session.reset and agent_session.bind, whose descriptor carries the invoke facts
// of the thread's operator (05 section 4.6, brief M2-12 design note 5).
func takesInvokeFacts(action string) bool {
	return action == string(authorize.ActionAgentInvoke) || action == string(authorize.ActionRunFollowupCreate) ||
		action == string(authorize.ActionCommandAutocomplete) || action == string(authorize.ActionInteractionCreate) ||
		action == string(authorize.ActionAgentSessionReset) || action == string(authorize.ActionAgentSessionBind)
}

// pendingReason is the reason of a pending person or device whose pending gate passed.
func pendingReason(live domain.Liveness) domain.Reason {
	switch {
	case live.Status == string(authz.PrincipalPending):
		return domain.ReasonPrincipalPending
	case live.HasDevice && live.DeviceState == domain.DevicePending:
		return domain.ReasonDevicePending
	}
	return ""
}

// kindFacts fills the facts of the visibility rules and atoms that depend on the resource kind,
// for the final rights (in) and the base rights before acting for (base).
func (a *Authorizer) kindFacts(ctx context.Context, s *actingPrincipal, req domain.Expr, r authorize.Resource,
	res resolved, in, base *domain.Input) error {
	var err error
	if onSpace(r, res) && in.Eff.Level < domain.LevelRead {
		if in.SpaceHasVisibleChannel, base.SpaceHasVisibleChannel, err = a.spaceHasVisibleChannel(ctx, s, res.path.SpaceID); err != nil {
			return err
		}
	}
	if r.Kind == authorize.ResourceAgent || req.Contains(domain.ReadOnOperatedChannel) {
		if in.ReadOnOperatedChannel, base.ReadOnOperatedChannel, err = a.readsOperatedChannel(ctx, s, r.ID); err != nil {
			return err
		}
	}
	if r.Kind == authorize.ResourceGroup {
		in.GroupMember = slices.Contains(s.entry.snap.Groups, r.ID) &&
			(s.viewAs == nil || slices.Contains(s.viewAs.snap.Groups, r.ID))
		base.GroupMember = in.GroupMember
	}
	if req.Contains(domain.TargetHasCap(domain.CapManage)) {
		if in.Target, err = a.target(ctx, s, r.TargetChannelID); err != nil {
			return err
		}
		base.Target = in.Target
	}
	return nil
}

// onSpace reports a resource decided on a space path: a space, or a command scoped to a space
// (M2-16), whose visibility and register guard read SpaceHasVisibleChannel.
func onSpace(r authorize.Resource, res resolved) bool {
	return r.Kind == authorize.ResourceSpace || (r.Kind == authorize.ResourceCommand && res.path.Kind == domain.PathSpace)
}

// spaceHasVisibleChannel reports read on at least one channel of space (final and base rights).
func (a *Authorizer) spaceHasVisibleChannel(ctx context.Context, s *actingPrincipal, space ids.ID) (bool, bool, error) {
	chans, err := a.structure.Channels(ctx)
	if err != nil {
		return false, false, sourceError("structure source", err)
	}
	var final, base bool
	for _, c := range chans {
		if c.SpaceID != space {
			continue
		}
		f, b := s.rights(channelPath(c))
		final = final || f.Level >= domain.LevelRead
		base = base || b.Level >= domain.LevelRead
	}
	return final, base, nil
}

// readsOperatedChannel reports read on a channel the agent operates (final and base rights).
func (a *Authorizer) readsOperatedChannel(ctx context.Context, s *actingPrincipal, agent ids.ID) (bool, bool, error) {
	if agent.IsZero() {
		return false, false, nil
	}
	list, err := a.structure.ChannelsOperatedBy(ctx, agent)
	if err != nil {
		return false, false, sourceError("structure source", err)
	}
	var final, base bool
	for _, id := range list {
		// The channel facts come from the structure memo of a scope, and the loop ends at the
		// first channel that answers both (#689).
		c, ok, err := a.channel(ctx, id)
		if err != nil {
			return false, false, sourceError("structure source", err)
		}
		if !ok {
			continue
		}
		f, b := s.rights(channelPath(c))
		final = final || f.Level >= domain.LevelRead
		base = base || b.Level >= domain.LevelRead
		if final && base {
			break
		}
	}
	return final, base, nil
}

// target resolves the destination channel of thread.move. The zero id names no channel: it is
// the nil UUID a client may send in target_channel_id, so it is an unknown and thus invisible
// target like any other id without a channel (not_found, the same answer as an unknown thread,
// M1-62).
func (a *Authorizer) target(ctx context.Context, s *actingPrincipal, channel ids.ID) (*domain.TargetFacts, error) {
	if channel.IsZero() {
		return &domain.TargetFacts{}, nil
	}
	res, found, err := a.resolveChannel(ctx, ids.ID{}, channel, ids.ID{})
	if err != nil {
		return nil, err
	}
	if !found {
		return &domain.TargetFacts{}, nil
	}
	f, _ := s.rights(res.path)
	visible := f.Level >= domain.LevelRead
	if res.path.DM {
		visible = res.path.Participant(s.id) && f.Level >= domain.LevelRead
	}
	return &domain.TargetFacts{Visible: visible, Eff: f}, nil
}

// grantFacts fills the grant guard facts: the new grant of grant.create, whose target must equal
// the resource, and the stored grant of grant.revoke.
func (a *Authorizer) grantFacts(action string, r authorize.Resource, res resolved, in *domain.Input) error {
	switch action {
	case string(authorize.ActionGrantCreate):
		if r.Grant == nil {
			return internal("grant.create without the grant")
		}
		shape, target, err := shapeOf(r.Grant)
		if err != nil {
			return err
		}
		want := domain.Target{Kind: domain.TargetKind(r.Kind)}
		switch want.Kind {
		case domain.TargetSpace:
			want.SpaceID = res.path.SpaceID
		case domain.TargetChannel:
			want.ChannelID = res.path.ChannelID
		case domain.TargetHost:
			want.HostID = r.ID
		case domain.TargetInstance:
		}
		if target != want {
			return internal("grant.create: the grant's target is not the resource")
		}
		in.Grant = &domain.GrantFacts{Shape: shape}
	case string(authorize.ActionGrantRevoke):
		if res.grant == nil {
			return internal("grant.revoke without a stored grant")
		}
		in.Grant = &domain.GrantFacts{Shape: res.grant.Shape()}
	}
	return nil
}

// shapeOf parses the grant facts of a descriptor.
func shapeOf(g *authorize.GrantFacts) (domain.GrantShape, domain.Target, error) {
	lvl := domain.LevelNone
	if g.Level != "" {
		l, err := domain.ParseLevel(g.Level)
		if err != nil {
			return domain.GrantShape{}, domain.Target{}, internal("grant facts with an invalid level")
		}
		lvl = l
	}
	caps, err := domain.ParseCaps(g.Caps)
	if err != nil {
		return domain.GrantShape{}, domain.Target{}, internal("grant facts with an invalid capability")
	}
	tg := domain.Target{Kind: domain.TargetKind(g.TargetKind), SpaceID: g.TargetSpaceID, ChannelID: g.TargetChannelID, HostID: g.TargetHostID}
	return domain.GrantShape{SubjectKind: domain.SubjectKind(g.SubjectKind), TargetKind: tg.Kind, Level: lvl, Caps: caps}, tg, nil
}

// invokeFacts gathers the facts of the agent.invoke guard; inside a structure scope the project
// facts of the channel are read fresh.
func (a *Authorizer) invokeFacts(ctx context.Context, s *actingPrincipal, f *authorize.InvokeFacts, res resolved, t time.Time) (*domain.InvokeFacts, error) {
	ch := res.channel
	out := &domain.InvokeFacts{
		AgentID: f.AgentID, TriggerOrigin: f.TriggerOrigin, MentionsAgent: f.MentionsAgent, ActiveRunAgentID: f.ActiveRunAgentID,
		NewThread:      f.NewThread,
		RequireMention: ch.RequireMention, ThreadRequireMention: ch.ThreadRequireMention, FreeResponse: ch.FreeResponse,
		AllowMentionedAgents: ch.AllowMentionedAgents, ProjectBound: ch.ProjectBound, ProjectReady: ch.ProjectReady,
	}
	if _, scoped := authorize.StructureMemoFrom(ctx); scoped && !ch.ID.IsZero() {
		// The memo of a structure scope may predate a readiness change, which writes no event
		// (M2-03 design note 8, 07 SR2): the project facts are read fresh, the path stays memoized.
		fresh, ok, err := a.structure.Channel(ctx, ch.ID)
		if err != nil {
			return nil, sourceError("structure source", err)
		}
		if ok {
			out.ProjectBound, out.ProjectReady = fresh.ProjectBound, fresh.ProjectReady
		}
	}
	if f.AgentID.IsZero() || res.path.Kind != domain.PathChannel {
		return out, nil
	}
	pf, found, err := a.principal.Principal(ctx, f.AgentID)
	if err != nil {
		return nil, sourceError("principal source", err)
	}
	out.AgentFound, out.AgentKind, out.AgentStatus = found, string(pf.Kind), string(pf.Status)
	pol, ok, err := a.policies.AgentPolicy(ctx, f.AgentID)
	if err != nil {
		return nil, sourceError("agent policy source", err)
	}
	out.PolicyFound, out.BillingMode, out.CredentialHolderID = ok, pol.BillingMode, pol.CredentialHolderID
	out.ToolClass, out.ReportedToolClass, out.AgentCannotServeProject = pol.ToolClass, pol.ReportedToolClass, pol.CannotServeProject()
	if found && string(pf.Kind) == domain.KindAgent {
		v := s.entry.snap.PermissionVersion
		ae, err := a.load(ctx, authz.CredentialRef{PrincipalID: f.AgentID}, v, t)
		if err != nil {
			return nil, err
		}
		out.AgentLevel = domain.Effective(ae.snap, domain.KindAgent, f.AgentID, res.path).Level
	}
	if out.DevEnvironmentReady, err = a.policies.DevEnvironmentReady(ctx, s.id, res.path.ChannelID); err != nil {
		return nil, sourceError("agent policy source", err)
	}
	return out, nil
}

// structureEntry is a thread or channel read kept in the structure memo of a scope.
type structureEntry[T any] struct {
	facts T
	found bool
}

// memoKeys of the structure memo: the thread or channel by ID.
type (
	threadMemoKey  ids.ID
	channelMemoKey ids.ID
)

// thread reads the thread facts of id, once per structure scope (authorize.WithStructureScope).
func (a *Authorizer) thread(ctx context.Context, id ids.ID) (authz.ThreadFacts, bool, error) {
	return memoized(ctx, threadMemoKey(id), func() (authz.ThreadFacts, bool, error) { return a.structure.Thread(ctx, id) })
}

// channel reads the channel facts of id, once per structure scope.
func (a *Authorizer) channel(ctx context.Context, id ids.ID) (authz.ChannelFacts, bool, error) {
	return memoized(ctx, channelMemoKey(id), func() (authz.ChannelFacts, bool, error) { return a.structure.Channel(ctx, id) })
}

// memoized returns the value of key from the structure memo of ctx, or reads it with read and
// keeps a successful read there; without a scope it always reads. Errors are never kept.
func memoized[T any](ctx context.Context, key any, read func() (T, bool, error)) (T, bool, error) {
	m, ok := authorize.StructureMemoFrom(ctx)
	if !ok {
		return read()
	}
	if v, ok := m.Load(key); ok {
		e := v.(structureEntry[T])
		return e.facts, e.found, nil
	}
	facts, found, err := read()
	if err == nil {
		m.Store(key, structureEntry[T]{facts: facts, found: found})
	}
	return facts, found, err
}

// purposeAttachment is files.purpose of a file uploaded into a channel (M3-03).
const purposeAttachment = "attachment"

// interactionFacts converts the interaction facts of a descriptor (M2-15); nil stays nil.
func interactionFacts(f *authorize.InteractionFacts) *domain.InteractionFacts {
	if f == nil {
		return nil
	}
	return &domain.InteractionFacts{Stage: f.Stage, OwnerKind: f.OwnerKind, ComponentState: f.ComponentState, ExpiresAt: f.ExpiresAt,
		RequiredCapability: f.RequiredCapability, RestrictedTo: f.RestrictedTo, ComponentRunID: f.ComponentRunID,
		ComponentRunActive: f.ComponentRunActive, RunStarterID: f.RunStarterID, ComputerHeld: f.ComputerHeld, MessageID: f.MessageID}
}

// invocationFacts converts the token facts of run.start and run.token.renew (M2-09).
func invocationFacts(f *authorize.TokenFacts) *domain.InvocationFacts {
	return &domain.InvocationFacts{Verdict: invocationVerdicts[f.Verdict], BillingModeUsed: f.BillingModeUsed,
		BillingModeExpected: f.BillingModeExpected, BillingKeyType: f.BillingKeyType, BillingProvider: f.BillingProvider,
		BillingMethod: f.BillingMethod, ToolClassUsed: f.ToolClassUsed, ToolClassClaim: f.ToolClassClaim}
}

// invocationVerdicts converts the verdicts of kernel/authorize; a value outside the map becomes
// the zero verdict, which Decide refuses as an internal error.
var invocationVerdicts = map[authorize.TokenVerdict]domain.InvocationVerdict{
	authorize.TokenValid: domain.InvocationValid, authorize.TokenExpired: domain.InvocationExpired,
	authorize.TokenSuperseded: domain.InvocationSuperseded, authorize.TokenInvalid: domain.InvocationInvalid,
}

// fileOnPath reports whether a file resource lives on a channel path: an attachment, or a file
// without facts (an event row) that names a thread, channel or space.
func fileOnPath(r authorize.Resource) bool {
	if r.File != nil {
		return r.File.Purpose == purposeAttachment
	}
	return !r.ThreadID.IsZero() || !r.ChannelID.IsZero() || !r.SpaceID.IsZero()
}

// fileFacts converts the file facts of a resource; nil stays nil.
func fileFacts(f *authorize.FileFacts) *domain.FileFacts {
	if f == nil {
		return nil
	}
	return &domain.FileFacts{Purpose: f.Purpose, Attached: f.Attached}
}

// checkFileFacts refuses a file resource without its facts in request mode (M3-03, docs/DECISIONS.md
// D-M3-03-17): only filter and delivery mode, which decide stored events by their scope, may leave
// them out, so no request widens access by omitting them.
func checkFileFacts(ctx context.Context, r authorize.Resource) error {
	if r.Kind == authorize.ResourceFile && r.File == nil && !authorize.IsFilter(ctx) {
		return internal("file resource without its facts in request mode")
	}
	return nil
}

// checkedAction is actionFor followed by checkFileFacts: the catalogue entry of act for r, and the
// refusal of a file resource without its facts in request mode.
func (a *Authorizer) checkedAction(ctx context.Context, act authorize.Action, r authorize.Resource) (domain.ActionSpec, domain.Expr, *domain.PreviewFacts, error) {
	spec, req, preview, err := a.actionFor(act, r)
	if err != nil {
		return spec, req, preview, err
	}
	if err := checkFileFacts(ctx, r); err != nil {
		return spec, req, preview, err
	}
	return spec, req, preview, checkCommandFacts(ctx, act, r)
}
