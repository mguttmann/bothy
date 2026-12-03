// SPDX-License-Identifier: Apache-2.0

package trigger

// Kind is the claim trigger_kind of an invocation token (05 section 5).
type Kind string

// The trigger kinds of 05 section 5.
const (
	// TriggerMessage: a message opened the run (agent.invocation).
	TriggerMessage Kind = "message"
	// TriggerFollowup: a follow-up message to an active run (agent.followup).
	TriggerFollowup Kind = "followup"
	// TriggerInteraction: a component was used (interaction.created).
	TriggerInteraction Kind = "interaction"
	// TriggerCommand: a command was executed (command.invoked).
	TriggerCommand Kind = "command"
	// TriggerAutocomplete: the server asks for suggestions (command.autocomplete_requested).
	TriggerAutocomplete Kind = "autocomplete"
	// TriggerWake: a fired wake-up, as a wake run (agent.invocation) or a wake input into the
	// active run of its person (agent.wake_input); the triggering object is the wake-up, claim
	// wake_id (04 15.9, 09 5.8.3, stage AR).
	TriggerWake Kind = "wake"
)

// Kinds returns the trigger kinds in the order of 05 section 5, followed by wake (stage AR)
// and team (team channels, 09 3.9.9; 00 glossary "Trigger kind").
func Kinds() []Kind {
	return []Kind{TriggerMessage, TriggerFollowup, TriggerInteraction, TriggerCommand, TriggerAutocomplete, TriggerWake, TriggerTeam}
}

// TriggerTeam is the trigger kind of a run of a team channel member and of its token: the
// triggering object is the input message in the member's work thread (09 3.9.9).
const TriggerTeam Kind = "team"
