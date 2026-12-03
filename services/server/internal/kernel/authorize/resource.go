// SPDX-License-Identifier: Apache-2.0

package authorize

import (
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Resource describes the resource of one Authorize call. The calling use case loads the resource
// first (02 section 9.2) and fills what it knows; authz resolves the path through the structure
// itself and treats SpaceID, ChannelID and ThreadID only as hints that must agree with it (a
// contradiction is an internal error).
//
// Example (reading a message):
//
//	r := authorize.Resource{Kind: authorize.ResourceMessage, ID: msg.ID, ThreadID: msg.ThreadID, OwnerID: msg.AuthorID}
//	d, err := az.Authorize(ctx, p, authorize.ActionMessageRead, r)
type Resource struct {
	// Kind is the resource kind of the catalogue.
	Kind ResourceKind
	// ID is the resource; zero for the instance.
	ID ids.ID
	// SpaceID, ChannelID and ThreadID are path hints. A resource below a channel (message,
	// reaction, run and the like) names its thread or channel; a channel or thread may name itself
	// in ID instead.
	SpaceID   ids.ID
	ChannelID ids.ID
	ThreadID  ids.ID
	// OwnerID is the principal the resource belongs to: author of a message or reaction, creator
	// of a thread, holder of a device, session, token, draft or setting, starter of a run, the
	// agent or app itself, the principal itself for user and principal resources.
	OwnerID ids.ID
	// TargetChannelID is the destination channel of thread.move.
	TargetChannelID ids.ID
	// TargetThreadID is the second target of agent_session.bind (07 section 4.2, 09 section 9.4
	// point 1): the thread in which the reference is current; zero when it is current nowhere.
	// authz checks visibility and the same requirement on its path, so the use case checks
	// nothing there itself.
	TargetThreadID ids.ID
	// HasAttachments marks a message.create with attachments (needs upload).
	HasAttachments bool
	// RestrictedTags marks a thread.tags.set that touches restricted tags (needs manage).
	RestrictedTags bool
	// Grant describes the new grant of grant.create and the existing grant of grant.revoke.
	Grant *GrantFacts
	// Invoke describes the trigger of agent.invoke, of interaction.create (the card's agent,
	// origin human, the agent of the thread's active run; brief M2-15 design note 8 b), and of
	// agent_session.reset and agent_session.bind, which address the thread's operator (AgentID)
	// explicitly by a human (TriggerOrigin human, MentionsAgent true) and start no run (brief M2-12
	// design note 5).
	Invoke *InvokeFacts
	// Command describes a slash command (M2-16) for command.read and command.register on kind
	// command and for command.invoke on the target thread; the owner of a command is OwnerID.
	// Required in request mode on kind command and for command.invoke, where a missing value is
	// an internal error; nil only in filter mode for the receive check of command.changed, whose
	// path is the event scope (ResourceFromEvent).
	Command *CommandFacts
	// Interaction describes the component of interaction.create, and of the re-check before a
	// delivery that an interaction caused (agent.invoke at stage deliver; 05 section 5 point 6,
	// 04 section 15.3 step 2). nil for every other check; required for interaction.create, where
	// a missing value is an internal error.
	Interaction *InteractionFacts
	// Token is the verdict of the invocation token of run.start and run.token.renew, computed by
	// runs (M2-09), with the mode facts of run.start; required for those two actions, where a
	// missing value is an internal error, ignored otherwise.
	Token *TokenFacts
	// PreviewOf is the action that access.preview previews.
	PreviewOf Action
	// HostID is the path hint of a terminal_session: its host (terminal_sessions.host_id, M2-40).
	// authz resolves the host through it; a terminal_session without it is an internal error.
	HostID ids.ID
	// Terminal describes the session of terminal.attach for the quick reattach (M2-40) and, from
	// M2-44, the live facts of terminal.open, terminal.attach and terminal.stream (the connection
	// of the host, the profile verdict, the device of the current session token); required for
	// terminal.open, terminal.attach and terminal.stream, ignored otherwise.
	Terminal *TerminalFacts
	// DeliveryOf is the receive action of the event a webhook_out.deliver check delivers
	// (event_log.receive_action); empty for a personal event, whose receive action is "self" and
	// whose Audience decides. Used only by webhook_out.deliver (M2-26), which decides it on the
	// same resource.
	DeliveryOf Action
	// Audience is the audience principal of a personal event to deliver, zero otherwise; used
	// only by webhook_out.deliver (M2-26).
	Audience ids.ID
	// HostAuth carries the verdict of the Ed25519 proof of a host principal (host.connect, M2-43);
	// required for a host principal, whose liveness it decides, ignored otherwise.
	HostAuth *HostAuthFacts
	// File describes a file resource (kind file) for the visibility of file.read and file.delete
	// (M3-03): required in request mode, where a missing value is an internal error, so no caller
	// widens access by leaving it out; nil only in filter and delivery mode, where the event scope
	// is the path (ResourceFromEvent).
	File *FileFacts
	// IssueTicket marks file.read through createFileTicket (M3-05): the caller wants a download
	// ticket, which binds to a login session (12 section 9.2), so authz refuses a principal without
	// a session (API token, agent, app) with forbidden step_up_not_possible after the visibility
	// check. Ignored for every other action.
	IssueTicket bool
	// Computer describes the run and the desktop of the agent actions of computer use
	// (computer.desktops.list, computer.open, computer.attach; CU-04, 07 SR13): required for those
	// three, where a missing value is an internal error, ignored otherwise. The terminal module
	// gathers it from runs (a read port in the transaction of the check) and from its own hosts.
	Computer *ComputerFacts
	// Event marks the descriptor of a stored event (ResourceFromEvent) and carries its full
	// scope. When the stored resource kind is not a resource of the receive action (pin.added
	// names a message, thread.read takes a thread), authz decides on the object of the scope the
	// action takes instead, and on the target of a grant for grant.read (M1-63).
	Event *EventScope
}

// FileFacts describes a file for the visibility rule of kind file (docs/spec/05-actions.md
// section 2.2, docs/DECISIONS.md D-M3-03-17): an attachment that is not attached yet is visible
// only to its uploader (Resource.OwnerID) with read on its scope channel (Resource.ChannelID); an
// attached one to every reader of the path of its message (Resource.ThreadID or ChannelID); an
// avatar or branding file is readable through file.read by every signed-in principal (M3-10); a
// gdpr_export file never through file.read (its path is gdpr.export.download, M7).
//
// Example:
//
//	r := authorize.Resource{Kind: authorize.ResourceFile, ID: f.ID, ChannelID: f.ScopeChannelID, OwnerID: f.UploadedBy,
//		File: &authorize.FileFacts{Purpose: "attachment", Attached: false}}
type FileFacts struct {
	// Purpose is files.purpose: attachment, avatar, branding or gdpr_export.
	Purpose string
	// Attached reports that the file hangs on a message (set by M3-07).
	Attached bool
}

// TerminalFacts describes a terminal session for the step-up rule of terminal.attach (08 section
// 6.3 point 5): its state, the device and login session that opened it and the time it was
// detached (zero when it is not detached); for terminal.open it carries the live facts and the
// open session counts, and a nil value there is an internal error (M2-46).
//
// Example:
//
//	r := authorize.Resource{Kind: authorize.ResourceTerminalSession, ID: s.ID, HostID: s.HostID, OwnerID: s.UserID,
//		Terminal: &authorize.TerminalFacts{SessionState: "detached", SessionDeviceID: s.DeviceID,
//			SessionAuthSessionID: s.AuthSessionID, DetachedAt: s.DetachedAt}}
type TerminalFacts struct {
	// SessionState is terminal_sessions.state.
	SessionState string
	// SessionDeviceID and SessionAuthSessionID are the device and the login session of the session.
	SessionDeviceID, SessionAuthSessionID ids.ID
	// DetachedAt is terminal_sessions.detached_at; zero for none.
	DetachedAt time.Time
	// HostConnected reports a control connection of the host after its first report
	// (app.ControlLinks.Connected, M2-44); false gives host_not_active for terminal.open and
	// terminal.attach.
	HostConnected bool
	// ProfileKnown is the verdict of the requested profile and working directory of
	// terminal.open (terminal/domain.ProfileKnown, M2-44); false gives terminal_profile_unknown.
	// Ignored by every other action.
	ProfileKnown bool
	// OpenSessionsOfPerson and OpenSessionsOfHost are the sessions of the person and of the host
	// that are not closed, counted by the terminal module under its person lock and host row lock
	// for terminal.open (M2-46 Design note 9); the guard terminal_session_limit compares them
	// with terminal.max_sessions_per_person and terminal.max_sessions_per_host. Ignored by every
	// other action: attaching creates no session.
	OpenSessionsOfPerson, OpenSessionsOfHost int
}

// ComputerFeeder is one row of 03 run_feeders of the run of a computer action: the principal an
// input of the run spoke for (zero for NULL) and its source (trigger, followup, interaction,
// command, wake_input or context).
type ComputerFeeder struct {
	PrincipalID ids.ID
	Source      string
}

// ComputerFacts are the facts of the guard rule SR13 (07 section 5, docs/spec/27-computer-use.md
// 5.1 step 5) for one agent action of computer use. RunID must be the run of the acting-for
// binding of the request; authz decides SR2, SR13 items 1 to 3 and 5 from the run facts and item
// 4 from the desktop facts, which the terminal module computes from its hosts (27 section 4 item
// 3). Every field is read fresh for the check; a zero value fails closed.
//
// Example:
//
//	r := authorize.Resource{Kind: authorize.ResourceHost, ID: hostID, Computer: &authorize.ComputerFacts{
//		RunFound: true, RunID: run, RunAgentID: agent, TriggeredBy: alex, RunActive: true, ToolClass: "host",
//		TriggerKind: "message", TriggerOrigin: "human", TriggerAuthorID: alex, HostConnected: true, HostListed: true}}
type ComputerFacts struct {
	// RunFound reports that the run exists; RunID, RunAgentID and TriggeredBy are its id, agent
	// and runs.triggered_by.
	RunFound                       bool
	RunID, RunAgentID, TriggeredBy ids.ID
	// RunActive reports a run in queued, running or waiting_input (09 5.1).
	RunActive bool
	// ToolClass is the tool class of the run's agent (none, read, write or host; SR2).
	ToolClass string
	// TriggerKind is runs.trigger_kind: message, command, interaction, team or wake.
	TriggerKind string
	// TriggerOrigin and TriggerAuthorID are messages.origin and the author of the triggering
	// message of a message run; empty otherwise.
	TriggerOrigin   string
	TriggerAuthorID ids.ID
	// TriggeringCommand reports runs.triggering_command_id set (the command form of SR13 item 2).
	TriggeringCommand bool
	// Feeders are the rows of run_feeders of the run (SR13 item 5).
	Feeders []ComputerFeeder
	// HostState is the state of the desktop (computer.open and computer.attach); HostConnected
	// reports its control connection after the first report; HostListed reports a desktop of
	// TriggeredBy after 27 section 4 item 3 (helper connected, enabled, every permission granted,
	// generation above the disabled generation, assignee NULL or the person).
	HostState     string
	HostConnected bool
	HostListed    bool
}

// EventScope is the scope of a stored event (event_log.space_id, channel_id, thread_id).
type EventScope struct {
	SpaceID, ChannelID, ThreadID ids.ID
	// AudienceID is the audience of a personal event whose receive action is not self; zero for
	// none. sync sets it (M2-08): a receive action on the principal kind agent
	// (agent.events.consume of agent.invocation, 05 section 6) is decided on the audience, whom
	// the delivery rule already matched with the receiver.
	AudienceID ids.ID
}

// HostAuthVerdict is the result of the proof check of a host service (24 section 3.5): the
// terminal use case checks the proof, authz turns the verdict into the liveness of the host
// principal.
type HostAuthVerdict uint8

// The verdicts of the proof of a host service.
const (
	// HostAuthInvalidZero is the zero verdict; authz treats it as an internal error.
	HostAuthInvalidZero HostAuthVerdict = iota
	// HostAuthValid is a proof that verified with the registered key of the host.
	HostAuthValid
	// HostAuthUnknownKey is a proof of an unknown host, a host without keys or a key other than
	// the registered one (close code 4110).
	HostAuthUnknownKey
	// HostAuthInvalid is a proof that does not verify, names another challenge, host or time, or
	// is malformed (close code 4113).
	HostAuthInvalid
)

// HostAuthFacts describes the authentication of a host principal for host.connect (M2-43).
//
// Example:
//
//	r := authorize.Resource{Kind: authorize.ResourceHost, ID: hostID,
//		HostAuth: &authorize.HostAuthFacts{Verdict: authorize.HostAuthValid}}
type HostAuthFacts struct {
	// Verdict is the result of the proof check.
	Verdict HostAuthVerdict
}

// GrantFacts is the shape of a grant for the delegation rules (07 section 2.6). The strings are
// the column values of grants (subject_kind, level, capabilities, target_kind).
type GrantFacts struct {
	// SubjectKind is user, group, agent or app.
	SubjectKind string
	// Level is read, write or trigger; empty on a host.
	Level string
	// Caps are the capabilities.
	Caps []string
	// TargetKind is instance, space, channel or host.
	TargetKind string
	// TargetSpaceID, TargetChannelID and TargetHostID name the target of the kind.
	TargetSpaceID, TargetChannelID, TargetHostID ids.ID
}

// InvokeFacts describes one trigger of agent.invoke (05 section 5).
type InvokeFacts struct {
	// AgentID is the agent to trigger.
	AgentID ids.ID
	// TriggerOrigin is messages.origin of the trigger: human, agent, app, import or system.
	TriggerOrigin string
	// MentionsAgent reports whether the trigger mentions the agent.
	MentionsAgent bool
	// ActiveRunAgentID is the agent of the active run of the thread; zero for none (set by runs
	// from M2).
	ActiveRunAgentID ids.ID
	// NewThread reports that the thread of the resource is the auto thread of the triggering
	// message (09 section 3.7): the guard applies the channel's main-thread mention rule, which 05
	// section 5 point 3 names "in the main thread and for new threads", instead of
	// thread_require_mention. runs sets it at delivery (M2-08); the acceptance decides on the main
	// thread itself and leaves it false.
	NewThread bool
}

// The stages of InteractionFacts (brief M2-15 design note 8 b and c).
const (
	// InteractionStageAccept is the check of interaction.create when a person operates a component.
	InteractionStageAccept = "accept"
	// InteractionStageDeliver is the check of agent.invoke before the delivery an interaction
	// caused (interaction.created, or agent.invocation of a run it opened): the component is
	// already used by that interaction, so its state and the rule run_active are not checked.
	InteractionStageDeliver = "deliver"
)

// InteractionFacts describes the component a person operates, for the interaction rules of 05
// section 5 point 6 (brief M2-15 design note 8): its state and expiry, required_capability and
// restricted_to, and its run. The use case reads them from the locked rows (stage accept) or from
// the component at delivery (stage deliver). The strings are the column values of
// message_components and runs; authz refuses a value outside their lists as an internal error.
//
// Example (a click on an approval card bound to the run of Alex):
//
//	r := authorize.Resource{Kind: authorize.ResourceComponent, ID: c.ID, ThreadID: msg.ThreadID, OwnerID: msg.AuthorID,
//		Invoke: &authorize.InvokeFacts{AgentID: msg.AuthorID, TriggerOrigin: "human", ActiveRunAgentID: active.AgentID},
//		Interaction: &authorize.InteractionFacts{Stage: authorize.InteractionStageAccept, OwnerKind: "agent",
//			ComponentState: c.State, ExpiresAt: c.ExpiresAt, RequiredCapability: "approve_actions",
//			RestrictedTo: "run_starter", ComponentRunID: run.ID, ComponentRunActive: true, RunStarterID: run.TriggeredBy}}
type InteractionFacts struct {
	// Stage is InteractionStageAccept or InteractionStageDeliver.
	Stage string
	// OwnerKind is the kind of the card's author: agent or app.
	OwnerKind string
	// ComponentState is message_components.state (active, used, expired or disabled), read from
	// the locked row.
	ComponentState string
	// ExpiresAt is message_components.expires_at; zero means never.
	ExpiresAt time.Time
	// RequiredCapability is message_components.required_capability; "" when none.
	RequiredCapability string
	// RestrictedTo is message_components.restricted_to: any, run_starter or owner.
	RestrictedTo string
	// ComponentRunID is message_components.run_id; zero for a component without a run.
	ComponentRunID ids.ID
	// ComponentRunActive reports that the run of ComponentRunID is queued, running or
	// waiting_input.
	ComponentRunActive bool
	// RunStarterID is runs.triggered_by of the run of ComponentRunID; zero without a run.
	RunStarterID ids.ID
	// ComputerHeld reports that the run of ComponentRunID has a computer session that is not
	// closed (CU-04): only RunStarterID may then operate its components (07 SR13 item 5).
	ComputerHeld bool
	// MessageID is the card the component belongs to; authz compares it with the cards cutoff of
	// an app that owns the card (V3-RUNS-BOUNDS/8). Zero when unknown.
	MessageID ids.ID
}

// CommandFacts describes a slash command for command.read, command.register and command.invoke
// (docs/spec/09-agents.md section 10, M2-16). Zero values mean "not applicable".
//
// Example (one item of listChannelCommands):
//
//	r := authorize.Resource{Kind: authorize.ResourceCommand, ID: c.ID, OwnerID: c.OwnerPrincipalID,
//		Command: &authorize.CommandFacts{OwnerKind: "agent", ScopeKind: "instance", OfferedInChannelID: channelID}}
type CommandFacts struct {
	// OwnerKind is the principal kind of the owner: agent or app.
	OwnerKind string
	// OwnerID is the owner of the command when the resource's OwnerID names another principal
	// (command.invoke and command.autocomplete name the thread's creator there); zero means
	// Resource.OwnerID. authz reads it for the app-owner guard (M2-25).
	OwnerID ids.ID
	// ScopeKind is instance, space or channel; ScopeSpaceID and ScopeChannelID name the target of
	// space and channel.
	ScopeKind                    string
	ScopeSpaceID, ScopeChannelID ids.ID
	// OfferedInChannelID is the channel of a command list (listChannelCommands): command.read then
	// decides whether the command is offered in that channel (09 section 10.3); zero otherwise.
	OfferedInChannelID ids.ID
	// RequiredLevel is commands.required_level (write or trigger), for command.invoke.
	RequiredLevel string
	// Control is commands.control, for command.invoke.
	Control bool
	// ActiveRun reports, for command.invoke, that the target thread has a run in queued, running
	// or waiting_input (of any agent).
	ActiveRun bool
}

// ResourceFromEvent returns the descriptor of a stored event for the check of its receive action
// at delivery (docs/spec/04-sync-protocol.md "Flow" point 2, 07 section 8.1): REST catch-up
// (M1-63) and the gateway hub (M1-65) build it from the columns resource_kind, resource_id,
// space_id, channel_id, thread_id and audience_principal_id of event_log. A thread, channel or
// space names itself in ID and carries no hint; any other kind carries only its most specific
// scope (the thread, else the channel, else the space). Reason: the scope of an event is a copy
// from the time of the event, and a thread moved since then would contradict it, which authz
// treats as an internal error; the most specific hint lets authz read the current path from the
// structure, so the rights at delivery decide (04 "Basic rule"). Event carries the whole scope, so
// authz can decide an event whose resource kind the receive action does not take on the object it
// does take.
//
// audience is event_log.audience_principal_id, zero for a broadcast event. For kind file only it
// becomes OwnerID (brief M3-10 design note 7): the event row has no column for the purpose, so the
// personal file.updated of an avatar or logo file names its uploader as audience and authz admits
// exactly that principal to a file without path; any other kind ignores it.
//
// Example:
//
//	r := authorize.ResourceFromEvent(ev.ResourceKind, ev.ResourceID, ev.SpaceID, ev.ChannelID, ev.ThreadID, ev.AudiencePrincipalID)
//	d, err := az.Authorize(authorize.Filter(ctx), p, authorize.Action(ev.ReceiveAction), r)
func ResourceFromEvent(kind string, id, spaceID, channelID, threadID, audience ids.ID) Resource {
	// An unknown kind stays empty, which Authorize refuses as an internal error (fail closed).
	k, _ := ParseResourceKind(kind)
	r := Resource{Kind: k, ID: id, Event: &EventScope{SpaceID: spaceID, ChannelID: channelID, ThreadID: threadID}}
	if k == ResourceThread || k == ResourceChannel || k == ResourceSpace {
		return r
	}
	if k == ResourceFile {
		r.OwnerID = audience
	}
	switch {
	case !threadID.IsZero():
		r.ThreadID = threadID
	case !channelID.IsZero():
		r.ChannelID = channelID
	default:
		r.SpaceID = spaceID
	}
	return r
}
