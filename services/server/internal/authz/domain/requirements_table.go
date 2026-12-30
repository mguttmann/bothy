// SPDX-License-Identifier: Apache-2.0

package domain

// requirementGroups is the requirement table, written by hand from the column "Permission" of
// docs/spec/05-actions.md with the mapping of the brief M1-28 ("Requirement table"): one row per
// 05 text and expression, with the actions that carry it. Source repeats the 05 text verbatim,
// so each text appears once in this file. Overrides by action id (message.create,
// thread.tags.set, group.read, stats.read, grant.read) and the deferred entries of 07 section 4.2
// are rows of their own and win over the text rule; typing.start ("human and write") reads as
// All(Human, Level(write)) (docs/DECISIONS.md M1-28). A ticket that builds a deferred action
// moves it to the row of its expression and removes it from testdata/deferred_actions.golden.
//
//nolint:goconst // action ids repeat the generated catalogue
var requirementGroups = []struct {
	source  string
	expr    Expr
	actions []string
}{
	{"owner or manage", Any(Owner, HasCap(CapManage)), []string{"access.explain", "grant.revoke"}},
	{"permission of the target action", Preview, []string{"access.preview"}},
	{"owner", Owner, []string{
		"access.view_as", "agent.billing_mode.set", "agent.billing_mode.set_all", "agent.create",
		"agent.credential_holder.set", "agent.disable", "agent.enable", "agent.host.set", "agent.interview", "agent.project_folders.read", "agent.templates.read", "agent.tool_class.set",
		"agent.update", "app.install", "app.read", "app.resume", "app.scopes.update", "app.suspend",
		"app.uninstall", "audit.read", "audit.verify", "channel.operator.set", "channel.project.bind",
		// Not gated by HumanSession: a channel or thread that cannot be read is 404 first (28 16.1).
		"cloud.place.read", "cloud.place.set",
		"cost.reconcile", "dev_environment.manage", "feature_flag.read", "feature_flag.update",
		"gdpr.request.decide", "group.create", "group.delete", "group.member.add", "group.member.extend", "group.member.remove",
		"group.update", "identity_provider.manage", "identity_provider.read", "import.manage",
		"import.read", "instance.branding.update", "instance.settings.read", "instance.settings.update",
		"owner.add", "owner.remove", "price.manage", "price.read", "signing_key.rotate", "space.archive",
		"space.create", "space.delete", "space.restore", "space.operator.set", "space.reorder", "status.manage", "team.read",
		"team.stop", "team.update", "user.create",
		"user.disable", "user.enable", "user.update", "webhook_out.manage", "webhook_out.read",
		"webhook_out.redeliver",
	}},
	{"agent-self and effective operator", ChannelOperator, []string{"agent.config.read"}},
	// The hosted agents of a runner (26 3.2, 3.3, A1-03): agent-self on the calling runner for the
	// list; for a token the resource is the hosted agent with OwnerID its hosted_by, and the agents
	// module refuses the agent itself, an inactive target and a runner without hosts_agents as 404.
	{"agent-self (a runner reporting `hosts_agents`)", AgentSelf, []string{"agent.hosted.list"}},
	{"agent-self of the runner named in `hosted_by` of the target", AgentSelf, []string{"agent.hosted_token.issue"}},
	{"agent-self", AgentSelf, []string{
		"agent.events.consume", "agent.heartbeat", "agent.triggerers.read", "agent_session.report",
		"channel.project.trash", "run.context.read", "run.finish", "run.update", "run.wake.list_pending",
	}},
	// The wake-ups of stage AR (07 2.14, AR-04): the runner acts as the agent of the run or of the
	// wake-up (the resource's owner is that agent); runs checks the run's state and the checks of
	// the wake-up's person with agent.invoke, owners and the channel switch.
	{"agent-self of the run's agent, run active", AgentSelf, []string{"run.wake.create"}},
	{"agent-self of the run's agent, run `interrupted`, `stale` or `failed`", AgentSelf, []string{"run.wake.recover"}},
	{"agent-self of the wake-up's agent", AgentSelf, []string{"run.wake.check", "run.wake.fire"}},
	{"agent-self of the run's agent", AgentSelf, []string{"cloud.run_place.read", "run.launch.check"}},
	// run.wake.cancel: runs passes the wake-up's agent as owner for an agent caller and the
	// wake-up's person for a person, so AgentSelf and Self each name their own subject.
	{"agent-self of the wake-up's agent, the wake-up's person, or `manage` on the channel", Any(AgentSelf, Self, HasCap(CapManage)), []string{
		"run.wake.cancel",
	}},
	{"`read` on the thread", AtLeast(LevelRead), []string{"run.wake.read"}},
	{"trigger and rules from 5", AtLeast(LevelTrigger), []string{"agent.invoke"}},
	{"owner or agent-self or read on a channel that the agent operates", Any(Owner, AgentSelf, ReadOnOperatedChannel), []string{
		"agent.read",
	}},
	// agent.definition.read (A1-02, 26 4.1 item 3): the owner, and the agent itself through its
	// hosting runner's hosted connection; another agent and a person who is no owner are refused.
	{"owner or agent-self", Any(Owner, AgentSelf), []string{"agent.definition.read"}},
	// A session switch is trigger plus the agent.invoke guard on the thread (brief M2-12 design
	// note 5); the guard runs in guards, and agent_session.bind also on its second target.
	{"trigger and `agent.invoke`", AtLeast(LevelTrigger), []string{"agent_session.bind", "agent_session.reset"}},
	{"read", AtLeast(LevelRead), []string{
		"agent_session.read", "channel.read", "cost.read.thread", "gateway.focus",
		"message.read", "message.revisions.read", "push.deliver", "run.read", "space.read",
		"thread.read",
	}},
	// command.read by resource kind (M2-16 design note 8 d): read on the channel of a list, and on
	// a single command its visibility rule decides (owner, scope target, offered in a channel).
	{"read", ByKind(map[string]Expr{kindChannel: AtLeast(LevelRead), kindCommand: Auth}), []string{"command.read"}},
	{"public", Public, []string{
		"auth.login.begin", "auth.login.complete", "console.csp_report", "instance.discovery.read", "status.public.read",
	}},
	{"self", Self, []string{
		"access.view_as.end", "auth.logout", "auth.step_up", "identity.link", "local_credential.set",
		"mention.list", "passkey.register", "push.register", "push.unregister",
		"self.profile.update", "session.extension.create",
	}},
	// The own read states, drafts and settings (M1-61 note 22): data of a person (03 read_states,
	// drafts, user_settings reference users), so an agent or app naming itself gets
	// subject_kind_not_allowed from authorize, never from the module.
	// The quiet hours of M3-18 are a person's data the same way (03 quiet_hours references users).
	{"self", All(Human, Self), []string{"draft.read", "quiet_hours.update", "settings.read", "settings.update"}},
	{"public (valid refresh token and DPoP proof of the family)", Public, []string{"auth.token.refresh"}},
	{"manage", HasCap(CapManage), []string{
		"channel.archive", "channel.behavior.read", "channel.behavior.update", "channel.create",
		"channel.autonomous_runs.set", "channel.delete", "channel.read_only.set", "channel.reorder", "channel.restore", "channel.update", "forum_tag.manage", "pin.create",
		"pin.delete", "space.update", "webhook_in.create", "webhook_in.read", "webhook_in.revoke",
	}},
	{"human", Human, []string{"client_metrics.submit", "dm.create", "search.assist"}},
	// command.autocomplete (M2-17 design note 3): an agent owner needs trigger and the agent.invoke
	// guard without a run, an app owner the required_level of the command.
	{"trigger and `agent.invoke` without a run (for app commands `required_level`)", AutocompleteLevel, []string{
		"command.autocomplete",
	}},
	{"agent-self or app-self, owner of the command", Any(AgentSelf, AppSelf), []string{
		"command.autocomplete.respond",
	}},
	// search.assist.respond (14 4.10): the resource is the agent the request was sent
	// to, so only that agent itself passes.
	{"agent-self, the assistant agent the request was sent to", AgentSelf, []string{"search.assist.respond"}},
	// agent.interview.respond (A1-07, 26 6.1 item 2): the resource is the builder agent the request
	// was sent to, so only that agent itself passes.
	{"agent-self, the builder agent the request was sent to", AgentSelf, []string{"agent.interview.respond"}},
	// command.invoke (M2-16): the level of the command, then the guard (app owner internal, model
	// command during an active run run_active); agent commands add agent.invoke in runs.
	{"`required_level` of the command and rules as described", CommandLevel, []string{"command.invoke"}},
	{"agent-self or app-self with scope", Any(AgentSelf, AppSelf), []string{
		"command.register", "command.remove",
	}},
	{"author of the message (agent-self or app-self)", Any(AgentSelf, AppSelf), []string{"component.update"}},
	{"owner; space with manage", ByKind(map[string]Expr{kindInstance: Owner, kindAgentRes: Owner, kindSpace: Any(Owner, HasCap(CapManage))}), []string{
		"cost.read.aggregate",
	}},
	{"app with scope `costs:reconcile`", AppKind, []string{"cost.reconcile.submit"}},
	{"app with scope `cloud:report`", AppKind, []string{"cloud.account_task.take", "cloud.report.submit", "cloud.run.read"}},
	{"owner or app with scope `costs:reconcile`", Any(Owner, AppKind), []string{"cost.reconcile.read"}},
	{"owner or self", Any(Self, Owner), []string{"dev_environment.read", "device.approve"}},
	{"agent-self (runner of the environment)", AgentSelf, []string{"dev_environment.report"}},
	{"system", System, []string{
		"device.expire", "grant.expire", "group.member.expire", "group.member.sync",
		"instance.bootstrap", "owner.recover", "price.load_start", "signing_key.transition", "terminal.terminate", "computer.terminate",
		"webhook_out.transition",
	}},
	{"self or owner", Any(Self, Owner), []string{
		"device.list", "device.revoke", "gdpr.request.create", "gdpr.request.read", "identity.read",
		"identity.unlink", "passkey.revoke", "session.list", "session.revoke",
	}},
	{"participant", Participant, []string{"dm.leave"}},
	{"self and read", All(Self, AtLeast(LevelRead)), []string{"sidebar.update"}},
	// notification_pref.update is a person's data too (M3-18, 03 notification_preferences
	// references users): agents and apps get subject_kind_not_allowed from authorize.
	{"self and read", All(Human, Self, AtLeast(LevelRead)), []string{
		"draft.write", "notification_pref.update", "read_state.mark_unread", "read_state.update",
	}},
	{"auth", Auth, []string{
		"events.catch_up", "instance.read", "run.overview.read", "search.query", "status.read",
		"sync.snapshot.read",
	}},
	{"read and +export", All(AtLeast(LevelRead), HasCap(CapExport)), []string{"export.channel"}},
	{"self or manage", Any(Self, HasCap(CapManage)), []string{"file.delete", "template.manage"}},
	// file.read by purpose (05 section 2.2; M3-03, brief M3-10 design note 6): an attachment needs
	// read on its path (the visibility of kind file adds the uploader rule); an avatar or a logo
	// any signed-in principal; gdpr_export read, never reached because its visibility refuses it;
	// an event row without facts read on its path or, without a path, the audience itself.
	{"read", ByFilePurpose(map[string]Expr{
		purposeAttachment: AtLeast(LevelRead), purposeAvatar: Auth, purposeBranding: Auth, purposeGDPRExport: AtLeast(LevelRead),
		FileEventPath: AtLeast(LevelRead), FileEventSelf: Self,
	}), []string{"file.read"}},
	{"write", AtLeast(LevelWrite), []string{
		"file.transcribe", "reaction.add", "thread.close", "thread.create", "thread.reopen",
	}},
	// file.transcript.submit (M3-09 design note 14): evaluated on the file resource of M3-07, whose
	// attached form carries the thread and channel of its message, so ThreadOperator is the fixed
	// operator of that thread or the channel's effective operator for a main thread; an unattached
	// file is visible to its uploader only, so another agent gets not_found.
	{"agent-self: operator of the thread whose message the file is attached to, and read", All(ThreadOperator, AtLeast(LevelRead)), []string{
		"file.transcript.submit",
	}},
	{"write and +upload", All(AtLeast(LevelWrite), HasCap(CapUpload)), []string{"file.upload"}},
	{"auth (person with an active device, agent, app with `events:subscribe`)", Auth, []string{"gateway.connect"}},
	{"self (data subject) or owner", Any(Self, Owner), []string{"gdpr.export.download"}},
	{"owner or manage (on `host` only owner)", Any(Owner, HasCap(CapManage)), []string{"grant.create"}},
	{"owner or manage", ByKind(map[string]Expr{kindSpace: Any(Owner, HasCap(CapManage)), kindChannel: Any(Owner, HasCap(CapManage)), kindHost: Owner, kindPrincipal: Owner}), []string{
		"grant.read",
	}},
	{"owner or self", Any(Owner, GroupMember), []string{"group.read"}},
	// host.connect (M2-43): only the host itself, authenticated with its key (07 section 3).
	{"host-self", HostSelf, []string{"host.connect"}},
	// host.manage and host.read are gated by HumanSession (M2-39, 05 section 4.14).
	{"owner", All(HumanSession, Owner), []string{"host.manage"}},
	// host.pair (M2-41): the use case proves the pairing code before authorize runs, as for the
	// refresh token; the host is visible to any principal for exactly this requirement.
	{"public (valid pairing code)", Public, []string{"host.pair"}},
	{"owner or assignee or +terminal", All(HumanSession, Any(Owner, Assignee, Terminal)), []string{"host.read"}},
	// import.apply (M8-03): an owner; the running source and the target in a channel of the source
	// are checks of the importer use case (409 import_not_running, target_outside_source).
	{"owner", Owner, []string{"import.apply"}},
	// interaction.create (M2-15 design note 8 b): trigger on the path; the guard of agent.invoke with
	// the interaction rules follows in step 9.
	{"trigger", AtLeast(LevelTrigger), []string{"interaction.create"}},
	{"agent-self or app-self", Any(AgentSelf, AppSelf), []string{"interaction.respond"}},
	{"write", All(AtLeast(LevelWrite), HasCapIf(CapUpload, FactHasAttachments)), []string{"message.create"}},
	{"(write and author) or manage", Any(All(AtLeast(LevelWrite), Self), HasCap(CapManage)), []string{
		"message.delete",
	}},
	{"write and author", All(AtLeast(LevelWrite), Self), []string{"message.update"}},
	{"write and self", All(AtLeast(LevelWrite), Self), []string{"reaction.remove"}},
	{"trigger and (triggering person of the run or manage)", All(AtLeast(LevelTrigger), Any(Self, HasCap(CapManage))), []string{
		"run.cancel",
	}},
	// A follow-up (M2-11): write and the trigger level agent.invoke requires; the guard of
	// agent.invoke applies to the descriptor's facts (guards, docs/decisions.d/M2-11.md D-M2-11-9).
	{"write and `agent.invoke`", All(AtLeast(LevelWrite), AtLeast(LevelTrigger)), []string{"run.followup.create"}},
	// The invocation token (M2-09): runs computes the verdict, Token decides on it; a valid token
	// starts a run, a valid or expired one renews it.
	{"agent-self and token valid", All(AgentSelf, Token(InvocationValid)), []string{"run.start"}},
	{"agent-self and token current", All(AgentSelf, Token(InvocationValid, InvocationExpired)), []string{"run.token.renew"}},
	{"auth and self", All(Auth, Self), []string{"self.read"}},
	{"owner or manage", ByKind(map[string]Expr{kindInstance: Owner, kindSpace: Any(Owner, HasCap(CapManage))}), []string{
		"access.hints.read", "stats.read",
	}},
	{"read or self", ByKind(map[string]Expr{kindChannel: AtLeast(LevelRead), kindUserRes: Self}), []string{
		"template.read",
	}},
	// The terminal actions (M2-40, 05 section 4.14): overrides by action id put each behind the gate
	// of HumanSession; Terminal of terminal.attach is evaluated on the session's host.
	{"self and +terminal", All(HumanSession, Self, Terminal), []string{"terminal.attach"}},
	{"self or owner", All(HumanSession, Any(Self, Owner)), []string{"terminal.close"}},
	{"self or owner", All(HumanSession, ByKind(map[string]Expr{kindTerminalSession: Any(Self, Owner), kindHost: Auth})), []string{
		"terminal.read_own",
	}},
	{"human and +terminal", All(HumanSession, Terminal), []string{"terminal.open"}},
	{"self", All(HumanSession, Self), []string{"terminal.stream"}},
	// The computer actions (CU-04, 07 2.15, 27): the three agent actions are decided by the
	// computer path of the Authorizer (SR9 binding, SR2, SR13), whose first atom is AgentSelf; stop
	// and disable are open to every active owner in a session, the read to the triggering owner.
	{"agent-self, bound to an active run by SR9 whose run satisfies SR13", AgentSelf, []string{"computer.desktops.list"}},
	{"agent-self, bound to an active run by SR9; SR2; SR13", AgentSelf, []string{"computer.open"}},
	{"holder of the session's attach token; run active; SR13", AgentSelf, []string{"computer.attach"}},
	{"the triggering owner of the session", All(HumanSession, Self, Owner), []string{"computer.session.read"}},
	{"an active owner in a session", All(HumanSession, Owner), []string{
		"cloud.account.activate", "cloud.account.pause", "cloud.account.read", "cloud.account.remove", "cloud.account.sign_in",
		"cloud.account_task.answer", "cloud.log.read",
		"cloud.session.answer", "cloud.session.dismiss", "cloud.session.read", "cloud.session.stop", "cloud.settings.read", "cloud.settings.set", "computer.device.disable", "computer.stop",
	}},
	{"manage on source and target", All(HasCap(CapManage), TargetHasCap(CapManage)), []string{"thread.move"}},
	{"write", All(AtLeast(LevelWrite), HasCapIf(CapManage, FactRestrictedTags)), []string{"thread.tags.set"}},
	// A person deletes their own chat like their own message; manage deletes any (D-DEL-4).
	{"write and (creator or manage)", All(AtLeast(LevelWrite), Any(Self, HasCap(CapManage))), []string{
		"thread.delete", "thread.restore",
	}},
	{"write and (creator or manage or operator agent)", All(AtLeast(LevelWrite), Any(Self, HasCap(CapManage), ThreadOperator)), []string{
		"thread.title.update",
	}},
	// token.create names the owner first, so a caller without either right is refused with
	// owner_only (brief M1-44: a personal token of an owner has no owner rights, SR5).
	{"owner; self for own token", Any(Owner, Self), []string{"token.create"}},
	{"owner; self for own token", Any(Self, Owner), []string{"token.revoke"}},
	{"owner; self for own tokens", Any(Self, Owner), []string{"token.list"}},
	{"human and write", All(Human, AtLeast(LevelWrite)), []string{"typing.start"}},
	{"human; apps with scope", Any(Human, AppKind), []string{"user.read"}},
	// The post of an incoming webhook (M2-27 design note 3a): the token stage makes the actor the
	// app of the webhook, which needs write on the webhook's channel. The right is not Public, so an
	// anonymous principal fails closed with unauthenticated before the expression; a person gets
	// subject_kind_not_allowed.
	{"public with token; the app needs write", All(AppKind, AtLeast(LevelWrite)), []string{"webhook_in.post"}},
	{"grants and scope of the receiver", Delivery, []string{"webhook_out.deliver"}},
}

// requirements indexes requirementGroups by action id.
var requirements = func() map[string]Requirement {
	m := map[string]Requirement{}
	for _, g := range requirementGroups {
		for _, a := range g.actions {
			if _, dup := m[a]; dup {
				panic("authz: action " + a + " has two requirement entries")
			}
			m[a] = Requirement{Source: g.source, Expr: g.expr}
		}
	}
	return m
}()
