// SPDX-License-Identifier: Apache-2.0

package token

import (
	"encoding/json"
	"errors"
	"slices"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"

	"github.com/OWNER/bothy/services/server/internal/runs/domain/field"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

// The invocation-bearing event types of 04 section 15.3 and 05 section 6: every delivery of one of
// them to an agent passes runs.Delivery (M2-08).
const (
	EventAgentInvocation    = "agent.invocation"
	EventAgentFollowup      = "agent.followup"
	EventInteractionCreated = "interaction.created"
	EventCommandInvoked     = "command.invoked"
	// EventAgentWakeInput is a wake-up that fired into the running run of its person (09 5.8.3,
	// 04 15.9, stage AR); it goes over the follow-up path with a token of trigger kind wake.
	EventAgentWakeInput = "agent.wake_input"
)

// DeliveryDenial says what a denial of agent.invoke before a delivery changes (M2-08 design note
// 3 e to g).
type DeliveryDenial uint8

// The consequences of a denial before a delivery.
const (
	// DenyKeepRun sends nothing and leaves the run unchanged (agent.invocation of a started run,
	// command.invoked; ending such a run is the revocation path of M2-09).
	DenyKeepRun DeliveryDenial = iota + 1
	// DenyFailRun fails the queued run with the mapped reason and the triggering message with it.
	DenyFailRun
	// DenyFailFollowup refuses the follow-up: its message gets trigger_state failed, the run is
	// unchanged (ruling D-M2-08-5).
	DenyFailFollowup
	// DenyRefuseWake refuses a wake input: the wake-up ends refused with the reason, the note and
	// the notification of 09 5.8.4; the run is unchanged (stage AR).
	DenyRefuseWake
)

// DeliveryRule is one cell of the delivery matrix: whether the delivery is checked at all, whether
// an allowed delivery records the jti of its token in runs.invocation_jti and what a denial does.
type DeliveryRule struct {
	// Skip: the run has ended; nothing is checked, nothing is sent (nothing can start).
	Skip bool
	// Record: an allowed delivery replaces runs.invocation_jti and clears renewed_from_jti.
	Record bool
	// Denial is the consequence of a denial; zero when Skip.
	Denial DeliveryDenial
	// ReturnWake: a skipped agent.wake_input puts its wake-up back to pending, so it fires after
	// the run as a wake run (09 5.8.3): the run no longer runs at the delivery.
	ReturnWake bool
}

// ErrUnknownDelivery is the error of DeliveryMatrix for an event type that bears no invocation or
// a state outside 09 5.1.
var ErrUnknownDelivery = errors.New("runs: no delivery rule for this event type and run state")

// DeliveryMatrix returns the rule of a delivery of eventType for a run in state (M2-08 design note
// 2, ruling D-M2-08-3): terminal runs are skipped without a check; agent.invocation records its
// jti only while queued, because in waiting_input the original invocation must not resume the run
// without an answer of a person (D-W-44); agent.followup and interaction.created record it only in
// waiting_input, where they may resume the run; command.invoked never records it (09 5.1 lists it
// under no start).
//
// Example:
//
//	r, _ := DeliveryMatrix(EventAgentInvocation, lifecycle.StateQueued) // Record, DenyFailRun
func DeliveryMatrix(eventType string, state lifecycle.State) (DeliveryRule, error) {
	switch state {
	case lifecycle.StateCompleted, lifecycle.StateFailed, lifecycle.StateCancelled:
		if !InvocationBearing(eventType) {
			return DeliveryRule{}, ErrUnknownDelivery
		}
		return DeliveryRule{Skip: true, ReturnWake: eventType == EventAgentWakeInput}, nil
	case lifecycle.StateQueued, lifecycle.StateRunning, lifecycle.StateWaitingInput:
	default:
		return DeliveryRule{}, ErrUnknownDelivery
	}
	switch eventType {
	case EventAgentInvocation:
		if state == lifecycle.StateQueued {
			return DeliveryRule{Record: true, Denial: DenyFailRun}, nil
		}
		return DeliveryRule{Denial: DenyKeepRun}, nil
	case EventAgentFollowup, EventInteractionCreated:
		return DeliveryRule{Record: state == lifecycle.StateWaitingInput, Denial: DenyFailFollowup}, nil
	case EventCommandInvoked:
		return DeliveryRule{Denial: DenyKeepRun}, nil
	case EventAgentWakeInput:
		// A wake input goes only into a running run: a queued run has no process to write into, and
		// a waiting run waits for its person's answer, which a wake-up must not give (ruling
		// D-AR-04-4). It never records its jti: it starts nothing.
		if state != lifecycle.StateRunning {
			return DeliveryRule{Skip: true, ReturnWake: true}, nil
		}
		return DeliveryRule{Denial: DenyRefuseWake}, nil
	}
	return DeliveryRule{}, ErrUnknownDelivery
}

// InvocationBearing reports whether an event of eventType carries an invocation and therefore
// passes runs.Delivery before every delivery to an agent: agent.invocation, agent.followup,
// interaction.created, command.invoked (04 section 15.3, 05 section 6) and agent.wake_input (04
// 15.9, stage AR).
func InvocationBearing(eventType string) bool {
	return slices.Contains(InvocationBearingTypes(), eventType)
}

// InvocationBearingTypes returns every invocation-bearing event type, the inputs an agent receives
// for a run.
func InvocationBearingTypes() []string {
	return []string{EventAgentInvocation, EventAgentFollowup, EventInteractionCreated, EventCommandInvoked, EventAgentWakeInput}
}

// The deny reasons of authorize (07 4.1) the delivery maps to their own run reason.
const (
	denyBillingPersonal   = "billing_mode_personal_not_holder"
	denyToolClass         = "tool_class_owner_only"
	denyProjectNotReady   = "project_not_ready"
	denyCannotServe       = "operator_cannot_serve_project"
	denyChannelReadOnly   = "channel_read_only"
	denyChannelArchived   = "channel_archived"
	denyPrincipalInactive = "principal_inactive"
	denyNotReachable      = "agent_not_reachable"
)

// DeliveryReason maps the reason of a denial of agent.invoke before a delivery to the code of
// runs.state_reason, trigger_state_reason and the counter value of bothy.agent.invocation.denied
// (M2-08 design note 6, ruling D-M2-08-4). agentActive is whether the agent is active now (the
// agents port): agent_not_reachable of an inactive agent is agent_disabled. Every other reason,
// unknown ones included, is access_revoked (AZ-M51). The audit keeps the exact authorize reason.
//
// Example:
//
//	DeliveryReason("no_grant", true)            // access_revoked
//	DeliveryReason("agent_not_reachable", false) // agent_disabled
func DeliveryReason(authzReason string, agentActive bool) string {
	switch authzReason {
	case denyBillingPersonal:
		return lifecycle.RunReasonBillingModePersonalNotHolder
	case denyToolClass:
		return lifecycle.RunReasonToolClassOwnerOnly
	case denyProjectNotReady, denyCannotServe:
		// The run reasons of 09 5.2 are closed: an operator that cannot serve the project is a
		// project that is not ready for the run (F-PROJEKT-BEREIT).
		return lifecycle.RunReasonProjectNotReady
	case denyChannelReadOnly, denyChannelArchived:
		return lifecycle.RunReasonChannelReadOnly
	case denyPrincipalInactive:
		return lifecycle.RunReasonUserDisabled
	case denyNotReachable:
		if !agentActive {
			return lifecycle.RunReasonAgentDisabled
		}
	}
	return lifecycle.RunReasonAccessRevoked
}

// DeliveryReasons returns every value DeliveryReason yields, in the order of design note 6: the
// value list of bothy.reason of bothy.agent.invocation.denied (signals.md).
func DeliveryReasons() []string {
	return []string{
		lifecycle.RunReasonBillingModePersonalNotHolder, lifecycle.RunReasonToolClassOwnerOnly, lifecycle.RunReasonProjectNotReady, lifecycle.RunReasonChannelReadOnly,
		lifecycle.RunReasonUserDisabled, lifecycle.RunReasonAgentDisabled, lifecycle.RunReasonAccessRevoked,
	}
}

// QueuedTooOld reports whether a run queued at queuedAt has reached run.queued_max_age at now: at
// exactly queuedAt plus maxAge it is too old (09 5.5, D-AG-16).
func QueuedTooOld(queuedAt, now time.Time, maxAge time.Duration) bool {
	return !now.Before(queuedAt.Add(maxAge))
}

// LevelTrigger is the claim level of every allowed delivery: an allow of agent.invoke implies the
// effective level trigger, the highest (05 4.10, 07 2.3; M2-08 design note 7).
const LevelTrigger = "trigger"

// DeliveryFacts are the facts of one allowed delivery from which DeliveryGrant builds the grant of
// the token (M2-08 design note 7).
type DeliveryFacts struct {
	// EventType is the invocation-bearing type of the event.
	EventType string
	// RunTriggerKind is runs.trigger_kind (message, command or interaction).
	RunTriggerKind string
	// RunID, AgentID and TriggeredBy are the run, its agent (aud) and the trigger (sub).
	RunID, AgentID, TriggeredBy ids.ID
	// ObjectID is the triggering object of the resolver: the message of agent.invocation and
	// agent.followup, the interaction or the command of the others, the wake-up of a wake run and
	// of agent.wake_input.
	ObjectID ids.ID
	// ThreadID, ChannelID and SpaceID are the run's thread now and its channel and space.
	ThreadID, ChannelID, SpaceID ids.ID
	// BillingMode and ToolClass are the configured agents.billing_mode and agents.tool_class now,
	// never the reported class.
	BillingMode, ToolClass string
	// PermissionVersion is the version the check pinned.
	PermissionVersion int64
	// Control marks the delivery of command.invoked of a control command, whose grant may lack a
	// run (R-AZ-25, M2-16 design note 13 c).
	Control bool
}

// DeliveryGrant returns the grant of the token of an allowed delivery: trigger_kind per event type
// (runs.trigger_kind for agent.invocation, followup, interaction, command), the triggering object
// in the member of its kind, level trigger and the configured policy. Errors: ErrUnknownDelivery
// for a type outside InvocationBearing or a run trigger kind the event cannot carry.
func DeliveryGrant(f DeliveryFacts) (InvocationGrant, error) {
	g := InvocationGrant{
		AgentID: f.AgentID, TriggeredBy: f.TriggeredBy, RunID: f.RunID, ThreadID: f.ThreadID, ChannelID: f.ChannelID,
		SpaceID: f.SpaceID, Level: LevelTrigger, BillingMode: f.BillingMode, ToolClass: f.ToolClass,
		PermissionVersion: f.PermissionVersion, Control: f.Control,
	}
	switch f.EventType {
	case EventAgentInvocation:
		g.TriggerKind = trigger.Kind(f.RunTriggerKind)
	case EventAgentFollowup:
		g.TriggerKind = trigger.TriggerFollowup
	case EventInteractionCreated:
		g.TriggerKind = trigger.TriggerInteraction
	case EventCommandInvoked:
		g.TriggerKind = trigger.TriggerCommand
	case EventAgentWakeInput:
		g.TriggerKind = trigger.TriggerWake
	default:
		return InvocationGrant{}, ErrUnknownDelivery
	}
	switch g.TriggerKind {
	case trigger.TriggerWake:
		g.WakeID = f.ObjectID
	case trigger.TriggerMessage, trigger.TriggerFollowup, trigger.TriggerTeam:
		g.MessageID = f.ObjectID
	case trigger.TriggerInteraction:
		g.InteractionID = f.ObjectID
	case trigger.TriggerCommand:
		g.CommandID = f.ObjectID
	case trigger.TriggerAutocomplete:
		// Autocomplete has no run and no delivery of these events (M2-17).
		return InvocationGrant{}, ErrUnknownDelivery
	default:
		return InvocationGrant{}, ErrUnknownDelivery
	}
	return g, nil
}

// PrincipalRefPayload is the schema PrincipalRef inside an event payload.
type PrincipalRefPayload struct {
	ID           string `json:"id"`
	Kind         string `json:"kind"`
	Handle       string `json:"handle"`
	DisplayName  string `json:"display_name"`
	AvatarFileID string `json:"avatar_file_id,omitzero"`
}

// InvocationPayloadInput are the members of AgentInvocationPayload (M2-08 design note 14) of a
// message trigger, with TriggerKind command of a command run (M2-16 design note 12 c) and with
// TriggerKind interaction of an interaction trigger (M2-15), except the session, which
// InvocationPayload takes as its own required argument (M2-12).
type InvocationPayloadInput struct {
	RunID, ThreadID, ChannelID, SpaceID ids.ID
	// MessageID is the triggering message of trigger kind message; zero for command.
	MessageID ids.ID
	// TriggeredBy is the triggering person as PrincipalRef.
	TriggeredBy PrincipalRefPayload
	// BillingMode is the configured mode at the acceptance.
	BillingMode string
	// SettingsVersion is channels.settings_version; 0 omits the member.
	SettingsVersion int64
	// TriggerKind is message ("" means message), command or interaction.
	TriggerKind string
	// InteractionID is the interaction of trigger kind interaction; zero otherwise.
	InteractionID ids.ID
	// CommandInvocationID, CommandID, CommandName and Options are set exactly for command: the
	// invocation_id of the answer, the command and the parsed options in definition order.
	CommandInvocationID, CommandID ids.ID
	CommandName                    string
	Options                        []OptionValue
	// Wake is the wake-up of trigger kind wake (stage AR); nil otherwise.
	Wake *WakeFacts
	// Team is the team facts of trigger kind team (09 3.9.9), required for it; nil otherwise.
	Team *TeamFacts
}

// TeamFacts are the members of AgentTeamFacts in agent.invocation of a team run (09 3.9.9).
type TeamFacts struct {
	ChannelID, MemberID ids.ID
	Handle              string
	// Source is TeamSourceOwner or TeamSourceMember; SourceHandle is the source member's handle.
	Source, SourceHandle string
	Addressed            bool
	Members              []TeamMemberFacts
}

// TeamMemberFacts is one member of AgentTeamFacts.members.
type TeamMemberFacts struct {
	MemberID, AgentID, HomeChannelID ids.ID
	Handle                           string
}

// teamPayload is AgentTeamFacts.
type teamPayload struct {
	ChannelID    string              `json:"channel_id"`
	MemberID     string              `json:"member_id"`
	Handle       string              `json:"handle"`
	Source       string              `json:"source"`
	SourceHandle string              `json:"source_handle,omitzero"`
	Addressed    bool                `json:"addressed"`
	Members      []teamMemberPayload `json:"members"`
}

// teamMemberPayload is AgentTeamMember.
type teamMemberPayload struct {
	MemberID      string `json:"member_id"`
	Handle        string `json:"handle"`
	AgentID       string `json:"agent_id"`
	HomeChannelID string `json:"home_channel_id"`
}

// payloadOf returns the payload form of the team facts; members is never null.
func (t *TeamFacts) payloadOf() *teamPayload {
	p := &teamPayload{
		ChannelID: t.ChannelID.String(), MemberID: t.MemberID.String(), Handle: t.Handle, Source: t.Source, Addressed: t.Addressed,
		Members: make([]teamMemberPayload, 0, len(t.Members)),
	}
	if t.Source == wake.TeamSourceMember {
		p.SourceHandle = t.SourceHandle
	}
	for _, m := range t.Members {
		p.Members = append(p.Members, teamMemberPayload{
			MemberID: m.MemberID.String(), Handle: m.Handle, AgentID: m.AgentID.String(), HomeChannelID: m.HomeChannelID.String(),
		})
	}
	return p
}

// WakeFacts are the members of the wake-up in agent.invocation of a wake run and in
// agent.wake_input (09 5.8.3: the first input names the label, the reason and the result).
type WakeFacts struct {
	ID         ids.ID
	Kind       wake.Kind
	Reason     wake.Reason
	Label      string
	ResultText string
}

// wakePayload is the member wake of AgentInvocationPayload and AgentWakeInputPayload.
type wakePayload struct {
	Kind       string `json:"kind"`
	Reason     string `json:"reason"`
	Label      string `json:"label"`
	ResultText string `json:"result_text"`
}

// payloadOf returns the member wake of w.
func (w WakeFacts) payloadOf() *wakePayload {
	return &wakePayload{Kind: string(w.Kind), Reason: string(w.Reason), Label: w.Label, ResultText: w.ResultText}
}

// invocationPayload is AgentInvocationPayload in schema order.
type invocationPayload struct {
	RunID               string                `json:"run_id"`
	ThreadID            string                `json:"thread_id"`
	ChannelID           string                `json:"channel_id"`
	SpaceID             string                `json:"space_id,omitzero"`
	TriggerKind         string                `json:"trigger_kind"`
	MessageID           string                `json:"message_id,omitzero"`
	InteractionID       string                `json:"interaction_id,omitzero"`
	WakeID              string                `json:"wake_id,omitzero"`
	Wake                *wakePayload          `json:"wake,omitempty"`
	Team                *teamPayload          `json:"team,omitempty"`
	CommandInvocationID string                `json:"command_invocation_id,omitzero"`
	CommandID           string                `json:"command_id,omitzero"`
	CommandName         string                `json:"command_name,omitzero"`
	Options             *[]OptionValuePayload `json:"options,omitempty"`
	TriggeredBy         PrincipalRefPayload   `json:"triggered_by"`
	BillingMode         string                `json:"billing_mode"`
	AgentSession        json.RawMessage       `json:"agent_session,omitempty"`
	SessionMode         string                `json:"session_mode,omitempty"`
	SettingsVersion     int64                 `json:"settings_version,omitzero"`
}

// InvocationPayload encodes the payload of agent.invocation: IDs, the trigger kind, the triggering
// person, the billing mode, the session of DecideSession and the settings version, for a message
// trigger the message, for a command run the invocation, the command and its parsed options, for
// an interaction trigger the interaction (no message_id; M2-15 design note 11 c), never content, a
// prompt, skills, form values or a project binding (04 2.2 rules 1 and 4), and no JSON null (ADR
// 0053). The session decision is a required argument, so every writer of agent.invocation decides
// it (M2-12 design note 9): an operator run carries session_mode and, where a row exists,
// agent_session; a guest run carries neither (09 3.6). Errors: a zero ID, an empty person or
// billing mode, the members of another trigger kind, a session without mode, a guest session with
// a row, or resume or bind without a row.
//
// Example:
//
//	p, err := InvocationPayload(in, lifecycle.DecideSession(true, nil)) // session_mode new
func InvocationPayload(in InvocationPayloadInput, session lifecycle.SessionDecision) ([]byte, error) {
	if in.RunID.IsZero() || in.ThreadID.IsZero() || in.ChannelID.IsZero() || in.TriggeredBy.ID == "" ||
		in.TriggeredBy.Kind == "" || in.BillingMode == "" {
		return nil, field.ErrPayload
	}
	if err := session.Check(); err != nil {
		return nil, err
	}
	p := invocationPayload{
		RunID: in.RunID.String(), ThreadID: in.ThreadID.String(), ChannelID: in.ChannelID.String(),
		TriggeredBy: in.TriggeredBy, BillingMode: in.BillingMode, SettingsVersion: in.SettingsVersion,
	}
	if err := setTrigger(&p, in); err != nil {
		return nil, err
	}
	if session.Mode != lifecycle.SessionGuest {
		p.SessionMode, p.AgentSession = string(session.Mode), session.Row
	}
	if !in.SpaceID.IsZero() {
		p.SpaceID = in.SpaceID.String()
	}
	return json.Marshal(p)
}

// setTrigger sets the trigger kind and its members of p from in: the message of a message trigger,
// the invocation, command and options of a command run, the interaction of an interaction trigger.
// Errors: the members of another trigger kind, or a kind that agent.invocation never carries.
func setTrigger(p *invocationPayload, in InvocationPayloadInput) error {
	commandSet := !in.CommandID.IsZero() || !in.CommandInvocationID.IsZero() || in.CommandName != "" || in.Options != nil
	if (in.Wake != nil && trigger.Kind(in.TriggerKind) != trigger.TriggerWake) || (in.Team != nil && trigger.Kind(in.TriggerKind) != trigger.TriggerTeam) {
		return field.ErrPayload
	}
	switch trigger.Kind(in.TriggerKind) {
	case trigger.TriggerWake:
		return setWakeTrigger(p, in, commandSet)
	case "", trigger.TriggerMessage:
		if in.MessageID.IsZero() || !in.InteractionID.IsZero() || !in.CommandID.IsZero() || !in.CommandInvocationID.IsZero() || in.CommandName != "" || in.Options != nil {
			return field.ErrPayload
		}
		p.TriggerKind, p.MessageID = string(trigger.TriggerMessage), in.MessageID.String()
	case trigger.TriggerCommand:
		if !in.MessageID.IsZero() || !in.InteractionID.IsZero() || in.CommandID.IsZero() || in.CommandInvocationID.IsZero() || in.CommandName == "" {
			return field.ErrPayload
		}
		opts := OptionPayloads(in.Options)
		p.TriggerKind, p.CommandInvocationID, p.CommandID, p.CommandName, p.Options = string(trigger.TriggerCommand),
			in.CommandInvocationID.String(), in.CommandID.String(), in.CommandName, &opts
	case trigger.TriggerInteraction:
		if !in.MessageID.IsZero() || in.InteractionID.IsZero() || commandSet {
			return field.ErrPayload
		}
		p.TriggerKind, p.InteractionID = string(trigger.TriggerInteraction), in.InteractionID.String()
	case trigger.TriggerTeam:
		return setTeamTrigger(p, in, commandSet)
	case trigger.TriggerFollowup, trigger.TriggerAutocomplete:
		// agent.invocation carries message, command and interaction runs.
		return field.ErrPayload
	default:
		return field.ErrPayload
	}
	return nil
}

// wakeInputPayload is AgentWakeInputPayload (04 15.9).
type wakeInputPayload struct {
	RunID    string       `json:"run_id"`
	ThreadID string       `json:"thread_id"`
	WakeID   string       `json:"wake_id"`
	Wake     *wakePayload `json:"wake"`
}

// WakeInputPayload encodes the payload of agent.wake_input: the run, its thread, the wake-up and
// its kind, reason, label and result text (09 5.8.3). Errors: a zero ID.
//
// Example:
//
//	p, err := WakeInputPayload(run, thread, WakeFacts{ID: wake, Kind: wake.WakeAt, Reason: wake.WakeReasonAgent})
func WakeInputPayload(runID, threadID ids.ID, w WakeFacts) ([]byte, error) {
	if runID.IsZero() || threadID.IsZero() || w.ID.IsZero() {
		return nil, field.ErrPayload
	}
	return json.Marshal(wakeInputPayload{RunID: runID.String(), ThreadID: threadID.String(), WakeID: w.ID.String(), Wake: w.payloadOf()})
}

// WakeInputWakeID reads wake_id of an AgentWakeInputPayload. Errors: a payload that is not the
// schema or names no valid ID.
func WakeInputWakeID(payload []byte) (ids.ID, error) {
	var p wakeInputPayload
	if err := json.Unmarshal(payload, &p); err != nil {
		return ids.ID{}, field.ErrPayload
	}
	id, err := ids.Parse(p.WakeID)
	if err != nil || id.IsZero() {
		return ids.ID{}, field.ErrPayload
	}
	return id, nil
}

// setWakeTrigger sets the trigger of a wake run: the wake-up and its facts, no message, command or
// interaction (09 5.8.5). Errors: the members of another trigger kind or no wake-up.
func setWakeTrigger(p *invocationPayload, in InvocationPayloadInput, commandSet bool) error {
	if !in.MessageID.IsZero() || !in.InteractionID.IsZero() || commandSet || in.Wake == nil || in.Wake.ID.IsZero() {
		return field.ErrPayload
	}
	p.TriggerKind, p.WakeID, p.Wake = string(trigger.TriggerWake), in.Wake.ID.String(), in.Wake.payloadOf()
	return nil
}

// setTeamTrigger sets the trigger of a team run: the input message and the team facts, no
// interaction, command or wake-up (09 3.9.9). Errors: the members of another trigger kind, no
// message or no team facts.
func setTeamTrigger(p *invocationPayload, in InvocationPayloadInput, commandSet bool) error {
	if in.MessageID.IsZero() || !in.InteractionID.IsZero() || commandSet || in.Team == nil {
		return field.ErrPayload
	}
	p.TriggerKind, p.MessageID, p.Team = string(trigger.TriggerTeam), in.MessageID.String(), in.Team.payloadOf()
	return nil
}

// followupPayload is AgentFollowupPayload.
type followupPayload struct {
	RunID     string `json:"run_id"`
	ThreadID  string `json:"thread_id"`
	MessageID string `json:"message_id"`
}

// FollowupPayload encodes the payload of agent.followup (run, thread and the follow-up message),
// which M2-11 appends. Errors: a zero ID.
func FollowupPayload(runID, threadID, messageID ids.ID) ([]byte, error) {
	if runID.IsZero() || threadID.IsZero() || messageID.IsZero() {
		return nil, field.ErrPayload
	}
	return json.Marshal(followupPayload{RunID: runID.String(), ThreadID: threadID.String(), MessageID: messageID.String()})
}

// interactionPayloadIDs is the part of InteractionCreatedPayload the delivery reads.
type interactionPayloadIDs struct {
	Interaction struct {
		ID    string `json:"id"`
		RunID string `json:"run_id"`
	} `json:"interaction"`
}

// InteractionDeliveryIDs reads interaction.id and interaction.run_id of an
// InteractionCreatedPayload, the interaction and the run of a delivery of interaction.created
// (M2-15 design note 11 a). Errors: a payload that is not the schema or names no valid IDs.
func InteractionDeliveryIDs(payload []byte) (interaction, run ids.ID, err error) {
	var p interactionPayloadIDs
	if err := json.Unmarshal(payload, &p); err != nil {
		return ids.ID{}, ids.ID{}, field.ErrPayload
	}
	interaction, err = ids.Parse(p.Interaction.ID)
	if err != nil || interaction.IsZero() {
		return ids.ID{}, ids.ID{}, field.ErrPayload
	}
	run, err = ids.Parse(p.Interaction.RunID)
	if err != nil || run.IsZero() {
		return ids.ID{}, ids.ID{}, field.ErrPayload
	}
	return interaction, run, nil
}

// InvocationInteractionID reads interaction_id of an AgentInvocationPayload of trigger_kind
// interaction (M2-15 design note 11 b); zero when the payload names none. Errors: a payload that
// is not JSON or an interaction_id that is not an ID.
func InvocationInteractionID(payload []byte) (ids.ID, error) {
	if len(payload) == 0 {
		return ids.ID{}, nil
	}
	var p struct {
		InteractionID string `json:"interaction_id"`
	}
	if err := json.Unmarshal(payload, &p); err != nil {
		return ids.ID{}, field.ErrPayload
	}
	if p.InteractionID == "" {
		return ids.ID{}, nil
	}
	id, err := ids.Parse(p.InteractionID)
	if err != nil {
		return ids.ID{}, field.ErrPayload
	}
	return id, nil
}

// FollowupMessageID reads message_id of an AgentFollowupPayload, the trigger of agent.followup at
// delivery (M2-08 design note 5). Errors: a payload that is not the schema or names no valid ID.
func FollowupMessageID(payload []byte) (ids.ID, error) {
	var p followupPayload
	if err := json.Unmarshal(payload, &p); err != nil {
		return ids.ID{}, field.ErrPayload
	}
	id, err := ids.Parse(p.MessageID)
	if err != nil || id.IsZero() {
		return ids.ID{}, field.ErrPayload
	}
	return id, nil
}
