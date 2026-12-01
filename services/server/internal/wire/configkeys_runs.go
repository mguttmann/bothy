// SPDX-License-Identifier: Apache-2.0

package wire

import "github.com/OWNER/bothy/services/server/internal/platform/config"

// runsConfigKeys returns the keys of the runs module from docs/spec/03-data-model.md
// "Configuration values of this chapter" (M2-05): the largest encoded run_steps.detail, to which the
// detail of the adapter_reason step is cut (D-M2-05-8); and from 09 section 21 the largest age of
// a queued run (M2-08) and the window of a run without heartbeat (M2-09); the limits of the
// components of cards from 03 and 09 section 21 (M2-15); the length of last_text_excerpt and the
// number of stored steps of a live-box patch (M2-10); the lengths of the status line and the
// summary (AUD-srv-runs-01); the byte bounds of the run context (M2-13).
func runsConfigKeys() []config.Key {
	return []config.Key{
		{Name: "run.step_detail_max_bytes", Kind: config.KindInt, Default: "16384", Min: "64", Max: "1048576", Chapter: chapter03,
			Doc: "Largest encoded run_steps.detail in bytes; a longer detail is cut."},
		// M2-10: the live box keeps the end of the agent's last text and at most this many steps
		// (03 runs and run_steps; rulings D-M2-10-6 and D-M2-10-7).
		{Name: "run.excerpt_max_chars", Kind: config.KindInt, Default: "500", Min: "1", Max: "100000", Chapter: chapter03,
			Doc: "Runes of last_text_excerpt a patch keeps; a longer text keeps its end."},
		{Name: "run.max_steps_persisted", Kind: config.KindInt, Default: "2000", Min: "1", Max: "100000", Chapter: chapter03,
			Doc: "Stored steps per run; above it older finished steps merge into one summary step."},
		// AUD-srv-runs-01: the two texts of an adapter that every run.state_changed carries. An
		// event they still overfill (a lower sync.event_payload_max_bytes, a row from before the
		// limits) goes out without them and marked truncated (04 2.2 rule 2).
		{Name: "run.status_line_max_chars", Kind: config.KindInt, Default: "500", Min: "1", Max: "2000", Chapter: chapter03,
			Doc: "Runes of status_line a patch or awaitRunInput keeps; a longer text keeps its start."},
		{Name: "run.summary_max_chars", Kind: config.KindInt, Default: "2000", Min: "1", Max: "8000", Chapter: chapter03,
			Doc: "Runes of the summary finishRun keeps; a longer text keeps its start."},
		// M2-08: a run nobody starts within this age fails with agent_unavailable (09 5.5, D-AG-16).
		{Name: "run.queued_max_age", Kind: config.KindDuration, Default: "48h", Min: "1s", Chapter: chapter09,
			Doc: "How old a run that was not started may become; then it fails with agent_unavailable."},
		// M2-13: the byte bounds of the run context (09 4.6 and 21; AG-21): per element, and the
		// sum of thread_context and channel_context without the triggering message.
		{Name: "agent.context_max_bytes", Kind: config.KindInt, Default: "262144", Min: "1", Chapter: chapter09,
			Doc: "Sum of the contents in a run context without the triggering message, in bytes; older elements are dropped first."},
		{Name: "agent.context_message_max_bytes", Kind: config.KindInt, Default: "32768", Min: "1", Chapter: chapter09,
			Doc: "Content of one run-context element in bytes; a longer content is cut at a UTF-8 boundary with truncated true."},
		// M2-09: a started run whose agent sends no heartbeat this long fails with stale (09 5.5).
		{Name: keyOrphanTimeout, Kind: config.KindDuration, Default: "15m", Min: minDeadline, Chapter: chapter09,
			Doc: "Without a heartbeat for this long while a run is active, the run fails with stale."},
		// M2-51: a running run without a start or stored patch this long gets the stall notice
		// stall_warned_at from runs.stall_check (09 5.5, 03 section 9).
		{Name: "run.stall_after", Kind: config.KindDuration, Default: defaultStallAfter, Min: minDeadline, Chapter: chapter03,
			Doc: "Without progress (a start or a stored patch) for this long, a running run gets the stall notice."},
		// M2-15: the components of cards (03 message_components, 09 11.1).
		{Name: "component.default_ttl", Kind: config.KindDuration, Default: defaultDay, Min: "1s", Chapter: chapter03,
			Doc: "Expiry of a component without its own expires_at."},
		{Name: "component.max_per_message", Kind: config.KindInt, Default: "25", Min: "1", Max: "1000", Chapter: chapter09,
			Doc: "Most components of one card message."},
		{Name: "component.custom_id_max_chars", Kind: config.KindInt, Default: "100", Min: "1", Chapter: chapter09,
			Doc: "Longest custom_id of a component in Unicode characters."},
		{Name: "component.form_max_fields", Kind: config.KindInt, Default: "10", Min: "1", Chapter: chapter09,
			Doc: "Most fields of one form component."},
		// AR-04: the wake-ups and the caps of autonomous inputs (09 5.8 and 21, stage AR).
		{Name: "run.wake_max_pending", Kind: config.KindInt, Default: "5", Min: "1", Max: "1000", Chapter: chapter09,
			Doc: "Pending wake-ups per thread; a further create is refused with wake_max_pending."},
		{Name: "run.wake_max_wait", Kind: config.KindDuration, Default: "7d", Min: "1m", Chapter: chapter09,
			Doc: "Longest time from creation to the deadline of a wake-up, for a usage_limit wake-up from its not_before."},
		{Name: "run.wake_min_delay", Kind: config.KindDuration, Default: defaultWakeMinDelay, Min: "0s", Chapter: chapter09,
			Doc: "Earliest fire and first check of every wake-up after its creation."},
		{Name: "run.usage_wake_max", Kind: config.KindInt, Default: "20", Min: "1", Max: "10000", Chapter: chapter09,
			Doc: "Usage-limit wake-ups per run, every state counted; above it refused with a note."},
		{Name: "run.wake_label_max_chars", Kind: config.KindInt, Default: "120", Min: "1", Max: "1000", Chapter: chapter09,
			Doc: "Longest label of a wake-up in Unicode characters; longer is too_long."},
		{Name: "run.autonomous_chain_max", Kind: config.KindInt, Default: "25", Min: "0", Max: "100000", Chapter: chapter09,
			Doc: "Consecutive autonomous inputs per thread and person; 0 means no chain cap."},
		{Name: "run.autonomous_idle_max", Kind: config.KindInt, Default: "3", Min: "1", Max: "1000", Chapter: chapter09,
			Doc: "Consecutive idle autonomous inputs per thread and person; at least 1, cannot be switched off."},
		// FEAT-TEAM-CHANNEL-SERVER: the team channels (09 3.9 and 21). The brake defaults are high on
		// purpose: the brake catches loops, it is no cost limit (owner answer of 2026-11-21).
		{Name: "team.turn_budget", Kind: config.KindInt, Default: "200", Min: "1", Max: "100000", Chapter: chapter09,
			Doc: "Member inputs per team channel since an owner's last message; the next one pauses the channel."},
		{Name: "team.pingpong_max", Kind: config.KindInt, Default: "40", Min: "1", Max: "100000", Chapter: chapter09,
			Doc: "Longest alternation of inputs between the same two members without an owner message; a longer one pauses the channel."},
		{Name: "team.max_members", Kind: config.KindInt, Default: "20", Min: "1", Max: "1000", Chapter: chapter09,
			Doc: "Members per team channel."},
		{Name: "team.handle_max_chars", Kind: config.KindInt, Default: "32", Min: "1", Max: "64", Chapter: chapter09,
			Doc: "Longest handle of a team member."},
	}
}

// defaultWakeMinDelay is the default of run.wake_min_delay (09 21, AR-04).
const defaultWakeMinDelay = "60s"

// defaultStallAfter is the default of run.stall_after (03 section 9).
const defaultStallAfter = "10m"

// keyOrphanTimeout is run.orphan_timeout, which the cross-check
// heartbeat_persist_below_orphan_timeout compares with agent.heartbeat_persist_interval.
const keyOrphanTimeout = "run.orphan_timeout"
