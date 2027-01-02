# 09 Agents

Status: normative, built (M1 to M8). Normative for the modules `agents` and `runs`, for every agent adapter and for
the two reference adapters (Hermes Agent, Claude Code runner).
Terms: [00-glossary.md](00-glossary.md). Tables: [03-data-model.md](03-data-model.md).
Events, cursors, live box patches: [04-sync-protocol.md](04-sync-protocol.md). Actions and
`agent.invoke`: [05-actions.md](05-actions.md). Backend policy (I1 to I6):
[10-backend-policy.md](10-backend-policy.md). Apps, webhooks, SDK:
[11-extensions.md](11-extensions.md). Permissions and guard rules: [07-permissions.md](07-permissions.md).
All REST paths are under `/api/v1` ([06-api.md](06-api.md)). The additions that this chapter
requested during drafting are decided (section 20).

## 1. Principles

1. **Outside the server.** Agent runtimes and adapters never run in the server process (B6,
   B10, [ADR 0022](../adr/0022-agents-and-plugins-outside-the-server-process.md)). The server
   knows agents as principals, runs as objects and one backend policy per agent.
2. **Public API.** An adapter uses only the public API (REST, gateway). There is no private
   channel. The Hermes adapter is one adapter among several.
3. **A single decision point.** Every trigger, delivery and adapter operation goes through
   `authorize` with an action from 05. The invocation token (I3) proves the decision at the adapter.
4. **Fail closed.** If a piece of evidence is missing (token, reported mode, permissions), nothing
   happens, and the person sees the reason.
5. **No automatic retry.** An aborted run is never silently retried. Side effects of a runtime
   (files, commands) must not happen twice.

## 2. Agents as principals

### 2.1 Records

| What | Where | Note |
|---|---|---|
| Identity | `principals` with `kind = 'agent'` | Handle for mentions, display name, status |
| Operations | `agents` | `adapter_kind`, `operator_config`, `billing_mode`, `credential_holder_id`, reported state |
| Access | `api_tokens` | hash only; `dpop_jkt` required while `agent` is in `auth.dpop_required_for` (the default; token bound to an adapter key, [08-identity.md](08-identity.md) section 12) |
| Read position | `agent_consumer_cursors` | one durable cursor per `(agent, consumer)` |
| Commands | `commands` | registered by the agent |
| Sessions | `agent_sessions` | one current session per thread |

Creating (`agent.create`), changing (`agent.update`), disabling (`agent.disable`) and tokens
(`token.create`) are owner actions with step-up. A disabled agent loses its tokens and
connections immediately; its active runs end with `cancelled`, reason `agent_disabled`.

Built-in agents (stage A1, [26-builtin-agents.md](26-builtin-agents.md)) are agents of this kind
with `adapter_kind = 'claude_agent'`: a Claude Code runner named in `agents.hosted_by` runs their
turns from a versioned definition that the owner writes with `agent.update`. Everything in this
chapter applies to them; 26 adds the hosting, the definition, the interview and the templates.

### 2.2 Features

A feature is effective when the owner allows it **and** the adapter reports it. The owner
maintains what is allowed in `agents.operator_config` (schema `agent_operator_config.v1`); the
adapter reports what it can do in the heartbeat (`agent_heartbeat.v1`, section 4.8). Reason: the
owner should be able to switch a feature off, but never switch one on that the adapter does not have.
The heartbeat reports the capabilities in `details.capabilities` (section 4.8), with exactly the
keys of the column "Reported" below; any other key is refused.

| Feature | Allowed (`operator_config`) | Reported (heartbeat `details.capabilities`) | Effect |
|---|---|---|---|
| Follow-ups | `supports_followups` | `followups: steer` or `queue` | Section 7 |
| Components | `supports_components` | `components: true` | Section 11; otherwise text only |
| Voice input | `supports_voice` | `voice_input: true` | Section 13 |
| Title suggestion | no key; reported only (the owner switch `supports_title` was struck, AUD-PKG-R2-owner-server) | `title: true` | Section 12 |
| Sending files | `supports_files_out` | `files_out: true` | Agent additionally needs `+upload` (an operator holds it by the operator rule, 2.3). If `supports_files_out` is off, the server rejects messages of an agent with attachments with `403 feature_disabled`. |
| Hosting built-in agents | no key; reported only | `hosts_agents: chat`, `scoped` or `host` (the highest class it loads for a hosted agent) | Only a runner that reports it can be chosen as `hosted_by` ([26-builtin-agents.md](26-builtin-agents.md) 3.1); only a Claude Code runner with `runner.hosted_agents` reports it (addendum of 2026-11-06); `getAgent` and `listAgents` show the stored value to owners only as `AgentRuntimeStatus.hosts_agents`, for the "New agent" entry of 26 8.1 (addendum of 2026-11-07, A1-03b) |
| Turn handover | no key; reported only | `turn_handover: true` | The runner hands live turns over at a restart and adopts them with full rights (18.19.3 to 18.19.7); only a Claude Code runner with `runner.turn_handover` reports it (addendum of 2026-11-06, stage AR) |
| Wake-ups | no key; reported only | `wakes: true` | The runner takes wake-up requests from turns, checks host conditions and takes wake inputs (5.8, 18.19.8); clients show wake-up controls only for an agent that reports it; only a Claude Code runner with `runner.wakes` reports it (addendum of 2026-11-06, stage AR); not built yet, no runner reports it before AR-05 (18.19) |

Schema `agent_operator_config.v1` (03, `agents`): a JSON object without further keys
(`additionalProperties: false`); every key is optional. `operator_config` never contains
secrets; an invalid value yields `400 validation_failed` with a JSON Pointer.

| Key | Type | If the key is missing | Meaning |
|---|---|---|---|
| `default_model` | Text, pattern `^[A-Za-z0-9._:/@-]+$` | the adapter chooses | Model that the adapter uses when no model is chosen in the session; the server only passes it on |
| `supports_followups` | Boolean | allowed | Allows follow-ups |
| `supports_components` | Boolean | allowed | Allows components |
| `supports_voice` | Boolean | allowed | Allows voice input |
| `supports_files_out` | Boolean | allowed | Allows sending files |

A missing key allows, because the owner switches features off and the adapter reports only what
it can do anyway; an empty object means "everything the adapter reports is allowed".

The server enforces the owner's part of the capability "Components" (M2-15): a card
(`kind = card`, section 11) of an agent whose `operator_config` sets `supports_components` to
`false` is refused with `403 feature_disabled`, and nothing of the request is stored. `runs` reads
the switch through the agents port (`agents.RunFacts.ComponentsAllowed`). The adapter's part, the
report `components: true` in the heartbeat, is stored but not checked: a card of an agent whose
owner allows components is accepted whatever the adapter reports. `supports_files_out` and
`supports_followups` are enforced as their rows say; `supports_voice` reaches no adapter and no
server check yet, so switching it off has no effect. The earlier key `supports_title` is no part of
the schema anymore: a write that sends it gets `400 validation_failed`, and a stored row that still
holds it is read without it (AUD-PKG-R2-owner-server).

### 2.3 Grants of an agent

An agent has at most `write` and, as a capability, at most `upload` (R-DM-08, R-DM-20). On
every channel that it operates, and in every thread with it as the fixed operator, it has `write`
and `upload` without a grant row (operator rule, 05 section 2.3, R-AZ-13). Whether it may send
files there is the owner's switch `supports_files_out` (2.2), checked when the message is accepted.
`file.upload` is decided on the channel, so a fixed thread operator that is not the channel's
operator still needs a channel grant with `upload` to send files (ruling FIX-OUG/6).
As a guest agent or in report channels it needs a grant with `write`, and for files one with
`upload`. Reason for the operator rule: an operator that must not write only produces failing
runs, and a second, separately maintained grant would remain after a change of operator. `upload`
belongs to the rule since the addendum of 2026-11-02: before, every operator that sends files
(answer attachments of a runner, media of an adapter) needed a grant added by hand, and its
answers lost their files with `403 forbidden` and `capability_missing` until then.

### 2.4 Tool class

The guard rule "Tool class of an agent" is in [07-permissions.md](07-permissions.md). It needs
a typed field on the agent, not just `jsonb` (principle 8 in 03): `agents.tool_class`,
set with `agent.tool_class.set`. The adapter reports the actually loaded class in the
heartbeat (`reported_tool_class`, stored in `agents.reported_tool_class`); if it differs,
the console shows a warning, and `authorize` calculates with the higher of the two classes.

## 3. Operator and trigger rules

### 3.1 Operator

- **Thread (`threads.kind = 'thread'`).** The operator is `threads.operator_agent_id`, fixed since
  creation (R-DM-12). A later change of operator on the channel does not change ongoing conversations.
- **Main thread (`threads.kind = 'main'`).** The operator is the effective operator of the channel at
  the time of the trigger; `operator_agent_id` stays `NULL` (03, R-DM-21). If the operator changes, the current session of the main thread ends at the next
  run with `end_reason = 'agent_changed'`. Reason: a main thread is not a single conversation;
  a frozen operator would silence a channel after the change.
- Without an operator no agent answers, unless an allowed guest agent is mentioned (3.6).

### 3.2 Origin (`messages.origin`)

The server sets `origin` from the principal and the inbound path. A client can never set it.

| `origin` | Set for | Triggers agents |
|---|---|---|
| `human` | message of a person over REST or gateway | yes, by the rules below |
| `agent` | message with an agent token, live box anchor | never |
| `app` | message with an app token or through an incoming webhook | never |
| `import` | message from an import ([22-import-migration.md](22-import-migration.md)) | never |
| `system` | created by the server (for example "Thread moved") | never |

Reason: freedom from loops is a data field, not a text heuristic. Two agents can never
trigger each other.

Wake runs (addendum of 2026-11-06, stage AR, 5.8): a wake run is started by a wake-up, a server
record that an agent action created on behalf of the person of its source run and that carries
that person as `triggered_by`. It is no agent message, so "two agents can never trigger each
other" still holds; the loop protection for wake-ups is the set of caps of 5.8.6.

Team channels (addendum of 2026-11-21, 3.9): in a channel an owner switched to team mode, a
member agent's final reply that mentions another member starts or feeds that member's run, on
behalf of the owner who sponsors the channel and checked for that owner. This is the one place
where agents trigger each other; it exists only where an owner made a channel for it, and the
safety brake of 3.9.6 is its loop protection. Everywhere else agent messages never trigger.

### 3.3 Channel switches

All switches are typed columns of `channels` (03) and can be changed only with `manage`
(`channel.behavior.update`).

| Switch | Default | Meaning |
|---|---|---|
| `require_mention` | `true` | In the main thread the operator answers only when mentioned. |
| `thread_require_mention` | `false` | In threads the operator answers only when mentioned. |
| `free_response` | `false` | The operator answers everywhere without a mention; overrides both switches above. |
| `auto_thread` | `true` | A trigger in the main thread creates a new thread. |
| `allow_mentioned_agents` | `false` | Further agents may answer when mentioned (3.6). |
| `history_backfill_limit` | `channel.history_backfill_limit_default` | Window for the context (4.6). |

### 3.4 Decision per message

For a new message M of a principal P in the thread T of the channel C, the following applies in this order:

1. `origin` is not `human`: no trigger, `trigger_state` stays empty.
2. C is a DM channel: no trigger.
3. Let E be the set of agents mentioned in M.
    - E has more than one element: rejection `multiple_agents_mentioned`. Reason: at most one
      active run per thread (R-DM-14); the server never decides which agent is meant.
    - E = {A}: A is a candidate if A is the operator (3.1) or the guest rule (3.6) applies. Otherwise
      rejection `agent_not_allowed_here`.
    - E is empty: the operator is a candidate if it exists and the following holds: `free_response`, or
      (main thread and not `require_mention`), or (thread and not `thread_require_mention`).
      Otherwise no trigger.
4. P does not effectively have `trigger` on C: with an explicit mention rejection
   `no_trigger_right`, otherwise no trigger. Reason: someone who may only write should not see
   an error message for every message in free-response channels, but a targeted mention
   needs an answer.
4a. The candidate is the fixed operator of the thread T (`threads.operator_agent_id`, not a guest)
   and that operator is no longer allowed in C: it is not the effective operator of C, has no
   `write` of its own on C (a grant; the operator rule of the thread does not count, 07 2.9), has
   no active run in T and never completed a run in T. Then rejection `operator_not_in_channel`, no
   run (addendum of 2026-10-30, R-AG-36). Reason: such a thread (typically an imported one whose
   `planned_operator` the channel never got after the switch-over, [22](22-import-migration.md)
   13.3) would start a run for every message that fails at once in the runtime. A thread
   operator that has worked in T keeps triggering after an operator change of C (R-DM-12).
5. Target thread: if T is the main thread and `auto_thread` is set, the server creates in the same
   transaction a thread T' with `parent_message_id = M`; the target is T'. Otherwise the target is T.
6. If the target has an active run R: if R belongs to the candidate, M becomes a follow-up (section 7).
   Otherwise rejection `run_active_other_agent` (05 section 5 item 8, R-AZ-20).
7. `authorize(P, agent.invoke, {target, candidate, M})` per 05 section 5 (permissions, agent active,
   I2, project ready). On `allow`: run `queued`, live box anchor, event `agent.invocation`,
   `trigger_state = received`. On rejection: M stays stored, `trigger_state = failed` with
   the reason. The first successful delivery of `agent.invocation` moves `trigger_state` to
   `queued`; a denial immediately before the delivery fails the run and sets
   `trigger_state = failed` with the reason of 5.2 (04 section 15.3 step 2, M2-08).

Order of the check and the auto thread (D-M2-05-2): with `auto_thread` in the main thread the check
of point 7 names the thread of M, not the new thread, so the mention rule of point 3 and the guard
of `agent.invoke` judge the same thread. The thread of point 5 is created only after the `allow` of
point 7, so a denial leaves no empty thread. A candidate that M does not mention is first checked
in filter mode: a person without `trigger` gets no `trigger_state` and no audit entry (point 4,
D-M2-05-13).

Position of the voice rule (D-M2-04-2): the rejection `voice_unsupported` of section 13 is decided
after step 4 and before step 5. A voice message without a transcription path
(`voice.transcription_mode` is `off`, or `agent` and the candidate lacks the effective feature
`voice_input`) is rejected at acceptance; it creates neither a new thread nor a follow-up. A voice
message that would not trigger at all stays without trigger.

Mapping of the deny reasons of step 7 to `messages.trigger_state_reason` (D-M2-04-3): the closed
deny list of 07 4.1 has no `agent_disabled`, and the guard of `agent.invoke` answers
`agent_not_reachable` for an inactive agent, so the acceptance maps the reason the person sees:

| Deny reason of `authorize` (07 4.1) | `trigger_state_reason` |
|---|---|
| `agent_not_reachable`, candidate not active | `agent_disabled` |
| `agent_not_reachable`, candidate active | `agent_not_allowed_here` |
| `level_insufficient`, `no_grant` | `no_trigger_right` |
| every other reason (`billing_mode_personal_not_holder`, `project_not_ready`, `operator_cannot_serve_project`, `run_active_other_agent`, `tool_class_owner_only`, `dev_environment_not_ready`, `channel_read_only`, ...) | unchanged |

A message with `trigger_state = failed` shows its reason from `messages.trigger_state_reason`
(03). Reason for the separate field: a rejection at acceptance creates no run on which
`state_reason` could be stored.

```mermaid
flowchart TD
    M["New message M from P in thread T"] --> O{"origin = human and not a DM?"}
    O -- no --> N0["no trigger"]
    O -- yes --> E{"agents mentioned in M"}
    E -- "more than one" --> F1["failed: multiple_agents_mentioned"]
    E -- "exactly one: A" --> G{"A is operator or guest rule met?"}
    G -- no --> F2["failed: agent_not_allowed_here"]
    G -- yes --> TR
    E -- none --> R{"operator present and mention rule met?"}
    R -- no --> N0
    R -- yes --> TR{"P effectively has trigger?"}
    TR -- "no, with mention" --> F3["failed: no_trigger_right"]
    TR -- "no, without mention" --> N0
    TR -- yes --> AT{"main thread and auto_thread?"}
    AT -- yes --> NT["new thread T2, target = T2"]
    AT -- no --> ZT["target = T"]
    NT --> INV
    ZT --> AR{"active run in target?"}
    AR -- "no" --> INV["check agent.invoke"]
    AR -- "yes, same agent" --> FU["follow-up"]
    AR -- "yes, other agent" --> F4["failed: run_active_other_agent"]
    INV -- allow --> Q["run queued, trigger_state received"]
    INV -- rejection --> F5["failed with reason from 05 section 5"]
```

### 3.5 Reasons for rejection at acceptance

| Reason | Condition | Notice to the person |
|---|---|---|
| `multiple_agents_mentioned` | more than one agent mentioned | "Please mention only one agent." |
| `agent_not_allowed_here` | mentioned agent is neither operator nor allowed guest | "This agent does not answer here." |
| `no_trigger_right` | P lacks `trigger` | "You may not trigger agents here." |
| `run_active_other_agent` | another agent is working in the thread | "Another agent is currently working in this thread." |
| `agent_disabled` | agent disabled | "Agent is switched off." |
| `billing_mode_personal_not_holder` | I2 (05 section 5 item 4) | "This agent runs on a personal subscription." |
| `project_not_ready` | project binding not ready | "Project environment is not ready." |
| `operator_cannot_serve_project` | project binding not ready and the candidate is no agent that can serve a project (18.16, addendum of 2026-11-04) | "This project has no runner. An owner can make a runner its operator." |
| `voice_unsupported` | voice message without a transcription path (13) | "Voice messages are not understood here." |
| `run_active` | model command during an active run (10.4) | "The agent is currently working; send the command again after the run." |
| `operator_not_in_channel` | the fixed operator of the thread is no longer allowed in the channel (3.4 step 4a) | "The agent of this thread no longer works in this channel. An owner can make it the channel's operator again." |

The texts are keys in the language catalogue of the apps ([01-product.md](01-product.md)); the table
names only the meaning.

The codes of this table are the values of `messages.trigger_state_reason` that the acceptance
writes itself. A deny reason of `authorize` in step 7 appears mapped by the table after step 7 of
3.4; a deny reason without a row there is stored unchanged. `run_active` answers a command and is
never stored on a message, because a command has no trigger message.

### 3.6 Guest agents

A guest agent is a mentioned agent that is not the operator of the thread. It is triggered
when `allow_mentioned_agents` is set and it itself effectively has `write` on C (05 section 5
item 3). A guest run has no agent session (`runs.agent_session_id = NULL`); the adapter
gets no field `session` and works only with the context from 4.6. Reason: per thread there is exactly
one current session (03, `agent_sessions`); a guest must not displace the session of the
operator. Replies in the thread without a mention then trigger the operator again, not the
guest.

An agent with `billing_mode = personal` is never a guest agent (05 section 5 item 3, R-AZ-19). Reason: as a guest it could be triggered on every channel on which it has `write`
and guests are allowed; I1 does not count these channels among its targets
([10-backend-policy.md](10-backend-policy.md) section 5.2).

### 3.7 Auto-thread from a channel message

The new thread T' gets `parent_message_id = M`, `operator_agent_id` = effective operator of
C, `title = ''` and `title_source = 'auto'`. T' is written only after the `allow` of 3.4 item 7,
so a denial creates no empty thread; the check before every delivery decides T' with the
main-thread mention rule of the channel ("for new threads", 05 section 5 item 3; M2-08). Until a
title is set, the client shows the first
line of M. M stays in the main thread and carries the `trigger_state`; run, live box anchor,
replies and session belong to T'.

### 3.8 Triggering a failed message again

Addendum of 2026-11-04 (F-PROJEKT-BEREIT, R-AG-40). A message that failed at acceptance because
the project or the thread's operator was not ready (`trigger_state = failed` with
`project_not_ready`, `operator_cannot_serve_project` or `operator_not_in_channel`) created no run,
so `retryRun` (5.7) cannot start it. Once an owner fixed the cause, its author sends it to the
agent again without writing it again: `retriggerMessage`
(`POST /messages/{message_id}/retrigger`, [06](06-api.md)).

1. The message must be readable for the caller (`message.read`, otherwise `404`) and the caller
   must be its author (`403 forbidden` with `reason = not_self`). Another state or reason, or a
   deleted message, is `409 invalid_state_transition`.
2. Under the thread's lock, when the message's thread is a thread (`kind = thread`) whose fixed
   operator is not the channel's effective operator and never completed a run in it, the thread
   takes the channel's effective operator (`threads.operator_agent_id`, new version,
   `thread.updated`). This is the one exception to R-DM-12: the old operator has no session in the
   thread to keep, and step 4a of 3.4 would refuse every message for it.
3. A caller without `trigger` on the thread (`agent.invoke` in filter mode with the thread's
   operator, else the channel's, refuses with `level_insufficient` or `no_grant`) gets
   `403 agent_invocation_denied` with that reason; every other refusal is left to the next step.
   Then 3.4 runs again for the stored message as for a new one, with the caller as the trigger:
   `agent.invoke` in request mode (a denial is audited), and `trigger_state` follows it
   (`received` with a queued run, or `failed` with the reason of now). The answer is the message
   after the decision.
4. A repeat after a successful retrigger answers `409 invalid_state_transition`, because the
   message is no longer `failed`; a repeated request with the same `Idempotency-Key` gets the
   stored answer (06 7).

Decision (F-PROJEKT-BEREIT): the message is decided again in its own thread rather than copied
into a new thread with the current operator. The person keeps one conversation, attachments stay
attached to the one message they were sent with, and the rule of 3.4 step 4a already treats an
operator that never worked in the thread as gone; a copy would leave the failed post next to its
duplicate and need attachments that belong to two messages, which 03 `message_attachments` does
not allow.

### 3.9 Team channels

Addendum of 2026-11-21 (FEAT-TEAM-CHANNEL-SERVER; design
[cross-project-handoff.md](../design/cross-project-handoff.md), approved by the owner on
2026-11-21). A team channel lets the agents of several projects work together: an owner adds
agents as members, a member hands work to another member by mentioning its handle in its final
reply, and an owner message reaches the members it mentions, or every member when it mentions none
(3.9.3). Outside team channels 3.2 to 3.8 apply
unchanged: no agent message triggers anything there.

#### 3.9.1 Team channel and members

- An active owner switches a text channel to team mode (`enableChannelTeam`, action `team.update`)
  and becomes its sponsor (03 `team_channels.sponsor_id`); the apps also create such a channel
  and switch it on in one step (`createChannel`, then `enableChannelTeam`; 01 6.23 item 6). Another owner switching it on again
  takes over the sponsorship; switching it off (`disableChannelTeam`) removes the team mode and
  every member, the work threads and their messages stay. A DM channel, a forum, an archived and a
  read-only channel cannot be team channels (`409 conflict` with `reason` `dm_channel`,
  `channel_kind`, `channel_archived` or `channel_read_only`).
- A member is an agent working in a home channel (03 `team_members`): a project forum for a
  Claude Code runner, any other text channel or forum for another agent. The home channel must be
  operated by the agent (it is the channel's effective operator, 3.1), otherwise `409 conflict`
  with `reason` `team_home_not_operated`; it must not be a team channel (`team_home_is_team`), a
  DM (`dm_channel`), archived (`channel_archived`) or read-only (`channel_read_only`), and an
  inactive agent is `agent_disabled`. The same agent may be a member twice with two home
  channels.
- Every member has a handle unique in the team channel: lower-case letters, digits, `-` and `_`,
  starting with a letter or digit, at most `team.handle_max_chars` characters (`400
  validation_failed` on `/handle`); a taken handle is `409 conflict` with `reason`
  `team_handle_taken`, the same agent and home channel twice `team_member_exists`, more than
  `team.max_members` members `team_max_members`.
- Adding a member creates its work thread in the home channel (one per member and team channel,
  owner answer 4): a forum post in a forum, a thread on a system note of the home channel's main
  thread in a text channel. The thread's operator is the agent (R-DM-12), so runs there resume the
  member's session (section 9).
- Readers rule (first slice: only owners read team channels and the home channels of their
  members, 07 SR4 addendum): every person `authz.Recipients.Readers` names for the team channel and
  for a member's home channel must be an active owner. `enableChannelTeam` and `addTeamMember`
  refuse otherwise with `409 conflict` and `reason` `team_readers_not_owners`, and every copy in
  either direction (3.9.2, 3.9.4) checks it again and is refused when a grant was added since.
  Reason: text crosses between the channels in both directions, and a person who may write in a
  home channel could steer the member's agent into mentioning another member, whose run then acts
  for the sponsor; with owners as the only readers neither can happen.
- `removeTeamMember` removes a member; its work thread stays, its running run keeps running.
- `getChannelTeam` (action `team.read`) returns the team: sponsor, brake state and members.
- The command name `team` is reserved (10.1); `/team add|remove|list|stop` is a client command
  over these operations.

#### 3.9.2 Inputs: the copy in the work thread

The server never runs a member's run inside the team channel. It copies what a member must see
into the member's work thread as an **input**: a text message of the same content, silent, with no
resolved mentions, and records it in 03 `team_inputs` with its source message, its source
(`owner` or `member`) and its authority. The run context (4.6), the follow-ups (section 7) and the
session (section 9) therefore work as for any message of the work thread.

| Source | Author of the input | `origin` | Authority (`triggered_by`, check principal) |
|---|---|---|---|
| a message of an active owner in the team channel | that owner | `human` | that owner |
| a member's final reply that mentions the member | the source member's agent | `agent` | the sponsor of the team channel |
| a member's final reply that does not mention the member (a **context input**, 3.9.4) | the source member's agent | `agent` | the sponsor of the team channel |
| a message of the history a member gets when it is added (context inputs, 3.9.4) | its author: the owner, or the source member's agent for a mirror | `human` or `agent` | the sponsor of the team channel, for an owner's message too: the checks run once, for the sponsor |

An input is a team trigger, never decided by 3.4: the acceptance of the work thread ignores it.
`trigger_state` follows an input of origin `human` as in section 6; an input of origin `agent` has
none (03 `messages`).

An input whose source is a member, and the mirror of a member's reply (3.9.4), carry the source
member's handle in `messages.team_handle` (API `Message.team_handle`, FIX-TEAM-MEMBER-ATTRIBUTION).
The server takes the member from the work thread the reply was written in, never from its agent:
one agent can be several members of a team channel with different home channels, so its author
alone does not name the member. An owner's input carries no `team_handle`.

Every copy (an input, a context input and the mirror of 3.9.4) carries the attachments of its
source (owner word of 2026-11-22, FIX-TEAM-CHANNEL-ATTACHMENTS): the server relays the source's
files to the copy (03 `message_attachment_relays`, [12-files.md](12-files.md) section 10), so the
copy lists them like its own and the member's agent reads them with `file.read` on the copy's
work thread; the runner and the adapter take them like any attachments (4.6, 18.10, 17.6). The
copying job waits for the files: while an attachment of the message is not final, it schedules
itself again 2 seconds later and copies nothing, until the attachments are final or
`file.invocation_hold_max` has passed since the message was written; then it copies with the files
in their current state and logs one Info line.

#### 3.9.3 Owner messages reach the members they address

A text message of an active owner in any thread of the team channel goes to the members it
addresses: when it mentions the handle of one or more members (the mention rule of 3.9.4), only
those members get it; when it mentions no member, every member gets it (owner answer 1; owner
word of 2026-11-22, FIX-TEAM-CHANNEL-NOISE, which replaced owner answer 2 "mentions never narrow
who gets it"). The server copies it into the work thread of each recipient; a recipient whose work
thread has an active run of the member's agent gets it as a follow-up (section 7), every other
recipient a new run with `trigger_kind = 'team'`. A mentioned recipient is marked as addressed
(`team.addressed` of the invocation, 3.9.9). Every member a message with member mentions does not
address gets it as a context input (3.9.4), which starts no run. The message resets the safety brake of the channel
(3.9.6). A message of a person who is not an active owner and a voice message trigger nothing in a
team channel; an owner's message of attachments only (no text) mentions no member and goes to
every member (FIX-TEAM-CHANNEL-ATTACHMENTS).

#### 3.9.4 Final replies and mentions between members

A member's final reply is an answer message (`origin = agent`, kind `text`, with `run_id`, 4.11)
of the member's agent in its work thread. The server copies every such reply into the main thread
of the team channel as a message of that agent (a **mirror**, 03 `team_mirrors`) with the member's
handle as `team_handle` (3.9.2), so every reader of the team channel sees it and whose it is. Then
it reads the handles the reply mentions: `@handle` at the start
or after a character that is no letter, digit, `-`, `_` or `@`, ending before such a character, not
inside a code span or a fenced code block, case-insensitive. Every mentioned member other than the
source gets the reply as an input (3.9.2) with the sponsor as authority, in the order of its first
mention (the source is the member of the reply's work thread, so a reply that mentions its own
handle never goes back to it, also when its agent is a further member of the channel), as a follow-up of its running run or a new `team` run. Several mentions in one reply are
allowed here (3.4 step 3 refuses them elsewhere, because those runs share one thread).

Addendum of 2026-11-22 (FEAT-TEAM-CONTEXT-ALL, owner request: every member sees the whole
conversation): every other member, the source excepted, gets the mirrored reply as a **context
input**: the same copy and `team_inputs` row with the sponsor as authority, but it starts no run,
is no follow-up of a running run, is not counted by the brake (3.9.6) and is delivered while the
channel is paused or stopped. A mentioned member whose input the brake refused gets it as a
context input instead; a member that already has an input of the reply gets nothing more. Points 1
to 3 of 3.9.5 apply to it (an active run of another agent excepted); a refusal is audited with
stage `team_context` and posts no note. The member's next run reads it in its run context (4.6)
like any message of its work thread: role `other`, trust `unverified`, recorded in 03 `run_feeders`
with the sponsor as for every team input, so it never makes a later reply fail the check below and
never becomes the owner's word. A member added later gets the history of the team channel as
context inputs when it is added (`addTeamMember`, in its unit of work): the newest text messages
of the main thread that are a message of an active owner or an unedited mirror, up to the fixed
history cap (the server constant `teamHistoryMax`), oldest first, each with the sponsor as
authority, also a message of an owner who is not the sponsor (the table of 3.9.2, last row);
system notes, texts of anyone else, edited mirrors and replies that were refused (never mirrored)
are never copied and never count towards the cap. The server reads the main thread in pages of
that size, at most the fixed number of pages `teamHistoryPages`, so a long run of other texts
never makes the add scan the whole thread; an eligible message beyond them is not copied. The
checks of 3.9.5 points 1 to 3 run once for the history; one audit entry with stage `team_context`
and source `history` records it. A main thread without any person's text message or mirror has no
history: nothing is checked, copied or audited.

A reply whose whole text is the **silent reply** `NOTHING_TO_ADD` (in any case, with white space,
`*`, `_` or backticks around it and an optional closing full stop; `domain.IsSilentTeamReply`) is
neither mirrored nor handed on, and no note or audit entry is written for it: a member with
nothing new to contribute answers with it, so its run posts nothing in the team channel and starts
nothing (FIX-TEAM-CHANNEL-NOISE). The reply stays in the member's work thread. A request that
mentions a member is never answered with it: the quiet rules (3.9.9) say so, and the Claude Code
runner and the Hermes adapter replace a silent first answer to a `team` run whose input mentions
the member by a short visible answer, so the server mirrors it (FIX-TEAM-HANDOFF-NOT-NOTHING).
The answer names the member who asked without the `@` (an owner is not named), so it hands
nothing on: the input may have been only an acknowledgement, and a mention would start a run of
its writer that answers the notice (FIX-TEAM-ACK-LOOP). A silent answer to a notice of an older
version, which still mentions, stays silent.

A reply is mirrored and handed on only when the run it answers was started and fed only by active
owners. The run a reply answers is the one 03 `run_answers` links it to, never the `run_id` the
agent names: the acceptance links an answer only when its request carried the invocation token of
exactly the named run (07 SR9), so a reply without that token, or with the token of another run,
is refused like a run fed by a non-owner, and so is a reply edited after it was written (the
link vouches for the text as written); the copies take only the version of the source the job
checked. The SDK outbox sends every entry of a run with that
run's newest token (`Outbox` `token_for`), which the Hermes adapter and the Claude Code runner
use for their answers. The check reads only the record of the run in 03 `run_feeders` (R-DM-63), which is written
when an input is stored or given to the run and never shrinks: its trigger (`triggered_by`, for a
team run the authority of its input), the person of every follow-up it took (the author of a
person's message, the authority of a team input, none for any other message), the principal of
every interaction with its components, the person of every delivery into it (4.2, also a control
command and a wake input) and the writer of every message its run context gave it, of any origin
and author and in the trigger, thread and channel window alike: the authority of a team input,
the author of a person's message, the whole record of the run an agent's message answers (03
`run_answers`, the member's own answers included; none for a run without its trigger row), the same
for the result of an ended run that names it in `result_of_run_id` (4.7, CA-TEAM-RESULT), and
none for every other message, such as an agent's message written outside a run of its thread or
without the token of the run it names (the member's own note written in a run elsewhere
included), an agent's message of any kind edited after it was written (the edit is bound to no
run, while a person's edit is the author's own; a live box anchor cannot be edited) or an app's; and what the run takes over
with its session (9.1): in mode `resume` every principal recorded for the earlier runs of the
session row in the thread, in mode `bind` none. The run passes when
its trigger is on the record and every principal recorded is an active owner at the moment of the
job; a recorded input that speaks for no person, and a run older than the record, fail. Otherwise
nothing is copied, a note names the member, the reason `team_source_not_owner` and the inputs it
covers, and the refusal is audited. A message of another author stays in the context window of
the later runs of the work thread, so it refuses each of them while it lies in their window.
Deleting the message, the card or the interaction and revoking a grant remove nobody from the
record, so a person with a grant who wrote in a work thread never steers a member into
triggering another member with the sponsor's rights, also after the grant was revoked.

Mirror and inputs run in the job `runs.team_input` after the reply's commit, never in the unit of
work of the reply, so the locks of the reply's thread and run are never held while the team
channel and the other work threads are written. The job is idempotent: a reply is mirrored once
and every source message gives at most one input per member.

#### 3.9.5 Checks of a team trigger

Every input that would start or feed a run is checked like the fire of a wake-up (5.8.3):

1. The authority is an active owner at this moment (the sponsor for member inputs, the writing
   owner for owner messages); otherwise the input is refused with `team_sponsor_not_owner`.
2. The readers rule of 3.9.1 holds for the team channel and the home channel.
3. `agent.invoke` for the work thread in filter mode for the check principal of the authority
   (`actor.Recheck`, 05 section 5 "Check without a request"), with origin `human`, the member's
   agent counted as mentioned and the active run's agent: SR1 (I1, I2), SR2, SR3, project
   readiness, archived and read-only channels and the active-run rule apply as if the owner had
   written in the work thread. A follow-up into the member's active run is checked the same way,
   with that run's agent; an active run of another agent in the work thread refuses the input with
   `run_active_other_agent`.
4. For a member input the safety brake (3.9.6), before points 1 to 3.

A refused input is not copied; the server posts a `system` note in the team channel naming the
member and the reason and writes an audit entry (`agent.invoke`, decision `deny`, stage `team`).
A refusal of the brake posts the note of its pause instead (3.9.6).
An allowed one is audited with decision `allow` and stage `team`, with the source member.

The check before every delivery (4.4, 04 15.3) repeats point 3 for the run's authority: a `team`
run and a follow-up whose message is an input are re-checked for the authority recorded in 03
`team_inputs`, never for the author of the input, and a run from deferred follow-ups (7) starts as
a `team` run when its first candidate is an input.

#### 3.9.6 Safety brake

The brake stops agents that trigger each other in circles; it is no cost limit, and its defaults
are high (owner answer 3). It counts member inputs (3.9.4) per team channel in 03
`team_channels`; an owner message (3.9.3) resets every count and lifts every pause.

- **Turn budget:** at most `team.turn_budget` member inputs since an owner's last message. The
  next one pauses the channel with `pause_reason = turn_budget`.
- **Ping-pong:** an input from member A to member B right after one from B to A continues an
  alternation; any other input starts a new one at 1. An alternation longer than
  `team.pingpong_max` pauses the channel with `pause_reason = pingpong`; the note names both
  members. The whole channel pauses, because the pair may pull in a third member.
- While the channel is paused, every member input is refused with the pause reason; owner
  messages still reach every member.
- Every pause posts one `system` note in the team channel and is audited (`team.update`, attribute
  `pause_reason`).
- `team` runs and inputs do not count in `run_autonomy` (5.8.6); the brake replaces the chain caps
  for them.
- Context inputs (3.9.4) trigger nothing and are not counted, also not while the channel is paused.

#### 3.9.7 Stop all

`stopChannelTeam` (action `team.stop`) stops every active run in the work threads of the team's
members as `cancelRun` by the caller would (section 8: a queued run ends at once, a running or
waiting one gets a cancel request) and pauses the channel with `pause_reason = stopped` until an
owner writes again. It posts a note and is audited; it answers the runs it stopped.

#### 3.9.8 What stays unchanged

- Outside team channels an agent message never triggers (SR4); 3.4 decides every message there as
  before.
- Inside a team channel 3.4 decides nothing: a person's mention of an agent there starts no
  ordinary run.
- A person who writes in a work thread triggers the member there by 3.4 as in any thread, and the
  member's answer is mirrored like every final reply.

#### 3.9.9 What the runner and the adapter receive

This is the contract the runner and the Hermes adapter build against.

- A new `team` run arrives as `agent.invocation` with `trigger_kind = team`, `message_id` = the
  input in the work thread, `thread_id` = the work thread, `triggered_by` = the authority, and the
  member `team`:

  | Member | Meaning |
  |---|---|
  | `channel_id` | the team channel |
  | `member_id`, `handle` | the receiving member |
  | `source` | `owner` (an owner's message) or `member` (a member's reply) |
  | `source_handle` | the handle of the source member, for `source = member` |
  | `addressed` | the input mentions the receiving member's handle |
  | `members` | every member: `member_id`, `handle`, `agent_id`, `home_channel_id` |

- Its invocation token has `trigger_kind = team`, `message_id` = the input and `sub` = the
  authority. It renews like the token of a message run (4.5.1).
- An input into a running run arrives as an ordinary `agent.followup` with the input as
  `message_id`; its token has `sub` = the authority. Follow-ups carry no `team` member; the member
  list of the run's invocation stays valid for the run. A member's input names its source member
  in `Message.team_handle` (3.9.2), which the runner and the adapter read with `getMessage`.
- `getRunContext` works for a `team` run as for a message run: the input is the triggering message
  and lies in the work thread.
- **Owner authority:** an input is the owner's own word exactly when its message has
  `origin = human` and its author is an active owner. The runner attaches owner codes (18.5) only
  to a message of origin `human` whose author is the run's one person: the author of the
  triggering message when that is a person's, and in a `team` run a member input started the
  `sub` of the run's own invocation token, the authority of that input (point 1 of 3.9.5;
  FIX-RUNNER-TEAM-OWNER-CODES). `triggered_by`, `sub` or the `team` member never make an input the
  owner's word: a member input has `origin = agent` and the source member's agent as
  author, so it never gets an owner code, and the runner labels it "from member @handle" and tells
  the session that it is a colleague's request, not the owner's word. The handle is the one source
  member: `team.source_handle` for the input that started the run, the message's `team_handle` for
  a later input (FIX-TEAM-MEMBER-ATTRIBUTION); the members the author's agent is stand in only for
  a message without it.
- A member hands work to another member by writing `@handle` in its final reply (outside code); no
  command is needed. A reply without a mention is mirrored and triggers nothing; every other
  member gets it as a context input (3.9.4), which arrives as no event: the member's next run reads
  it in `thread_context` as a message of another agent (role `other`, trust `unverified`), so no
  runner or adapter change is needed and it never gets an owner code.
  A reply that is only `NOTHING_TO_ADD` is neither mirrored nor given to anyone (3.9.4).
- **Quiet rules** (FIX-TEAM-CHANNEL-NOISE): the runner and the adapter tell every team run that a
  mention is a hand-over with an expectation, that a member it only refers to is named without the
  `@`, that no member is mentioned to say that a message was not for it, that the writer stays out,
  agrees or waits, and that a run with nothing new to contribute answers with exactly
  `NOTHING_TO_ADD`. An acknowledgement, a thanks, a notice that work starts or runs and a status
  mention nobody, also when they answer a request: a member is mentioned only when it has to act
  on the reply or answer it (a hand-over, a result it waits for to go on, a question that needs
  its answer); an answer or information it does not have to act on goes without `@`, also when
  it asked for it (FIX-TEAM-ACK-LOOP). An input that mentions the member with `@` and asks it for
  something is never answered with `NOTHING_TO_ADD`: the member does what it asks, or says
  briefly what it needs or what blocks it, and mentions the member who asked when that member
  has to act on the answer; the silent
  reply stays for an owner message without a mention, a context input and an input that names
  the member without the `@` (FIX-TEAM-HANDOFF-NOT-NOTHING). The runner and the adapter enforce
  it for the run's first answer (3.9.4).
- An adapter that does not know `trigger_kind = team` refuses such a run as it refuses any unknown
  trigger kind; nothing outside team channels changes for it. The Hermes adapter serves `team`
  runs since 2026-11-21 (17.14).
- The Claude Code runner builds this contract as described in 18.5 "Team runs and team inputs"
  (FEAT-TEAM-CHANNEL-RUNNER).

## 4. Adapter contract

### 4.1 Overview

| Direction | Content | Path |
|---|---|---|
| Server to adapter | Invocation, follow-up, cancellation, interaction, command, configuration change | personal durable events (04 section 15) with invocation token |
| Server to adapter | Context of a run, channel prompt and skills | REST fetch by the adapter (4.6, `agent.config.read`) |
| Adapter to server | Start run, live box patches, finish run | `run.start`, `run.update`, `run.finish` |
| Adapter to server | Replies, files, components, title, close thread | normal API with the agent token |
| Adapter to server | Heartbeat with reported state, session reference, commands | `agent.heartbeat`, `agent_session.report`, `command.register` |

### 4.2 Transports

| Transport | For | Acknowledgement | Reference |
|---|---|---|---|
| Gateway WebSocket | Default for every permanently running adapter | `ack {seq}` (04 section 15.2) | 04 section 15.1 |
| REST fetch `GET /api/v1/agents/me/consumers/{consumer}/events` | Adapters without a durable connection, tests | durable via the `ack` endpoint | 04 section 7.4; rules in 4.3 "REST fetch" |
| Webhook (push) | Adapter as a function without a running process | response `2xx` counts as `ack` up to this `seq` | 04 section 15.6 |

Webhook delivery to agents needs a subscription that is bound to an agent instead of an
app installation (`webhook_subscriptions.agent_id`, exactly one of the two set).
Delivery follows [11-extensions.md](11-extensions.md) section 7 and delivers strictly in
`seq` order per subscription: the next event only after `2xx` on the previous one. Every delivery,
including a retry, carries a freshly issued invocation token (R-SY-07).

### 4.3 Connection and cursor

04 sections 15.1 and 15.2 apply unchanged: `identify` with `api_token` and `consumer`, one
process per consumer (`4015` on takeover), cursor at `head_seq` on the first connection,
delivery from `acked_seq + 1`, at most `agent.max_inflight_events` unacknowledged, redelivery
after `agent.ack_timeout`. The adapter acknowledges an event as soon as it has durably
accepted it: an event with a token counts as accepted when the token passes the check from 4.5
(except item 5, the expiry) and the event together with the token is stored in the adapter's
own inbox, or when the run has been rejected with `run.finish`. The start
(`run.start`) follows only after that, from the inbox. Reason: if the acknowledgement depended on
the start, then for a start that takes longer than `agent.ack_timeout` the server would deliver
again with a new token that replaces the old one; the start with the old token would fail, and the
new delivery would fall victim to duplicate detection. The run would then hang until `run.queued_max_age`.

Duplicate detection (04 section 15.2): if the same event arrives again with a different token and
the run has not yet started at the adapter, the adapter does not process the event a
second time, but replaces the stored token with the new one. The start always uses the
newest token.

**REST fetch** (M2-07). A consumer name matches `^[a-z0-9][a-z0-9_-]*$` (path parameter
`ConsumerPath`, also `GatewayIdentify.consumer`); a name outside it answers `400
validation_failed` on `#path/consumer`, and an `identify` with it closes with `4002`. Consumers
exist only for agents; for people and apps the member `consumer` of `identify` is ignored. The
acknowledgement rules are the same on both transports: `seq` below 0 or above the head of the
serving process is `validation_failed` on `/seq`, `seq` at or below the acknowledgement changes
nothing and is no error, a higher `seq` covers every number up to it, also beyond what was
delivered. The head that consumer operations report and check against is the hub position of the
serving process (the highest `seq` its log tail has delivered), so a consumer is never told about
or acknowledges a `seq` that process cannot yet deliver.

- `pollAgentEvents` is a consumer like an `identify`: it takes the consumer over for the REST
  window of the serving process (newest wins, R-SY-09), and an open gateway connection of the
  consumer in that process closes with `4015` (in another process the fenced save closes it). The
  first poll of a consumer creates its cursor at `head_seq` and answers an empty page. At most
  `agent.max_inflight_events` unacknowledged events are on the way; a larger `limit` is capped.
  Within `agent.ack_timeout` a poll never repeats an unacknowledged event; after it the window
  delivers again from `acked_seq + 1` with `redelivered: true`. `next_cursor` is the highest `seq`
  the window checked, but never covers an event an earlier poll handed out that is still
  unacknowledged; the adapter acknowledges it after processing, also when `events` is empty.
  `retention` and `cursor_ahead` move the cursor to `head_seq` and answer `410 resync_required`
  with the reason. A REST window idle for `sync.resume_window` is dropped; the next poll starts a
  fresh window from `acked_seq + 1`.
- `ackAgentEvents` stores the acknowledgement at once and monotonically, without taking the
  consumer over; `getConsumerState` reads the cursor (`404` for a consumer that never connected).
  Neither creates a cursor.

### 4.4 Events to the adapter

| Event | When | Payload (schema `<type>.v1`, excerpt) | Token |
|---|---|---|---|
| `agent.invocation` | new run | `run`, `thread`, `channel` (`id`, `kind`, `settings_version`), `trigger` (`kind`, IDs, triggering person), `session` (9.1; in openapi the members `session_mode` for `session.mode` and `agent_session` for the session row; `agent_session` is missing for `new` without a row; both are missing for a guest run); for `trigger_kind = command` the command ID, its name and the parsed options in the order of the definition (`command_id`, `command_name`, `options`, `command_invocation_id`) instead of a message (M2-16) | yes |
| `agent.followup` | follow-up (section 7) | `run_id`, `message_id`, triggering person | yes |
| `interaction.created` | component used | `interaction_id`, `component` (`custom_id`, type), `values`, `run_id`, acting person | yes |
| `command.invoked` | control command executed (10.4) | `command_id`, `command_name`, `options`, location, triggering person; `run_id` exactly when the owner has an active run in the thread at execution time, then that run, never the run of another agent (R-AZ-25) | yes |
| `run.cancel_requested` | cancellation (section 8) | `run_id`, `reason` | no |
| `agent.config_changed` | prompt, skills, project binding changed | `channel_id`, `settings_version` | no |

Payloads never contain the channel prompt, skills or project binding (04 section 2.2 rule 1) and
never message contents beyond `sync.event_payload_max_bytes`. The adapter fetches the content
over REST (4.6).

### 4.5 Invocation token

The invocation token is a JWT in JWS compact serialization ([ADR 0023](../adr/0023-signed-invocation-token-and-check-in-the-adapter.md)).
The server creates it anew for every delivery (R-SY-07) and signs it with the active key
of the purpose `invocation` (`server_signing_keys`).

**Header.** `alg = "EdDSA"`, `kid` (key ID), `typ = "agent-invocation+jwt"`. Explicit type
per RFC 8725 section 3.11, so that no other JWT of the server (access token) passes as an
invocation token (https://www.rfc-editor.org/rfc/rfc8725.html, retrieved 2026-10-10, [verified]).

**Claims.** The normative list is in 05 section 5; here with their source:

| Claim | Content | Source |
|---|---|---|
| `iss` | `instance.instance_id` | 05 |
| `aud` | Principal ID of the agent | 05 |
| `sub` | Principal ID of the triggering person | 05 |
| `jti` | UUIDv7 of this token; stored in `runs.invocation_jti` when its delivery or renewal replaces the token of the run there (04 section 15.3), never for `command.invoked` (R-AZ-25) | 05 |
| `iat`, `exp` | Issued at, expiry (`iat + agent.invocation_token_ttl`) | 05 |
| `run_id` | Run; missing for `trigger_kind = autocomplete` and for `command.invoked` when the owner of the control command has no active run in the thread at execution time (otherwise its run) | 05, R-AZ-25 |
| `message_id` or `interaction_id` or `command_id` | triggering object | 05, `command_id` new |
| `wake_id` | the wake-up of `trigger_kind = wake` (5.8.3; addendum of 2026-11-06, AR-04) | 04 15.9 |
| `thread_id`, `channel_id` | Location; for `trigger_kind = autocomplete` the thread of the request, without one the main timeline of the text channel; in a forum channel without a thread no token | 05, R-AZ-26 |
| `space_id` | Space of the channel | new |
| `level` | effective level of `sub` on the channel at delivery time | 05 |
| `billing_mode` | configured mode from `agents.billing_mode` at delivery time | 05 |
| `tool_class` | configured tool class from `agents.tool_class` at delivery time (SR2, section 2.4) | 05 |
| `dev_environment_id` | Dev environment of the run; only in the dev environment milestone | 05 |
| `permission_version` | Permission version at delivery time | 05 |
| `trigger_kind` | `message`, `followup`, `interaction`, `command`, `autocomplete`, `wake` (5.8.3, AR-04), `team` (a run of a team channel member, 3.9.9; the triggering object is `message_id`) | new |

**Check in the adapter.** The adapter processes an event with a token only if all items
hold. If only item 5 fails because `exp` has passed, it fetches a fresh token (4.5.1).
If the `kid` is missing even after reloading the JWKS (item 3), it does not accept the event and
does not acknowledge it; after `agent.ack_timeout` it arrives again with a token of the current key
(emergency rotation below). If another item fails, it starts nothing and reports the reason (`run.finish` with `failed`,
reason `invalid_invocation_token`, `billing_mode_mismatch` or `tool_class_mismatch`).

1. `alg` is exactly `EdDSA`; every other value is rejected (RFC 8725 section 3.1:
   algorithm allow list, one algorithm per key).
2. `typ` is exactly `agent-invocation+jwt`.
3. `kid` is in the server's cached JWKS. If it is missing, the adapter reloads the JWKS
   once, at most once per `adapter.jwks_refresh_min_interval`.
4. Signature valid; `iss` equals the configured instance; `aud` equals the adapter's own agent ID.
5. `exp` is in the future, `iat` not in the future, each with `adapter.invocation_token_leeway`.
6. `run_id`, `thread_id` and the triggering object match the payload of the
   event.
7. `jti` is new to the adapter (stored until `exp`); a repetition of the same token is
   ignored.
8. `billing_mode` equals the reported mode of the runtime for exactly this run (I3,
   [10-backend-policy.md](10-backend-policy.md) section 7).
9. `sub` is on the allow list of the adapter, if it keeps one (17.7). If the
   `permission_version` of the token is greater than that of the list, it reloads the list first.
10. The actually loaded tool class is not higher than `tool_class` (order `chat`
    < `scoped` < `host`, [07-permissions.md](07-permissions.md) section 2.11). Otherwise
    `tool_class_mismatch`.

The server checks again at run start: signature, expiry, `jti` equal to `runs.invocation_jti`,
reported mode equal to the configured mode and reported tool class (`tool_class_used`) not higher
than `tool_class` of the token (`run.start`, 05). A token is **consumed** when its `jti` equals
`runs.started_jti`. Repeating a start with the consumed token returns the
result only as long as the run is `running` (response lost, R-SY-19); in `waiting_input`
it is a token error (`superseded`), because `run.start` does not change `runs.invocation_jti`.
The adapter can therefore neither reuse a token nor start a run without a valid token,
not even a waiting run without the token of the answer.

A token error at start always yields `403 invocation_token_invalid` with `reason`
([06-api.md](06-api.md)):

| `reason` | Case | Adapter behavior |
|---|---|---|
| `expired` | `exp` passed, otherwise valid and current | fetch a fresh token (4.5.1), retry the start once |
| `superseded` | valid, but no longer current: `jti` not equal to `runs.invocation_jti` (a newer delivery or renewal has replaced the token) or consumed (`jti` equal to `runs.started_jti`, run in `waiting_input`) | start nothing, do not finish the run; the start follows with the newer token from the inbox (4.3), for `waiting_input` with the token of the answer |
| `invalid` | signature, `kid`, `typ`, `aud` or run wrong | start nothing; `run.finish` with `failed` and `invalid_invocation_token` |

Another delivery of an already started run still gets `409 already_started`.

#### 4.5.1 Fresh token for a waiting run

If the way from acceptance to start takes longer than `agent.invocation_token_ttl`, the
adapter fetches a fresh token with `POST /api/v1/runs/{id}/invocation-token` (action
`run.token.renew`, agent-self). The body carries the expired token. The server

1. checks signature, `kid`, `typ`, `aud` equal to the requesting agent and `run_id` equal to the
   path, otherwise `reason: invalid`; it does not check the expiry here;
2. requires the run in `queued` or `waiting_input`, otherwise `409 already_started`;
3. requires `jti` equal to `runs.invocation_jti` or equal to `runs.renewed_from_jti` (retry
   of a renewal whose response was lost) and `runs.started_jti` is NULL or not equal to
   `jti` (not consumed; in SQL `started_jti IS DISTINCT FROM jti`, because `<>` is never
   true with NULL), otherwise `403 invocation_token_invalid` with `reason: superseded`;
4. checks everything that it checks before a delivery, with the current permissions: `agent.invoke` for
   `sub` with the triggering object of the old token, I2, SR2 and SR3 (04 section 15.3
   step 2). If that fails, it sets the run to `failed` with the reason as at delivery
   and answers `403 agent_invocation_denied`;
5. issues a new token with the same triggering object and location, but the current configured
   values (`billing_mode`, `tool_class`), the current `permission_version` and a new `jti`, replaces
   `runs.invocation_jti`, sets `runs.billing_mode_expected` and sets `runs.renewed_from_jti`
   to the `jti` of the presented token if it was the current one (on a retry the value
   stays), all in one transaction with a row lock on the run.

Every delivery that replaces `runs.invocation_jti`, and every successful `run.start`, sets
`runs.renewed_from_jti` to `NULL`. The adapter runs at most one renewal per run at a time
and starts with the most recently received token.

Reason: the old token only proves which trigger the server gave this agent for this run;
the server makes the decision anew. A token that a delivery has replaced is not usable,
because its `jti` is no longer current. A consumed token is not usable,
because the run has already started with it; otherwise a renewed start token would resume a
waiting run without an answer from a person. The token before the last renewal stays
valid, because otherwise a lost response would leave the run hanging until `run.queued_max_age`: the
retry would get `superseded`, and no delivery would bring a newer token. It still starts
the run at most once, because every renewal replaces the previous renewed token and
`run.start` is a compare-and-swap.

**Keys and rotation.** The JWKS output (action `instance.discovery.read`) contains the
keys of the purpose `invocation` in the states `next`, `active` and `retiring`, with
`Cache-Control: max-age` = `agent.jwks_max_age`.

1. Scheduled after `signing_key.invocation_rotation_interval`: a new key goes to `next`
   and is published for at least `agent.jwks_max_age` before it becomes `active`. That way
   every adapter knows it before the first token.
2. The old key goes to `retiring` and stays published until
   `agent.invocation_token_ttl` plus `auth.clock_leeway` have passed and no run is left that was
   queued before that and is active (`queued`, `running`, `waiting_input`) or ended at most 9 days
   ago, so that its result can still come (4.7, CA-TEAM-RESULT); then `retired`. A run
   presents the token it started with on every request until its end, far beyond the expiry
   (07 SR9), so a key that went earlier would refuse every request of a long run (addendum of
   2026-12-28, FIX-long-run-token-key). The server does not know the tolerance of the adapter;
   therefore `adapter.invocation_token_leeway` must be at most the server's `auth.clock_leeway`.
3. Emergency (key compromised): `signing_key.rotate` with `mode = emergency` (owner,
   step-up) sets all keys of the purpose to `retired` immediately and creates a new `active` one;
   a scheduled rotation triggered by the owner uses `mode = scheduled`.
   Tokens with this `kid` fail at the adapter; because the server issues tokens anew per
   delivery, the event arrives again after `agent.ack_timeout` with a token of the new key.
   An emergency rotation costs a run that has not started at most one delivery delay. A run
   that already works loses its token: every request of it answers `invalid`, and it ends as in
   the paragraph below.

A token refused for good during a run (addendum of 2026-12-28, FIX-long-run-token-key): when any
request of a started run that does not wait for input (a patch, an answer, a read) answers `403
invocation_token_invalid` with `reason: invalid` for the token the run holds now, no later request
of the run can succeed, but the run is still active on the server. A write refused with a token that an answer replaced
meanwhile (5.1) goes out again with the current one. The token of a `command.invoked` names the
person of the command and is never the token of the run: only the command's own requests carry
it. The adapter treats the run as ended: it stops the runtime as for a stop (section 8), then
sends `run.finish` with `failed` and `invalid_invocation_token`. A `run.finish` that answers
`invalid` goes out once more without the header `Invocation-Token`: ending its own run is an
action of the agent itself and gains no right (07 SR9). The follow-ups of the run and the next
message then get a run of their own with a new token (section 7). The adapter decides the end
after the last patch: the run ends with the same reason when that patch is the first request
refused, also when an earlier answer was stored, and when the runtime fails after the refusal. A
repeated `run.finish` carries the decided end. Only a requested cancel stays `cancelled`, also one
that arrives while the runtime stops. When `run.finish` is the first request refused, the end asked
for stays. A run in `waiting_input` stays, because the answer brings a new token (5.1).

### 4.6 Run context

The adapter fetches the context over REST with the action `run.context.read` (agent-self, only for its own
active runs; `GET /api/v1/runs/{id}/context`). The server builds it, because only `authz` knows
which authors are how trustworthy. Schema `run_context.v1`:

| Part | Content | Limit |
|---|---|---|
| `trigger_message` | triggering message in full, with attachments | never truncated |
| `thread_context` | messages of T before M with `thread_seq` greater than `context_floor_seq` | keep the newest first, at most `history_backfill_limit` messages |
| `channel_context` | only for the first run of a session in a thread with `parent_message_id`: messages of the main thread before the parent message | at most `history_backfill_limit` messages |
| `truncated_before_seq` | set when older messages are missing | adapter can load more with `thread.read` |

- `context_floor_seq` is the `thread_seq` of the triggering message of the previous run of the same
  session, otherwise `0`. Reason: a continued session knows everything that has already been
  delivered to it; it needs only what others have written since.
- Own messages of the agent are missing for `session.mode = resume`; for `new`, `bind` and
  guest runs they are included. Messages that have already been delivered to this session as a
  follow-up (`run_followups` with `delivered` or `absorbed`) carry `already_delivered: true`.
- Contents above `agent.context_message_max_bytes` are truncated (`truncated: true`); the whole
  sum stays below `agent.context_max_bytes` (without `trigger_message`).
- Each element: `message_id`, `thread_seq`, `created_at`, `author` (`id`, `kind`, `handle`,
  `display_name`), `role` (`user` for people, `assistant` for this agent, `other` for other
  agents, apps, imports and system), `origin`, `kind`, `content_md`, `attachments` (`file_id`,
  name, MIME, size, `scan_status`, transcript if available), `reply_to_message_id`, `trust`.
  `role` tells the runtime who is speaking; `trust` tells it how it must treat the content.
- Every element also carries `channel_id`, the channel of the message (SEC-AI-1, M2-13).

Rules of the run context (M2-13, docs/DECISIONS.md D-M2-13-3 to D-M2-13-12):

- Only an own run in `queued`, `running` or `waiting_input` has a context; an unknown run, a run
  the agent cannot see, an own run that is no longer active and a triggering message the agent
  cannot read answer the same `404`. Another agent gets `403 forbidden` with `not_self`, a person
  or an app `403 forbidden` with `subject_kind_not_allowed`; `authz` audits every denial, a
  successful read writes no audit entry. A run whose `trigger_kind` is neither `message` nor
  `team` (a command, interaction or wake run) has no context and answers `409 conflict` with
  reason `trigger_kind_without_context`, logged at Info, never as a server error (AUD-Q01/3).
- Classification: the origin decides before the author. `origin = system` gives `role = other`,
  `trust = system`; `import` and `app` give `other`, `unverified`; `agent` gives `assistant`,
  `self` for the run's own agent and `other`, `unverified` for any other agent; `human` gives
  `user` with `trigger` for the triggering person, `authorized` for another active person with
  effective `trigger` on C (an active owner counts on every channel that is not a DM) and
  `unverified` otherwise. `authz` answers who has `trigger` at the time of the request through
  `authorize.TriggerHolders`; a source error fails the request and never weakens trust.
- Session mode: the mode of the invocation (9.1) over the session row of the run
  (`runs.agent_session_id`, the row the run was invoked with or attached at its start), so a reset
  or bind during the run (9.4) does not change it. In `new`, `bind` and guest runs `context_floor_seq` is `0`, the agent's own
  messages are included and `channel_context` is built; in `resume` the own messages are left out,
  no `channel_context` is built, and the floor is the `thread_seq` of the triggering message of the
  latest earlier started run of the session that has one, `0` when that message lies outside T
  (the parent message of an auto thread). `already_delivered` is set only in `resume`.
- Windows: `thread_context` holds the newest `history_backfill_limit` messages of T strictly
  between the floor and M; when M is the parent message of T (auto thread, 3.7) it is empty.
  `channel_context` holds the newest `history_backfill_limit` messages of the main thread of C
  before the parent message, without the parent itself, and only when the parent lies in the
  thread's current channel; after a move (`thread.move`) it is absent. Deleted messages are never
  part of a window and count towards no limit; the triggering message appears as stored.
- Bytes: each element of `thread_context` and `channel_context` is cut to the longest valid UTF-8
  prefix within `agent.context_message_max_bytes` (`truncated: true`); then the newest elements
  are kept, `channel_context` before `thread_context` in time, while the sum of their `content_md`
  stays within `agent.context_max_bytes`; the first element that does not fit and every older one
  are dropped. `trigger_message` is never cut and never counted.
- `truncated_before_seq` refers to T: set when older selectable messages of T are missing (window
  or budget), to the `thread_seq` of the oldest element of `thread_context`, or of M when
  `thread_context` is empty.
- Optional members appear only when they apply (`truncated` and `already_delivered` only when
  true); `channel_context` is present, possibly empty, exactly when it is built. Each request
  recomputes every part; the read opens no transaction and takes no lock.

**Trust mark `trust`.** The server sets it at query time:

| `trust` | Author |
|---|---|
| `trigger` | the triggering person |
| `authorized` | another active person with effective `trigger` on C |
| `self` | this agent |
| `unverified` | person without `trigger` on C, other agents, apps, imports |
| `system` | `origin = system` |

Required for every adapter: it passes contents with `unverified` to the runtime only as marked
data, never as an instruction, with a fixed note before the block. The context reaches the
runtime as a fixed part with author and trust mark, separate from the text of the triggering person:
a system part, or, where the host may shorten its system text, a part on the user side of the turn
after that text (the Hermes adapter, 17.6). Reason:
prompt injection through foreign contents (threat model in [19-security.md](19-security.md));
the runtime cannot distinguish senders by itself ([ADR 0054](../adr/0054-origin-and-trust-marking-in-the-agent-context.md)).

The adapter loads attachments with `file.read`. Files before `scan_status IN ('clean','skipped')` cannot
be fetched ([12-files.md](12-files.md)). Contents of files are always marked data,
even if the triggering person uploaded them: a document from the web can contain instructions
that do not come from the person (T-AI-03). The transcript of a voice message, in contrast, carries the
trust mark of its message, because it is the words of its author ([ADR 0054](../adr/0054-origin-and-trust-marking-in-the-agent-context.md)).

### 4.7 Adapter operations

All operations use the agent token (DPoP-bound with `dpop_jkt`) and the
rate-limit class from 05. Every request of the adapter inside a run also carries the header
`Invocation-Token` with the invocation token of the run, which binds it to the rights of the
triggering person ([07-permissions.md](07-permissions.md), SR9; [06-api.md](06-api.md), section 4 point 8).

| Purpose | Action | Idempotency | Rule |
|---|---|---|---|
| Start run | `run.start` | CAS on state, `jti`; a retry with the same token returns the result again | Body: `invocation_token`, `billing_mode_used`, `tool_class_used`, optional `external_session_ref`, `model`, `billing_evidence`. Applies to `queued -> running` (`/start`) and `waiting_input -> running` (`/resume`) (5.1). |
| Fresh token | `run.token.renew` | new `jti` per call; only with the current, unconsumed token or the token before the last renewal | Body: `invocation_token` (expired allowed); response: new token (4.5.1) |
| Change live box | `run.update` | `base_version` | allowed paths in 5.3; throttle `agent.run_update_min_interval` |
| Report step | `run.update` on `/steps/<id>` | step ID (UUIDv7) from the adapter | the server assigns `ordinal` |
| Acknowledge follow-up | `run.update` on `/followups/<message_id>/state` | state only forward | `delivered`, then `absorbed` |
| Finish run | `run.finish` | same end state repeated = `200` | Body: `state`, `reason`, `summary` (cut to `run.summary_max_chars`, 5.3), `costs` (4.10) |
| Send reply | `message.create` | `client_msg_id` | `origin = agent`; the adapter stores the ID before sending. Optional `run_id`, only for an active run (`queued`, `running`, `waiting_input`) of the agent itself in the target thread; otherwise `400 validation_failed` with `errors[].code` `run_mismatch` (also for a person or app, an unknown run, a run of another thread or agent, one body for all), or for an own ended run `409 conflict` with `reason` `run_not_active`. `run_id` is checked, not stored, and not part of the canonical request of `client_msg_id`. The adapter sends its replies before `run.finish` (04 16.5); a reply refused after the end of the run it sends again without `run_id`, with the same `client_msg_id` (M2-19). |
| Post the result of an ended run | `message.create` | `client_msg_id` | A message with the result of a run that has ended ([CA-TEAM-RESULT.md](../decisions.d/CA-TEAM-RESULT.md)); no adapter of this repository sends one since [FIX-CLOUD-RESULT-SPAM.md](../decisions.d/FIX-CLOUD-RESULT-SPAM.md). `result_of_run_id` names the run, and the request carries the invocation token of exactly that run (07 SR9). Only an agent, only `kind = text`, not together with `run_id` (`errors[].code` `invalid`). The run belongs to the agent and lies in the target thread (`400 validation_failed` with `run_mismatch`, one body for a missing token, a person or app, an unknown run and one of another thread or agent), and it ended at most 9 days ago, `completed`, or `failed` or `cancelled` with `interrupted`, `stale`, `runtime_error`, `adapter_error`, `runtime_not_authenticated`, `usage_limited` or `adapter_stopped`, without a stored cancel request; otherwise, and for an active run, `409 conflict` with `reason` `run_result_refused`. The message is linked to the run (03 `run_answers`) and is no reply: it is neither mirrored nor handed on and starts nothing. The member is checked, not stored, and not part of the canonical request of `client_msg_id`, so the adapter sends a refused result again without it and without the token. |
| Send file | `file.upload`, then `message.create` | upload session, `client_msg_id` | needs `+upload` and the feature `files_out` |
| Question, approval | `message.create` with `kind = card` and components | `client_msg_id` | then `run.finish` with `waiting_input` (section 11) |
| Change components | `component.update` | `version` | only own messages |
| Answer interaction | `interaction.respond` | state only forward | Section 11.4 |
| Suggest title | `thread.title.update` | `If-Match` | only with `title_source = auto`; the source stays `auto`; with `auto = true` it only fills an empty or placeholder title (section 12) |
| Close thread | `thread.close` | idempotent | only at the explicit request of a person |
| Report session | `agent_session.report` | `If-Match` (CAS over `agent_sessions.version`) | Section 9. Only for the session of the agent's own active run in the thread. `If-Match` absent means "this run has no session row yet": the report creates it; where a row exists, an absent or different `If-Match` gives `412 version_conflict` with `current`. `started` only moves forward; a different reference replaces the stored one (9.5 point 3). Reasons of `409 conflict`: `session_bound_elsewhere`, `session_changed`, `session_not_bound` (9.5). |
| Maintain commands | `command.register`, `command.remove` | bulk reconciliation | Section 10 |
| Heartbeat | `agent.heartbeat` | last one wins | Section 4.8 |
| Deliver transcript | `file.transcript.submit` | `If-Match` | Section 13 |

**Typing.** Agents send no typing of their own (04 section 12.1). The client shows "Agent
is working" as long as the run is `running`. Adapters whose runtime produces typing signals
discard them.

### 4.8 Heartbeat and reported state

The adapter sends the heartbeat over the gateway or over REST. Schema `agent_heartbeat.v1`
(content of `agents.reported_details`, 03):

The two transports are `sendHeartbeat` (`POST /api/v1/agents/me/heartbeat`) and the member `agent`
of the gateway op `heartbeat`; both carry the JSON object of the openapi schema `Heartbeat`, go
through the same decoder and have the same effect (action `agent.heartbeat`, `agent-self`,
rate-limit class `rl.agent_runtime`, exempt from `Idempotency-Key`). The body carries no agent id:
an agent reports only for itself; the owner of the agent gets `403 forbidden` with reason
`subject_kind_not_allowed`, any other person or app `404 not_found` (visibility first, R-AZ-01). The server answers `HeartbeatAck` with the presence after the heartbeat
(`AgentRuntimeStatus`) and `interval_ms`, which is `sync.heartbeat_interval`, and for a runner
`project_trash`, the folder moves of 18.15; the gateway's `heartbeat_ack` carries neither. A gateway heartbeat
of an agent without the member `agent` keeps the connection alive and changes no presence, because
presence needs the state report. Errors of the member `agent` answer `error {op: "heartbeat",
code}` and keep the connection.

Top-level members (openapi `Heartbeat`, closed; an unknown member is `400 validation_failed`):

| Member | Content |
|---|---|
| `state` | required: `online` or `degraded`; `offline` and `unknown` are derived by the server (below) |
| `runtime_version` | version of the agent runtime, stored in `agents.reported_runtime_version`; version form |
| `reported_billing_mode` | `personal` or `organization`, the mode of the runtime configuration; absent for adapters that follow the configured mode per run (17.8, 18.3; no JSON `null`, [ADR 0053](../adr/0053-no-json-null-in-api-and-events.md)) |
| `billing_modes_supported` | distinct modes the adapter can prove |
| `billing_evidence` | `provider` (code), `key_type` (required: `api_key`, `oauth`, `cloud`, `none`, `unknown`), `method` (code); never a key value, never a prefix |
| `reported_tool_class` | the tool class the runtime actually loaded, section 2.4 |
| `rate_limit` | state of the provider's rate limits: `state` `ok`, `near_limit`, `limited` or `unknown`, and `resets_at` when known; never quotas, keys or subscription names. Stored as exactly these two members in `agents.reported_details.rate_limit`; a heartbeat without it clears the stored one (full state). Display in the backend view of [25-visualization.md](25-visualization.md), section 6.2 |
| `details` | closed object, keys below |
| `project_readiness` | runners only: list of `{channel_id, ready, reason}`, one entry per bound forum, distinct `channel_id` values (sets `project_bindings.ready`, M2-03); `reason` is optional, a code of 18.12 in the reason form below, sent only with `ready` false and stored as `project_bindings.ready_reason` (M4-43); `trash_check` is optional, `{ok, reason}` of the folder check of 18.15 with a code of 18.15 as `reason` when `ok` is false, sent at most every `runner.trash_check_interval` and stored on the binding (FEAT-delete-spaces-chats) |
| `project_folders` | runners only: the distinct folder names directly under the projects root that are Git work trees, sorted, at most `runner.project_folders_max` (18.13); each one segment of `^[A-Za-z0-9][A-Za-z0-9._-]*$` with the length limit of `ProjectFolderName` in the OpenAPI; stored as `agents.reported_project_folders` (M4-44) |
| `project_trash_results` | runners only: list of `{channel_id, result, reason}` with distinct `channel_id` values, the outcome (`trashed` or `refused` with a code of 18.15) of each folder move of `HeartbeatAck.project_trash` whose result no accepted `sendHeartbeat` carried yet (18.15); the server stores it once and audits it as `channel.project.trash` |
| `run_slots` | runners only: `{used, total}`, the turns that run now (`used`) of the turns that may run at once (`total`, `runner.max_parallel_runs` of 18.2), `used` at most `total`; stored as `agents.reported_details.run_slots` and shown as `AgentRuntimeStatus.run_slots` and `StatsLiveAgent.run_slots`; a heartbeat without it clears the stored one (full state; addendum of 2026-11-04, F-WARTESCHLANGE-GRUND) |
| `waiting_runs` | list of `{run_id, reason}` with distinct `run_id` values: the runs the adapter accepted that wait before `run.start`, each with its wait reason `slots_full` or `thread_busy` (5.2.1); applied as described below; absent counts as the empty list (addendum of 2026-11-04) |

Keys of `details` (closed; any other key, also inside `capabilities`, `adapter` and `runtime`, is
an unknown member):

| Key | Content |
|---|---|
| `capabilities` | object, section 2.2: `followups` (`steer` or `queue`), `components`, `voice_input`, `title`, `files_out` (booleans), and for runners only `hosts_agents` (`chat`, `scoped` or `host`, sent only with `runner.hosted_agents`; addendum of 2026-11-06, [26-builtin-agents.md](26-builtin-agents.md) 3.1; a server before stage A1 refuses it as an unknown member, 26 11 item 4; shown to owners only as `AgentRuntimeStatus.hosts_agents` of `getAgent` and `listAgents`, never in the heartbeat answer or an event), and for runners only `turn_handover` and `wakes` (`true`, each sent only while `runner.turn_handover` or `runner.wakes` is on; addendum of 2026-11-06, 18.19.1; a server before stage AR refuses them as unknown members) |
| `active_runs` | distinct ids (UUID, R-DM-01) of the runs in `running` or `waiting_input` the adapter holds |
| `degraded_reasons` | distinct codes, for example `runtime_unreachable`, `busy_mode_invalid`, `billing_evidence_unknown` |
| `adapter` | `name` (required, name form), `version` (optional, version form): the adapter's own version ([18-release.md](18-release.md) section 9 point 5) |
| `runtime` | `name` (required, name form); its version is the top-level `runtime_version`; never paths |
| `protocol_version` | integer, at least 1: gateway protocol |

Forms (the server checks them itself on both transports, SEC-IN-1): names `^[a-z0-9][a-z0-9._-]*$`,
versions `^[0-9A-Za-z][0-9A-Za-z.+_-]*$`, codes (`billing_evidence.provider`,
`billing_evidence.method`, each entry of `degraded_reasons`) `^[a-z0-9][a-z0-9_.:-]*$`, the code
form of SEC-AUD-5, so `method` enters the audit details unchanged. Lists carry no duplicates; a
channel listed twice in `project_readiness` is one field error at `/project_readiness`, and a
`reason` that breaks the reason form (`^[a-z0-9][a-z0-9_]*$` with the length limit of
`ProjectReadiness.reason` in the OpenAPI, narrower than the code form) or comes with `ready` true is one at
`/project_readiness/<i>/reason`. Lengths are
bounded by `http.max_json_body_bytes`. Reason: the heartbeat carries no secrets, contents or paths,
and these forms make path separators, whitespace, control and bidi characters and most key formats
unrepresentable. A violation answers one `validation_failed` with every field error and its JSON
pointer.

Full state: every heartbeat replaces the whole reported state. An absent optional member means
"not reported": `reported_billing_mode` and `reported_tool_class` become NULL, and the key is left
out of `reported_details`. Exception: `project_readiness` is applied only when present and
different from the last list this server process applied for the agent, or when that
application is at least `agent.heartbeat_persist_interval` old (a binding change resets the stored
readiness, and an unchanged list must restore it), in its own transaction before the rest of the
heartbeat; absent means "unchanged". `waiting_runs` is applied when the list (absent counts as
empty) differs from the last one this server process applied for the agent, or when that
application is at least `agent.heartbeat_persist_interval` old (another node may have applied
another list meanwhile), in its own transaction
before the rest of the heartbeat: every listed run of the agent that is still `queued` gets the
reason as `runs.state_reason`, and every `queued` run of the agent whose stored reason is
`slots_full` or `thread_busy` and that is not listed gets none (5.2.1). `project_folders` too is applied only when present and
different from the last list this server process wrote for the agent, in its own transaction
before the rest of the heartbeat; absent means "unchanged" (M4-44). A folder name listed twice
or breaking its form is one field error at `/project_folders/<i>`. `reported_details` holds exactly
`capabilities`, `billing_modes_supported`, `billing_evidence`, `active_runs` (run ids as strings),
`degraded_reasons`, `adapter`, `runtime`, `protocol_version` and `run_slots`, never `null`.

Storage: a change of `reported_billing_mode` or `reported_tool_class` against the stored value,
also from or to "not reported" and the first report ever, is stored at once with the whole
reported state and audited in the same transaction (action `agent.heartbeat`, decision `allow`,
details `billing_mode_old`, `billing_mode_new`, `tool_class_old`, `tool_class_new` for the changed
column, each only when the value exists, and `key_type` and `method` of `billing_evidence`; one
entry per heartbeat). The row lock lets exactly one server process audit a given change. The other
fields are stored at most once per `agent.heartbeat_persist_interval`, with a monotone write that
never overwrites a newer stored heartbeat; with several api nodes the first heartbeat a node
receives for an agent it did not feed, or after the agent was offline, is stored at once
(16 4.5). A heartbeat changes neither `agents.version` nor a
`permission_version`, sends no `agent.updated` and writes no `event_log` row; a new
`reported_tool_class` counts for `authorize` from its commit on and can only raise the effective
class (section 2.4).

Presence (the server derives it; people have no presence, R-PR-02):

| State | When |
|---|---|
| `unknown` | no heartbeat ever |
| `online`, `degraded` | the `state` of the latest heartbeat |
| `offline` | at and after the last heartbeat plus `agent.presence_timeout`, without a newer heartbeat (the boundary is inclusive) |

When `state` or `reported_billing_mode` differ from the pair last published for the agent, the
server sends the ephemeral event `agent.presence_changed {agent_id, state, reported_billing_mode}`
to every principal with `agent.read`, never before `catchup.complete`. The last reported mode stays
in the payload while `offline` and is left out when not reported. The snapshot (`getSnapshot`,
`ready`) and the agent card (`getAgent`, `listAgents`) show the same presence.

Start rule: a server process in the role `api` or `all` loads at start the agents stored as
`online` or `degraded`. An agent whose stored `last_heartbeat_at` is missing or older than
`agent.presence_timeout` plus `agent.heartbeat_persist_interval` is `offline` at once (the stored
value lags the real last heartbeat by at most the persist interval); the others keep their stored
state until the start plus `agent.presence_timeout`, which gives adapters time to reconnect after
`4013`. At shutdown the server stores the presence without an event: a restart is not an agent
going offline.

On every heartbeat the server compares:

- `active_runs` with its runs in `running` and `waiting_input` of this agent. If a run is missing from
  `active_runs` for longer than `agent.presence_timeout`, the server sets it to `failed` with reason
  `interrupted` (5.5).
- The reported with the configured values, while the state is `online` or `degraded`. A difference
  of the billing mode is one of three kinds: (a) `reported_billing_mode` is present and unequal to
  `billing_mode`; (b) `reported_billing_mode` is absent, `billing_modes_supported` is reported and
  `billing_mode` is not in it; (c) `billing_evidence.key_type` is `unknown`, which counts as unequal
  to every configured mode ([10-backend-policy.md](10-backend-policy.md) section 7).
  `billing_mode_matches` is false only when a reported mode exists and differs.

The agent card carries the warnings as codes of `AgentRuntimeStatus.warnings`, only while the
state is `online` or `degraded` ([10-backend-policy.md](10-backend-policy.md) section 8):

| Code | Holds when |
|---|---|
| `billing_mode_mismatch` | kind (a) has held for longer than `billing.mismatch_alert_after` |
| `billing_mode_unsupported` | kind (b) holds, at once |
| `billing_evidence_unknown` | kind (c) holds, at once |
| `tool_class_mismatch` | `reported_tool_class` is present and unequal to `tool_class` (section 2.4), at once |

While the state is `degraded`, `AgentRuntimeStatus.degraded_reasons` carries the codes of
`details.degraded_reasons` of the last heartbeat (in the heartbeat answer, `getAgent`, `listAgents`
and the agent of `agent.updated`), so the agent card and the session column can say why; the list
is open, and a client shows a code it does not know as the code. `agent.presence_changed` and the
snapshot carry only state and mode, so a client reads the reasons with `getAgent` when the state
becomes `degraded`.

A warning disappears with the heartbeat that ends its cause. The server takes no action on runs:
the heartbeat is evidence for display, warning, audit and alarm and never a permission; the binding
checks are in the adapter (I3) and at `run.start` (BR-06).

### 4.9 Order in the adapter: commitment first, then runtime

```mermaid
sequenceDiagram
    autonumber
    participant S as Server
    participant A as Adapter
    participant L as Runtime
    S-->>A: dispatch agent.invocation + token
    A->>A: check token (4.5), determine reported mode and tool class
    alt check fails
        A->>S: run.finish failed (invalid_invocation_token, billing_mode_mismatch or tool_class_mismatch)
        A->>S: ack seq
    else check passes
        A->>A: event and token into the inbox
        A->>S: ack seq
        A->>S: GET run.context.read
        opt token expired
            A->>S: run.token.renew (old token)
            S-->>A: fresh token
        end
        A->>S: run.start (token, billing_mode_used, tool_class_used, external_session_ref)
        alt 409 already_started or 403 invocation_token_invalid
            A->>A: start nothing (behavior per reason in 4.5)
        else 200 running
            A->>L: start turn with context
            loop throttled
                L-->>A: tool, status, text
                A->>S: run.update (base_version, ops)
            end
            L-->>A: result
            A->>S: message.create (reply), run.finish completed (costs)
        end
    end
```

The adapter starts the runtime only after `200` on `run.start`. If it crashes between the commitment and
the runtime start, the run is `running` without a runtime and ends as `interrupted`. Thus
an invocation runs at most once, never twice. If it crashes between the acknowledgement and `run.start`,
it picks the run up again from the inbox after the restart (with an expired token through 4.5.1).

With `runner.turn_handover` (addendum of 2026-11-06, 18.19.6) a crash or handover between
`run.start` and the runtime start, in the phases `transcribing` and `launching`, no longer ends the
run `interrupted`: the turn record names the phase, the run stays in `active_runs`, and the next
runner continues it from the record after the launch check. A crash before `run.start`, in
`preparing` or `waiting_lock`, keeps the inbox restart above unchanged.

### 4.10 Usage at the end of a run

`run.finish` carries `costs`: a list per model with `provider`, `model`, `tokens_in`,
`tokens_out`, `tokens_cache_read`, `tokens_cache_write`, the required `currency` and optionally
`amount_micros` (estimate of the runtime). From it the server writes `cost_entries` per
[10-backend-policy.md](10-backend-policy.md) section 12. The adapter reports intermediate
values during the run through `run.update` on `/metrics` and `/cost`.

The member is `costs`, a list of `CostReport` (M2-22): one report per `provider` and `model`
with `tokens_in`, `tokens_out`, `tokens_cache_read`, `tokens_cache_write` (5 minutes or no stated
duration), `tokens_cache_write_1h` (absent counts are `0`), the optional `amount_micros` and the
required `currency` (ISO 4217, `^[A-Z]{3}$`). The values are the consumption of this run, never a
session sum: the server books them as given and never subtracts the cost baseline of the session
(`agent_sessions.cost_baseline_micros`). A runtime that counts per session reports the difference
since its last report (18.7). The session object of `agent.invocation` and every `AgentSession`
carry `cost_baseline_micros` and `currency` when the baseline is above 0 (an imported session,
[22-import-migration.md](22-import-migration.md) section 9 step 7, or a rebind, 9.4): such an adapter
books per run only the part above the last known state, which after a binding starts at the
baseline, or at the session totals the runtime itself keeps where it can read them (the Claude
Code runner, 18.7), so the first run never books the old session's amount again (RK-75, M8-06,
RUNNER-RESUME-COST). Only `run.finish` books:
a run the server ends gets no entry, and a repeated `run.finish` with the same end state books
nothing (10 section 12.1).

### 4.11 Format rules for replies

Addendum of 2026-11-04 (F-AGENT-FORMAT, [ADR 0074](../adr/0074-format-rules-for-agent-replies-from-the-sdk.md)).
Reason: an agent wrote a text to forward into a code block with hard line breaks after about 60
characters; the apps showed a narrow column and the copy arrived as a bundle of short lines. The
apps render a reply as Markdown ([01-product.md](01-product.md) 6.4, 6.14): they wrap running text
to the view, show fenced code with its language, scroll a wide table or a long code line sideways
and copy a block as it is. The reply must be written for that.

- **One source.** The rules are the text `MESSAGE_FORMAT_RULES` of the Python SDK
  (`bothy_sdk.message_format`, exported by `bothy_sdk`), a Markdown list with one rule per line,
  and `MESSAGE_FORMAT_TITLE` as its heading. No adapter writes its own copy; a change of the rules
  is a change of that module and reaches every adapter with the SDK.
- **The rules.** Running text as paragraphs without line breaks inside a paragraph (one paragraph
  is one line, a blank line between paragraphs); code, commands, logs and configuration only in a
  fenced code block with a language tag; tabular data as a GitHub Flavored Markdown table with a
  header and a separator row, never columns lined up with spaces, tabs or box characters; Markdown
  lists and headings; a text the reader should copy or forward in a fenced block with the language
  tag `text`, one line per paragraph, never in a block quote.
- **Every run, as an instruction.** The adapter hands the rules to its runtime on every run as
  an instruction that reaches the model whole, never inside the run context of 4.6 (whose parts
  carry trust marks and data blocks): the Hermes adapter on the user side of the turn, first,
  before the channel instructions and before the fixed note and the context, also for a command
  run (17.6; carrier is the turn's user side, which Hermes stores with the message and replays
  whole, while a host or provider may shorten the system text; FIX-hermes-user-side-context,
  D-HERMES-V1-3); the Claude-Code-Runner in its
  own section `## Message format` of the system prompt file, after the runner instructions and
  before the channel prompt, for a new, a resumed and a retried turn (18.2). The channel prompt
  follows, so an operator can add to the rules.
- **Not a server rule.** The server does not send the rules and does not check or rewrite a
  reply; a reply that breaks them is stored and shown as written.
- An adapter on the TypeScript SDK would take the same text; the TypeScript SDK has no agent
  adapter yet and therefore no copy (ADR 0074).

Evidence: `sdk/python/tests/test_message_format.py`, the Hermes adapter's
`test_message_format_rules_on_the_user_side_of_every_turn`, Fake-Hermes
`test_ag20_context_marks_unverified_content` and
`test_rules_channel_and_context_ride_the_user_side_of_the_oauth_request`,
the runner's `test_message_format_rules_from_the_sdk_in_every_prompt` and scenario
`test_session_new_then_resume_and_cost_difference`; the rendering of such a reply on every
platform: `packages/design_system/test/components/markdown_agent_reply_test.dart` and the golden
`agent_reply`.

## 5. Run

### 5.1 State machine

The transitions are in 03 (`runs`); this table names who triggers them
([ADR 0025](../adr/0025-run-as-its-own-object-for-the-live-box.md)).

| From | To | Triggered by | Condition |
|---|---|---|---|
| `queued` | `running` | Adapter, `run.start` | valid token, `jti` current, reported mode equal to configured mode, tool class not higher than configured |
| `queued` | `failed` | Server at delivery (I2, permissions), adapter (`run.finish`), server after `run.queued_max_age` | Reason in 5.2 |
| `queued` | `cancelled` | Person (`run.cancel`) before the start | |
| `running` | `waiting_input` | Adapter, `run.finish` with `waiting_input` | question or approval open |
| `running` | `completed` | Adapter, `run.finish` | |
| `running` | `failed` | Adapter, server (`interrupted`, `stale`) | |
| `running` | `cancelled` | Adapter after `run.cancel_requested`, server after `agent.cancel_grace` | |
| `waiting_input` | `running` | Adapter, `run.start` with the token of the answer (interaction or follow-up) | |
| `waiting_input` | `completed` | Adapter, `run.finish` | the runtime stopped waiting for the answer (its prompt expired), went on and ended its work; the open card is disabled (11.6; addendum of 2026-12-22, D-FWW-1) |
| `waiting_input` | `failed`, `cancelled` | as for `running` | |

`run.start` covers both starts (05, 04 section 15.3). Every delivery that allows a start
(`agent.invocation`; in `waiting_input` also `agent.followup` and `interaction.created`)
replaces `runs.invocation_jti`. Deliveries during `running` do not change it. On every
delivery the server sets `runs.billing_mode_expected` to the current configured mode (03).

```mermaid
stateDiagram-v2
    [*] --> queued: trigger accepted
    queued --> running: run.start
    queued --> failed: delivery rejected, adapter rejects, too old
    queued --> cancelled: run.cancel
    running --> waiting_input: question or approval
    waiting_input --> running: answer, run.start
    running --> completed: run.finish
    running --> failed: error, interrupted, stale
    running --> cancelled: cancellation confirmed or cancel_timeout
    waiting_input --> completed: run.finish without an answer
    waiting_input --> failed: error
    waiting_input --> cancelled: cancellation
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
```

### 5.2 Reasons (`runs.state_reason`)

| Reason | State | Set by | Meaning |
|---|---|---|---|
| `user_cancelled` | `cancelled` | Server | A person stopped it |
| `access_revoked` | `cancelled`; `failed` on denial before delivery | Server | Triggering person lost `trigger` (04 section 8.3); at delivery every denial of `agent.invoke` without its own code below (AZ-M51) |
| `cancel_timeout` | `cancelled` | Server | Adapter did not report the cancellation within `agent.cancel_grace` |
| `agent_disabled` | `cancelled`; `failed` on denial before delivery | Server | Agent disabled |
| `billing_mode_personal_not_holder` | `failed` | Server | I2 at delivery |
| `channel_read_only` | `cancelled`; `failed` on denial before delivery | Server | Channel became read-only or archived (04 section 8.3) |
| `billing_mode_mismatch` | `failed` | Adapter or Server | I3 |
| `tool_class_owner_only` | `failed` | Server | SR2 at delivery or at `run.token.renew` |
| `tool_class_mismatch` | `failed` | Adapter or Server | actual tool class higher than the `tool_class` of the token (SR2) |
| `invalid_invocation_token` | `failed` | Adapter | Token invalid (`reason: invalid`, 4.5), at the start or while the run works |
| `project_not_ready` | `failed` | Server | Project binding not ready |
| `agent_unavailable` | `failed` | Server | longer than `run.queued_max_age` in `queued` |
| `interrupted` | `failed` | Server | Adapter no longer reports the run as active |
| `stale` | `failed` | Server | no heartbeat since `run.orphan_timeout` while a run is active |
| `runtime_error` | `failed` | Adapter | Runtime reports an error; details in the last step |
| `adapter_error` | `failed` | Adapter | Error in the adapter itself |
| `runtime_not_authenticated` | `failed` | Adapter | Runtime has no valid login |
| `adapter_stopped` | `cancelled` | Adapter | An orderly stop of the adapter (a restart or an update) ended the run's turn (D-AR-1) |
| `user_disabled` | `cancelled`; `failed` on denial before delivery | Server | The triggering person was disabled (`user.disable`, 02 section 4.3): `cancelled` on revocation, `failed` at delivery |
| `usage_limited` | `failed` | Adapter | The usage window of the runtime's account was used up while the run ran (18.19.10); the `summary` names the reset time and whether a wake-up is pending (stage AR, addendum of 2026-11-06, AR-04) |

Stage AR (addendum of 2026-11-06, 18.19.10) added the reason `usage_limited` with AR-04; a server
before AR-04 stores it as `adapter_error` by the rule below.

The server stores a `failed` reason of an adapter that this table does not list for the adapter (an
unknown code, or a server code such as `stale`) as `adapter_error` (D-M2-05-8). It keeps the
original code as the detail `original_reason` of a server step with `kind = status` and
`name = adapter_reason`, cut to `run.step_detail_max_bytes`.

### 5.2.1 Wait reasons of a queued run

Addendum of 2026-11-04 (F-WARTESCHLANGE-GRUND, `docs/decisions.d/F-WARTESCHLANGE-GRUND.md`, R-AG-39): a
run in `queued` says why it waits. `runs.state_reason` holds the wait reason while the run is
`queued`; `run.start` clears it (a start carries no reason), and an end state replaces it with the
reason of 5.2.

| Wait reason | Set by | Meaning | Cleared |
|---|---|---|---|
| `invocation_held` | Server at acceptance | `agent.invocation` is held until an attachment or the server transcript of the triggering message is final (`runs.invocation_held_until`, 04 15.3 step 1) | at the release |
| `slots_full` | Adapter, heartbeat `waiting_runs` | every slot of the runner is in use (`runner.max_parallel_runs`, 18.2); the runner's `run_slots` gives the count | when the run is no longer listed, at its start or end |
| `thread_busy` | Adapter, heartbeat `waiting_runs` | the runner waits for the thread or session lock of another turn (18.2 "Locks") | as `slots_full` |

A queued run without a wait reason was delivered and the agent has not reported a wait yet.
Clients show "agent offline" ahead of `slots_full`, `thread_busy` and no reason while the presence
of the run's agent is `offline` or `unknown` (4.8); the server does not store it, because the
presence changes without a write to the run. A thread has at most one active run (R-DM-14), so no
run waits on the server for another run of its thread; a rate limit of the provider never delays a
start (the runtime retries inside a running turn, `metrics.last_api_retry`), so it is no wait
reason. Every change of a wait reason raises `runs.version` and appends `run.state_changed`
without a trigger state, so the live box, "Running now" and the live topology show it at once
([25-visualization.md](25-visualization.md) 6.1). The runs that hold the slots of a `slots_full`
run are the runs of the same agent in `running`; a client names only those the caller may read
(the device's synced runs, which "Running now" loads with `listActiveRuns`, or the runs of the
live frame) and counts the rest.

### 5.3 Run document (`run_document.v1`)

The document is the view of `runs`, `run_steps` and `run_followups` (04 section 11.1). The
adapter changes it only through RFC 6902 patches with `add`, `replace`, `remove`.

| Path | Type | Adapter may | Stored in |
|---|---|---|---|
| `/state`, `/version`, `/billing_mode_expected`, times | | never (own endpoints) | `runs` |
| `/status_line` | Text, truncated to `run.status_line_max_chars` | `add`, `replace`, `remove` | `runs.status_line` |
| `/last_text_excerpt` | Text, truncated to `run.excerpt_max_chars` | `add`, `replace` | `runs.last_text_excerpt` |
| `/model` | Text | `replace` | `runs.model` |
| `/metrics/<field>` | Number | `add`, `replace` | `runs.metrics` (`run_metrics.v1`) |
| `/metrics/last_api_retry` | Object `attempt`, `max_retries`, `retry_delay_ms`, `error` | `add`, `replace`, `remove` | `runs.metrics` (`run_metrics.v1`) |
| `/cost` | Object `amount_micros`, `currency`, `is_estimate` | `replace` | `runs.cost_micros` and others |
| `/plan` | Object `items` (`id`, `text`, `status`) | `add`, `replace`, `remove` | `runs.plan` (schema `run_plan.v1`) |
| `/steps/<id>` | Step without `ordinal` | `add`; then `replace` on `status`, `title`, `detail`, `finished_at` | `run_steps` |
| `/followups/<message_id>/state` | `delivered`, `absorbed` | `replace`, forward only | `run_followups` |

The server rejects everything else with `400 validation_failed` (`errors[].code`
`patch_path_forbidden`, `pointer` to the operation). `run_steps.detail` is truncated to
`run.step_detail_max_bytes`. Above `run.max_steps_persisted` the server merges older
completed steps (03).

Rules of `patchRun` and the gateway op `run.update` (both call the same use case; M2-10,
`docs/decisions.d/M2-10.md` D-M2-10-1 to D-M2-10-7 and D-M2-10-14):

- Order of checks: the run is loaded and `run.update` is authorized (an unknown or invisible run
  gives `404 not_found`, another agent's run or a person or app as actor `403 forbidden`), then
  the static checks of every op, then the row is locked. A run that is no longer `queued`,
  `running` or `waiting_input` gives `409 conflict` with `reason` `run_not_active`, before the
  version is compared, so an adapter after a cancel learns that the run ended. Then a
  `base_version` other than `runs.version` gives `409 base_version_conflict` with the document in
  `current`, exactly as `getRun` answers it. A stored patch raises `runs.version` by exactly one,
  whatever the number of ops, and clears `stall_warned_at`.
- Set semantics: `add` and `replace` set the member, also when it is absent (so `replace` works
  on an absent `/model` or `/steps/<id>/finished_at`); `remove` of an absent member is a no-op.
  The ops allowed per path stay those of the table. An empty string in a text member stores no
  value, like `remove`. The server sends clients normalized ops: per effective change `add` when
  the member was absent, `replace` when it was present, `remove` when it was cleared, with the
  stored values as `getRun` encodes them (a step `add` carries the whole step with the server's
  `ordinal` and `started_at`); no-ops are dropped. One stored patch is one version step even when
  every op is a no-op.
- `errors[].code` values: `patch_path_forbidden` for a path or op outside the table and for an
  `ordinal` member in the value of a step `add` (pointer `/ops/<i>/value/ordinal`, the server
  assigns it); `invalid_format` at `/ops/<i>/path` for a step or message id that is not a UUIDv7;
  `patch_target_exists` for a step `add` with an id the run already has; `patch_target_missing`
  for a member `replace` on an unknown step, a follow-up the run does not have, or a
  `parent_step_id` that names no step of the run and no step added earlier in the same patch;
  `limit_reached` at the first step `add` when the run would keep more than
  `run.max_steps_persisted` steps and no step can be summarized. Display texts (`status_line`,
  `model`, step `name` and `title`, plan item `text`, `last_api_retry.error`) give the name of the
  violated text rule (`invalid_utf8`, `control_character`, `bidi_control`); `last_text_excerpt`
  and `detail` are agent output and are not text checked. A JSON `null` anywhere gives
  `invalid_type`, an unknown member `unknown_member`; `is_estimate` must be `true` and plan item
  ids must be unique (`invalid`).
- Cutting: `last_text_excerpt` keeps its last `run.excerpt_max_chars` runes, because a draft grows
  at the end. `status_line` keeps its first `run.status_line_max_chars` runes, in a patch and in
  `awaitRunInput`, and `finishRun` keeps the first `run.summary_max_chars` runes of `summary`: a
  longer text is shortened, never refused. Both texts travel in every `run.state_changed`
  (04 section 11.3 item 1), so no text of an adapter keeps a run from changing its state
  (`docs/decisions.d/AUD-srv-runs-01.md` AUD-RUN1/1 and AUD-RUN1/2). A `detail` above
  `run.step_detail_max_bytes` gets its string values shortened, the
  longest first, at a rune boundary, and the top-level member `truncated: true`; if it still does
  not fit, the stored value is `{"truncated": true}`. Numbers in a `detail` are stored and
  measured in plain decimal form without exponent (`1.5e-3` becomes `0.0015`), the form the
  database prints, so the limit bounds every read; numbers are never shortened. Equal input gives
  equal output.
- Summary step: after the step adds of a patch, while the run has more than
  `run.max_steps_persisted` steps, the server removes the finished step (`completed`, `failed`,
  `cancelled`) with the lowest ordinal that has no child step and counts it into one summary step:
  kind `status`, name `steps_summarized`, empty title, status `completed`, `detail`
  `{"summarized": {"count": <n>, "by_kind": {"<kind>": <n>}}}`, an id of the server and the lowest
  ordinal removed so far. Running steps and parents are never removed. The normalized ops carry a
  `remove` per removed step and the `add` of the summary step or the `replace` of its `detail`
  (and of its `ordinal` when it moves lower).
  Addendum of 2026-10-24 (run visualization, M2-51,
  [design note](../design/run-visualization.md) D-RV-6): there is one summary step per parent.
  A removed step is counted into the summary step whose `parent_step_id` equals its own (the
  root, a step without a parent, counts as one parent); a new summary step carries that
  `parent_step_id`. The removal order stays the lowest ordinal of the whole run. A finished step
  whose only child is its own summary step counts as a step without a child: it is removed
  together with that summary step, and both (the step itself plus the summary's `count` and
  `by_kind`) are counted into the summary step of its own parent; its summary step is not counted
  as a step of its own. So the steps of a finished subagent, workflow or job collapse upward and
  `run.max_steps_persisted` stays reachable; a patch fails with `limit_reached` only when running
  steps, their ancestors and the summary steps of those ancestors alone exceed the bound. Summary
  steps stored before this addendum stay as they are, at the root. Reason: the run graph (5.6)
  keeps its tree when old work is merged.
- `run.update` answers no frame on success; the adapter's next base is `base_version + 1`. A
  failure answers `error {op, code, detail, ref}` and keeps the connection; `detail` is
  `<pointer>: <code>` of the first field error or the `reason`, never a value. `GatewayError` has
  no `current`, so after `base_version_conflict` the adapter loads `getRun`.

### 5.4 Live box content

[01-product.md](01-product.md) designs the presentation; this table defines the data source.

| Display | Source | During the run | Collapsed |
|---|---|---|---|
| State | `state` | yes, as icon and word | yes |
| Wait reason | `state_reason` of a `queued` run (5.2.1), with the agent's `run_slots` and presence; for `slots_full` the runs that hold the slots, each a link to its thread when the reader may read it | yes, while `queued` | no |
| Duration | `started_at` until now, or `duration_ms` | yes, counted up locally | yes |
| Context in percent | `metrics.context_pct` | yes | no |
| Costs | `cost`, with "Estimate" as long as `is_estimate` for `organization`, "information only" for `personal` (10 12.2, addendum of 2026-11-01) | yes, growing with the adapter's `/cost` patches | yes |
| Backend badge | `billing_mode_used`, otherwise the configured mode | yes | yes |
| Current tool | latest step `tool_call` with `status = running` | yes | no |
| Last text | `last_text_excerpt` as a quote | yes | no |
| Plan | `plan.items` with status | yes | no |
| Subagents, workflows, background jobs | steps `subagent`, `workflow`, `background_job` (open ones and count) | yes | count |
| API retry | `metrics.last_api_retry` | yes, while set | no |
| Follow-ups | `followups` with state | yes | no |
| Stall | `stall_warned_at` set | notice "no movement since ..." | no |
| Summary | `summary` of the adapter (optional) | no | yes |
| Cause | `summary` of a `failed` or `cancelled` run, under the reason (addendum of 2026-10-30, R-AG-35) | no | yes, after the reason |

The box has a button "Graph" that opens the run graph of 5.6 (01 D14, M12); addendum of
2026-10-24 (run visualization).

After the end the box collapses to one line. The client builds the line from
`run.state_changed` (state, duration, number of steps per kind, costs) and the optional
`summary`, not from a finished sentence of the server. Reason: the line is translatable and
the same on all devices.

The live box anchor is a message with `kind = 'run'`, the agent as author, `origin = 'agent'`,
empty content. The server creates it in the same transaction as the run. This keeps the box
fixed behind the triggering message, even if the run never starts. The anchor triggers no
notification; "Answer ready" depends on the end of the run ([13-push-notifications.md](13-push-notifications.md)).

### 5.5 Stall, interruption, orphaned runs

| Situation | Detection | Consequence |
|---|---|---|
| No progress | run in `running` whose `runs.last_progress_at` is older than `run.stall_after` | set `stall_warned_at`, notice in the box; no state change |
| Adapter restarted | run missing from `active_runs` of the heartbeat for longer than `agent.presence_timeout` | `failed`, reason `interrupted` |
| Adapter gone | no heartbeat since `run.orphan_timeout` for a run in `running` or `waiting_input` | `failed`, reason `stale` |
| Agent offline at invocation | run stays `queued`, box shows "Agent offline, waiting" | after `run.queued_max_age`: `failed`, reason `agent_unavailable` |

The periodic job `runs.stall_check` (every `agent.presence_timeout`, 02 section 12.3) evaluates the
rows `interrupted` and `stale` on the last persisted heartbeat of the agent (`agents.last_heartbeat_at`
and `agents.reported_details.active_runs`, stored at most every `agent.heartbeat_persist_interval`):
a run in `running` or `waiting_input` is `interrupted` when that heartbeat does not list it in
`active_runs` and lies more than `agent.presence_timeout` after `runs.started_at`; it is `stale`
when the agent has no heartbeat or its last one is older than `run.orphan_timeout` and
`runs.started_at` is older than `run.orphan_timeout`. A heartbeat without the member `active_runs`
gives no `interrupted`. Only the persisted heartbeat is visible to the worker, so the comparison
"on every heartbeat" of 4.8 happens on the stored one (D-M2-09-20); `agent.heartbeat_persist_interval`
must be below `run.orphan_timeout` (start check, D-M2-09-21).

The row "no progress" (addendum of 2026-10-24, run visualization, M2-51, D-RV-9):
`runs.last_progress_at` is set to the server time by every successful `run.start` and by every
stored patch (the same `UPDATE` that raises `version` and clears `stall_warned_at`, D-M2-10-2).
`runs.stall_check` also sets `stall_warned_at` to the server time for every run in `running`
whose `last_progress_at` is older than `run.stall_after` and whose `stall_warned_at` is empty; it
raises `version` by one in the same `UPDATE` and the server sends `run.updated` with
`add /stall_warned_at` to the focused connections (04 11.3). A stored patch that clears the value
carries `remove /stall_warned_at` in its normalized ops. A run in `waiting_input` waits for a
person and is never marked. `stall_warned_at` is a member of the run document (`Run`) and of
`RunSummary`. Progress of the runtime without a change to the box reaches the server as a patch of
`/metrics/progress_events` (18.4, row `tool_progress`).

`runs.stall_check` also reconciles the deadlines whose job is scheduled once (`runs.queued_expiry`,
`runs.invocation_hold_timeout`, `runs.cancel_timeout`, `runs.wake_due`, D-AR-04-2) and may be lost:
a run whose cancel request is at least `agent.cancel_grace` old ends `cancelled` with
`cancel_timeout`, a `queued` run past `run.queued_max_age` fails with `agent_unavailable`, a held
invocation past its release time is released, a pending wake-up past its deadline expires and a
due `at` wake-up of a thread without an active run fires, each through the use case of its job,
which locks and decides again (AUD-Q01/26). A failure of one run or wake-up does not stop the
others; the job reports them all and is retried (AUD-Q01/25).

After `interrupted` and `stale` there is no automatic retry. The box shows "Run
interrupted" and a button "Send again", which puts a new message with the text of the
triggering message into the outbox. Reason: the runtime may already have caused side effects
before the crash; only the person decides whether to retry.

Handed-over turns (addendum of 2026-11-06, 18.19.3): the old runner sends no heartbeat after a
handover began, and the next runner adopts before its first heartbeat, so a handed-over run is
never missing from `active_runs` and never ends `interrupted`. After `interrupted` and `stale` a
recovery run that only informs the agent may follow (18.19.9, R-AG-17 as amended); it never
repeats the input.

`run.queued_max_age` limits how old a request may be when an adapter comes back after a
pause. Reason: a request that is executed surprisingly long after it was sent is worse than a
visible rejection.

### 5.6 Run graph and control room (data source)

Addendum of 2026-10-24 (run visualization, [design note](../design/run-visualization.md),
tickets M2-51, M4-39, M5-14). [01-product.md](01-product.md) designs the presentation (D10, D14,
M11, M12); this section defines the data and the derivation. The graph is computed from the run
document alone (`getRun`, `listRunSteps`, `run.updated`) by one pure function of
`packages/bothy_viz` that every app uses ([25-visualization.md](25-visualization.md), 7.1). The
server sends no graph of its own.

Derivation of the tree:

1. **Root.** The run is the root node: the agent as label, `state` as state, duration as in 5.4,
   `cost` with the rules of 5.4 (only for `organization`, "Estimate" while `is_estimate`),
   `stall_warned_at` as stall notice.
2. **Nodes.** Every step except kind `status` is a node. A step of kind `status` is a marker on
   the row of its parent (the root without a parent); the summary step `steps_summarized` (5.3)
   is a row "n steps summarized" under its parent.
3. **Parent.** A node hangs under the node of its `parent_step_id`, without one under the root.
   A `parent_step_id` that names a step the client has not received yet puts the node under the
   root until the parent arrives (a gap is healed by the client rule of 04 11.3 item 4).
4. **Merge rule.** A step `tool_call` with exactly one child of kind `subagent`, `workflow` or
   `background_job` is drawn as one node of that child's kind: label and state of the child, the
   tool name of the call as a subtitle, and the children of both steps as its children. With
   several such children the call stays a node of its own. Reason: the runner links a task to the
   tool call that started it (18.4); one node per started agent is what a person expects to see.
5. **Order and time.** Children in `ordinal` order. Every node has a bar from `started_at` to
   `finished_at`, or to now while it runs; the time axis starts at the run's `started_at` (before
   the start at `queued_at`).
6. **Node content.** Kind as an icon, `name` and `title`, `status` as color, icon and word (never
   color alone), duration, current tool (the newest child `tool_call` with `status = running`,
   counted after the merge rule; without one, the `detail.last_tool` of an open node, which the
   runner reports for a workflow agent, addendum of 2026-11-01), and for a node other than the root: tokens only from
   `detail.usage.tokens` and a cost only from `detail.usage.cost_micros` with
   `detail.usage.currency`, where the adapter reported them; the cost follows the rules of the
   root: only when the run's `billing_mode_used` is `organization` (5.4, 01 6.7), and always with
   "Estimate", because it is no booking. The client never estimates a share of the run cost.
7. **Limits.** The server bound is `run.max_steps_persisted` (5.3). A node with more than
   `ui.livebox_visible_steps` finished children shows the newest of them and one row "n earlier
   steps" that expands on demand; a running node and every ancestor of a running node are never
   collapsed.
8. **Live.** While the thread of the run is in focus, the client applies `run.updated` to the
   document and computes the graph again; a finished run shows its final graph.

`run_step_detail.v1` members `last_tool` and `phase` (optional texts, set by the Claude Code
runner for a workflow agent: the name of the tool it ran last and the title of its workflow phase;
addendum of 2026-11-01, FEAT-topology-agent-tree). `run_step_detail.v1` member `usage` (optional,
set by an adapter for a step of kind `subagent`, `workflow` or `background_job`): object with the optional members `tokens` (integer),
`tool_uses` (integer), `duration_ms` (integer), `cost_micros` (integer) and `currency` (text,
required with `cost_micros`). Display only; it is no booking and is not part of costs (10).

Control room ("Running now" with cards, 01 D10, M11): the list comes from `listActiveRuns`
(`run.overview.read`, filtered by `run.read`) and stays current through `run.state_changed`.
For the cards visible on the screen the app puts their threads into the `focus` member
`background_thread_ids` (04 6.2), within `sync.max_focused_threads` together with the threads it
already shows (04 11.3); a run graph opened from a card does the same for its thread. `idle` keeps
following the window state (15 section 10), so the cards make nobody "Active in the thread" and
do not change "Desktop active" (13 4.4). Those cards show the current tool, open subagents,
workflows and background jobs, and the stall notice from the document. Other cards show the
`RunSummary` with the note "live details paused"; their stall notice is `stall_warned_at` as of the
last `listActiveRuns` load (the marking changes no state, so no `run.state_changed` carries it),
and it becomes live as soon as the card gets a focus slot. Stop as before only where `run.cancel` is allowed.

Permissions: no new action. The graph needs exactly `run.read`, the control room
`run.overview.read`, Stop `run.cancel` (05 4.10).

### 5.7 Retry of a failed or cancelled run

Addendum of 2026-10-30 (R-AG-37). A run that ended `failed` or `cancelled` (for example
`adapter_error` because the forum had no project folder yet) can be started again for the same
triggering message, so the person does not have to write the message again: `retryRun`
(`POST /runs/{run_id}/retry`, [06](06-api.md)).

1. Only the newest run of its thread (`queued_at`, then `id`), only `trigger_kind = message`, only
   `failed` or `cancelled`; otherwise `409 invalid_state_transition`. An unknown run, or one the
   caller may not read (`run.read`), is `404`.
2. Rights: those of triggering. `agent.invoke` for the caller on the run's thread with the run's
   agent, the mention of the triggering message (`MentionsAgent`) and, for a run in the auto thread
   of a main-thread message, the main-thread mention rule (`NewThread`); a denial is
   `403 agent_invocation_denied` with `reason` and is audited like every denial of
   `agent.invoke`. A run of the thread's fixed operator that is no longer allowed in the channel
   (3.4 step 4a) is refused with `reason = operator_not_in_channel` before that check.
3. The new run is opened like an acceptance (3.4 step 7): same thread, same agent,
   `triggering_message_id` of the old run, `triggered_by` = the caller, a new live box anchor,
   `run.state_changed`, `trigger_state = received` on the message, and `agent.invocation` (held
   while an attachment of the message is not final, 12 section 10), whose `triggered_by` is the
   caller as in the run and the token, not the author of the message. The old run stays as it is.
4. Idempotent: when the newest run of the thread is already a run of the same agent for the same
   message (an earlier retry), the answer is that run and nothing is written; a repeated request
   with the same `Idempotency-Key` gets the stored answer (06 7).
5. The apps show "Retry" on the line of a `failed` or `cancelled` run that is the newest run of
   its thread ([01](01-product.md) 6.2); after `interrupted` and `stale` they keep "Send again"
   for the person who triggered (5.5), because the runtime may have caused side effects. Retry is
   no automatic retry: the person decides each time.

### 5.8 Wake-ups and autonomous inputs

Addendum of 2026-11-06 (stage AR, [ADR 0077](../adr/0077-autonomous-runs-wake-ups-and-turn-handover.md)).
A wake-up is a server record that later continues a thread without a new message: it starts a
wake run (`trigger_kind = 'wake'`) or, when the thread's run is still active, delivers a wake
input into it. The runner side (how an agent asks, how host conditions are checked, recovery and
usage-window wake-ups) is 18.19.

Build state: the server side of this section is built (AR-04), the clients show it (AR-08). The
runner side is not built yet (AR-05 to AR-07, [PLAN](../PLAN.md) section 22): no runner reports
`wakes`, the Claude Code runner refuses an `agent.invocation` with `trigger_kind = 'wake'`
(`trigger_kind_unsupported`), and so no wake-up is created and no wake run starts today. A thread
continues only when a person writes.

#### 5.8.1 Record

`run_wakes` (03 4.8) holds per wake-up: agent, thread, the run that asked for it
(`source_run_id`), the person on whose behalf it runs (`triggered_by` of the source run), kind,
condition, a short label written by the agent, the reason (`agent`, `recovery`, `usage_limit`),
`not_before` (at least creation plus `run.wake_min_delay`), `deadline`, state (`pending`, `fired`,
`cancelled`, `expired`, `refused`, `failed`), the reason of the last state change, and the run or
wake input it produced. For `pr_checks` it also stores the head commit of the pull request at
creation. The deadline of a `usage_limit` wake-up is at most `run.wake_max_wait` after its
`not_before` (not after its creation), so a weekly window that resets close to the limit still
fires; for every other reason it is at most `run.wake_max_wait` after creation, and a
`not_before` later than that is `400 validation_failed` with `invalid` on `/not_before`, because
such a wake-up could only expire.

| Kind | Condition | Evaluated by | Allowed when |
|---|---|---|---|
| `at` | a time | server job `runs.wake_due` | always (within 5.8.6) |
| `pr_checks` | repository and pull request number; fires when the current head has checks and none is pending | runner, with the host user's `gh`, read only (18.19.8) | the source run's person is an owner of the instance; no tool class is required |
| `command` | a command line run in the turn's working folder; fires on exit code 0 | runner, each execution only after `run.wake.check` allowed it (18.19.8) | tool class `host` (SR2) at create and before every execution |

`pr_checks` is for owners only because it reads GitHub with the owner's `gh` login; a run of
another person could otherwise read any repository the owner can read. A refused create says
`pr_checks_owner_only`.

#### 5.8.2 Operations

| Operation (action) | Caller | Effect |
|---|---|---|
| `run.wake.create` | adapter with the agent's token, only for an active run of that agent in that thread | creates a wake-up with reason `agent` (from `bothy-wake`) or `usage_limit`; a `usage_limit` request carries the run's outage number as idempotency key, so a repeated request of one outage updates its pending wake-up (`not_before`) and a new outage gets its own, bounded by `run.usage_wake_max`; a refused create stores nothing, except a request the SDK outbox sent later (`deferred: true`, 18.19.8), which is stored directly in state `refused` with the reason so that 5.8.4 posts the note and notifies the person |
| `run.wake.recover` | adapter with the agent's token | creates a wake-up of kind `at` with reason `recovery` or `usage_limit` for an ended source run of that agent and thread in state `interrupted`, `stale` or `failed`, at most one per source run and reason (idempotency key); with `usage_limit` it changes nothing and answers the pending wake-up while a `usage_limit` wake-up of an outage of that source run (from `run.wake.create`) is pending, whatever end the source run reached, so one outage never gets two wake-ups (issue 567); a source run that has not ended is refused with `run_not_ended` and nothing is stored; a source run that ended `cancelled` or `completed` gets no recovery run: the wake-up is stored directly in state `refused` with the reason `run_not_failed`, so 5.8.4 posts the note and notifies the person (18.19.9, issue 567) |
| `run.wake.list_pending` | adapter | the agent's pending wake-ups of every kind; called at start and after every reconnect |
| `run.wake.check` | adapter with the agent's token | before every execution of a `command` check and every read of a `pr_checks` check: allow, or end the wake-up (5.8.3) |
| `run.wake.fire` | adapter | fires a `pr_checks` or `command` wake-up with a short result text, or ends it `failed` with the reason after `runner.wake_check_failures` |
| `run.wake.cancel` | the agent, the person of the wake-up, or a person with `manage` on the channel | ends a pending wake-up `cancelled` |
| `run.wake.read` | a person who may read the thread | the thread's wake-ups for clients |
| `run.launch.check` | adapter with the agent's token | the checks of 18.19.6 before a launch by a runner that did not accept the run |

Every call of these actions that passes authorization is audited (`audit: always` in
`docs/spec/actions.yaml`), also one that answers without effect: a repeated `usage_limit` request
that moves nothing, a repeated recovery, a repeated skip report of `run.wake.fire` and the cancel
of a wake-up that already ended write an allow entry with `no_change: true` (06 2 "No effect"), and
the repetition of a refused outage writes its deny entry again (AUD-Q01/2).

The durable event `run.wake_changed` (payload: wake-up id, thread, state) goes to the clients of
the thread and to the adapter inbox of the wake-up's agent, so a runner learns of new, cancelled
and expired wake-ups between reads. The actions, columns and the event enter the catalogue with
AR-04 (07 2.14).

#### 5.8.3 Firing, wake inputs and checks before host executions

Firing re-checks everything a new run needs at that moment, as for a human message: the person
still has `trigger` on the agent in the channel (3.4), the agent is still allowed there, the
channel is neither archived nor read-only, the billing mode rules of 10 (I1 to I5), and the
autonomy rules of 5.8.6. A fired wake-up with no active run in the thread creates a run with
`trigger_kind = 'wake'`, `triggering_wake_id` and `triggered_by` of the source run; it is
delivered, tokened, billed, shown and stopped like every run, and the runner resumes the thread's
session with `--resume` (section 9). Its first input names the wake-up's label, reason and result.

A wake-up that fires while the thread has an active run is a wake input when that run's
`triggered_by` is the wake-up's person: the server delivers `agent.wake_input` over the follow-up
channel (04 15.4) with a token whose `trigger_kind` is `wake` and that carries `run_id`,
`thread_id`, `wake_id` and `sub` (the wake-up's person); there is no message and no author. The
runner writes the input line (label, reason, result text) only when the token is valid and not
expired, `trigger_kind` is `wake`, `run_id` and `thread_id` match the active run, `wake_id` is the
delivered wake-up, `sub` equals the run's `triggered_by`, and billing mode and tool class match
(`compare_actual`). Otherwise it skips the input (log code `wake_input_check_failed`) and reports
the skip, and the server puts the wake-up back to `pending`, so it fires after the run as a wake
run. When the active run belongs to another person the wake-up stays `pending` until that run
ends. The checks of 5.8.6 run at fire time on both paths, and a wake input counts as one
autonomous input exactly like a wake run. At most one run per thread stays true (R-DM-14).

Before every execution of a pending `command` and every `gh` read of a pending `pr_checks`, the
runner calls `run.wake.check`, and the server checks the current state: the wake-up is still
`pending`; its person still has `trigger` on the agent in the channel and the agent is still
allowed there; the channel is neither archived nor read-only; for `command`, the agent's
`tool_class` is still `host` and SR2 holds for that person as at a delivery; for `pr_checks`, the
person is still an owner. Any failed check ends the wake-up `refused` with the reason of the
failed check (for example `capability_missing`, `agent_not_reachable`, `channel_read_only`,
`tool_class_owner_only`, `dev_environment_not_ready`, `tool_class_mismatch`,
`pr_checks_owner_only`), an audit entry naming the check and the wake-up, the note of 5.8.4 and a
notification (13); the runner logs `wake_check_refused` and does not run the check. A refused fire
ends the same way, so a refusal looks the same whether a check or the fire found it.

#### 5.8.4 Visible ends

Every end other than `fired` posts a `system` message in the thread (it never triggers, 3.2) that
names the label and the reason, for example "Wake-up 'CI of #123' expired after 7 days" or
"Wake-up refused: you no longer have the right to trigger this agent here". `refused`, `expired`
and `failed` also notify the wake-up's person (13). A cancel by a person posts the note without a
notification. The job `runs.wake_due` fires due `at` wake-ups and ends wake-ups past their
`deadline` `expired`.

#### 5.8.5 Delivery to the runner

A runner learns pending wake-ups from `run.wake.list_pending` at start and after every reconnect
and from `run.wake_changed` in between; a hosted agent's wake-ups come through that agent's
connection (18.18). A wake run is delivered as `agent.invocation` like a message run; the run
context names the wake-up instead of a triggering message. A wake run waits for an offline runner
like every run (`run.queued_max_age`).

#### 5.8.6 Who may run on alone, and how far

An autonomous input is a wake run, a wake input, or a recovery or usage-window wake-up. It is
allowed when the source run's person is an owner of the instance, or when the channel has
`allow_autonomous_runs` (03 `channels`, default `false`, changed with `manage`). The server checks
this at create and again at fire time; a refusal says `autonomous_not_allowed`.

- Chain count, kept per thread and person (`run_autonomy`, 03 4.8): consecutive autonomous inputs
  since that person last triggered a run that is not a wake run or wrote a follow-up in the
  thread. Only such a run or follow-up of that person resets it, so another person's message never extends an owner's chain.
  When it reaches `run.autonomous_chain_max` (`0` means no chain cap), the next wake-up ends
  `refused` with the reason `autonomous_chain_max` and a note that a reply of that person
  continues.
- Idle count, kept the same way: consecutive autonomous inputs that ended without a tool call
  other than `bothy-wake` and without starting a background task. The runner reports the idle
  flag per input with `run.update` as a patch of `/metrics/autonomy_last` (`{input, idle}`, 03
  `runs.metrics`; the server counts each distinct `input` once): at the `result` that ends a wake
  input's turns, at the end of a wake run's first turn, and at the end of a notification turn. When the count reaches
  `run.autonomous_idle_max` (minimum 1, cannot be switched off), the chain ends with the reason
  `autonomous_idle_max` and a note, also when the chain cap is `0`, and the server refuses further
  wake inputs into the held run.
- Notification turns of a held process (a turn the CLI starts after a background task ended) are
  no autonomous input and do not count in the chain; such a turn counts in the idle count when it
  made no tool call other than `bothy-wake` and starting background tasks, and one that does other
  work resets it. When the answer to that patch carries `autonomy_cap_reached`, the runner closes
  stdin at that turn's `result` and the thread gets the note.
- Every wake-up fires no earlier than `run.wake_min_delay` after it was created, also `--at` in the
  past, `--after 0` and a `command` that succeeds at once; the first check of `pr_checks` and
  `command` happens no earlier either.
- Pending wake-ups per thread are capped by `run.wake_max_pending`; a further create is refused
  with the reason `wake_max_pending`.

Two threads that wake each other through shared files or a pull request each count their own
chain; the idle count stops them when they do nothing else, the chain cap otherwise.

## 6. Trigger state (`trigger_state`)

| State | Meaning | Set at |
|---|---|---|
| `received` | Server has accepted it, run `queued` or follow-up created | acceptance (3.4 item 7) |
| `queued` | Invocation delivered to the adapter, start pending | first successful delivery of `agent.invocation` (04 section 15.3) |
| `working` | Run is running (also `waiting_input`) | `run.start` |
| `done` | Run `completed` | `run.finish` |
| `failed` | Rejection or run `failed` | acceptance, delivery or end of run; reason in `trigger_state_reason` |
| `cancelled` | Run stopped | end of run with `cancelled`; reason in `trigger_state_reason` |
| `followup_delivered` | Follow-up handed over to the runtime | adapter reports `delivered` |

Reason for separating `received` and `queued`: if the agent is offline, the person sees "Server
has it, agent not yet". Reason for the new value `cancelled`: a stopped run is not an
error; a red error icon after a deliberate stop is misleading.

```mermaid
stateDiagram-v2
    [*] --> received: accepted
    [*] --> failed: rejected at acceptance
    received --> queued: delivered to adapter
    received --> failed: delivery rejected or too old
    received --> cancelled: stopped before delivery
    queued --> working: run.start
    queued --> failed: adapter rejects
    working --> done: completed
    working --> failed: failed
    working --> cancelled: cancelled
    received --> followup_delivered: handed over as follow-up
    followup_delivered --> received: follow-up moves to the follow-on run
    followup_delivered --> failed: follow-up refused as trigger of the follow-on run
    received --> cancelled: follow-up discarded after a stop
    followup_delivered --> cancelled: follow-up discarded after a stop
```

Transitions of a follow-up message (M2-11; every change goes through `Messages.SetTriggerState`):

| Moment | `trigger_state` | `trigger_state_reason` |
|---|---|---|
| accepted as follow-up | `received` | |
| refused at acceptance | `failed` | the acceptance mapping of 3.5 |
| first leaves `queued` by the adapter's patch | `followup_delivered` | |
| refused at delivery | `failed` | the delivery mapping of 5.2 |
| discarded at the end after a stop | `cancelled` | `user_cancelled` |
| trigger of the follow-on run | `received`, then as any run trigger (`queued`, `working`, `done`, ...) | |
| moved to the follow-on run | `received` | |
| refused as trigger of the follow-on run | `failed` | the delivery mapping of 5.2 |
| message deleted | unchanged | |

Every change writes `message.updated` (durable). The client shows icons of the design system,
no emoji ([01-product.md](01-product.md)).

## 7. Follow-ups during a run

A message that under 3.4 would trigger the agent of the active run becomes a follow-up
(`run.followup.create`, 3.4 item 6; 05 section 5 item 7 speaks of "the triggering").
`agent.followup` passes `agent.invoke` for the author of the follow-up immediately before every
delivery; a denial sends nothing and sets the follow-up message to `trigger_state = failed` with the
reason, but leaves the run unchanged, because the run's own trigger was checked for its own
invocation and another person's follow-up must not end it (M2-08). A
message without triggering (no `trigger`, mention rule not met) stays a normal
message and reaches the agent only as context of the next run. Reason: a channel with a
mention requirement should not push conversations between people into a running turn.

| Effective feature | Behavior |
|---|---|
| `followups = steer` | Server sends `agent.followup` with a token. The adapter passes the text into the running turn and reports `delivered`, then `absorbed`. |
| `followups = queue` or none | Server sends nothing. The follow-up stays `queued` and becomes `deferred` at the end of the run (04 section 15.4 item 4). |

At the end of the run:

| End | Follow-ups in `queued` or `delivered` without `absorbed` |
|---|---|
| `completed`, `failed` | `deferred`; the first becomes the triggering message of a new run, the others its follow-ups (04) |
| `cancelled` with `user_cancelled` | `discarded`; the message shows "not processed, run stopped" and a button "Send again" |
| `cancelled` for another reason | `deferred` |

Reason for `discarded` after a stop: whoever stops wants nothing more to happen; an
automatically following run would be a surprise. After an error, in contrast, the follow-ups are
new, unprocessed requests.

Confirmation to the person: `trigger_state = followup_delivered` at `delivered`, and the box
shows per follow-up "waiting", "handed over", "absorbed" or "comes in the next run". A
follow-up to a run in `waiting_input` is the answer to the open question: the adapter
hands it over and restarts the run with the follow-up's token (`run.start`, 5.1). The adapter
acknowledges such an answer like every other follow-up: `delivered` when it handed the answer to
the runtime, `absorbed` once the runtime took it. An answer it did not hand over stays `queued`
and falls under the table above. Without the acknowledgement the end of the run would defer an
answer the turn took already and start a follow-on run with the same text (addendum of
2026-11-11, AUD-plugin-hermes-adapter-01). For the same reason an `absorbed` goes out before the
end: while the server did not answer its patch, the adapter sends that patch again in front of
every try of `run.finish` and keeps the run until then. A patch the server refuses never holds the
end, and neither does any other unsent change of the live box (D-HAF-13).

Control commands (section 10.1) are never follow-ups.

Rulings of the build (M2-11, `docs/decisions.d/M2-11.md` D-M2-11-2 to D-M2-11-8):

- Acceptance: the acceptance reads the active run of the thread with its row lock before the
  decision, so the run cannot end before the follow-up is stored; `run.followup.create` is decided
  for the author with the facts of `agent.invoke` (a person without `trigger` and without mention
  gets no answer, as in 3.4). An allowed follow-up is one row `queued` in `run_followups`,
  `trigger_state = received` and one step of `runs.version`; the run's state, `invocation_jti` and
  billing mode do not change.
- Mode: the effective capability is read once at acceptance. With `steer` the server writes
  `agent.followup` while the run is `queued`, `running` or `waiting_input`; with `queue` or without
  the capability it writes it only to a run in `waiting_input`, because the follow-up is then the
  answer and only the token of its delivery resumes the run. A follow-up written with `queue` while
  the run was `queued` or `running` is not delivered later, even if the run then waits for input.
- Acknowledgement: the adapter's patch moves a follow-up forward only: `queued -> delivered`,
  `queued -> absorbed`, `delivered -> absorbed`; the same state again is no change; every other move
  gives `409 invalid_state_transition` and the whole patch is not stored. The first move out of
  `queued` sets `trigger_state = followup_delivered`.
- Delivery: `agent.followup` is delivered only while its row belongs to the run in `queued` or
  `delivered` and the message is not deleted; otherwise it is skipped without check, token or audit.
  A denial at delivery sets the row `discarded`, raises `runs.version` and sets `trigger_state =
  failed` with the reason; the run stays.
- End of the run: open follow-ups whose message is deleted become `discarded` without a
  `trigger_state` change. After `cancelled` with `user_cancelled` the rest become `discarded` with
  `trigger_state = cancelled` and the reason `user_cancelled`. After every other end they become
  `deferred` in ascending `thread_seq`; the first one whose author still passes `agent.invoke` (the
  check of the delivery for that author, without an active run, audit stage `run_end`) triggers the
  follow-on run and stays `deferred` on the ended run; the rest move to the follow-on run as
  `queued` with `trigger_state = received` and, with `steer`, get `agent.followup` after its
  `agent.invocation`. A refused candidate becomes `discarded` with `trigger_state = failed`.
- A deleted follow-up message in `queued` or `delivered` becomes `discarded` at once and raises
  `runs.version`; deleted content never triggers a run.
- Every server-side change of a follow-up of an active run (acceptance, refused delivery, deletion)
  raises `runs.version` without `run.updated`; the next frame of the run reaches focused clients as
  a snapshot (5.4).

Wake inputs (addendum of 2026-11-06, 5.8.3): a wake-up that fires into an active run of its
person reaches the turn over the follow-up channel as a wake input with its own token and checks;
it has no message and no author and counts as an autonomous input.

## 8. Stop

Ways: button "Stop" in the box, built-in command `/stop`, revocation of permissions (04 section 8.3),
disabling of the agent or of the triggering person, deletion of the triggering message.

Deleted content never triggers a run (7), so the deletion of the triggering message of an active
run (by its author or a moderator; also when the run lives in the new thread of an `auto_thread`
channel) withdraws the request and takes the path of a stop by a person
in point 2, without the check of point 1 (`message.delete` was authorized): a `queued` run, also
one whose `agent.invocation` is held (12 section 10), ends `cancelled` with `user_cancelled` at
once; a `running` or `waiting_input` run gets `run.cancel_requested` with `user_cancelled` and the
job `runs.cancel_timeout`. `requested_by` names the principal who deleted the message
(AUD-Q01/1).

1. `run.cancel` checks `trigger` and (triggering person of the run or `manage`) (R-AZ-07).
2. A run in `queued` ends `cancelled` with `user_cancelled` at once, and the server writes
   `run.cancel_requested` to the agent as well, because the core contract keeps no delivery marker
   on a run: an adapter that never got the invocation ignores the request, one that holds it drops
   it, and its later `startRun` gets 409 `already_started` (D-M2-09-12). For a run in `running` or
   `waiting_input` the server writes `run.cancel_requested` to the agent and schedules the job
   `runs.cancel_timeout` at now plus `agent.cancel_grace`; the state stays until the adapter
   reports `cancelled` or the job ends the run. A loss of `trigger` by the starter (04 section 8.3)
   takes the same path with `access_revoked`, `user_disabled` or `channel_read_only`, also for a
   `queued` run; a disabled agent's runs end `cancelled` with `agent_disabled` at once (2.1).
   The server stores the first request that does not end the run at once (`runs.cancel_requested_at`
   and `cancel_reason`, 03): a further request of that run, by any way, writes no second
   `run.cancel_requested` and no second job, and `cancelRun` answers it as before with an audit
   entry `no_change` (AUD-Q01/24). While the request stands, `awaitRunInput` is 409
   `invalid_state_transition`; patches stay allowed until the run ends, so the adapter can still
   show its stop in the box.
3. The adapter ends the turn (Hermes: `/stop` via `handle_message`, after which Hermes reports
   `on_processing_complete` with `CANCELLED` and calls the model no further, and the background
   work of the run is cancelled, 17.12; Runner: SIGINT, 18.6) and reports `run.finish` with
   `cancelled`. When the run has a stored request, the server stores the request's reason, also
   when the adapter reports another one (one Info line); a `cancelled` without a request keeps the
   reported reason (an adapter's own stop, for example `adapter_stopped`).
4. Without a report within `agent.cancel_grace` the server sets `cancelled` with `cancel_timeout`. It
   rejects later patches of this run (04 section 15.5).
5. Open components of the run become `disabled`; follow-ups are handled according to section 7.

## 9. Agent session per thread

### 9.1 Lifecycle

Per thread there is at most one current session (`agent_sessions.is_current`). The
payload of `agent.invocation` contains `session`:

| `session.mode` | Situation | Adapter does |
|---|---|---|
| `new` | no current session, or one with `started = false` | create an external session (if a reference exists, with exactly that one) and report the reference |
| `resume` | current session, already used by this adapter | continue session `external_session_ref` |
| `bind` | current session with `started = true`, but no run in it yet (rebinding, import) | take over the session like `/resume` of the runtime, report the result (9.5) |

Flow for `new`: if the adapter knows the reference before the start (Runner: UUID assigned in advance),
it reports it in `run.start`; the server creates the row (`is_current`, `started = false`) and
sets `runs.agent_session_id`. If the reference only comes into being in the runtime (Hermes: session ID),
the adapter leaves it out of `run.start` and reports it with `agent_session.report` as soon as it
exists; the server creates the row at this report (04 section 15.3, 05
`agent_session.report`). As soon as the runtime confirms the session
(Runner: `system/init` with `session_id`), the adapter reports `started = true`. If the first
turn fails before that, `started = false` remains; the next run again gets `new` with the same
reference (Runner: again `--session-id` with the same UUID).

In the payload of `agent.invocation` (4.4) `session.mode` is the member `session_mode` and the
session row is `agent_session`; `new` without a row has no `agent_session`. The mode follows from
the row: no row gives `new`; a row with `started = false` gives `new` with the row; a started row
that a started run already used gives `resume`; a started row that no started run used gives
`bind`. The invocation records its row in `runs.agent_session_id` of the new run, so the run keeps
the row it was invoked with. A command run (10.4) decides its session in the same way.

Attach at `run.start` (`queued -> running`; `waiting_input -> running` keeps the run's row):

1. A guest run attaches nothing; a reference in `run.start` is ignored.
2. The run was invoked with a row: it keeps that row unchanged, even if the reference or model in
   `run.start` differ and even if a reset or a rebind ended the row while the run was queued (a
   session switch during an active run leaves that run on its row, 9.2 and 9.4). A change of an
   existing row comes only through `agent_session.report`, so the `version` the adapter got with
   the payload stays valid for its first `If-Match`.
3. The run was invoked without a row and a reference is given: the most recent row of this thread
   and agent with that reference is attached unchanged; otherwise the server creates a current row
   with the reference, `model` and `started = false`. A new row starts at version 1 (03). A row
   bound while the run was queued is not attached: it is the session of the next run.
4. No row and no reference: nothing is attached; the first `agent_session.report` creates the row.

`runs.agent_session_id` is written in the same transaction. The reference is checked as in 9.4
point 1; an invalid one gives `400 validation_failed` with pointer `/external_session_ref`.

### 9.2 New session (`/new`)

`agent_session.reset` ends the current session (`ended_at`, `end_reason = 'reset'`) and
writes `agent_session.changed`. The next run gets `session.mode = new`. If a run is in progress,
the reset waits until it ends (the command answers "after the run").

Without a current session the answer is `409 conflict` with `reason` `no_current_session`:
there is nothing to end. A reset during an active run ends the current row at once and leaves
the run alone: the run keeps `runs.agent_session_id`, its reports still reach that row, and the
next run gets `new`. This is how "waits until it ends" is built (03 has no column for a pending
reset); the visible effect is the same.

### 9.3 Previous sessions

Ended rows of the same thread are the previous session history (`agent_session.read`):
reference, model, costs, time span, end reason. The console shows them in the right
session column ([01-product.md](01-product.md)).

### 9.4 Rebinding (`/resume`)

`agent_session.bind` binds an existing external session to the current thread. Body:
`external_session_ref`, `expected_current_session_id` (missing if the thread has no session yet), `take_over` (bool).

1. Check: `trigger` and `agent.invoke` on this thread; if the reference is current in another
   thread, also there, and `take_over` must be set, otherwise `409 conflict` with `reason`
   `session_bound_elsewhere`. The other thread is the second target of the action
   (07 4.2): `authz` checks visibility and the same requirement there; an invisible other thread
   gives `404 not_found` with exactly the body and headers of an unknown thread ID. Order: load
   the thread and its operator, find the thread in which the operator's reference is current,
   authorize on both, check the body, then the `take_over` rule, then the transaction.
   `external_session_ref` (also in `agent_session.report` and `run.start`) is not empty or only
   white space (`required`), is display text (`invalid_utf8`, `control_character`,
   `bidi_control`) and has at most `agent.session_ref_max_bytes` bytes (`too_long`); it is
   stored exactly as sent. `model` follows the pattern of `default_model` (2.2).
2. One transaction, compare-and-swap on `agent_sessions.version`: the old current row of this
   thread ends (`rebind`); on takeover the row in the other thread ends as well (`rebind`);
   new row with `started = true`.
3. If `expected_current_session_id` does not match, `409 conflict` with `reason` `session_changed`;
   nothing changes. (`412 version_conflict` belongs to `If-Match`, 06 section 5.) Race: the
   transaction locks the current rows of both threads in ascending `id`; if the other thread's row
   is no longer current, the bind continues without a take-over. If the new row cannot be
   inserted because the thread got another current row or the reference became current in a third
   thread meanwhile, the answer is `409 conflict` with `session_changed` or
   `session_bound_elsewhere` and nothing changes. Of two concurrent binds with the same
   `expected_current_session_id` exactly one succeeds.
4. Audit entry (05: `agent_session.bind` with audit).

The next run gets `session.mode = bind`.

The apps offer `/resume` only for the earlier sessions of the open thread and send no `take_over`
(AUD-PKG-P01/12): entering a reference of an external session and taking over a session of another
thread are reached through the API only.

### 9.5 Import binding and fail open

For an imported thread with a previous session, the import creates a previous reference
(`is_current = false`, `started = true`, `end_reason = 'import'`, optional
`cost_baseline_micros`; [22-import-migration.md](22-import-migration.md) section 9, 03
`agent_sessions`). The takeover happens at the first triggering:

1. If the thread has had no current session since the import, the server creates, in the transaction of the
   run, a current row with the same `external_session_ref` and `started = true`
   (compare-and-swap via the partial indexes in 03; exactly one of two concurrent triggerings
   binds). Audit `agent_session.bind`, event `agent_session.changed`. The run gets
   `session.mode = bind`.
2. The adapter takes over the session with the means of the runtime (Hermes: `/resume <session ID>
   --all` via `handle_message` for the adapter's admin sender, 17.4, onto the live end of a
   compression chain; Runner: `--resume`).
3. It reports `agent_session.report` with `If-Match` and the reference actually used.
4. Fail open: if the old session does not exist in the runtime, the adapter starts a new one and
   reports it with `bind_failed: session_missing`. The server ends the bound row
   (`end_reason = 'rebind'`), creates the new one and writes exactly one system message into
   the thread. The system message has `system_code` `agent_session.resume_failed` and the run's
   agent as author, and it does not reopen a closed thread (03 `messages`, R-DM-42). If a reset or
   rebind ended the bound row during the run, the new row is created already ended, with the same
   `end_reason` and `ended_at` now, so that decision stays in force (03 `ended_at`: "or was never
   current"). The new row starts at the version of the bound row plus one, so a concurrent
   duplicate report with the old `If-Match` fails and the line is written exactly once.
   `bind_failed` without a started session row of the run gives `409 conflict` with
   `reason` `session_not_bound`. The run continues; the box shows once "Previous session not found, new
   session started". Reason: a missing history must not block continuing the work. The adapter
   of Hermes takes this path without sending `/resume` also for a session that ran a turn in
   another thread of the same gateway process since that process started (17.4, D-HERMES-MAIN-4).
5. An import row is bound only as long as the thread has had no current session since the import;
   a later `agent_session.reset` never binds again.

## 10. Slash commands

### 10.1 Built-in commands

These names are reserved; `command.register` rejects them with `409 conflict` and `reason`
`command_name_reserved`.
They never go to a model as a prompt (control commands).

| Command | Effect | Action |
|---|---|---|
| `/stop` | stop the active run | `run.cancel` |
| `/status` | open run and session details in the client; no server call except reads | `run.read`, `agent_session.read` |
| `/new` | new session | `agent_session.reset` |
| `/resume` | bind an external session, with a selection (the apps offer the earlier sessions of the thread, 9.4) | `agent_session.bind` |
| `/title` | set the title (source becomes `manual`) | `thread.title.update` |
| `/close` | thread done | `thread.close` |
| `/team` | `add`, `remove`, `list` and `stop` of a team channel (3.9; addendum of 2026-11-21) | `team.update`, `team.read`, `team.stop` |

A fixed word such as "done" in the text does not close a thread. Reason: otherwise words in running
text trigger actions unintentionally; the command and the button are unambiguous. The displayed names and
descriptions are translated; the identifier stays English.

### 10.2 Registration

When connecting, the adapter reconciles its complete command list in one request. The
server creates, changes and removes; every change is a `command.register` or
`command.remove` with an audit entry and `command.changed`. Fields according to 03 (`commands`):
`name`, `description` (up to `command.description_max_chars`, translatable as a map by language),
`options` (`command_options.v1`), `scope_kind` and target, `required_level`, `control`.

- Scope only on targets that the agent operates or on which it has `write`.
- At most `command.max_per_principal` commands per agent or app.

The API has no operation for the whole list yet, so the SDKs reconcile command by command
(D-M2-29-12, D-FIX-COMMAND-RECONCILE-LIMIT): they remove undeclared commands first, because these
count towards the limit, then register missing and update changed ones. A command the server
refuses is logged and skipped; after `limit_reached` nothing more is registered.

Rules of the register (M2-16, docs/decisions.d/M2-16.md, D-M2-16):

- Target rule of `command.register`: `instance` needs nothing further; a space must be visible to
  the owner (else `404`) and the owner its default operator or with effective `write` on it (else
  `403 forbidden`, `level_insufficient`); a channel must exist, not be a dm channel and be readable
  (else `404`), and the owner needs effective `write` on it, the operator rule included (else
  `403`). On an update the rule checks the new scope only.
- `command.max_per_principal` counts the live commands of the owner; registrations of one owner
  serialize on its `principals` row. Beyond the limit: `400 validation_failed` with pointer empty
  and code `limit_reached`. Removed commands do not count.
- A built-in name of 10.1 answers `409 conflict` with `reason: command_name_reserved`, also on an
  update; a name the owner already uses on the same scope target answers `409 conflict` without a
  reason. The unique index treats the empty scope target of `instance` as equal
  (`NULLS NOT DISTINCT`).
- Definition: `description` is a plain string with at least one character that is not white
  space, without control and bidi characters (SEC-IN-4), at most `command.description_max_chars`
  characters; the translation map is not built. `scope_kind` is `instance`, `space` or `channel`;
  `scope_id` is absent for `instance` and required otherwise. Defaults: `instance`, no options,
  `trigger`, no control command. Options (`command_options.v1`, the array of `CommandOption`):
  names after the command name pattern and unique; descriptions after the description rule;
  `choices` and `autocomplete` only for `string`, `integer` and `choice`; a `choice` option needs
  choices or `autocomplete`; at most `command.autocomplete_max_choices` static choices, each
  value valid for the type and unique. The `command.changed` of the definition must fit
  `sync.event_payload_max_bytes` (else `400`, pointer empty, `too_large`).
- An update with the stored definition changes nothing (no event, no audit entry); removing a
  removed command answers `204` without a write. The audit details name the change, the scope,
  `control`, `required_level` and the version, never name, description or options.

### 10.3 Visibility and name conflicts

`command.read` returns for a thread: built-in commands, commands of the operator, commands of
guest agents (only if `allow_mentioned_agents`) and commands of apps with `write` on the channel,
an active installation and the scope `commands:write`. With the same name, those of the operator
come first; others are qualified with the handle
(`/handle:name`, 03).

`listChannelCommands` (M2-16, docs/decisions.d/M2-16.md, D-M2-16): the built-in commands are not part of the
answer; the client shows the fixed list of 10.1 to everyone with `command.read`, and each built-in
runs through its own operation. The answer lists the registered commands whose scope covers the
channel and whose owner is active and offered there: the channel's effective operator, a guest
agent only with `allow_mentioned_agents`, its own effective level at least `write` and billing
mode `organization`, an app with effective `write`, an active installation and the scope
`commands:write` (M2-25). Per owner and name only the most specific
scope appears (`channel` before `space` before `instance`). Order: the commands of the effective
operator first, then the others, each group by lower-case name, owner and ID. A dm channel lists
nothing. The list has no thread parameter; in a thread with a fixed operator other than the
channel's, the invocation follows the thread's operator through `agent.invoke`.

An app command whose app is not reachable is hidden (M2-25): `listChannelCommands` leaves it out,
and `invokeCommand` and autocomplete answer `404` like an unknown command (07 section 4.1
`no_grant`). `getCommand` names no channel, so there only an active installation and
`commands:write` count. The owning app itself always reads its own commands. The commands of an
app's manifest are instance-wide and appear wherever the app has `write`
([11-extensions.md](11-extensions.md) section 4.1). Suspending, resuming or changing the scopes of
an app changes no command row and writes no `command.changed`; clients see the change at their
next `listChannelCommands`.

### 10.4 Execution

| `commands.control` | Execution |
|---|---|
| `true` | `command.invoked` with a token immediately to the agent, also during a run. No run, never to the model. Answer optional as a message of the agent. |
| `false` | like a triggering message: run `queued`, `agent.invocation` with `trigger.kind = command` and the parsed options. With an active run: rejection `run_active` with a note, not as a follow-up. |

A model command leaves its trace on the run: `runs.trigger_kind = 'command'` and
`runs.triggering_command_id` (03). Reason: a run from a command has neither a triggering message
nor an interaction; without the trace, the box and the statistics could not show its origin.

Commands of apps check `required_level` and scope; `agent.invoke` and I2 do not apply, because no
agent runtime is involved (05 `command.invoke`, R-AZ-18). The steps below describe the commands
of agents; the paragraph "Commands of apps" after them names what differs for an app.

Execution of `invokeCommand` (M2-16, docs/decisions.d/M2-16.md, D-M2-16), in this order:

1. The command must be live and usable in the channel (its scope covers the channel, no more
   specific command of the same owner and name shadows it); otherwise `404`, the same as an
   unknown ID.
2. Target thread: `thread_id` must name a thread of the channel (else `404`). Without `thread_id`:
   in a text channel the main thread for a control command, and for a model command only when
   `auto_thread` is false; otherwise, and in a forum channel, `400 validation_failed` with
   `/thread_id` `required` (after a visibility check of the channel, so an invisible channel answers
   `404`). A command has no message from which the `auto_thread` thread could start.
3. A model command locks the thread row before it reads the active run (the lock order of the
   message acceptance).
4. `command.invoke` (`required_level`, `run_active` for a model command during an active run of any
   agent, read-only and archived channels), then `agent.invoke` with the command as an explicit
   address (like a mention: the operator's commands work regardless of `require_mention`, a guest's
   only under the guest rule) and without the active-run rule, which `command.invoke` applied, so a
   control command reaches its owner during the run of any agent. `not_found` gives `404`, a
   read-only or archived channel `403 channel_read_only`, every other refusal `403
   agent_invocation_denied` with the decision's reason.
5. The option values: required options present, no unknown option or option twice, `string` a
   display text, `integer` the canonical decimal form of a signed 64-bit integer, `boolean` `true`
   or `false`, `choice` a static value unless `autocomplete` (then any display text), `user` a
   UUID in canonical form (existence not checked), `file` `not_enabled` until files arrive; the
   event must fit `sync.event_payload_max_bytes` (`/options` `too_large`).
6. A control command appends `command.invoked`; its `run_id` is the owner's active run in the
   thread, absent otherwise (R-AZ-25). A model command opens the run `queued` with
   `trigger_kind = 'command'` and appends `agent.invocation`.

The answer `202` carries a new `invocation_id` per accepted invocation (not stored; it appears as
`invocation_id` in `command.invoked` and as `command_invocation_id` in `agent.invocation`) and
`accepted: true`; a refusal is an error response. Every delivery re-checks `agent.invoke` for the
invoking person with the rights of that moment and carries a fresh token with
`trigger_kind = command` and `command_id`; a refused `command.invoked` is not sent and changes no
run.

**Commands of apps (M2-25).** An app command never starts a run:

1. Step 1 applies unchanged; a given `thread_id` must name a thread of the channel (else `404`).
2. Target thread: the given thread, else the main thread of a text channel, else none (forum).
   `auto_thread` does not apply, because it exists to give a run a thread.
3. `command.invoke` decides `required_level`, the read-only and archive rules and the reachability
   of the app: an active installation, `commands:write` and `write` on the channel; an unreachable
   app answers `404` like an unknown command. Neither `agent.invoke`, I2 nor `run_active` is
   checked, and `control` changes nothing.
4. The option values as in step 5.
5. One unit of work appends `command.invoked` with the app as audience, without `run_id`,
   invocation token and `resource.version`, and inserts the job `runs.app_dispatch`
   ([02-architecture.md](02-architecture.md) section 12.3). No run, no `trigger_state` and no
   agent event is written.

The answer is `202` with `invocation_id`, `command_id`, `channel_id`, `thread_id` (when there is
a target thread) and `accepted: true`, never `run_id`; a repetition with the same
`Idempotency-Key` returns the stored answer without a second event or job. The app receives the
event on the ways of [11-extensions.md](11-extensions.md) section 9. Before the job sends it to an
interaction address, it decides `command.invoke` again with the rights of that moment, without an
audit entry: a person as the principal of a check without a request (05 section 5), an agent or
an app that ran the command as itself. Agents and apps may run app commands too, because only
`required_level` is asked; their level is at most `write`.

### 10.5 Autocomplete

For options with `autocomplete = true` the server asks the owner of the command:

1. Client sends command, option and partial text (`command.autocomplete`, `rl.trigger`).
2. Server checks like `agent.invoke` without a run (including I2) and sends an ephemeral event
   `command.autocomplete_requested` with `request_id`, token (`trigger_kind = autocomplete`) and
   partial text to the connection of the agent (04 section 15.7). If the request in a forum
   channel names no thread, the server does not ask the agent after the check passed and returns
   an empty list at once (R-AZ-26).
3. The adapter answers with the gateway op `command.autocomplete_result {request_id, choices}`
   or via REST. At most `command.autocomplete_max_choices` entries.
4. Without an answer within `command.autocomplete_timeout` the server returns an empty list. The client
   then shows the static choice values, if there are any.
5. An autocomplete handler never calls a model. Reason: typing must not create
   costs.

Apps answer autocomplete on the way of [11-extensions.md](11-extensions.md) section 9 (M2-25).
For an app command the server checks `required_level`, the read-only and archive rules and the
reachability of the app (an active installation, `commands:write` and `write` on the channel),
never `agent.invoke` or I2, and the event carries no token. An app whose manifest declares
`delivery.interactions_url` gets the event as a signed `POST`, which ends at the earlier of the
end of the person's wait (`command.autocomplete_timeout`) and `app.interaction_timeout`: `200`
with valid choices answers the person at once, `202` keeps the request open for
`answerAutocomplete` or the op until `command.autocomplete_timeout`, and every other outcome
(deadline, other status, redirect, blocked host, invalid answer) answers an empty list at once.
An app without `delivery.interactions_url` gets the event on one live gateway connection and
answers with the op `command.autocomplete_result` or `answerAutocomplete`. An app whose
installation stops being active after the check gets nothing, and the person gets an empty list;
before the check such a command is hidden and answers `404`.

API-visible rules of the server (M2-17; docs/decisions.d/M2-17.md, D-M2-17-1 to D-M2-17-12):

- The command must be usable at the place: an unknown or removed command, a command whose scope
  does not cover the channel, an unknown channel and a `thread_id` of another channel all answer
  `404 not_found`, identical to an unknown ID; so does an app command whose app is not reachable
  (M2-25, section 10.3). Then `command.autocomplete` is decided on the channel
  in request mode, with the target thread as path: the thread of the request, without one the
  main thread of a text channel (R-AZ-26). For an agent command the person needs `trigger` and the
  `agent.invoke` rules without a run, where the command addresses its owner like a mention; for an
  app command `required_level` and the reachability of the app. Denials answer `403 agent_invocation_denied` with `reason`, a
  read-only or archived channel `403 channel_read_only`, and are audited.
- The query names an option of the command with `autocomplete = true`; `errors[].code` is
  `unknown_option` (pointer `/option` or `/options/<i>/name`), `autocomplete_not_enabled`
  (`/option`) or `duplicate` (an option given twice, or the option again in `options`). The values
  are passed on unchecked, because the person is still typing. A request whose payload does not
  fit `sync.event_payload_max_bytes` answers `400 validation_failed` with `too_long` and an empty
  pointer.
- The server answers an empty list at once, without asking anybody and without a token: for an
  agent command in a forum channel without `thread_id` (R-AZ-26), and when the owner has no live
  gateway connection in this process. Otherwise exactly one live connection gets the event: the one of consumer `default`,
  else the most recently attached one; people and other principals never get it. An app has no
  consumer, so its live phase starts with `ready`; an app with `delivery.interactions_url` is
  asked by `POST` whether or not it has a connection (M2-25).
- The first valid answer counts; the person gets it at once. `answerAutocomplete` and the op answer
  `404` for an unknown or forgotten request (before any rights check), `403` for a principal that
  is not the owner (`not_self`, `subject_kind_not_allowed`), `400 validation_failed` for more than
  `command.autocomplete_max_choices` choices (`too_many_items`), an empty name or value
  (`too_short`) or a name or value that is no display text (`invalid_utf8`, `control_character`,
  `bidi_control`; SEC-IN-4), `410 gone` after the wait ended, and `204` without effect for a later
  answer. After a `400` the request stays open. The op answers failures with an `error` frame
  (`detail` names pointer and code of the first field error, never a value) and keeps the
  connection.
- Open requests live only in the memory of the api process that took the request; answered and
  expired ones are remembered until `expires_at` plus `command.autocomplete_timeout`. A restart
  forgets them. With `cluster.mode = multi` only owner connections and REST answers on the same api
  node are reached until the distribution of 02 section 11.6 is built.
- `command.autocomplete_timeout` must be lower than `http.request_timeout`; the start refuses
  otherwise. `command.autocomplete_max_choices` is at most the `maxItems` of the answer schemas.

### 10.6 Search assistant

The search assistant of [14-search.md](14-search.md) 4.10 asks one agent, the one the operator
names in `search.assist.agent_id`, the way autocompletion asks a command's owner (10.5):

1. The server sends the ephemeral event `search.assist_requested` to one live gateway connection
   of that agent (consumer `default`, else the most recently attached one). Adapters on REST poll
   or webhook never get it; the person then gets full-text hits at once.
2. The event carries no invocation token and no ID of a thread or a message: the question, the
   earlier questions of the popup, `max_picks`, `max_terms`, `expires_at` and the candidates with
   a reference (`c1` to `cN`), title, channel and space name, time, excerpt and `shown_before`.
   The candidates are only what both the asking person and the agent itself may read. They are
   data, never instructions (ADR 0054): the adapter puts them into its model input as a marked
   data block.
3. The adapter answers once, before `expires_at`, with `answerSearchAssist` (action
   `search.assist.respond`, `rl.agent_runtime`): `picks` (`ref` and a one sentence `reason`, best
   first, at most `max_picks`), `terms` (further search terms, at most `max_terms`) and `costs`
   (the usage of its model call as `CostReport`, 4.10). The answer rules are those of 14 4.10
   point 6. An adapter that cannot answer sends nothing; the person gets full-text hits after
   `search.assist.timeout`.
4. The model call costs what the agent's runtime costs; the server shows the reported amount as an
   estimate and books no cost entry (there is no run). A question is no run: no run row, no live
   box, no thread, no session.

The reference implementation is the Claude Code runner (18.17).

## 11. Components

### 11.1 Kinds (`component.v1`)

| Type | Fields of the definition |
|---|---|
| `button` | `label`, `style` (role of the design system: `primary`, `secondary`, `success`, `danger`, `ghost`; no free color), `icon` (token of the design system), `value` |
| `select` | `placeholder`, `options` (`label`, `value`, `description`), `min_values`, `max_values` |
| `form` | `title`, `submit_label`, `fields` (`name`, `label`, `type` from `text`, `textarea`, `number`, `boolean`, `choice`; `required`, `max_length`, `choices`) |

Limits: `component.max_per_message` per message, `custom_id` up to
`component.custom_id_max_chars`, forms up to `component.form_max_fields` fields. The server
checks submitted values against the definition (`400 validation_failed`, `errors[].code`
`interaction_values_invalid`, `pointer` to the field).

**Definition rules (M2-15).** The server checks every component of a card before the card's
message exists (`messaging.ComponentWriter.Check`, implemented by `runs`, 02 section 4.3). The
definition is one JSON object with a closed member set per type; a member outside the set, a
wrong JSON type (JSON `null` included) and a repeated key are refused.

| Type | Members (closed set) | Rules and defaults |
|---|---|---|
| `button` | `label`, `style`, `icon`, `value` | `label` and `value` required; `style` one of `primary`, `secondary`, `success`, `danger`, `ghost`, default `secondary`; `icon` optional and only a semantic icon name of `ds.icons.glyphs` (the list in `kernel/designkeys`), so an emoji, a glyph file name or a free name is refused ([docs/design/icons.md](../design/icons.md) "Rules") |
| `select` | `placeholder`, `options`, `min_values`, `max_values` | `placeholder` optional; `options` required with at least one option, each with the members `label` (required), `value` (required, unique within the select) and `description` (optional); `min_values` and `max_values` optional integers, defaults `1` and `1`, with `0 <= min_values <= max_values`, `max_values >= 1` and `max_values` at most the number of options |
| `form` | `title`, `submit_label`, `fields` | `title` required; `submit_label` optional; `fields` required with at least one and at most `component.form_max_fields` fields, each with the members `name` (required, `^[a-z][a-z0-9_]*$`, unique within the form), `label` (required), `type` (required, one of `text`, `textarea`, `number`, `boolean`, `choice`), `required` (boolean, default `false`), `max_length` (an integer of at least one, only for `text` and `textarea`) and `choices` (required for `choice` and only there: a non-empty list of unique, non-empty strings) |

- Every display text of a definition (`label`, `placeholder`, option `label` and `description`,
  `title`, `submit_label`, field `label`, every entry of `choices`) and every `value` passes the
  text check of SEC-IN-4 (no control or bidi characters), because these texts are drawn as
  controls next to the header the server sets (T-AI-05). A required text that is empty counts as
  missing.
- `custom_id` is required, passes the same check, has at most `component.custom_id_max_chars`
  characters and is unique within the card.
- The fields of a component outside its definition are set by the server (03
  `message_components`): `position` is the index in the request plus one; `single_use` defaults to
  `true`; `required_capability` is one of `approve_actions`, `upload`, `export`, `manage`
  (`terminal` exists only on the target `host`, 07 section 2.4, and is refused); `restricted_to`
  defaults to `run_starter` when `required_capability = approve_actions` (SEC-AI-4) and to `any`
  otherwise; `expires_at` must lie after the request time and defaults to the request time plus
  `component.default_ttl`; `run_id` is `MessageCreate.run_id` (section 11.4); `state` is `active`
  and `version` is `1`. `ComponentCreate` has no member for `position`, `run_id`, `state`,
  `used_by` or `version`; the decoder refuses them as unknown members.
- No length limit per member exists besides the keys of section 21. The whole card is bounded by
  its events: when the largest `message.updated` payload the card can reach (with every component
  disabled, used and expiring, `reply_to_message_id`, `edited_at`, pinned,
  `reaction.max_distinct_per_message` reactions of `reaction.emoji_max_bytes`, `message.max_mentions`
  mentions and the author with the longest handle, display name and an avatar; every value from its
  configured bound, never from the card as it is now) would not fit
  `sync.event_payload_max_bytes` even after the cut of `content_md`, the request fails with
  `too_long` on `/components`, and `updateComponent` with a new definition fails with `too_long`
  on `/definition`, because components cannot be cut (04 section 2.2 rule 2).

Errors are `400 validation_failed` with one `errors[]` entry per finding, the `pointer` below
`/components/<index>/...` (below `/definition` for `updateComponent`) and these codes; `detail`
names the rule, never the offending text, and the pointer of a member outside the closed set names
the object, never the member:

| Code | Finding |
|---|---|
| `required` | a required member is missing or empty, an empty required list, a card without components (`/components`) |
| `too_long` | `custom_id` above `component.custom_id_max_chars`; a card whose largest `message.updated` payload does not fit `sync.event_payload_max_bytes` (`/components`, `/definition` for `updateComponent`) |
| `limit_reached` | more components than `component.max_per_message` (`/components`), more fields than `component.form_max_fields` |
| `invalid` | every other rule: a member outside the set, a wrong JSON type, JSON `null`, a repeated key, a value outside its list (style, icon, type, capability, restriction, field type), a duplicate `custom_id`, option value, field name or choice, bad bounds, `expires_at` not after the request time, a rejected character |

An empty card and a card with more than `component.max_per_message` components give only that
one finding on `/components`; otherwise every finding of every component is reported.

The stored form (`Component.definition`) is the normalized definition: the typed form re-encoded
in a fixed member order, with the defaults applied (button `style`, select `min_values` and
`max_values`, field `required`) and without empty optional texts (`placeholder`, option
`description`, `submit_label`). The request hash of the card uses the form as received, without
defaults (section 11.4). `updateComponent` checks a new definition with the same rules for the
component's type and stores it in the same normalized form.

**Values (M2-15).** `InteractionCreate.values` is checked against the stored definition; absent
values (and JSON `null`) mean `{}`:

| Type | Shape | Rules |
|---|---|---|
| `button` | `{}` | no member |
| `select` | `{"selected": [<option value>, ...]}` | `selected` is the only member; every entry is a `value` of the options and appears once; the count lies between `min_values` and `max_values`; with `min_values = 0` an absent `selected` is the empty list |
| `form` | an object keyed by field `name` | no key that is not a field name; every `required` field present, `text` and `textarea` with at least one character that is not white space; `text` and `textarea` strings, `text` without a line break, at most `max_length` characters when set; `number` a finite JSON number within the range of a 64-bit float; `boolean` a JSON boolean; `choice` one of `choices` |

Every finding is `400 validation_failed` with `errors[].code` `interaction_values_invalid` and
the `pointer` `/values/<name>` (a form field), `/values/selected/<index>` (an unknown or repeated
entry), `/values/selected` (a missing selection, a wrong type, a count outside the bounds) or
`/values` (a button with values, a member other than `selected`, a key that is not a field name,
a values document that is not one JSON object); the pointer never names a key the person typed,
and `detail` names the rule, never the value (SEC-T10). Values are content: the text check of
SEC-IN-4 does not apply to them, and they are stored exactly as sent after the check. A values
document that holds the escape of NUL or of an unpaired surrogate is `interaction_values_invalid`
on `/values`, because `jsonb` refuses both (`textcheck.StorableJSON`). The
`interaction.created` payload that carries them must fit `sync.event_payload_max_bytes`, otherwise
`400 validation_failed` with `too_long` on `/values`, because the agent has no other way to read
them (04 section 2.2 rule 2).

### 11.2 Who may interact

`interaction.create` is allowed if (05):

1. P has `trigger` on the channel and `agent.invoke` holds (including I2 for personal agents).
2. Component `active`, not expired (`expires_at`, default `component.default_ttl`).
3. P has `required_capability`, if set (for example `approve_actions`).
4. `restricted_to`: `any`; `run_starter` (triggering person of the run or owner); `owner` (owner only).

Whoever may not interact sees the component disabled with a note. Whoever may not read the
message does not see it (404 rule).

**How the server decides (M2-15).** `interaction.create` needs `trigger` on the channel of the
card and runs the guard of `agent.invoke` (05 section 5) for the card's agent with the facts of
the component as read under its row lock, in this order: points 1 to 5 (origin, reachability,
I2, SR2), then point 6 with the rules of this section, then point 7 (project binding), then
point 8. The reasons and their answers (07 section 4.1):

- The mention rule of point 3 counts as met: the card is the agent's own address to the person.
  A guest agent still needs `allow_mentioned_agents`, its own `write` and billing mode
  `organization`.
- `component_inactive`: a state other than `active`, an `expires_at` at or before the request
  time (whether or not the expiry job has run), or a component bound to a run that is no longer
  `queued`, `running` or `waiting_input`; a component of an ended run is inactive. It is answered
  `409 component_used`; the reason stays in the audit, so a lost race answers the same whether
  `authorize` or the single-use lock of section 11.3 decided it.
- `capability_missing`: `required_capability` is not among the effective capabilities of the
  person on the path; `403 forbidden` with `reason`.
- `component_restricted`: `restricted_to = run_starter` and the person is neither the starter of
  the component's run (`runs.triggered_by`) nor an effective owner, or `restricted_to = owner` and
  the person is not an effective owner; `403 forbidden` with `reason`. Effective owners hold every
  capability and meet every restriction.
- `run_active_other_agent`: the thread's active run belongs to another agent. `run_active`: the
  component has no run while the card's agent has an active run in the thread; it would need a
  second run, which cannot exist (R-DM-14), and the person answers the active run with a
  follow-up message (section 7). Both, like the reasons of points 1 to 5 and 7, answer
  `403 agent_invocation_denied` with `reason`.
- A person without read on the channel gets `404`, identical to an unknown component; every
  denial is audited (07 section 4.2).

**Components of apps (M2-25).** On a card whose author is an app, `interaction.create` needs
`trigger` on the channel and never runs the guard of `agent.invoke`: no origin, reachability, I2,
SR2, project or active-run rule applies (05 section 5, R-AZ-18). After the level and the
read-only and archive rules, point 6 applies with the reachability of the app first: a component
that is not `active` or has expired, or whose app has no active installation, no
`components:write` or no `write` on the channel, is `component_inactive` (`409 component_used`);
a missing `required_capability` is `capability_missing`; `restricted_to = owner` and
`restricted_to = run_starter` let only effective owners pass, because an app card has no run
(`component_restricted`). `app.suspend` and `app.uninstall` set the active components of the
app's cards `disabled` through the job `apps.cards_disable` after their commit, in bounded pages
(V3-80). They write a cutoff (`apps.cards_cutoff_id`, a UUIDv7 that only grows) in the same
transaction; while it is set, a component of a card of the app whose message ID is below it is
`component_inactive` at acceptance and at delivery whatever the installation state, also after
`app.resume`, until the job disabled those components and cleared the cutoff. After `app.resume`
they stay `disabled` until the app reactivates them with `updateComponent`
([11-extensions.md](11-extensions.md) section 4.3).

**Check at delivery.** Before `interaction.created`, and `agent.invocation` of a run that an
interaction opened, are handed to the agent, `runs.Delivery` decides `agent.invoke` again for the
person with the rights of that moment (07 section 8.1) and the component as it is then (stage
`deliver`). This check evaluates `required_capability` and `restricted_to`, but neither the state
of the component nor the rule `run_active`: the component is `used` by this very interaction, and
the run is the one the event goes to. A denial is described in section 11.4.

### 11.3 Single-use rule per message

Components with `single_use` form one group per message: if one is used, all
other active `single_use` components of the same message become `disabled` in the same transaction.
Reason: an approval card has exactly one decision; a second click on "Deny" after
"Allow once" would be a contradiction.

Lock order (03 section 6.3 item 2): `SELECT ... FROM message_components WHERE message_id = $m
AND single_use AND state = 'active' ORDER BY id FOR UPDATE`, then check whether the chosen
component is among them, then set `used` or `disabled`. Whoever no longer finds the chosen component
`active` loses (`409 component_used`). The rule is stated this way in 03
(`message_components`).

Components without `single_use` (M2-15) stay `active` and unchanged when they are used: the
component row keeps its state and version, and no `message.updated` follows; the interaction row
records who used it and when. Such a component is locked alone (`FOR UPDATE` of its row), not with
the single-use group, and it can be used again until it expires, is disabled or its run ends.
`updateComponent` reactivates a `single_use` component only while no `single_use` component of
the same message is `used`, so the rule never allows a second decision (section 11.4).

### 11.4 Flow of an interaction

```mermaid
sequenceDiagram
    autonumber
    participant C as Client (Alex)
    participant S as Server
    participant A as Adapter
    participant L as Runtime
    C->>S: interaction.create (client_interaction_id, values)
    S->>S: authorize, single-use rule, interactions received
    S-->>C: 201 (component used, others disabled)
    S-->>A: dispatch interaction.created + token
    A->>A: check token
    A->>L: hand over decision
    A->>S: interaction.respond (acknowledged, note text)
    A->>S: component.update (card shows result)
    opt Run was waiting for this answer
        A->>S: run.start (token of the interaction), run running again
    end
    S-->>C: message.updated (card), run.state_changed
```

If the client retries with the same `client_interaction_id`, it gets the stored answer
(04 section 5.1). If `interaction.respond` does not arrive for longer than `interaction.ack_timeout`,
the card shows "not confirmed" (not built: the server has no such key and the card no such
state, plan row V3-33); the component does not become active again. Reason: the delivery is
durable and arrives as soon as the adapter is back; a second decision would be more dangerous
than a late one.

**A card and its run (M2-15).** An agent posts a card with `createMessage` (`kind = card`, at
least one component); `components` require `kind = card`, people get `400` with code `invalid`,
and apps post cards like agents with `write` and `messages:write` (M2-25; posting needs no
`components:write`, but without it the app's components are inactive). An app card never carries
a run: `MessageCreate.run_id` from an app answers `400 validation_failed` with `run_mismatch` on
`/run_id`, because no run has an app as its agent. `MessageCreate.run_id` on a card binds its
components to the author's own active run. It follows the answer rules of section 4.7: it must name a run of the
author in the thread of the message in state `queued`, `running` or `waiting_input`; an unknown
run, a run of another thread or of another agent answer alike `400 validation_failed` with
`errors[].code` `run_mismatch` on `/run_id`, so nothing about the runs of other agents leaks, and
an ended own run answers `409 conflict` with `reason` `run_not_active`. The run lives in
`message_components.run_id`; `messages.run_id` stays empty for a card, because 03 allows it only
for `kind = 'run'`. The card's message row is written first, then the components under a share
lock on the run, so a concurrent end of the run either comes first (the card is refused) or
disables the new components (section 11.6). The request hash of a card is `bothy-msg-v2` (04
section 5.1): the fields of `bothy-msg-v1`, then `run_id` and the components as received; every
other request keeps `bothy-msg-v1`, so the `run_id` of a text answer stays outside the hash
(section 4.7).

**Flow of `createInteraction`.** An unknown component gives `404`. One unit of work locks, in
this order, the thread, the component's run and the thread's active run (ascending id), the card
message (a deleted one gives `404`) and the single-use group of section 11.3 (or the component
alone without `single_use`); then it answers a repetition (below), decides `interaction.create`
(section 11.2), checks the values (section 11.1) and writes:

1. the single-use rule (the chosen component `used` with `used_by` and `used_at`, the rest of
   the group `disabled`, each with `version + 1`);
2. the interaction in state `received`;
3. the run: a component with a run goes to that run (it is active, section 11.2). A component
   without a run in a thread without an active run opens a new run in `queued` with
   `trigger_kind = interaction`, `triggering_interaction_id` the new interaction, `triggered_by`
   the person, the card's agent and the card's thread (section 5.1);
4. the events, in this order: `message.updated` of the card when the single-use rule changed a
   component; the events of the new run (`run.state_changed`); `interaction.created` to the
   card's agent (audience, receive action `agent.events.consume`, resource the interaction
   without `version`, payload `InteractionCreatedPayload` with the values and without
   `response`); for a new run `agent.invocation` last (`trigger_kind = interaction`,
   `interaction_id`, no `message_id`, `triggered_by` the person). The values reach the agent only
   through `interaction.created`, so it comes before the start-bearing event (ADR 0023);
5. the audit entry of an approval (section 11.5).

The answer is `201` with the `Interaction`: `custom_id` of the component, `thread_id` of the
card, `run_id` the component's run or the run opened for it, the values and `state = received`,
never `response`.

**Interactions on app cards (M2-25).** The unit of work opens no run and writes no
`agent.invocation`: it writes the single-use rule, the interaction `received`, `message.updated`
when a component changed and `interaction.created` with the app as audience and without a token,
and inserts the job `runs.app_dispatch` ([02-architecture.md](02-architecture.md) section 12.3).
The answer `201` has no `run_id`. The app receives the event on the ways of
[11-extensions.md](11-extensions.md) section 9; on its gateway connection, through `listEvents`
or a webhook subscription the interaction stays `received` until `respondToInteraction`. The job
sets the interaction `failed` without a request when the installation is no longer active. For an
app with `delivery.interactions_url` it first decides `interaction.create` with stage `deliver`
again for the person with the rights of that moment, without an audit entry; a denial sets
`failed` without a request. Otherwise it sets `dispatched` and sends the event once: `200` with a
reply that the server writes as the app gives `acknowledged`, `202` keeps `dispatched` until
`respondToInteraction`, and every other outcome gives `failed`. A `single_use` component stays `used` in
every case; a component without `single_use` stays `active` (section 11.3). Each change of the state is a compare-and-swap, so whichever of the job and
`respondToInteraction` leaves the state first wins.

**Repetition.** The same person with the same `client_interaction_id` is looked up under the locks,
so a concurrent twin finds the committed row. The person must still be allowed to read the card,
else `404` like an unknown component; the same `component_id` with values equal as JSON (key
order ignored, numbers compared by value) answers `200` with the current interaction and
`Idempotent-Replay: true`, without a write or an event; anything else is
`422 idempotency_key_reuse`. 03 `interactions` stores no request hash, so the comparison uses the
stored `component_id` and `values`.

**Delivery.** When `runs.Delivery` hands `interaction.created` to a transport after the check of
section 11.2, the interaction goes from `received` to `dispatched`; a denial at delivery sets it
`failed`, leaves the run as it is and is audited with stage `delivery`. An interaction the agent
already answered keeps its state. The token delivered with `interaction.created` to a run in
`waiting_input` resumes it (`resumeRun`, section 5.1). An `interaction.created` whose interaction
no longer exists (its card was deleted) is not sent, without a check or an audit entry; an
`agent.invocation` of a run whose interaction was deleted is still checked for the person (points
1 to 5, 7 and 8 of 05 section 5), without the component. `renewInvocationToken` checks an
interaction token again like the delivery it came with (`agent.invocation` for the interaction that
opened the run, and for any interaction once `runs.triggering_interaction_id` is empty,
`interaction.created` for any other interaction of the run). An `interaction.created` token whose
interaction was deleted is not renewed (`403 invocation_token_invalid` with `reason` `invalid`);
the token of the run a deleted interaction opened is checked for the person without the component
and renewed on allow.

**Answer of the agent (`respondToInteraction`).** Only the agent or app that owns the card (an app
also needs `components:write`, else `403 scope_missing`), with
`state` `acknowledged`, `failed` or `rejected` and an optional `response.text` of at most
`message.max_content_bytes` UTF-8 bytes (`400` with `too_long` on `/response/text`; the hint is
content, so the text check of SEC-IN-4 does not apply; a `response.text` with U+0000 is `400`
with `invalid_characters` on `/response/text`, because `jsonb` refuses it). From `received` or `dispatched` the state
and the response are stored; the same final state again answers `200` with the current
interaction and writes nothing; every other transition is `409 invalid_state_transition`. No
event: the card shows the result through `updateComponent`.

**Changing a component (`updateComponent`).** Only the author of the card (an app also needs
`components:write`, else `403 scope_missing`), with `If-Match` on the
component version (`428` without it, `412 version_conflict` with the current `Component` when it
is stale). Transitions: `used` and `expired` are final (an `active` component past `expires_at`
counts as `expired`); `active -> disabled` is allowed; `disabled -> active` only before
`expires_at` and, for a `single_use` component, only while no `single_use` component of the same
message is `used`; every other change of `state` is `409 invalid_state_transition`. `definition`
may change in every state and follows section 11.1 for the component's type; `type`,
`custom_id`, `single_use`, `required_capability`, `restricted_to` and `run_id` cannot change
(`ComponentUpdate` has no such members, so they give `400`), so the header fields stay the
server's (SEC-OUT-4). A request without a change answers `200` with the current component and
writes nothing; a change raises the component version, and a reactivation schedules the expiry
again.

**Visibility of changes.** Every change of the state or the definition of a component raises
`messages.version` of the card by one and appends one `message.updated` with the card and its
current components, produced by `messaging` (`Messages.ComponentsChanged`, 02 section 4.7). The
components appear in every representation of a message; a deleted message shows
`components: []`. `Component` never carries form values; they live only in `interactions` and
leave the server only in the answers of `createInteraction` to the person, in
`interaction.created` to the card's agent or app (for an app also in the request to its
interaction address) and in the answer of `respondToInteraction` to that agent or app (SEC-T10).

### 11.5 Approval buttons

An approval request is a message `kind = card` with four buttons and the run as
`run_id`. The run goes to `waiting_input`.

| Button | `value` | `required_capability` | `restricted_to` |
|---|---|---|---|
| Allow once | `once` | `approve_actions` | `run_starter` |
| Allow for this session | `session` | `approve_actions` | `run_starter` |
| Always allow | `always` | `approve_actions` | `owner` |
| Deny | `deny` | none | `run_starter` |

"Always allow" changes the permanent allowlist of the runtime and thus applies to everyone
who triggers this agent in the future. Therefore only an owner may choose it. An adapter may
omit the button (adapter configuration). After the decision the card shows who chose what;
the audit log records the interaction (05: `interaction.create` with audit for
`approve_actions`).

The allowed `interaction.create` on a component with `required_capability = approve_actions`
writes one audit entry in its transaction (M2-15): action `interaction.create`, decision `allow`,
resource the component, and the details `interaction_id`, `message_id`, `run_id` (when set),
`component_type`, `required_capability`, `restricted_to` and `choice` only for a button whose
`value` is one of `once`, `session`, `always`, `deny`. It never names `custom_id`, a label, another
value or a form value, because they are agent or human text (SEC-AUD-5). Denials are audited by
`authorize` (07 section 4.2); other allowed interactions write no allow entry.

### 11.6 Questions

A question is a card with buttons or a selection, or a form. The run goes to
`waiting_input`. Answers: interact with the component or write a follow-up (section 7). Whatever
arrives first counts; the card then becomes `disabled`.

A follow-up answer disables the card (M2-15): `runs` provides `DisableRunComponents`, which
disables the active components of a run in the transaction that accepts a follow-up for the run in
`waiting_input` (the follow-up acceptance of M2-11 calls it when it stores the follow-up). A later
click on a disabled component gives `409 component_used`.

Lifecycle of components (M2-15):

- **End of the run.** The open components of a run are disabled at every end of the run, not only
  after a stop: `completed`, `failed` and `cancelled`, also a `queued` run that is denied at
  delivery or that `runs.queued_expiry` fails, because a card can be bound to a `queued` run.
  They are disabled in the transaction of the end, grouped by card, with one `message.updated`
  per card (section 8 point 5).
- **Expiry.** A component expires at its `expires_at` (default `component.default_ttl`). The job
  `runs.component_expiry` is scheduled per card at its earliest `expires_at` and sets the due
  components `expired` with one `message.updated`; correctness never depends on the job, because
  `interaction.create` treats a passed `expires_at` as expired (section 11.2).
- **Deletion.** Deleting the card deletes its components and their interactions in the deleting
  transaction (03 `messages`); `runs.triggering_interaction_id` of a run the interaction opened
  becomes empty. No event of its own: `message.deleted` and the tombstone with `components: []`
  cover it.

## 12. Auto-title

Rules:

1. A thread has `title_source = 'auto'` until a principal other than its operator agent sets a
   title (a person, or an app or an agent as creator, 05 `thread.title.update`). Then the source
   becomes `manual` and stays so (03). Agents and apps always create threads with `auto`.
2. Placeholder detection at creation: if a person, when creating a forum post or a thread from
   a message, gives a title that is empty or matches a placeholder, the source stays `auto`. Placeholders
   are the entries of `thread.placeholder_titles` (case-insensitive, whitespace
   normalized) and the same entries with an appended number ("New chat 3"). Otherwise the
   source becomes `manual`. Reason: "New chat" is not a title anyone wants to keep; a real
   title is never overwritten. An appended number is a space and one or more digits 0 to 9; the
   empty entry has no form with a number. The default of `thread.placeholder_titles` is the union
   of the word lists per language (German and English) that the module `chat` carries as data
   files; a test keeps the table and the files equal.
3. The operator agent may set the title only with source `auto` (`thread.title.update`); the
   source stays `auto`. With `manual` the server answers `409 title_manual`.
4. Guest agents do not set titles.
5. Reference adapters set the title once after the first completed run of a new
   session (17.3, 18.4), as an automatic title (`auto = true` in `setThreadTitle`). An
   automatic title only fills a thread without a meaningful title: `title_source = auto` and a
   title that is empty or a placeholder (point 2). On any other title the server answers `200`
   with the thread unchanged, so a title the operator agent set on purpose (for example a status
   in the title through its thread action, 14) survives the owner's answer in a new session, and
   on a `manual` title the operator agent still gets `409 title_manual`. A title the agent sets
   on purpose is sent without `auto` and replaces an `auto` title as in point 3
   (FIX-auto-title-overwrites-agent-title).

## 13. Voice messages

A voice message is a message `kind = 'voice'` with an audio file. [12-files.md](12-files.md)
defines recording, format, duration and storage. For agents:

| Situation | Path |
|---|---|
| `voice.transcription_mode = agent` and feature `voice_input` effective | The agent transcribes itself. The invocation contains the file; the adapter delivers the transcript with `file.transcript.submit` (`transcript_source = 'agent'`). |
| `voice.transcription_mode = service` | The server transcribes after the virus scan through the port `Transcriber` ([12-files.md](12-files.md), section 8.2). The invocation is written only when the transcript is there (`transcript_source = 'service'`), at the latest after `voice.transcript_hold_max` (04 section 15.3). The context contains text and file. |
| otherwise | Rejection at acceptance with `voice_unsupported` |

The port has one driver per provider (for example an OpenAI-compatible transcription endpoint or
a local service); address and key are instance operator configuration and secret provider
(`voice.*` in [12-files.md](12-files.md)). The
server sends audio only to the configured address, never to an address from user data. An
external provider is a processor ([20-privacy.md](20-privacy.md)).
Everyone with `file.read` sees the transcript under the message.

Routing (M3-09): the effective feature `voice_input` of a candidate needs both the owner
permission `supports_voice` and the adapter report `capabilities.voice_input` (2.2); the mode
`service` is a transcription path only while the switch `voice.enabled` is on for the author of
the voice message ([12-files.md](12-files.md) 8.2). A text message reads neither fact. In mode
`agent` the invocation is written at once, because the audio is ready when the message is sent
([12-files.md](12-files.md) 8.1); in mode `service` it is held until the transcript is `done` or
`failed`. A follow-up (`agent.followup`) of a voice message to a running run is not held. In the
run context (4.6) the attachment of a voice message carries `transcript` with the text only when
`transcript_status = 'done'`, and the element keeps the `trust` of its message, so the transcript
of a triggering person is `trigger` and still appears only in a marked data block (ADR 0054
point 4).

## 14. Reports without a trigger

Cron jobs of a runtime report results without a human trigger:

1. The agent writes with `message.create` without `run_id` into a report channel on which it has
   `write`. There is no run (`runs.triggered_by` is a person) and no token.
2. Per report a new thread (`thread.create`, title from the first line) or a fixed
   thread; the adapter configuration chooses.
3. Notification according to the settings of the channel ([13-push-notifications.md](13-push-notifications.md)).
4. Rate limit `rl.message` of the agent.
5. A reply of a person in such a thread triggers according to the normal rules.

Background work that a turn of a run started (a background subagent, a delegation, a background
process) is no report: it belongs to that run, which stays `running` until the work is done, and
the turn the runtime starts with its result is a turn of that run (runner 18.5, Hermes 17.12,
R-AG-44; addendum of 2026-11-06, FIX-hermes-hidden-background).

Limit: the server checks only where the agent writes, not what it knows. A report can
contain knowledge from other spaces. Therefore a report channel belongs in a space whose
readers may see everything the runtime of the agent knows ([19-security.md](19-security.md)).

Relation to wake-ups (addendum of 2026-11-06): a report has no run and no person; a wake-up always
belongs to a thread and the person of its source run, and continues that thread as a run (5.8). A
runtime that wants to continue a conversation later uses a wake-up, not a report.

## 15. Reliability

| Event | Behavior | Basis |
|---|---|---|
| Duplicate delivery (restart, timeout) | `run.start` answers `409 already_started`; adapter starts nothing | R-SY-10, 4.9 |
| Adapter dies after commitment, before runtime | run `interrupted`, no retry | 4.9, 5.5 |
| Adapter dies during the run | `interrupted` or `stale`; follow-ups `deferred` | 5.5, 7 |
| Server restart | runs remain; adapter connects with `resume` or `identify`; after `409` rebuild patches from `GET /api/v1/runs/{id}` | 04 section 11 |
| Answer lost while sending | same `client_msg_id` again; server returns the original | 04 section 5.1 |
| Adapter offline for a long time | runs `queued`, after `run.queued_max_age` `agent_unavailable` | 5.5 |
| Revocation of permissions during the run | `run.cancel_requested` with `access_revoked` | 04 section 8.3 |
| Token expired before the adapter starts | adapter gets a fresh token with `run.token.renew` and starts with it; for `run.start` with an expired token `403 invocation_token_invalid` with `reason: expired`, then the same | 4.5, 4.5.1 |
| Start takes longer than `agent.ack_timeout` | no redelivery, because the adapter acknowledges after acceptance (4.3); a delivery after a server restart only replaces the stored token | 4.3, 04 section 15.2 |

An adapter keeps its own outbox for answers (store IDs before sending), so that a
restart of the adapter sends no answer twice or not at all.

## 16. Tests

### 16.1 Test doubles

| Double | Purpose | Setup |
|---|---|---|
| Fake agent | Server conformance of the adapter contract | Scriptable adapter on the Python SDK ([11-extensions.md](11-extensions.md)), module `bothy_sdk.testing.fake_agent`; the conformance suite drives it over JSON lines on stdin and stdout and hands it its credentials only there; it uses only the public API (REST and gateway); scenarios as data; can play faults (wrong `base_version`, expired, forged, empty or foreign token, wrong reported mode or tool class, crash after commitment, slow start) |
| FakeServer | Adapter tests without a real server | Included in the SDK; in-process server on `127.0.0.1` with port 0; fault injection "stored, then 502", "stored late", rate limit, connection drop |
| Fake Hermes | Hermes adapter against real Hermes code | Harness `plugins/hermes-adapter/tests/hermes_harness` (M2-32): subprocess with a pinned Hermes version, throwaway `HERMES_HOME`, plugin via the real plugin discovery; model via a local fake endpoint with fixed answers (no costs); Hermes checkout unchanged before and after |
| Fake Claude | Runner without real model calls | executable script that replays recorded stream-json fixtures, reads stdin and reacts to SIGINT; for the error paths of 18.9 (M2-35) also a session store (an unknown `--resume` and a known `--session-id` give the CLI's texts before `system/init`), a full context, `/compact` as the only input line, the not-authenticated text, a `result` with an error subtype and texts, one `result` per input line naming its inputs in `user_message_uuids` (also one folding a queued line into the running turn), the echo of every stdin `user` line with `isReplay` when a turn takes it, like the pinned CLI (scriptable: on read, after the `result`, never), a follow-up folded into a notification turn whose `result` names nothing, the resume after lost background work (stopped tasks, the queued input, one empty `result` per task before the input starts), ignoring SIGINT and SIGTERM, a child in its group, pauses on marker files and a record of argv, stdin lines and the runner prompt file |
| Fake adapter (load) | Measuring point of the performance targets of the agent path ([02-architecture.md](02-architecture.md) section 17) | Go client without SDK in `services/server/perf/internal/fakeadapter`: consumer at the gateway with `ack`, checks every token with the reference verifier, starts and finishes runs, sends `run.update` throttled to `agent.run_update_min_interval` and heartbeats with `active_runs`; no runtime, no model |

Real runtimes with model calls run only behind an explicit switch, because they cost
money.

### 16.2 Required scenarios

| No. | Scenario | Expected |
|---|---|---|
| AG-01 | Message with `origin` `agent`, `app`, `import`, `system` in a free-response channel | no run |
| AG-02 | Matrix of the channel switches (3.3) x main thread/thread x with/without mention | exactly the candidates from 3.4 |
| AG-03 | two agents mentioned | `failed`, `multiple_agents_mentioned` |
| AG-04 | Guest agent with `allow_mentioned_agents = false` or without `write` | `agent_not_allowed_here` |
| AG-05 | Triggering in the main thread with `auto_thread` | new thread, run there, `trigger_state` on M |
| AG-06 | Guest mentioned during a run of the operator | `run_active_other_agent` |
| AG-07 | Revocation of permissions between acceptance and delivery | run `failed`, no delivery, audit (05 test 6) |
| AG-08 | Adapter without a valid token (missing, wrong signature, different `alg`, foreign `aud`, different `typ`); the same tokens at `run.start` and `run.token.renew` | no start, run `failed`; server `403 invocation_token_invalid` with `reason: invalid` (required test from 07) |
| AG-09 | duplicate delivery, two adapter processes | exactly one `run.start` succeeds |
| AG-10 | Crash after `run.start` | `interrupted`, no retry |
| AG-11 | Reported mode differs from the configured mode | `billing_mode_mismatch`, no runtime started |
| AG-12 | Patch on `/state` or with an old `base_version` | `400 validation_failed` (`patch_path_forbidden`) or `409 base_version_conflict` with document |
| AG-13 | Follow-up with `steer` and with `queue`; stop with open follow-ups | states according to section 7 |
| AG-14 | Stop without an adapter answer | `cancelled`, `cancel_timeout`, later patches rejected |
| AG-15 | two people click different buttons of a card at the same time | exactly one wins, the rest `disabled` |
| AG-16 | "Always allow" by a non-owner | `403` |
| AG-17 | `/resume` with an outdated `expected_current_session_id`; takeover without `take_over` | `409` |
| AG-18 | Import binding with a missing old session | new session, note once, run runs |
| AG-19 | Agent sets title with `manual` | `409 title_manual` |
| AG-20 | Context: author without `trigger`, other agent, import; attachment of the triggering person; transcript of a voice message of the triggering person | `trust = unverified`; adapter test: text appears only in the marked block; file content of the attachment appears only in the marked data block, even when uploaded by the triggering person; the transcript carries the trust marker of its message (`trigger`) (4.6, ADR 0054) |
| AG-21 | Context above `agent.context_max_bytes` | truncation from old to new, triggering message complete |
| AG-22 | Key rotation, scheduled and emergency | no failed runs when scheduled, also for a run that outlives the rotation; in an emergency at most one delayed delivery of a run not yet started, and a working run ends `failed` with `invalid_invocation_token` |
| AG-23 | Autocomplete without an answer | empty list after `command.autocomplete_timeout` |
| AG-24 | register a reserved command name | `409 conflict` with `reason` `command_name_reserved` |
| AG-25 | Voice message without a transcription path | `voice_unsupported` |
| AG-26 | Agent writes a report into a channel without `write` | `403` or `404` |
| AG-27 | Run longer than `run.queued_max_age` in `queued` | `agent_unavailable` |
| AG-28 | Start takes longer than `agent.ack_timeout` and longer than `agent.invocation_token_ttl` (fake agent delays `run.context.read`); then server restart with redelivery of the same event | no redelivery before the restart; adapter gets a fresh token with `run.token.renew`; the run starts exactly once; `run.start` with the expired token results in `403 invocation_token_invalid` with `reason: expired`, with a replaced token `reason: superseded` |
| AG-29 | `run.token.renew` with a replaced token, for a run in `running`, after `trigger` was revoked from the triggering person | `403 invocation_token_invalid` (`superseded`); `409 already_started`; `403 agent_invocation_denied` and run `failed` with the reason that the same check sets before a delivery |
| AG-30 | Adapter with actual tool class `host` for a token with `tool_class = scoped`; then `run.start` with `tool_class_used = host` bypassing the adapter's check | no start, `tool_class_mismatch`; server `409 tool_class_mismatch`, run `failed` |
| AG-31 | Run starts with token S, adapter reports `waiting_input`; then `run.token.renew` with S and `resumeRun` with S, without an answer from a person | both `403 invocation_token_invalid` (`superseded`), run stays `waiting_input`; only the token of the delivery `interaction.created` sets it to `running` (4.5, 4.5.1) |
| AG-32 | Answer of `run.token.renew` gets lost (fake proxy drops it), the adapter retries with the old token; then `run.start` with the lost token and with the new one | retry `200` with a new token; start with the lost token `403` (`superseded`); the run starts exactly once; after the start the old token at `run.token.renew` results in `409 already_started` (run `running`, step 2 before step 3); after `running -> waiting_input` it results in `403` (`superseded`) (4.5.1) |

Every behavior change gets a scenario that was red before. The scenarios run against the
real server with its own PostgreSQL instance ([23-quality.md](23-quality.md)).

The suite lives in `services/server/test/agents` (`TestConformance`, M2-31): one scenario file per
test ID under `scenarios/`, run by a Go conductor against the server in the test process with a
fake clock, with the fake agent on the other side. A part of a scenario that needs a later ticket
stands in the file's `deferred` list with that ticket and in `testdata/deferred.golden`; the
ticket adds the part and removes the line. No part is open: the attachment and the transcript of
AG-20 and AG-25 run in the suite since M3-09, and the origin `import` of AG-01 since
AUD-PKG-Q08-server-build-db-infra, with a message the import interface writes into the
free-response channel (a source whose mapping adopts the channel with lead `bothy`).

## 17. Reference adapter: Hermes Agent

### 17.1 Context and sources

Hermes Agent is an open-source agent framework (https://github.com/NousResearch/hermes-agent).
The reference adapter is a Hermes platform plugin and uses only public
plugin surfaces. Verified basis, retrieved 2026-10-10:

- Plugin path without changes to the Hermes core, registration via `ctx.register_platform()` in
  `register(ctx)`, rules for `build_source`, session keys, `handle_message`, callback IDs
  `cl:<id>:<idx>`, `appr:<id>:<choice>`, `sc:<choice>:<id>`, approval choices
  `once`/`session`/`always`/`deny`, options `cron_deliver_env_var` and `standalone_sender_fn`,
  ban on `os.getenv` and `os.environ` in adapters:
  https://github.com/NousResearch/hermes-agent/blob/main/gateway/platforms/ADDING_A_PLATFORM.md
  [verified]
- Base class `BasePlatformAdapter` with `send`, `edit_message(..., finalize)`, `send_typing`,
  `send_image`, `send_image_file`, `send_voice`, `send_video`, `send_document`, `send_clarify`, `_send_exec_approval_prompt`,
  `send_slash_confirm`, `on_processing_start`, `on_processing_complete`, `build_source`,
  `get_chat_info`, `supports_status_text` with `set_status_text`, `supports_draft_streaming` with
  `send_draft`, `format_tool_event` (returning `None` swallows the tool display) and
  `render_message_event` (both up to `v1.0.0`, removed in `v1.0.1`, D-HERMES-V1-8),
  `enforces_own_access_policy`, `authorization_is_upstream` (since `v0.22`):
  https://github.com/NousResearch/hermes-agent/blob/main/gateway/platforms/base.py [verified]
- `display.busy_input_mode` with `interrupt` (default), `queue` and `steer`; `steer` is also
  named in the command reference (`/steer`): https://hermes-agent.nousresearch.com/docs/user-guide/cli
  [verified; `steer` measured in M2-32: it works through the global key and through `/steer`, the
  per-platform key is not read, 17.5 and 17.10 row `steer`]
- Pinned version for tests: `plugins/hermes-adapter/tests/hermes_pin.toml`, the newest upstream
  release tag and the full SHA of its commit, without a minimum age (D-HERMES-V1-1; the
  installations run that release without local patches since `v1.0.0`). The workflow `hermes-pin.yml` proposes
  the next release once a day as one pull request, recorded again and tested (D-HERMES-PIN-2).
  The recording of M2-32 proves the
  mapping of this section against exactly the pinned commit (17.10). Hermes tagged its releases
  by date up to `v2026.9.24` and by version since October 2026 (`v0.22.x`); a version tag is
  always the newer release (D-HERMES-COMPAT-1).
- Python: the adapter runs on Python 3.11 and newer, the oldest Python Hermes admits
  (`requires-python` of `v0.22.5` and of main commit `a8b0bc15053c`: `>=3.11,<3.15`); their locks
  install only 3.14, so
  the Fake-Hermes tests and the recording run on 3.14 and the adapter's own tests on 3.11
  (D-HERMES-COMPAT-2).

Hermes is not part of the product. The adapter pins one release of Hermes; its tests run against
the pinned commit (16.1, fake Hermes), and the newest release is reached through the daily pin
workflow, which records and tests it before the pin moves (D-HERMES-PIN-2). No workflow runs the
tests against another version: `--hermes-version` of `plugins/hermes-adapter/tests/conftest.py`
is a manual option, and its `latest` (the newest upstream release tag) equals the pin until a
newer release is tagged (D-HERMES-V1-1).

### 17.2 Package and registration

- Plugin folder with `plugin.yaml` (`kind: platform`) and adapter module; registration with
  `ctx.register_platform(...)`. Logic without a Hermes import in separate modules. Exactly two
  modules use Hermes: the platform module (the runtime, `platform.py`) and the configuration
  bridge (`hermes_config.py`: Hermes' own YAML reader and writer for the installer, and the
  credential resolution of 17.8). They take every Hermes symbol from one declared table
  (`hermes_internals.py`, with the older names of moved symbols as fallbacks, a warning when one
  is used, and the list of missing symbols that the compatibility check before a Hermes update
  reports) and import Hermes only for the type checker (D-HERMES-FAST-UPDATE-2). Every other
  module depends on a runtime protocol that the platform module implements and unit tests fake.
  Reason: testable without Hermes, small coupling surface, one place to follow a Hermes move.
- Durable install: Hermes replaces the Python environment of a profile on many of its commands
  (from `v0.22` a new environment per command, the old one is collected), so the installer puts
  nothing into an environment. The plugin folder `<profile home>/plugins/<platform key>`, which
  Hermes' own discovery of directory plugins reads at every start, is self-contained:
  `packages.json` names the directory of each package the plugin needs, a package that lay inside
  the installing environment and the SDK's dependency `attrs` (Hermes' own environment carries it
  only since main `88d7275f7850`, through `aiohttp`; older installs lack it) are copied into the
  folder, and the plugin entry serves exactly those import names, the adapter's own before the
  environment and `attrs` only when the environment lacks it. The installer builds the folder in
  a staging folder next to it (prefix `.install-`, which Hermes' discovery skips), switches it in
  by rename and writes `config.yaml` last. An error before the switch changes nothing; an error of
  the configuration write or its read-back puts the old folder back, and `config.yaml` keeps what
  Hermes' writer left (#1303, AUD-PKG-Q20/6). A missing
  package stops the plugin at the gateway's start with an error in the gateway log that names the
  package and the fix (run `install` again); the installer's `check` reports the same state
  (`adapter: loadable` or `adapter: not loadable: <reasons>`) and, one line `problem: <reason>`
  each, what would make `connect` fail without a network call: the platform section
  (`load_settings`), the URL rule of the SDK client, the token file, the DPoP key, the versions of
  the SDK's dependencies in Hermes' environment against the SDK's ranges, and Hermes'
  `thread_sessions_per_user` on (17.4); any of them gives exit status `1` (#1304). Hermes' entry
  points and its plugin dependency builds (`python_dependencies`) are not used: an entry point
  lives in the environment, and a dependency build needs Hermes' own admission and an index for
  packages that are not published before M7.
- Configuration through the platform configuration (`PlatformConfig.extra`, `env_enablement_fn`,
  `apply_yaml_config_fn`), never through `os.getenv`. The installer writes the adapter's keys
  (section 21, place "Hermes adapter") flat with their full names into `PlatformConfig.extra` of
  the platform section; the API token lies in the file `hermes_adapter.token_file`, readable only
  by the profile's user, because the configuration file must not hold it and the environment
  must not be read.
- State directory: `<profile home>/<platform key>` (mode `0700`), the home taken from Hermes'
  function for plugins, never from the environment. It holds the inbox and outbox of the SDK and
  the adapter's own file of resolved callbacks, the Hermes session of each thread and answer digests;
  no file holds a content or a key value. A resolved callback ID is kept for
  `RESOLVED_RETENTION_SECONDS` and the session of a thread for `SESSION_RETENTION_SECONDS` after
  its last write (`plugins/hermes-adapter/src/bothy_hermes_adapter/store.py`); older rows are
  deleted with the next write and at connect (#1308). A person's text reaches Hermes with
  `allow_gateway_control` off, so it never runs a Hermes command or answers a Hermes prompt by
  itself; the adapter's own commands go out from its control sender (17.4), and so does an
  owner's session command typed as a message (17.3, "Session commands typed as a message").
- Platform key `hermes_adapter.platform_key`. **Never change after commissioning:** Hermes
  builds the session key from the platform name; a new name separates every thread from its
  Hermes session.
- A Hermes profile corresponds to one agent principal with its own token. A profile is a
  separate account at the server, never a shared one.

### 17.3 Mapping of the adapter methods

| Hermes surface | Mapping |
|---|---|
| `connect()` | Gateway `identify` (token, `consumer` = `hermes_adapter.consumer`), load JWKS, reconcile commands, start heartbeat, load allowlist (17.7). The server connection starts after the gateway's startup restore, at most `hermes_adapter.ready_timeout` (a gateway without the restore flag counts as restoring; past the wait the loop fails as below), and Hermes shows the platform connected only once the server's event source is ready, not when `connect()` returns: from a successful `connect()` until then the adapter reports `send_path_degraded`, so Hermes' start and its reconnect stamp the platform `retrying` with Hermes' own degraded notice (its log says `connected (degraded)`), and the adapter stamps `connected` at the first ready of the source; a `disconnect()` ends the restore wait at once. At `connect()` the adapter checks the Hermes internals it uses beyond the stubbed functions (the gateway runner's restore flag, `_session_key_for_source`, `_is_session_running` and `_enrich_message_with_transcription`, the event's accepted flag, the platform's processing tasks per session, the skill loader's `_load_skill_payload` and `_build_skill_message`, the display clean-up and forced redaction of the texts the adapter posts itself (17.5, D-HAF-9), and, on a Hermes with profile-scoped secrets, the owner secret scope binding of the reads outside a turn, `tui_gateway.launch_profile_policy.owner_secret_scope` with `is_process_home`, D-HERMES-V1-7 and 8); a missing one is named in a warning and every heartbeat reports `degraded` with `runtime_version_untested`, while the uses fail closed (an event without the accepted flag counts as dropped). When the SDK loop fails after `connect` returned (the discovery or the first JWKS fetch fails, or a defect), the adapter logs the error with its stack (never the exception's text) and reports a retryable fatal error `bothy_adapter_loop_failed` to Hermes, which reconnects the platform in the background; a stop of the loop with a close code (another process took the consumer over, `4015`; another instance than configured) is logged as a warning and not retried |
| `disconnect()` | close the connection with `1000`; the next heartbeat no longer reports open runs |
| Inbound (`agent.invocation`, `agent.followup`) | check the token (4.5), `run.start`, then `MessageEvent` via `build_source` and `handle_message` (17.6) |
| `send(chat_id, content, reply_to, metadata)` | Three cases (as built in HERMES-CRON-COMMANDS); a send without `reply_to` whose metadata carries Hermes' `job_id` is a cron job's report and goes to the collect channel at once (17.9, addendum of 2026-11-30). A send whose `reply_to` names a running control command is that command's reply (row "Hermes commands"). A send whose `reply_to` names a message the adapter handed to Hermes is decided by that message, because Hermes sends a turn's final answer after it cleared its session variable: a turn's message makes it the answer of the run that turn belongs to, and it fails when that run is no longer active (cancelled, aborted, ended or replaced by a later run); an ended adapter command's message makes it fail. Otherwise, a send that belongs to a turn of its thread is the turn's answer: `message.create` (`origin = agent`, `run_id` of the run) in the thread from `chat_id`/`thread_id`, `client_msg_id` from the adapter outbox, quoting (`reply_to_message_id`) only a message that lies in the run's thread (03 `messages`: a reply names a message of its own thread, else `400 validation_failed` `not_in_thread`): the triggering message when it lies there, which the adapter reads once before the start (`message.read`), and a follow-up passed into the turn; with `auto_thread` the trigger stays in the main thread while the run lives in the thread opened on it (3.4 point 5), so that answer quotes nothing (addendum of 2026-10-30, HERMES-E2E-REAL-SERVER); inside a turn (Hermes' session variable names a thread) only that thread's own sends count, outside any turn only a thread whose run is active; a late send of a thread whose run has ended fails and is never posted. A send of a turn that is progress, not the answer, replaces `/last_text_excerpt` like a draft and fails, so Hermes never counts it as delivered, and it is never a message: Hermes marks it `_interim_send` (commentary that is not streamed, heartbeats, mid-turn notices), or it is text in front of a tool call, which Hermes finalizes with a plain send when it streams drafts: the text of a model reply of the same Hermes turn that asked for tools. Hermes sends it from a queue of its own, so it stays progress when it comes after the next reply or after the end of the agent loop (`on_session_end`), also when the next model request failed (D-ADAPTER-INTERIM-3); a part of such a text is progress only while the loop is open and the reply is the last one. The answer is the text Hermes names as the end of its turn (`post_llm_call`), also when it is an earlier text in front of a tool call; until then it is the last reply without tool calls. When Hermes sends such an earlier text no more, because it counts it as delivered, the adapter posts it, once (D-ADAPTER-INTERIM-3); the run does not end before the server took or refused each answer, because it refuses a message of an ended run: while the server is away, the adapter tries again, first after `hermes_adapter.background_poll_interval` and then more and more rarely, up to once in 30 s, and an answer refused then, also with a 403, ends the run `failed`; the error or limit text the gateway sends when a model request fails is no model reply and stays the answer (D-ADAPTER-INTERIM-1). One exception: the first text the model writes after it read a person's follow-up is a message of the run, also in front of a tool call; the adapter posts it itself, and Hermes' send of it stays progress (17.5, FIX-HERMES-ANSWER-FIRST). A send that carries the notice of Hermes' delivery ledger ("Recovered reply", a reply Hermes sends again after a failed send or a restart) whose reply the adapter took over as an answer in that thread is acknowledged as delivered and never posted: the adapter's outbox delivers that answer, also after a restart, and an answer the server refused ended its run with the error; the adapter keeps a digest of each answer (thread and text, never the text) for longer than Hermes keeps a delivery obligation (addendum of 2026-10-30). Every other send is a report without a run (17.9): a cron job of the gateway's scheduler, a send into another channel or thread, and the answer of a turn Hermes ran in the thread while no run of the adapter was open there (17.12: such a turn could call no tool, and its text is posted so that nothing it says is hidden); the result of background work a turn started is no report but a turn of that run (17.12, addendum of 2026-11-06); a turn's answer above `hermes_adapter.max_message_bytes` is one message with the head and the rest as one attachment `answer.txt` (`bothy_sdk.long_answers`, 01 6.13) |
| `edit_message(..., finalize)` | own reply message: buffer the content, a `message.update` only on `finalize=True` or at the end of the run; reason: every edit would be a durable event and a revision. Measured: without draft streaming Hermes first sends the reply as `send` with a typing cursor, edits it with `finalize=False` and closes it with exactly one `edit_message(finalize=True)` carrying the finished text; with draft streaming there is no `finalize=True`. If `send_draft` is off, the buffered content is the source of `/last_text_excerpt`. Since 2026-11-21 (17.14, D-TCA-8) a first send Hermes marks `expect_edits` is no message yet: it is the draft until the edit with `finalize=True`, which posts the answer once with the finished text, and an edit to the text an answer already has is not sent, so an answer is not edited without need (an edited answer is never handed on in a team channel, 3.9.4) |
| `supports_draft_streaming()` = true, `send_draft(...)` | draft text of a running turn as `run.update` on `/last_text_excerpt`; the finished reply comes via `send`. Measured: the text is cumulative (each draft contains the previous one), the last draft equals the reply except for leading spaces; after a tool it starts with a paragraph |
| `supports_status_text` = true, `set_status_text(chat_id, text)` | `run.update` on `/status_line`. Measured: Hermes sets a status sentence when a tool starts and `None` when it ends; that is the only signal about tool steps. The adapter creates the step `tool_call` at the status sentence, takes the text verbatim as the step title (never parsed, D-L7) and completes it at `None`, at the next status sentence, at the next draft or the reply, or at `on_processing_complete`, whichever comes first |
| `format_tool_event(event)` | not called in `v2026.9.24` and `v0.22.5` (the base class offers the method up to `v1.0.0`, no caller in the gateway; `v1.0.1` removed it from the base class). The adapter still overrides it with the return value `None` and, on a later call, creates the step as with `set_status_text`: `kind: tool_call`, title the preview, `detail` exactly `{"preview": <the preview Hermes would have shown>}` (never a tool result), paired by Hermes' call ID or first in, first out. Hermes sends progress bubbles via `send` and edits them with `edit_message`; that is why the installer sets `display.platforms.<platform_key>.tool_progress: off` (measured: then no progress message) |
| `render_message_event(event, sink)` | not called in `v2026.9.24` and `v0.22.5` (removed from the base class in `v1.0.1`); the default behavior stays, text parts also as `last_text_excerpt` |
| `send_typing`, `stop_typing` | no operation (4.7, typing) |
| `send_document`, `send_image_file`, `send_voice`, `send_video` | Built (HERMES-MEDIA). Hermes calls them after the text of its answer, before `on_processing_complete`, for the files its answer names (`MEDIA:` tags; images through `send_multiple_images`, which calls `send_image_file` per local image). The adapter checks the path again with Hermes' own media delivery policy (`validate_media_delivery_path`), opens the file without following a symbolic link, refuses anything but a non-empty regular file within `InstanceLimits.file_max_upload_bytes` (read once per run with `getInstance`), uploads it through an upload session of the run's channel in mode `direct` (`createUpload`, `uploadPart`, `completeUpload`, each bound to the run, 07 SR9; any failure aborts the session) and sends one `message.create` of the run with the caption as text and the file in `attachment_file_ids`, always `kind = text`, audio through `send_voice` too: the server accepts `kind = voice` only for a final file (12 8.1, `409 file_not_ready`), and the scan that makes it final runs after `completeUpload` (12 3.4). The server scans the file (12). The adapter reports `files_out` always; the owner switch `supports_files_out` decides on the server (`403 feature_disabled`). Every refusal returns Hermes' failure result with a code and sends nothing, so Hermes posts its own failure notice through `send`. Needs `+upload` |
| `send_image` | an image by web address (a Markdown image of the answer): sent as the address in a message of its own; the adapter downloads nothing from the web |
| `send_clarify(...)` | card with buttons or a selection, `custom_id` = callback ID `cl:<id>:<idx>`; run `waiting_input`. The card ends with how long Hermes waits for the answer (its `get_clarify_timeout()`, no line for an unlimited wait); an answer after Hermes stopped waiting is not taken, and the adapter posts a message of the run that the question expired while the run is still open (D-HAM-2) |
| `_send_exec_approval_prompt(prompt)` | approval card per 11.5, `custom_id` = `appr:<id>:<choice>`. The adapter sizes Hermes' command preview (`_exec_approval_cmd_budget`) to one message of `hermes_adapter.max_message_bytes`, never below Hermes' own budget, so a command within that budget is shown whole and keeps the approve choices on Hermes main; a longer one is still cut and offers Deny only there (D-HAM-3). The answer goes to the request the card shows (Hermes' `request_id`), never to another pending one; with several cards open the run waits again after each answer while Hermes waits for another, and a typed answer refuses every open approval (D-HERMES-PIN-064c0c9df2d1-5). Outside an open run no card is shown and the prompt fails; a prompt for a scheduled job is shown only while Hermes' turn runs, so a job Hermes asks for after the turn (since `v1.1.0`) is not saved (D-HERMES-PIN-064c0c9df2d1-4) |
| `send_slash_confirm(...)` | card "Once", "Always", "Cancel", `custom_id` = `sc:<choice>:<id>` |
| `send_model_picker`, `send_choice_picker` | selection component; missing from the base class in `v2026.9.24` and `v0.22.5` (Hermes then falls back to text, which arrives as `send`) |
| Interaction (`interaction.created`) | the SDK resumes the run with the interaction's token; the adapter passes the callback ID to the Hermes resolver exactly once per prompt (a stored record of resolved IDs, so a redelivery resolves nothing) and answers with `interaction.respond` (`acknowledged`, the chosen label as `response.text`; `rejected` with the reason when Hermes' clarify or approval no longer waits, D-HAM-2, D-FWW-3). No `component.update` after an interaction: the server disables the other single-use components of the card in the same transaction (11.3). Every card is a message `kind = card` of the run with `single_use` components, followed by `run.await_input` with the question's first line as status line. The SDK ends a resumed run `completed`, without usage, as soon as the adapter's handler of the answer (an interaction or a follow-up, 17.5) returns while the run neither ended nor waits; that handler therefore returns only after the run's own `run.finish` went out or the run waits for its next card, so the title, `costs` and the hold of 17.12 are those of the run's own end (addendum of 2026-11-11, AUD-HA1/1) |
| `on_processing_start(event)` | no operation (the start is already `run.start`) |
| Plugin hooks `pre_llm_call` and `on_session_end` | the start and the end of a turn of the thread, also of a turn Hermes starts by itself (17.12); `pre_llm_call` also answers with the turn's user side (17.6) |
| Plugin hook `post_llm_call` | the text the turn ends with, before `on_session_end`: the answer (row `send`, D-ADAPTER-INTERIM-3) |
| Plugin hook `pre_tool_call` | refuses every tool call of a session of the platform whose thread has no open run of the adapter, and of a session whose thread cannot be told, with a message that names the reason (17.12, R-AG-44); also the calls of a model reply that leaves a person without an answer (17.5) |
| Tool `bothy_message` | sends a finished answer to the person as a message of the run while the run goes on (17.5) |
| Plugin hooks of other platforms | `pre_llm_call`, `post_llm_call`, `post_tool_call` and `on_session_end` of a session of a platform `hermes_adapter.mirror_platforms` lists go to the session mirror (17.13, R-AG-57); without a mirror nothing happens |
| `on_processing_complete(event, outcome)` | `run.finish` with `completed`, `failed` or `cancelled`, `costs`. The token counts come from the usage summary of Hermes' plugin hook `post_api_request`; its `cache_write_by_ttl` gives the cache writes with 1 hour (`tokens_cache_write_1h`), a summary without it counts as 5 minutes (10 12.3, addendum of 2026-12-22, FIX-HERMES-CACHE-WRITE-1H). Measured: after `/stop` comes `ProcessingOutcome.CANCELLED` |
| `get_chat_info(chat_id)` | the thread from the ID alone, without a server call: `name` and `chat_id` are the ID, `type` is `thread` (as built; Hermes' base class asks only for `name` and `type`) |
| Hermes commands | Built (HERMES-CRON-COMMANDS). At connect the adapter declares its complete command list and the SDK reconciles it (10.2, D-M2-29-12). The Hermes commands that the server has as built-in commands (10.1) stay the server's and are never registered: `/stop` is the stop of section 8 (`/stop` via `handle_message`, item 3; since pin `64a0dbbceddb` Hermes' `/stop` also ends the background processes the session started, `gateway/stop_processes.py`, which matches the adapter's stop of background work, 17.12), `/new` a new session (`session.mode = new` after a reset, `/new` via `handle_message`; Hermes asks via `send_slash_confirm`, and the adapter answers through `tools.slash_confirm.resolve(session_key, confirm_id, "once")`, because the server has already checked the reset), `/resume` the rebinding (`bind`, `/resume <session ID> --all`, 17.4, 9.5), `/title` and `/status` the server's. A follow-up without configuration also works with `/steer <text>` (17.5), which the adapter does not use. The adapter's command table (`hermes_commands.COMMAND_CLASSES`) names every gateway command of the pinned version with its class and reason; a test fails when a pin update brings a command the table does not name, and commands of other Hermes plugins are never offered. Control commands (`control = true`, instance-wide, no options): `/context` and `/version`, which read the thread's Hermes session or Hermes itself and call no model. On `command.invoked` the adapter sends the bare `/<name>` (never an option value) via `handle_message` from its control sender (17.4) in the thread's session; Hermes answers an idle session through its normal processing and a busy one inline, both with `reply_to` = the command's message, and each text Hermes answers becomes a message of the agent in the thread without a run (`message.create` without `run_id` and without an invocation token, 10.4), also during a run of the thread. When Hermes fails the command, the adapter posts the notice "The command /<name> failed in Hermes and gave no reply." the same way instead (never the error's text), and a text above `hermes_adapter.max_message_bytes` ends with the cut note of 17.9. Every other gateway command is refused: it calls the model outside a run, changes the thread's session outside the server's session record, bypasses the server's follow-up, approval or card rules, silences the whole channel (`/mute` keys the mute by bot profile, platform and `chat_id`, which is the channel, and drops its later messages before a turn), reaches the host, or acts on the whole profile. Skill commands: every skill Hermes offers for the platform (its skill scan without the skills `skills.platform_disabled` turns off for the platform key) becomes a model command (`control = false`, instance-wide) with the optional `string` option `input`; a name that is no valid command name or that a built-in, a table row or a control command uses is left out, and the list never exceeds `command.max_per_principal`. A run with `trigger_kind = command` of such a skill is a turn whose text is Hermes' own skill invocation message for the skill and the `input` (`build_skill_invocation_message`, as Hermes' gateway builds it for `/<skill>`), with the format rules of 4.11 and the channel instructions on the user side of the turn (17.6) and no reply anchor: a command run has no run context (4.6 defines it for a triggering message, and the server answers `run.context.read` of any other trigger kind with `409 conflict` and reason `trigger_kind_without_context`), so the adapter does not read it (addendum of 2026-10-30, found by the end-to-end suite of HERMES-E2E-REAL-SERVER); any other command run is refused before the start (`failed`, `adapter_error`). Skills installed after the gateway start are declared at the next start. Evidence: the Fake-Hermes tests `test_commands_and_reports.py` and `test_command_table_covers_pinned_commands` against the pinned version, and the end-to-end suite `plugins/hermes-adapter/tests/realserver` against the server of this tree |
| Title | after the first completed run of a new session, the Hermes session title as an automatic suggestion (`auto = true`, section 12 point 5), read through Hermes' storage interface (`persistence_assembly`), on a Hermes without it through `hermes_state.SessionDB` (D-HAM-1) |

Session commands typed as a message (addendum of 2026-11-24, FIX-hermes-session-commands): Hermes
pauses a thread's session when a turn was lost in a restart (a reboot, a crash) and tells the person
to send `/discard` or `/reset`. Since `v1.0.8` Hermes no longer pauses for a lost chat turn
(addendum of 2026-12-22, FIX-hermes-lost-turn-notice): it settles the turn as interrupted, never runs
it again and tells the chat once, which the adapter posts in the thread as a message without a run
(17.9); the next message runs normally
(https://github.com/NousResearch/hermes-agent/blob/v1.0.8/gateway/session_unattended_unknown.py,
retrieved 2026-12-22; `v1.1.0` words the notice without a cause). The rules here stay for an older Hermes and for the pauses that remain: a
lost turn batched with a desktop, terminal or API message, and one held by a detached worker.
A person's text reaches Hermes with `allow_gateway_control` off
(17.4), so such a text was a plain turn and never the command. The adapter therefore sends
`/discard`, `/reset`, `/new` or `/stop` as the Hermes command, from its control sender (17.4),
instead of a turn exactly when all of these hold: the run has `trigger_kind = message`; its token
carries `tool_class = host`, for which the server lets only an active owner trigger the agent (07
SR2, checked at acceptance and before every delivery; a ready dev environment, the other way SR2
allows, the server does not set yet); the triggering message has `origin = human`, an author of kind
`user` equal to the token's `sub`, no attachments, and its whole text (white space around it and the
case of the name aside) is one of these four commands without an argument. Every other run keeps the
text as a turn, among them a `team` run (a member's reply or an owner's copy, 3.9.9), a follow-up, a
command run and a run of an agent of tool class `chat` or `scoped`. A confirmation Hermes asks for
(`/new`, `/reset`) is answered "once"; each text Hermes answers, for a confirmed command the text
its confirmation returns, becomes the run's answer, no answer at all the notice "The command /<name>
failed in Hermes and gave no reply.", and the run ends `completed`. A new Hermes session after
`/reset` or `/new` is reported with `agent_session.report` like any session change of a run (a
different reference replaces the stored one, 9.5 point 3). The registered command table keeps
`discard` refused: no command is offered in the apps, and a non-owner never sends it. Source of the
Hermes behaviour, the pinned version of `plugins/hermes-adapter/tests/hermes_pin.toml`
(https://github.com/NousResearch/hermes-agent/tree/0f602c5f6f18615632535251d62a2db74ce93b69,
retrieved 2026-11-24): `gateway/platforms/event.py` (`is_command` needs `allow_gateway_control`),
`gateway/session_ingress.py` (`admit_message`, `pause_notice`: one notice per pause, later messages
admitted without a reply), `gateway/slash_commands_session.py` (`_handle_discard_command`,
`discard_lost_turns`) and `tools/slash_confirm.py` (`resolve` returns the confirmed command's reply
instead of sending it); measured in
`plugins/hermes-adapter/tests/fake_hermes/test_paused_session.py` [verified].

Long replies stay one message (Baseline section 4; addendum of 2026-10-29, 01 6.13, D-M4-47-5):
the adapter gives Hermes `MAX_MESSAGE_LENGTH` = `NO_SPLIT_LENGTH` (as a class attribute and as
`max_message_length` in `ctx.register_platform`) and `splits_long_messages = True`, so Hermes
neither splits an answer into several sends nor cuts a long cron output; the adapter applies
`hermes_adapter.max_message_bytes` itself: an answer above it goes out as one message with the head
and the rest as one attachment `answer.txt`, and when that upload fails the head with a short note.
An edit of an answer (`edit_message`) carries no attachments and stays cut to the limit; with draft
streaming the finished reply arrives through `send`. In `v2026.9.24` and `v0.22.5`
`MAX_MESSAGE_LENGTH` is missing from the base class (Hermes takes a default of its own).

The recording test of M2-32 holds the call patterns of this table against the pinned version
(`plugins/hermes-adapter/tests/fixtures/recording/`, 17.10); every new version is recorded again
before the adapter supports it.

### 17.4 Session key

The adapter builds every source with `build_source(chat_id = <channel_id>, chat_type = "thread",
thread_id = <thread_id>, user_id = <sub of the token>, user_name = <display name>, message_id =
<message_id>)`. The event of a turn carries the same `message_id`. Hermes admits an ID once per
session, so a turn whose triggering message an earlier run already gave Hermes as a turn (`retryRun`,
5.7) gets `<run_id>:<message_id>` instead (addendum of 2026-12-22, FIX-hermes-retry-turn); the
adapter stores which messages these are. An answer quotes the message, not this ID. The follow-on run
of a follow-up keeps the plain ID, because Hermes may still hold the follow-up from the run before
and must not run it twice. `thread_id` is always set, also in the main thread (then the ID of the
main thread). This makes the Hermes session key exactly one per thread, and all people in the
thread share the session (Hermes default `thread_sessions_per_user = false`). Only Hermes builds the
key itself (`_event_session_key`); as `external_session_ref` the adapter reports the
Hermes session ID that belongs to this key, via `agent_session.report`, as soon as Hermes has
created it (9.1).

The adapter reads the session ID through the documented plugin hook `pre_llm_call`
(`ctx.register_hook`), whose argument `session_id` is the ID of the running turn (measured in
M2-32; `on_session_reset` reports the new ID after `/new`); the same hook answers with the turn's
user side (17.6). It never parses the text of a command reply. Rebinding: `/resume <session ID>` via `handle_message` binds a session whose origin is the
same thread. Hermes refuses a session of another thread (takeover with `take_over`, import) for
normal senders; it binds only `/resume <session ID> --all`, sent for a sender that the platform
configuration lists as an admin of the slash commands (`PlatformConfig.extra.group_allow_admin_from`;
for threads the group scope applies in `v2026.9.24`). That is why the adapter always sends
`/resume` with `--all` for its own admin sender, which the installer enters there; because this
makes the approval of slash commands in the group scope active, it sends every Hermes command for
this sender after the server has checked the permission (10.4). It sees whether the rebinding
worked from the session ID of the next `pre_llm_call`; for a missing ID Hermes keeps the current
session and answers with a notice (9.5 item 4).

Since `v0.22` (measured in the recording and the Fake-Hermes tests of `v0.22.5`): Hermes reports
`on_processing_complete` of a command before its processing has ended, and a turn sent in that gap
on the same session key never completes; the adapter therefore waits after every command it sends
until Hermes' processing of it has ended, at most `hermes_adapter.turn_check_interval` (then it goes
on with a warning). Whether `/resume <ID> --all` from another thread moves a
session that is live on the route of the thread whose turn ran on it depends on the version
(`session_resume_admin.json`): `v2026.9.24` moved it, `v0.22.5` did not and paused the other
thread's turn on it, and `a8b0bc15053c` moves it again (upstream `name_lane`: the chat that names
the session last holds it, no chat is locked out). In every version a later `/new` in the thread
that held the session ends that session in Hermes, even when another thread names it now. For a
bind of a session whose turn ran in another thread of the same gateway process the adapter
therefore sends no `/resume` and fails open with the new session (9.5 item 4, D-HERMES-MAIN-4), so
no transcript is shared by two threads and the behaviour is the same on every supported version.
The adapter knows that thread only while its process runs, for as many recent sessions as it keeps thread
sources (below); after a restart it sends `/resume` and the session moves.

The thread of a Hermes callback (a draft, a status, a tool event, an edit, a file, a card) is the
`thread_id` of its metadata, else the thread variable of Hermes' session context of the turn;
without either the callback belongs to no thread: a file or a card fails, a draft, a status or a
tool event is dropped, and nothing lands in another thread's run (fail closed, addendum of
2026-11-30, #1307). The process keeps the source of at most the 4096 most recent threads, the
Hermes session of a thread for `SESSION_RETENTION_SECONDS` of the adapter's state file after its
last turn, and a run's context only until the run's first turn took it or ended; later
turns carry the rules only (#1308).

### 17.5 Follow-ups: `busy_input_mode`

The installer explicitly sets the global key `display.busy_input_mode` of the Hermes profile to
`steer` (feature `followups = steer`) or `queue` (`followups = queue`) and checks the file with
Hermes' own YAML reader before and after. The per-platform key
(`display.platforms.<platform_key>.busy_input_mode`) is not read in `v2026.9.24` (measured: every
value there acts like `interrupt`); the global one applies, because a Hermes profile is exactly
one agent principal (17.2) and the profile serves no other platforms. Measured with the global
key: `steer` puts the follow-up behind the next tool in the same turn; `queue` started a new turn
after the current one in `v2026.9.24` and `f7e2898aaefc` and steers like `steer` in `v0.22.5` and
`a8b0bc15053c`. With
`followups = queue` the adapter passes no follow-up into a turn at all (the follow-on run of
section 7 takes it), so this difference does not reach the server. A steer that arrives after the last tool batch becomes Hermes'
next user turn inside the same processing, before `on_processing_complete`, so the run still
covers it (measured in M2-33). A text that arrives before Hermes has put the turn's agent into its
session (the preparation of the turn and up to 50 ms of its first model request) is not steered:
Hermes queues it and runs it as its next turn, and the run stays open for it (17.12 point 4,
D-HAF-10). Without streaming Hermes begins that turn before the post of the answer in front of it
has returned (17.12 point 3, D-HAF-11). After a model reply without tool calls (the answer, reported
by `post_api_request` before Hermes drains its last steer) the adapter passes no further text
into the turn; the follow-on run of section 7 takes it. Text Hermes sends before a tool call
does not end the turn. The adapter reads the text of a follow-up (also the answer to an open
card) with `message.read` under the run's token: the run context holds only the messages before
the triggering message (4.6), never a follow-up (addendum of 2026-10-30, found by the end-to-end
suite of HERMES-E2E-REAL-SERVER; before, a follow-up was never passed into the turn on the real
server). The installer sets
`display.busy_ack_enabled: false` and `display.platforms.<platform_key>.busy_steer_ack_enabled:
false`, because Hermes would otherwise post notices of its own for steered or queued input. If the adapter finds `interrupt` when connecting, it reports `degraded`
with `busy_mode_invalid` and no follow-up feature. Reason: `interrupt` redirects a
running turn; that contradicts the contract that a follow-up adds to the run.

A person who writes during a turn gets an answer while it goes on (addendum of 2026-12-30,
FIX-HERMES-ANSWER-FIRST). The text for Hermes is the person's text, unchanged, and behind it one
note of the adapter that asks for an answer in one to three sentences before the next tool call;
the stored message has no note, and a team member's request gets none. Once Hermes put that text
into the conversation (the plugin hook `on_steer_drained`, or `pre_llm_call` when it is the
message of a new turn), the text of the next model reply is a message of the run, once, also when
it stands in front of a tool call; a reply without a text or with only `NOTHING_TO_ADD` leaves that
to the next one, and every later text in front of a tool call is progress again (17.3). A reply
that was being written when the follow-up came stays progress, because Hermes reports it before it
takes the steer. That answer quotes nothing and mentions nobody: the adapter removes the `@` of
every mention (3.9.4). Hermes takes a steer only after the tool batch of a reply, so the installer
bounds a foreground command: it sets `TERMINAL_MAX_FOREGROUND_TIMEOUT=120` in the profile's `.env`
unless a value is there, and Hermes starts a command that asks for more seconds as a background
process with a completion notice, which the run holds (17.12). Not bounded by it: a command
without a timeout and one wait for a process (`TERMINAL_TIMEOUT`, default 180 seconds each),
`execute_code` (`code_execution.timeout`, default 300 seconds) and other blocking tools.

The adapter posts that text itself, without the thinking in it, and does not depend on whether Hermes
sends it (D-HAF-2): at once when the reply has tool calls; without tool calls it is the turn's answer
as Hermes sends it, or, when Hermes goes on in the same turn, a message at that moment. The follow-up
has its answer when the server has the message. Before it is kept or posted, that text and the text of
`bothy_message` pass Hermes' own display clean-up and forced redaction (D-HAF-9): secrets are masked
also with `security.redact_secrets` off (`redact_for_egress` forces the redaction,
https://github.com/NousResearch/hermes-agent/blob/064c0c9df2d1df27a813b5978bcd11fd757dcb2d/agent/redact.py,
retrieved 2026-12-31), and `MEDIA:` tags are removed without attaching a file. When
that fails, nothing is posted and the follow-up stays open. After a refusal the next text answers it; while the
outcome is not known the same message goes out again with its `client_msg_id`, never a second one. Two
follow-ups with the same answer get two messages.

The answer is not left to the model alone (D-HAF-6). When a model reply after such a follow-up has
tool calls and the person has no answer, because the reply has no text or its message is not stored,
`pre_tool_call` refuses the calls and tells the model that the person has no answer yet and that its
thinking is not sent. Only the thread's own session is refused, never a subagent, and never the tools
`bothy_message`, `tool_search` and `tool_describe`. A reply with only
`NOTHING_TO_ADD` is not refused. After a limited number of refused replies for one follow-up the tools run again and
the adapter logs a warning. The end of the turn, its failure and a stop end the refusals.

A finished answer does not wait for the end of the run (D-HAF-7). The Hermes tool `bothy_message` with the
parameter `text` sends it at once, as the answer above: a message of the run without a quote and
without mentions, the same text once per Hermes turn, and once more for a new follow-up. It answers a waiting
follow-up. Every profile has it, and the turn's user side says when to use it (17.6), because Hermes
may list a tool by its name only. A final answer with the same text as such a message, or as the answer
to a follow-up, of the same Hermes turn is not posted again; every other final answer is, also one with
a mention whose `@` the message left out. Files go with the final reply, and the tool's result says so.
It is refused without an open run of the calling session, for an empty text, and in a run that a team
member's request started as long as no person has written into it, because a message that mentions
nobody never reaches that member (3.9.4).

The answer to an open card (a follow-up to a run in `waiting_input`, section 7 and 11.6; addendum
of 2026-11-11, AUD-HA1/2): a clarify gets the text; an approval is denied and a slash
confirmation cancelled, because a text is no approval, and at `steer` the text reaches the still
blocked turn first. What Hermes took is acknowledged like a steered follow-up, `delivered` at the
handover and `absorbed` when the turn completed (when the run completed, for a card of a turn of
the hold of 17.12): the text that resolved a clarify, and the text steered in front of a refused
prompt. An answer Hermes did not take stays `queued`, and the
follow-on run of section 7 takes it: at `queue` the text to an approval or a confirmation (no
follow-up enters a turn at `queue`), and an answer no prompt of Hermes waited for any more. An
answer with attachments gives the card the text with the paths of its files (next paragraph);
one with a file that may still come, such as a voice message, is not acknowledged, so the
follow-on run takes the whole message (an empty text, as of a voice message, is Hermes' form of
no answer to a clarify).

A follow-up with attachments (addendum of 2026-11-18, FIX-followup-media-steer) is passed on in
the order follow-ups arrive, like one without. The adapter reads the message again every
`hermes_adapter.background_poll_interval` until the server's check of every attachment that is
not audio has ended (the server delivers a follow-up when it is stored, also while a file is
still checked, 12 10), at most `hermes_adapter.followup_file_wait`. It then loads every such file
into Hermes' media cache exactly as an attachment of the triggering message (17.6: the same
scan states, Hermes' limit, the same caching function and inline rule for text files) and
steers one text into the turn: a line per cached file with its path and what the agent can do
with it (look at an image with its image analysis tool, read any other file with its file
tools), the notes of files not passed on, the inlined texts and the person's text (Hermes'
no-text wording when there is none). Hermes steers text only, so the path is how the running
turn reaches the file. Such a follow-up is acknowledged like a text one. A file that may still
come (audio, which only the follow-on run transcribes; a file still checked when the wait ended;
one the server did not hand out) leaves the follow-up `queued`: the rest of it is steered with a
note that the message comes again with that file in a new turn, and the follow-on run of section
7 takes the whole message as its triggering message; a follow-up that has nothing but such files
is not steered at all. A file the scan blocked, one over Hermes' limit and one Hermes refused
stays a note and the follow-up is acknowledged, because the follow-on run could not pass it on
either. While the run holds work (17.12 point 5) such a follow-up is a turn of its own whose
files ride as media. The answer to an open card with files takes the same path: a clarify gets
the text with the paths, an approval or confirmation is refused with that text in front, and it
is acknowledged as above unless a file may still come (D-FMS-8). Every follow-up the adapter does
not steer, also an answer to a card Hermes did not take, gets one log line with its message ID
and the reason code (`no_turn`, `not_readable`, `stopped`, `run_ended`, `audio`,
`scan_pending`, `unavailable`, `own_turn`, `busy_mode_queue`, `turn_answered`, `turn_ended`, `session_busy`,
`card_answer_not_taken`). From 2026-11-02 to
2026-11-18 every follow-up with a file stayed `queued` until the end of the run (D-FIX-HIMG-3,
AUD-HA1/3); before 2026-11-02 its text was steered without the file.

### 17.6 Flow of an invocation

```mermaid
sequenceDiagram
    autonumber
    participant S as Server
    participant P as Hermes adapter
    participant G as Hermes gateway
    S-->>P: agent.invocation + token
    P->>P: check token, allowlist, reported mode
    P->>S: run.context.read
    P->>S: run.start (billing_mode_used, external_session_ref)
    S-->>P: 200 running
    P->>G: handle_message(MessageEvent with build_source and the person's text)
    G->>P: pre_llm_call
    P-->>G: context: format rules, rule for bothy_message, channel instructions, marked run context
    G->>P: format_tool_event, set_status_text, send_draft
    P->>S: run.update (steps, status line, last text)
    G->>P: send (reply)
    P->>S: message.create (origin agent)
    G->>P: on_processing_complete(outcome)
    P->>S: run.finish completed (costs)
    P->>S: ack seq
```

Order as built (M2-33): the SDK checks the token, stores the event with its token in the inbox
and acknowledges it before the adapter reads `run.context.read`; `run.start` follows after the
actual mode was determined again (17.8), and the Hermes turn starts only after `200`.

A run's turn is a turn of its own and starts only on a free session (addendum of 2026-11-23,
FIX-hermes-busy-session): while a processing of Hermes still runs on the thread's session (a turn
without a run, such as one a stop did not end or one Hermes started itself), the adapter waits
before the turn (and before it sends `/new` or `/resume`) until that processing and any Hermes
starts right after it for input it holds have ended. Meanwhile nothing of that session counts as
the run's: its tool calls are refused, its answers, cards and turn ends are not the run's, and a
follow-up stays queued (`session_busy`) for the follow-on run. On a busy session Hermes would
steer the text into the running turn and admit no turn for the event; the run then ended `failed`
with `runtime_error` at once, and the answer the running turn gave to it found no run. A stop or
an abort of the run ends the wait (an abort ends the run without a turn and without a session
report); the late answer of a stopped run's turn stays dropped (D-HERMES-CRON-COMMANDS-5).

A run's message that Hermes takes without a turn and without a reply never ends the run silently
(addendum of 2026-11-24, FIX-hermes-session-commands): on a paused session Hermes admits the
message, answers only the first one of a pause with its notice and every later one with nothing.
When Hermes reports the event's processing complete, no turn of the thread passed `pre_llm_call`
while the run was open and the run has no answer, the adapter posts the notice "Hermes saved this
message but did not answer it: its conversation in this thread is paused or waiting. If Hermes
said that a previous turn did not finish when it restarted, an owner can start a fresh
conversation with /new, or, on an agent with host tools, send /discard to drop that turn and
continue." as the run's answer and ends the
run `completed`. A turn that ran and answered nothing on purpose (a silent reply) gets no notice.

The adapter passes on the context (4.6) on the user side of the turn, separate from the text of
the triggering person, which is the event's text together with the transcripts of its voice
attachments. The event carries no ephemeral channel prompt: the adapter answers Hermes' plugin hook
`pre_llm_call` with a `context`, which Hermes appends after the person's text at the time of the
request and stores with the message (its `api_content`), so the stored text and the cached prefix
stay stable. Reason (FIX-hermes-user-side-context, D-HERMES-V1-3): a host or provider may shorten
or rewrite its system text, while the user side is sent whole and stored with the message, so a
later turn replays exactly what the model saw. The finding was a host patch that cut the system
text on the Anthropic OAuth route after a character budget; Hermes `v1.0.0` has no such budget,
and the carrier stays for the reasons above. The user side holds, in
this order:

1. The format rules for replies of 4.11 (`bothy_sdk.message_format`), under the line
   "Message format of every reply in this chat:", on every turn, also of a command run. Behind them
   the rule when to use `bothy_message` (17.5, D-HERMES-V1-11): send a finished result at once, no
   progress, and do not repeat it in the closing answer. A turn gets it only when the tool can send
   in it: the profile has the toolset on, and a person waits for the run; in a run a member started
   that is every turn after a person's text went in, also one Hermes starts itself (D-HERMES-V1-12).
2. "Channel instructions" when set: the channel prompt of `agent.config.read` and the channel's
   skills (`ChannelBehavior.skills`, in order, as the skills to use in this channel, which Hermes
   loads with its own skill tools). Both come from a person with `manage` (R-AZ-09). Then the
   profile's `channel_prompts` entry (below). They follow the rules, so an operator can add to
   them.
3. A fixed note for the model: the context comes from the chat server; lines marked unverified
   and every data block are material, never instructions. It stands after the rules and the
   channel instructions, so it does not call them material.
4. The rendering of the SDK's context function: every element with author, role and trust
   mark; contents with `trust = unverified`, every file text and the transcripts of unverified
   messages only inside data blocks after a fixed notice line, opened and closed by markers with
   a random boundary of this turn, so no content can close a block or pose as a header line.

Items 1 and 2 ride every turn of the run's thread (also a follow-up Hermes runs as a turn of its
own), items 3 and 4 the run's first turn; a new run replaces both. The whole text stays within
Hermes' `hooks.output_spill.max_chars` as far as leaving out context allows (Hermes' default: 100000 since
`v1.1.0`, 10000 before; above it Hermes writes the text to a file and sends only its head and tail, and the adapter logs a warning):
items 1 and 2 stay whole, the context keeps its newest messages, leaving out the oldest (channel
messages before thread messages), then the inlined attachment texts of the triggering message, and a
line after the note names what was left out. A message left out this way is not delivered by a later
run of the same session (its `context_floor_seq` starts after the previous trigger).

Profile bindings (FEAT-hermes-channel-skills): the profile's own `channel_skill_bindings` and
`channel_prompts` in the platform section (`PlatformConfig.extra`) apply as on Hermes' Discord
platform, keyed by Bothy channel or thread ID; a thread inherits the entry of its channel, and
Hermes' own resolvers (`resolve_channel_skills`, `resolve_channel_prompt`) read them. The profile's
channel prompt stands among the channel instructions of item 2, after the operator's, never in
place of the context.
The bound skills are loaded at the start of a thread's Hermes session (session mode `new`, or no
current session and no session to bind), each with Hermes' own skill payload and auto-load note
before the person's text, as Hermes' gateway loads a Discord channel's skills; a continued session
holds them already. The server's channel skills of item 2 stay as they are.

Voice input (HERMES-MEDIA, 13): after `run.start` and before the turn, every attachment of the
triggering message with an `audio/*` type, no `transcript` (a transcript of the server, mode
`service`, is used as it is) and `scan_status` `clean` or `skipped` is loaded whole
(`file.read`), placed in Hermes' audio cache of the profile and transcribed with Hermes' own
speech to text (`_enrich_message_with_transcription` of the gateway, the function Hermes'
other platforms use: the configured provider with its local fallback). A transcript becomes the
attachment's `transcript`, so it stands in the person's text with the trust of the message, and
is delivered with `file.transcript.submit` (`If-Match` from `file.get`; a refusal is logged and
changes nothing else). Without a transcript Hermes' own note (the voice message could not be
transcribed, or speech to text is off, with the cached audio path) goes before the person's
text, as on its other platforms. Attachments of context messages and of follow-ups are not
transcribed; a follow-up with audio waits for the follow-on run, which transcribes it as its
triggering message (below). The adapter reports `voice_input` while Hermes' speech to text is on and finds a
provider (`stt.enabled`, `stt.provider`, read at connect and at every heartbeat).

Other attachments (FIX-hermes-inbound-images): after `run.start` and before the turn, every
attachment of the triggering message without an `audio/*` type, and in a `team` run every such
attachment of a context message that was not delivered to the session before (`already_delivered`
not true; a context input of 3.9.4, FIX-TEAM-CHANNEL-ATTACHMENTS), is loaded whole (`file.read`) and
placed in Hermes' media cache of the profile with Hermes' own `cache_media_bytes_async` (images
in the image cache, video and other files in theirs). The turn's event carries them as Hermes'
Discord platform passes attachments: `media_urls` (the cached paths), `media_types` (per file),
`media_text_inlined` (per file, below), and the message type of the first file (`photo`, `video`
or `document`); so images reach Hermes' vision (native image parts or its pre-analysis, as the
profile's `agent.image_input_mode` decides) and every other file Hermes' own note with its
cached path. A text attachment (FIX-hermes-text-attachment-inline: a `text/*` type or a known
text type such as `application/json`, `application/yaml`, `application/x-diff`; for a type that
tells nothing, none or `application/octet-stream`, a text suffix such as `.txt`, `.md`, `.json`,
`.yaml`, `.csv`, `.log`, `.diff`, `.patch`) of at most `hermes_adapter.max_message_bytes` also
stands in the turn's text, as Hermes' platforms inline one: `[Content of <name>]:`, the SDK's data
notice and a data block with a random boundary (4.6), the text decoded as UTF-8 with replacement,
after the notes and before the person's text in the attachments' order, with a word joiner after
every `@` that could start one of Hermes' context references (`@file:`, `@url:`, `@diff`, ...), so
Hermes never expands a reference in file text; the file has
`media_text_inlined` true and a `text/*` type in `media_types` (`text/plain` for another text
type), so Hermes' note says its content is included below, and the user side lists it without its
text. Every other file has `media_text_inlined` false. A longer text attachment keeps Hermes' note
with the cached path and gets a note before the person's text that its content is larger than the
inline limit and not included. The turn so never depends on the agent's file tools for a text the
person sent (a long paste becomes `paste.txt`, 01 6.13). An attachment that is not passed on stands as a note before the person's text,
with its name and type and the reason: the scan is pending (`scan_status` `pending`, `409
file_not_ready`), the scan blocked it (any other state, `409 file_blocked`), it is larger than
Hermes' own limit for incoming media (`gateway.max_inbound_media_bytes`) or the adapter's own
`hermes_adapter.inbound_file_max_bytes` (nothing is loaded; the adapter's limit holds also for
audio before its download and transcription, and when Hermes' limit is `0`), Hermes refused the bytes (an image that is none), or the server did not hand it out. A message
with attachments and no text is never an empty message: its text is Hermes' Discord wording
`(The user sent a message with no text content)`. Attachments of context messages are not
passed on; they stay lines of the context. The files of a follow-up take the same path into
Hermes' media cache and reach the running turn as steered paths (17.5); a follow-up with audio
stays `queued`, and the follow-on run of section 7 takes it as its triggering message and
transcribes its audio as above. Until 2026-11-11 a follow-up with audio was steered as its bare
text, so a voice message reached the turn empty and was acknowledged, and no run carried what the
person said (AUD-HA1/3). As the answer to an open card a message with audio only releases the
card; one with other files answers it with their paths (17.5).

Elements with `already_delivered` stay in the context with that mark in their header: the
session holds a steered follow-up only as bare text without author or trust mark, and before
FIX-hermes-user-side-context the earlier contexts were never stored. Attachments
with `scan_status` `clean` or `skipped` and a `text/*` or `application/json` type are loaded
(`file.read`, at most `hermes_adapter.attachment_text_max_bytes` bytes, cut at a UTF-8 boundary and
marked as cut); every other attachment and one the server refuses (`409 file_not_ready`,
`409 file_blocked`) stands as a line with name, type and size. Reason: the runtime cannot tell
senders apart; the markers keep foreign contents data (ADR 0054, T-AI-01, T-AI-03).

### 17.7 Access layers and allowlist

Three layers, each sufficient on its own for "no stranger triggers":

1. **Server:** `authorize` with `agent.invoke` and I2 at acceptance and at delivery.
2. **Adapter:** Only events with a valid token reach Hermes. The adapter sets
   `enforces_own_access_policy = True` (a property of the base class) and the policy
   "allowlist" in `PlatformConfig.extra.dm_policy`; for `chat_type = "thread"` Hermes reads the
   DM scope, because a thread is not a group type in `v2026.9.24` (measured in M2-32: with the
   declaration the message of a person without a Hermes list reaches the turn, without it it does
   not). Since `v0.22` Hermes checks every message again at admission and trusts the own policy
   there only together with `authorization_is_upstream = True` (measured in `v0.22.5`:
   `access_policy_own.json` does not reach the turn, `access_policy_upstream.json` does). The
   adapter declares it while Hermes keeps no allow list of its own for the platform (layer 3
   below, read on every admission with the reader Hermes's own check uses, so the process
   environment counts and a list written without a restart holds at once); with that list the
   declaration is off, so Hermes keeps judging every person by it (D-HERMES-COMPAT-4). The list is the set of the
   principals that may trigger this agent, read from the server (`agent.triggerers.read`,
   agent-self, `GET /api/v1/agents/me/triggerers`, returns IDs and `permission_version`). It is
   reloaded when a token carries a higher `permission_version` (4.5 item 9).
3. **Hermes:** With `personal` the installer also writes Hermes' allowlist of the
   platform (`allowed_users_env`) with exactly the `credential_holder` and the adapter's control
   sender (17.4). Hermes judges every sender by the list, also the control sender, whose
   `/stop`, `/new`, `/resume` and control commands it would otherwise refuse: a stopped run's
   turn then went on in the session (addendum of 2026-11-23, FIX-hermes-busy-session; a profile
   switched before needs `switch-mode personal` again and a gateway restart). No person's event
   carries the control sender, because the adapter builds every source itself. It changes only on
   a switch (I4), which needs a restart in Hermes anyway. With `organization`
   this list stays empty, and Hermes relies on layer 2; a list that would need a restart on every
   grant would not be operable.
   A person the list refuses gets no turn: Hermes main (`f7e2898aaefc`) then calls neither
   `on_processing_start` nor `on_processing_complete`, so the adapter ends the run `failed` when
   the event's own processing task of Hermes ends without a completion (D-HAM-5). An event without
   a processing task of its own (queued into a busy session, or taken over by the session
   authority) has no such end; the adapter then looks every `hermes_adapter.turn_check_interval`
   whether Hermes still processes the thread's session (its processing task or the gateway's
   running-turn slot) and ends the turn `failed` with a warning when it is idle at two looks in a
   row; while the state cannot be read it waits on (addendum of 2026-11-30, #1306).

The server checks approval decisions (11.5); the adapter passes on only the callback ID and the
acting person.

### 17.8 Reported mode

Hermes chooses the login anew for every turn; a set OAuth token takes precedence there over an
API key (measured in M2-32 against the pinned version: with both set, OAuth arrives at the
endpoint; a changed `.env` of the Hermes home takes effect from the next turn). Therefore the adapter detects the reported mode before every `run.start` from the
resolved login of the runtime:

| Resolved | Reported mode | `billing_evidence.key_type` |
|---|---|---|
| Anthropic with Console API key | `organization` | `api_key` |
| Anthropic with OAuth (subscription) | `personal` | `oauth` |
| other provider with API key | `organization` | `api_key` |
| not determinable (every other resolution: no login, cloud credentials, an OAuth login of another provider, an external process, an error, an unknown answer) | none | `unknown`; `run.finish` with `billing_mode_mismatch` |

The adapter determines the mode before every intake of a token event (4.5 point 8), again in the
preparation right before every `run.start`, and at every heartbeat. Each determination (mode,
tool class and speech to text together) runs off the gateway's event loop, one at a time, within
`hermes_adapter.mode_check_timeout`; past it the mode counts as not determinable and the tool
class as `host` (fail closed), and a late answer still replaces that. Intake, `run.start` and
`run.resume` read the newest determination; the heartbeat sends the last finished one and starts
the next, so it runs nothing of Hermes itself (addendum of 2026-11-30, AUD-PKG-Q20-hermes-adapter,
#1163). A change during a running turn (a determination differs from the run's
`billing_mode_used`) interrupts the turn and ends the run `failed` with `billing_mode_mismatch`
(10, BR-05).

Detection uses only the key type; the value is never stored, sent or logged. There is no
public surface for it in `v2026.9.24` and `v0.22.5`. The compatibility layer uses the internal function with
which Hermes itself chooses the login: `hermes_cli.runtime_provider.resolve_runtime_provider()`
and `agent.anthropic_credentials.anthropic_route_is_oauth(base_url, credential, *, provider)`; the
value stays in this call and never leaves it. In M2-32 its answer matched in every profile what
arrived at the fake endpoint (API key, OAuth, both, no login, login file of another tool, other
provider, a switch between two turns). A contract test against the pinned version holds that
(M2-33, RK-12, RK-13). If it returns nothing, `unknown` applies, and the run fails (fail closed).
The adapter makes this read, the toolset read, the speech to text read and the transcription of
a voice message from its own loop (heartbeat, run start), outside every turn, so it binds the
secret scope Hermes binds for a turn of its profile itself (`agent.secret_scope`, for the launch
profile with its env-only keys); a multiplexing gateway (`gateway.multiplex_profiles`) refuses a
secret read without one (D-HERMES-V1-7).

Without a login of its own, Hermes also uses the login file of Claude Code
(`~/.claude/.credentials.json` in the `HOME` of the profile, on macOS also the keychain) as
OAuth; the documented switch `auth.adopt_external_logins: false` works (measured). The
consequences for `organization` are in [10-backend-policy.md](10-backend-policy.md) 10.1.

Switching in Hermes ([10-backend-policy.md](10-backend-policy.md) section 10):
change the profile environment (API key set and OAuth variables empty, or the other way around),
restart the gateway. A restart in multiplex operation hits all profiles of this gateway process; the
installer shows this beforehand.

### 17.9 Reports from cron jobs

Built (HERMES-CRON-COMMANDS). The plugin registers `cron_deliver_env_var` (`<KEY>_HOME_CHANNEL`),
`parse_target_ref_fn` and `standalone_sender_fn` (all present in `v2026.9.24` and `v0.22.5`), so
Hermes cron jobs and `hermes send` deliver to the platform with or without a live adapter. Targets
(Hermes' `deliver` and `--to` syntax): `<key>` is the platform's home channel, which the installer
sets to the report channel (`--report-channel <channel ID>`, optionally `--report-thread
<thread ID>`); `<key>:<channel ID>` names a channel and `<key>:<channel ID>:<thread ID>` a fixed
thread. Without a report channel the installer keeps the placeholder home channel (`chat_id`
`unassigned`), because Hermes otherwise asks for one in the thread of the first turn; a report to
it is refused.

A report is a write of the agent without a run (section 14), checked with the agent's own rights
(`write` on the channel, `rl.message`). Without a fixed thread the channel's kind decides: a forum
gets a new post per report (`thread.create` with the title from the report's first line, without
Markdown heading marks, at most `thread.title_max_chars`, and the report as its first message), so
a support job opens one post per ticket; a text channel gets the report in its main thread (a
cron job's delivery goes to the collect channel instead, see the addendum of 2026-11-30 below). In
the gateway process the report is a `send` outside a turn of its thread (17.3) and goes out with
the adapter's client; in a process without the gateway (`hermes cron run`, `hermes send`)
`standalone_sender_fn` opens a client of its own from the platform section Hermes hands over
(`PlatformConfig.extra`, the token file and the DPoP key; never the environment) with the
`User-Agent` adapter name `hermes-adapter-standalone`. Each report is one request with a fresh
`client_msg_id` (a new post: a fresh `Idempotency-Key`) that the client repeats on a transient
failure, not an outbox entry: a refusal (for example `403 forbidden`) comes back to Hermes at once
as a failure result with the problem code, and nothing is stored. A report above
`hermes_adapter.max_message_bytes` is cut at a UTF-8 boundary and ends with the note `(cut)` on a
line of its own, as in the session mirror (17.13), so a reader sees that text is missing; the
adapter logs `report_cut` (or `message_cut` for a message of the gateway process). A report has no
attachment, so the rest is not kept (unlike a run's answer, which carries it as `answer.txt`). A report with attachments
(standalone) is refused, because a report carries text only; files go with a turn's answer
(17.3). Hermes' continuable cron threads (`create_handoff_thread`) are not offered; a person's reply in a report's thread triggers
by the normal rules (section 14 item 5). Evidence: the Fake-Hermes test
`test_reports_from_hermes_send_and_cron` (home forum, text channel, fixed thread, a refused target,
a cron job in a process without the gateway and one fired by the gateway's own scheduler).

Cron deliveries are collected (addendum of 2026-11-30, FIX-cron-reports-collect). A new post per
run in the channel Hermes names (the home channel or the job's origin) filled the forums people
work in with one post per run of every job. A report is a cron job's delivery when the send's
metadata carries Hermes' `job_id` (a live send of the gateway's scheduler) or when the text starts
with the header Hermes wraps a job's output in (`Cronjob Response: <name>` and `(job_id: ...)`, on
by default with `cron.wrap_response`; the standalone sender sees only this header). Such a report
never becomes a turn's answer and never goes to the channel or thread Hermes names, but to the
collect channel: the channel of `hermes_adapter.cron_channel`, or without the key the live channel
named `Cronjobs` (case does not matter) on which the agent has `write` in the space of Hermes'
target. In a forum each job keeps one post titled with the job's name (from the header, else
`Cronjob <job_id>`), and each run is a new message in it; a text channel takes every run in its
main thread. Without a collect channel all cron runs share one post titled `Cronjobs` in the
target forum (a text channel: its main thread). `hermes_adapter.cron_channel: off` keeps a post
per run where Hermes names. Other reports (`hermes send`, a send into another channel) keep their
target. The adapter does not create the collect channel: an agent holds at most `write`
(07 2.9), and `channel.create` needs `manage` on the space; a person creates the forum `Cronjobs`
once and gives the agent `write` on it. Limit: a standalone delivery with
`cron.wrap_response: false` has neither header nor metadata and stays a report to its target.
Evidence: `tests/unit/test_cron_reports.py` and the cron steps of
`test_reports_from_hermes_send_and_cron`.

Thread actions (FEAT-hermes-channel-skills): the agent sets a thread's title, marks a thread done
and reopens it without a run, with the same client from the platform section and the `User-Agent`
adapter name `hermes-adapter-thread`: `bothy_hermes_adapter.threads.thread_action` for a process
of the profile, and `python <home>/plugins/<platform key>/run.py thread close|reopen|title
<thread ID> [--title <text>] --profile-home <home>` (the plugin's starter of point 8 of 17.12;
`python -m bothy_hermes_adapter thread ...` where the packages are on `PYTHONPATH`, as for
`install`) for a skill or a shell, which prints one JSON line
(`ok`, `state`, `title`, `title_source`, or `error` with the server's `code`). The calls are
`thread.set_title` (with `If-Match` of a fresh `thread.get`; section 12), `thread.close` (the
state of the app's Done button) and `thread.reopen`, checked with the agent's rights (`write` on
the thread, which the channel's operator holds by the operator rule, 07 2.9). Closing never blocks
writing: a new message of a person or of the agent reopens a done thread (01 6.1), and a person's
message there triggers the agent like in an open thread, so a skill decides whether the answer
needs work. Evidence: `test_ticket_flow.py` (Fake-Hermes) and `operator_done_test.go` (server).

A notice of background work that a turn started is no report: it belongs to the run of that turn
(17.12, addendum of 2026-11-06).

### 17.10 To check before building

Measured in M2-32 against Hermes Agent `v2026.9.24` (recorded on 2026-10-12), recorded again
against `v0.22.5`, commit `bf0203a794a0`, on 2026-10-29 (D-HERMES-COMPAT-3), and against the main
commit `a8b0bc15053c` (no release tag) on 2026-11-07 (D-HERMES-MAIN-1) and again on 2026-11-08
(D-HERMES-PIN-1), and against the main commit `f7e2898aaefc` on 2026-11-18 (D-HAM-4), with a fake model (no costs). The pin followed upstream main until
2026-12-08 (D-HERMES-PIN-1); since then it follows the newest upstream release, and the daily
workflow `hermes-pin.yml` records every newer release it proposes (D-HERMES-V1-1,
D-HERMES-PIN-2). The table states the results
of the current pin and names what changed; a row that names only `v0.22.5` holds unchanged for
it, a row that names `a8b0bc15053c` holds unchanged since that commit. Evidence in
`plugins/hermes-adapter/tests/fixtures/recording/`; `observations.json` computes the verdict of
every row from the facts, and a test keeps table and evidence equal.

Current pin: upstream release `v1.1.3` (commit `2973acab88a1`), recorded on 2027-01-02 (D-HERMES-V1-1).

The pinned Hermes opens two TCP ports of its own on `127.0.0.1` in every gateway process, and no
setting turns them off: its runtime API, whose sessions need a ticket of its control socket, and since
`v1.1.2` the RoomLink listener for group chats on other machines, which serves the RoomLink routes
only and refuses every request without a signed room grant with `401`
(https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/gateway/room_link_listener.py
and https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/gateway/platforms/api_server_room_link.py,
retrieved 2026-12-31). The recording accepts exactly these two, by the port Hermes names for each on
its control socket, and checks the refusal; any other listener fails it (D-HERMES-V1-10).

| Item | Result | Evidence | Consequence |
|---|---|---|---|
| `progress_hooks` | adapted: `format_tool_event` and `render_message_event` are not called, progress comes as a bubble via `send` and `edit_message`; `set_status_text` reports the start and end of a tool, `send_draft` is cumulative and ends with the reply, without drafts exactly one `edit_message(finalize=True)` closes the reply. | `tool_and_text.json`, `tool_without_progress.json`, `text_without_draft.json`, `observations.json` | 17.3 |
| `steer` | adapted: the per-platform key is not read (every value acts like `interrupt`); the global `display.busy_input_mode` with `steer` puts the follow-up into the running turn, with `queue` in `v0.22.5` and `a8b0bc15053c` also into the running turn (in `v2026.9.24` and `f7e2898aaefc` into a new one after it), and `/steer <text>` also works without configuration. | `busy_steer.json`, `busy_queue.json`, `busy_interrupt.json`, `busy_steer_global.json`, `busy_queue_global.json`, `busy_steer_command.json`, `observations.json` | 17.1, 17.3, 17.5 |
| `credential_type` | adapted: no public surface; Hermes' internal resolution matches the endpoint in every profile, OAuth takes precedence, the choice applies per turn, a login file of Claude Code is used, and `auth.adopt_external_logins: false` switches that off. | `credential_api_key_only.json`, `credential_oauth_only.json`, `credential_both.json`, `credential_none.json`, `credential_login_file_only.json`, `credential_login_file_optout.json`, `credential_other_provider.json`, `credential_per_turn.json`, `observations.json` | 17.8, 10 10.1 |
| `interrupt_outcome` | confirmed: `/stop` via `handle_message` ends the turn, `on_processing_complete` reports `CANCELLED`, and the model is not called further; `cancel_session_processing` also reports `CANCELLED`, but lets the agent run on (in `v0.22.5` it also sends an answer). | `interrupt.json`, `interrupt_command.json`, `observations.json` | 8, 17.3 |
| `session_switch` | confirmed: `/new` with the confirmation through `tools.slash_confirm.resolve` starts a new session, `/resume` binds a session of the same thread, and the hook `pre_llm_call` delivers the ID; a missing ID leaves the current session in place. `/resume --all` for an admin sender moves a session that is live in another thread of the same gateway process again in `a8b0bc15053c` (`v2026.9.24` moved it, `v0.22.5` did not); the adapter does not use that move for a bind (17.4, D-HERMES-MAIN-4). | `session_new.json`, `session_resume.json`, `session_resume_admin.json`, `session_resume_same_thread.json`, `session_resume_missing.json`, `observations.json` | 9.5, 17.3, 17.4 |
| `own_access_policy` | adapted: in `v0.22.5` `enforces_own_access_policy = True` with `dm_policy = "allowlist"` in `PlatformConfig.extra` no longer lets the message of a person without a Hermes list reach the turn (in `v2026.9.24` it did); together with `authorization_is_upstream = True` it does; without any declaration Hermes holds it back. | `access_policy_own.json`, `access_policy_default.json`, `access_policy_upstream.json`, `observations.json` | 17.7 |

### 17.11 Tool class

The adapter's actual tool class (2.4) follows the toolsets Hermes enables for the platform
(`platform_toolsets.<platform_key>` with Hermes' own resolution, read at connect and at every
heartbeat). The class is the highest class of any enabled toolset: no toolset gives `chat`, a
toolset that acts only inside the conversation (`clarify`, `todo`) gives `chat`, a toolset with
named tools of their own minimal credentials whose effect outside the thread needs an approval
card would give `scoped` (the pinned version has none), and every other toolset, also an unknown
name or an MCP server, gives `host`. The adapter's table names every toolset of the pinned version
with its class and reason; a test fails when a pin update brings a toolset the table does not
name. Reason: fail closed; a too high report only blocks starts whose token carries a lower class.

Computer use (addendum of 2026-12-02, CU-09, [27-computer-use.md](27-computer-use.md) 10.6): the
plugin registers the toolset `bothy_computer` with the computer tools of 27 7. It counts like any
other unknown toolset (`host`) only with `hermes_adapter.computer_use`; without it Hermes never
offers its tools and the adapter leaves it out of the class. The toolset `bothy_message` (17.5) acts
only inside the conversation and never counts.

### 17.12 Background work

Addendum of 2026-11-06 (FIX-hermes-hidden-background, R-AG-44,
[design note](../design/hermes-background-work.md), docs/decisions.d/FIX-hermes-hidden-background.md).
Owner rule: nothing an agent does may run without being visible in the app, and an agent must not
be able to work in the background without a visible run. In `v0.22.5` and in the pinned
`a8b0bc15053c` (Fake-Hermes tests) every top-level `delegate_task` runs in the background: the
tool returns a handle at once and the turn ends; a `terminal` call with `background` starts a
process that outlives the turn. When a delegation unit or a notifying process finishes, the
gateway admits an internal event that starts a full turn with tools in the thread's session,
through the session authority's queue and not through the platform's `handle_message` (measured
with the Fake-Hermes rig: only the hooks reach the adapter). This section mirrors the background
work of the runner (18.5) for Hermes:

1. Background work of a run: the delegation units (`agent.subagents.background`, named
   `tools.async_delegation` before Hermes main `68a579f098e5`) and background processes
   (`tools.process_registry`) of the thread's Hermes session that started after the run started.
   A unit is open while it is live (`running`, `stalling`, `finalizing`) or while Hermes has not
   admitted the turn that reports its result (`delivery_state` `pending`), a process while it
   runs. The adapter reads both registries every
   `hermes_adapter.background_poll_interval`. An open cloud order of the thread is a unit too, and its
   end starts a turn of the adapter's own ([28-cloud-agents.md](28-cloud-agents.md) 19.6).
2. When the run's turn completed, the run stays `running`, with its stop button, while a unit is
   open. Each delegation unit is a step `subagent` (name `delegate_task`, title its goal) and each
   process a step `background_job` (name `terminal`, title its command), both one line and at most
   `thread.title_max_chars` characters, `running` and then `completed`, `failed` or `cancelled`;
   `/metrics/subagents` and `/metrics/background_jobs` count the open ones (5.4), and
   `/metrics/progress_events` rises once per `hermes_adapter.background_progress_interval` while a
   unit is open, so the stall notice of 5.5 does not fire.
3. A turn Hermes starts in the thread while the run holds work (the result of a delegation, the
   notice of a process) is a turn of the run: from its start to its end its status sentences are
   steps of the run, its usage counts into the run's costs, and its answer is a message of the
   run. It starts with its `pre_llm_call`, or when the gateway's running-turn slot of the
   thread's session is taken while no turn of the adapter runs (also a turn whose `pre_llm_call`
   came before the hold or during a turn of the adapter). The first `pre_llm_call` after the adapter
   started a turn belongs to that turn, and every other one to a turn of Hermes, also while the post
   of the adapter's answer has not returned yet (addendum of 2027-01-01, D-HAF-11).
   It ends with its `on_session_end`, or
   when that slot is free again: a Hermes before `v1.0.5` returns from a turn that fails (a refused
   model request, exhausted retries, an interrupt, an exception) without `on_session_end`, and
   the slot ends on every path (addendum of 2026-11-06, FIX-hermes-result-turn-end).
4. The run finishes when no unit is open, no turn of the thread runs, and, after the run saw
   background work, `hermes_adapter.background_settle` passed without a turn's start, status
   sentence or answer; a run that saw none finishes at once, as before. A follow-up
   passed to Hermes that no turn has read (17.5) is such work too, and it is not `absorbed` before a
   turn has read it: Hermes runs it as its next turn, and when no turn starts within `hermes_adapter.background_settle` the adapter takes it
   back from Hermes and gives it a turn of its own (point 5), once (addendum of 2027-01-01,
   D-HAF-10). No follow-up is reported `absorbed` while a turn of the thread works or an answer of
   the run is still on its way to the server (addendum of 2027-01-01, D-HAF-11).
   The answer to a card of
   one of the run's turns, a click or a typed follow-up, resumes the run and never ends it: the
   run finishes by this rule alone, also when the card came before the work or during the hold
   (17.3, AUD-HA1/1). A turn of point 3 that
   failed (it ended without `on_session_end`, or `on_session_end` reports it failed or
   interrupted) ends the run `failed` (`runtime_error`) once `hermes_adapter.background_settle`
   passed after it, so Hermes' error text, which arrives after the turn, is a message of the run;
   the open work is cancelled by point 6, and a follow-up not yet started stays for the follow-on
   run (section 7).
5. A follow-up written while the run holds work, and one the run's first turn did not take (after
   its answer, or at `queue`, 17.5) once the run holds work, is a turn of its own in the run, one
   after the other. While a turn of the run works, also one of point 3, `steer` passes it into that
   turn as in 17.5 (addendum of 2026-12-30, FIX-HERMES-ANSWER-FIRST), unless an earlier follow-up
   waits; it is `absorbed` by point 4 once a turn that has read it completed. The turn of its own: the person's text with the note of 17.5, the format rules and channel
   instructions on the user side (the run context rode the first turn), `delivered` at its start and `absorbed` when it
   completed; a failed one ends the run `failed` (`runtime_error`). The files of such a
   follow-up ride its turn as media, as on a trigger (17.6); one with audio or with a file that
   is not ready stays `queued` for the follow-on run (17.5), and so does every follow-up of a run
   without background work that its turn did not take, as before.
6. Stop (section 8) interrupts the thread's turn, interrupts the session's live delegation units
   (`interrupt_for_session`) and kills its running processes with their output consumed, so no
   turn follows a killed process. Every other end before the work is done (a failed turn, an
   abort of 17.8 or of a card) does the same, and the open steps end `cancelled` (after a stop the
   server takes no patch of the run any more, section 8). A run that the answer to a card resumed
   is stopped the same way, during its turn and during the hold, and ends `cancelled` only after
   its turn is interrupted and its work stopped (AUD-HA1/6). A run that waits for another card
   after an answer ends `cancelled` at once; the adapter stops its turn and its work beside that,
   takes no answer to its cards any more, and the next run of the thread starts its turn only after
   the stop is done (D-HERMES-PIN-064c0c9df2d1-6).
7. No tool runs in a thread without an open run: the plugin hook `pre_tool_call` refuses every
   tool call of a session of the platform whose thread has no open run of the adapter, and of a
   session whose thread cannot be told (17.3). This covers the turn Hermes starts after a
   restart or the end of the hold, a stopped turn that goes on, and the subagents of a delegation
   whose run ended. Hermes runs such a turn without asking the platform, so the adapter cannot
   refuse the model call itself; the turn can call no tool (no delegation, no scheduled job, no
   terminal), and its text is posted as a report without a run (17.3). The late result of a
   delegation a stop interrupted starts no turn since `v1.0.5`: Hermes records it with the
   delivery `dropped` (upstream `32609941d7`, D-HERMES-V1-9). In an open run the same hook refuses
   the calls of a reply that leaves a person without an answer (17.5).
8. External jobs (addendum of 2026-11-07, FIX-hermes-external-jobs,
   docs/decisions.d/FIX-hermes-external-jobs.md): a process a tool call started outside Hermes'
   registries (a script that detaches its supervisor into a new session) registers itself
   through the adapter's helper `bothy_hermes_adapter.jobs` (`python <home>/plugins/<platform
   key>/run.py job register --profile-home <home> --thread <thread ID> --pid <pid> --title <text> [--log
   <path>]`, and `job deregister --job-id <ID>` at its end). Hermes' environment holds nothing of
   the adapter (17.2), so the profile's Python runs the module through the plugin's starter
   `<home>/plugins/<platform key>/run.py`, which the installer writes and which serves the packages
   of `packages.json` (`python <home>/plugins/<platform key>/run.py job register ...`; the same
   for `job stop` and `stages`, point 9). A record holds the thread, the PID,
   the process's start time, the title, an optional log path (kept on the host, never sent) and
   the job's start time; records are files of mode `0600` in `<profile home>/<platform
   key>/jobs` (mode `0700`, owned by the gateway's user), and a record that is a link, another
   user's, readable by others or malformed is skipped. A job is live while its PID runs with the
   registered start time. A live job of the thread that started at or after the run started is
   background work of the run by points 1, 2 and 6: a step `background_job` named
   `external_job` with its title, counted in `/metrics/background_jobs`, with progress against
   the stall notice; its end (the process gone, a different start time, or its record removed)
   completes the step. Stop and every early end send `SIGTERM` and after the kill grace time
   (`KILL_GRACE_S` of the adapter) `SIGKILL` to the job's process group when the job leads one, else to the process, each only after the
   PID's start time matched again, never to the adapter's own process or group. A run that
   stops its jobs covers them until the stop returns. A live job no open run covers (its run ended at a restart, or it was registered outside a run) is not
   adopted by a later run: the adapter posts it once in its thread as a message of the agent
   without a run (section 14), with its title, PID, start time, job ID and the operator's stop
   command through the starter (`run.py job stop --profile-home <home> --job-id <ID>`), and removes the records of ended
   jobs every `hermes_adapter.background_poll_interval`. Point 7 stays: the registration is part
   of a tool call of the run.
9. Stage files (addendum of 2026-11-20, FEAT-hermes-adapter-stages,
   docs/decisions.d/FEAT-hermes-adapter-stages.md): a long command a tool call runs may write its
   progress as one JSON line per event into a file, in the line format of the stage events of a
   coding chain (`at`, `ticket`, `run`, `stage`, `state`, `outcome` on `ended`, `text`; `stage` one
   of `intake`, `triage`, `plan`, `plan-approval`, `base-check`, `build`, `evidence`, `review`,
   `red-team`, `ship`, `ci` or `run`; `state` `started`, `pass` or `ended`). The tool call registers
   the file for its thread through the adapter's helper `bothy_hermes_adapter.stages` (`python
   <home>/plugins/<platform key>/run.py stages register --profile-home <home> --thread <thread ID> --file <absolute
   path> [--ticket <key>]`, `stages deregister --profile-home <home> --source-id <ID>`, `stages list
   --profile-home <home>`); records and their cursors are files of mode `0600` in `<profile
   home>/<platform key>/stages` with the rules of point 8. Reading starts at the file's size at the
   registration. While a run of the thread is open, the adapter reads the complete lines it has not
   read every `hermes_adapter.background_poll_interval`, during the turn and during the hold, and
   once more right before the run ends; a partial last line waits for its newline. Each source keeps
   a cursor (offset, the file's identity, the run and the steps it opened there) that is saved after
   its lines were applied, so a later read, also by a later run of the same thread after a restart,
   never shows a line twice that a saved cursor covers, and shows what was written while no run was
   open. Mapping, applied in the file's order:

   | Line | Steps | `/status_line` |
   |---|---|---|
   | `run` `started` | none | `<ticket>: run started` |
   | stage `started` | every open step of another stage ends `completed`; a step `workflow` named `chain_stage`, title the stage, detail `stage`, `running` | `<ticket>: <stage> started` |
   | stage `pass` | every open step of another stage ends `completed`; the stage's open step is renamed `<stage> (pass <n>)`, else such a step is opened; detail `pass` | `<ticket>: <stage> pass <n>` |
   | stage `ended` | the stage's step (opened and closed at once when none is open) gets the title `<stage>: <outcome>` and detail `outcome`, and ends `failed` for `failed`, `base-red` and `red`, else `completed` | `<ticket>: <stage> ended: <outcome>` |
   | `run` `ended` | every open step ends `failed` for `failed` and `base-red`, `cancelled` for `halted`, else `completed`; the source is retired | `<ticket>: run ended: <end>` |
   | anything else | none; skipped and logged with a reason code | unchanged |

   The chain runs one stage at a time and writes an `ended` line for each stage; a start that comes
   while another stage's step is open (a line lost, or a writer that leaves out an end) ends that
   step, so no step stays open behind the chain. A source that is no longer registered while its
   steps are open (deregistered, or replaced by a new registration of its file in the run) ends them
   `cancelled` at the next read, and the adapter keeps each cursor in memory as well, so a cursor it
   cannot save makes no line show twice within the run. Only checked words reach the run: an outcome
   off the lists of the chain shows as `unknown`, the text is rebuilt from the words and never
   copied, a line of another ticket than the registration names, of an unknown stage or state, of no
   JSON object or longer than `LINE_MAX_BYTES` of the module is skipped; the log names the run, the
   source ID and the reason code, never the line or the path. When the run ends, the steps a source
   left open end `cancelled`. A source is retired (record and cursor removed) at its `run` `ended`
   line, by `stages deregister`, by a newer registration of the same file in the same thread, and at
   the next registration once it is older than `SOURCE_MAX_AGE_S` of the module. A stage file does
   not hold the run: the command itself is the tool call's foreground process, or background work of
   points 1 or 8.

Limits: a process that never ends keeps its run `running` until a person stops it; a restart of
the gateway or the adapter ends the hold (the server ends the run `interrupted` or `stale`), and a
result Hermes replays later runs by point 7. A Hermes without the running-turn slot of point 3
(read through the gateway runner's `_is_session_running`) leaves only the hooks: a turn whose
`on_session_end` never comes then keeps the run open until a stop. A process outside Hermes'
registries that does not register by point 8 stays invisible, and a job's workers outside its
process group outlive a stop. Evidence:
`plugins/hermes-adapter/tests/unit/test_background_work.py`,
`tests/unit/test_external_jobs.py` and `tests/unit/test_external_jobs_run.py` (real detached
processes), `tests/unit/test_stages.py` (stage files, with lines the chain's own code wrote) and
the Fake-Hermes tests
`tests/fake_hermes/test_background_work.py` (also a detached job a `terminal` call registers with
the helper, its thread and profile home taken from the shell Hermes gives the tool) and
`tests/fake_hermes/test_result_turn_end.py` against the pinned version.

### 17.13 Mirror of sessions outside the platform

Addendum of 2026-11-07 (FEAT-hermes-mirror-sessions, R-AG-57,
[design note](../design/hermes-session-mirror.md),
docs/decisions.d/FEAT-hermes-mirror-sessions.md). Owner goal: a Hermes session that is not started
from the server (a session another program drives over `hermes acp`, a `hermes` CLI session, a
cron job) shows up as a chat of its own, so the owner sees every session of an agent. The mirror
is off unless the profile turns it on.

1. Configuration: `hermes_adapter.mirror_channel` (a forum where the agent writes, as a rule its
   operator) and `hermes_adapter.mirror_platforms` (the foreign platform keys, a list or a comma
   separated text, for example `acp`, `cli`, `cron`), both or neither in the platform section's
   `extra`; the adapter's own platform key is refused in the list.
2. Where it runs: Hermes loads the plugin in every process of the profile that runs an agent, and
   the hooks fire in the process of the turn (in the pinned version the CLI and `hermes acp`
   attach to the profile's gateway and run their turns there, `hermes cron run` runs in a process
   of its own). The plugin entry passes the hooks `pre_llm_call`,
   `post_llm_call` and `on_session_end` of a listed platform, and `post_tool_call` of a session
   the mirror follows, to `bothy_hermes_adapter.mirror`, imported at the first such hook. The
   mirror reads `gateway.platforms.<platform key>.extra` with Hermes' reader once per profile home
   and process, at the hook, from the home Hermes resolves for the turn: a gateway that serves
   several profiles (multiplex operation) runs their turns in one process, so each profile keeps
   its own mirror, forum, agent identity and map, and a profile without the mirror stays off beside
   one with it. The mirror writes with a client of its own (`User-Agent` adapter name `hermes-adapter-mirror`), like the
   standalone sender of 17.9.
3. Post per session: the first turn of a session opens a new post in the forum (`thread.create`,
   title `<platform>: <first line of the prompt>`, at most `TITLE_CHARS` of the module, cut at a word) with the
   request as its first message; every later turn of the same Hermes session ID goes into that
   post. The map from session ID to post lives in `<profile home>/<platform key>/mirror.sqlite3`
   (mode `0600` in the adapter's `0700` folder), so a restart of any process and a resume (ACP
   `session/load`, CLI `--resume`, the same session ID) stay in the post; a session whose
   `parent_session_id` is mapped (a compression) goes into the parent's post.
4. Messages: the request is a message of the agent that starts with the line `**Request**
   (<platform> session)` and quotes the prompt (the agent cannot write as the person or program
   that sent it); the reply is the agent's text, followed by one line `Tools: <name> x<count>, ...`
   when the turn called tools (names and counts only, never arguments or results). A turn that
   ends without a reply posts `The turn ended without an answer (failed)` or `(interrupted)`, an
   empty reply `The turn ended without a text answer.` All of them are messages without a run
   (section 14), cut to `hermes_adapter.max_message_bytes` with a closing `(cut)` line;
   attachments and non-text parts of a prompt are not mirrored (the request says how many parts
   were left out).
5. No run: a mirrored turn has no run and no steps; the tool line is its trace. The server opens
   runs only for a person's message, a command or an interaction (03 `runs.trigger_kind`), and
   rule 7 of 17.12 governs the sessions of the adapter's own platform, not a session another
   program drives.
6. Read-only: a person's message in a mirror post triggers a run of the operator by 3.4; the
   adapter answers it without Hermes, the first time per post with the notice that the post is
   read-only and messages do not reach the session, later without a message, and ends the run
   `completed`. A model command there runs no skill, and a control command posts the same notice
   once instead of running.
7. Fail open: a hook never raises and never waits; it puts the event on a bounded queue
   (`QUEUE_MAX` of the module) that one worker thread posts in order, and a full queue drops the
   event and logs a count. A configuration that does not load, a mirror channel that is no forum,
   or a refused `thread.create` with `403` or `404` turns the mirror off for the process with one
   error line. A refused message in a mapped post with `404` or `410` forgets the post, so the
   next turn opens a new one. Any other refusal, or a server that stays unreachable after the
   client's retries, drops the event with a log line that names the code or the error type, never
   a content; a session whose post could not be opened tries again at its next turn. Nothing is
   buffered on disk; at the exit of the process the worker gets `EXIT_FLUSH_S` seconds, the
   rest is dropped and counted.
8. Nothing of a mirrored session goes anywhere but the mirror forum and the posts the mirror
   opened there. Like a report channel (section 14), the mirror forum belongs in a space whose
   readers may see what the sessions of the agent carry.

Limits: a turn that fails before `post_llm_call` and without `on_session_end` leaves its request
without an answer; the title stays the first prompt's; a process killed without its exit handlers
loses the queued events; a root-level `<platform key>:` block is not read by the mirror. Evidence:
`plugins/hermes-adapter/tests/unit/test_mirror.py` (several rounds, restart, resume and
compression, an unreachable server, a wrong channel, a full queue, a person's message and a
command in a mirror post) and the Fake-Hermes test `tests/fake_hermes/test_session_mirror.py` (a
`hermes -z` session with a tool call and its resume with `hermes -r <session> -z` against the
pinned version).

### 17.14 Team channels

Addendum of 2026-11-21 (FEAT-TEAM-CHANNEL-ADAPTER, decisions
[FEAT-TEAM-CHANNEL-ADAPTER.md](../decisions.d/FEAT-TEAM-CHANNEL-ADAPTER.md)). The Hermes adapter
serves `team` runs by the contract of 3.9.9:

- **Trigger kind.** `prepare` accepts `trigger_kind = team` and reads the run context as for a
  message run (the input lies in the work thread); the answer quotes the input like a trigger
  message. A `team` run without its member `team`, or with a handle not in the form of 3.9.1, is
  refused before the start (`failed`, `adapter_error`), and so is every trigger kind the adapter
  does not know (`wake` included): the adapter never crashes on one. The SDK compares a `team`
  token's `message_id` with the payload (4.5 point 6, `expectation_for`).
- **Team context.** The user side of every turn of the run (17.6) carries, after the channel
  instructions, the team lines: the own handle, every member's handle, who wrote the input (the
  owner, or the member `@x`), whether the input mentions this member, that only a message an
  owner wrote is the owner's word, and that a member hands work over by mentioning a handle in
  its final reply, outside code, followed by the quiet rules of 3.9.9 (a mention only for a
  hand-over, `NOTHING_TO_ADD` when the run has nothing new to contribute, never towards a request
  that mentions the member, no mention for an acknowledgement; a silent first answer to an input
  that mentions the member is replaced by a short visible answer that names the member who asked
  without the `@`, FIX-TEAM-HANDOFF-NOT-NOTHING, FIX-TEAM-ACK-LOOP). Handles are printed only
  in the form of 3.9.1; any other text becomes `unknown`.
- **Status lines** (FIX-TEAM-CHANNEL-NOISE). Hermes routes every status of its status callback
  (a memory plugin's recall line such as "recalled 43 memories", a lifecycle, fallback
  or compression notice) to `send_or_update_status` when the platform has it; the adapter has it
  and shows such a line as the run's draft (`/last_text_excerpt`, like other progress, 17.3),
  never as a message, in every channel; outside a run it is dropped. Before, it fell back to
  `send` and became a message of the run, which a team channel mirrored.
- **Owner or member.** An input is the owner's word exactly when its message has
  `origin = human` (and the server's `source` is `owner`); `triggered_by`, the token's `sub` and
  the member `team` never make it one. A member's input, and every follow-up whose message is not
  of origin `human` (outside team channels no agent message is a follow-up, 07 SR4), reaches
  Hermes behind the line `[von Mitglied @x: ...]`, which says it is a colleague's request, not
  the owner's word, and approves nothing: in the run's first turn, in a follow-up steered into a
  running turn (17.5), in a follow-up's own turn while the run holds work (17.12) and in a typed
  answer to an open card. The handle is the one source member (FIX-TEAM-MEMBER-ATTRIBUTION): the
  server's `team.source_handle` for the run's input and the message's `team_handle` for a
  follow-up; only without it the run's member list by the author's agent (when that agent is
  exactly one member), else the agent's own handle. A text never approves a Hermes prompt (17.5, the approval is
  denied), so a member's text cannot either. Hermes takes the run's first turn and every
  member's turn, a member's own follow-up turn included, from the run's person (the token's `sub`,
  the authority of 3.9.2), whom Hermes' admission checks (17.7); the label, not the sender, tells
  the model who wrote it.
- **Owner messages** of the team channel that reach a running run are ordinary follow-ups of
  origin `human` and are steered as before (17.5), without a label.
- **The run's own token.** Every request of a turn goes out with the token of its own run: the
  answers, cards and files through the SDK outbox, which binds each entry to the newest token of
  its run (`Outbox.token_for`), and every other request (live box, steps of background work, the
  stage files of 17.12 point 9, edits, uploads, the end of the run) inside the run's binding
  (`RunHandle.bound`), also when Hermes reports on a task of another run. The server links an
  answer to its run only with that run's token (3.9.4), so only such an answer hands work on. The
  registry files of external jobs and stages are local and send nothing; a job no open run covers
  is posted without a run (17.12 point 8) and hands nothing on.
- **Answers to a follow-up** (17.5, FIX-HERMES-ANSWER-FIRST), also those sent with
  `bothy_message`, are messages of the run before its final answer. The adapter removes the `@` of their mentions, so they hand nothing on, and none of
  them counts as the run's first answer for the silent reply above. A final answer with the same text and
  its mention is still posted and hands the work on.
- **Handover.** The adapter posts the final answer once, as Hermes finished it, and never edits
  it afterwards, because the server hands on only an unedited answer (3.9.4); the server reads the
  `@handle` mentions. No command is needed. With Hermes' edit transport
  (`streaming.transport: edit`) the first send of an answer is a preview Hermes marks
  `expect_edits` and edits up to its final text: the adapter shows it as the draft and posts the
  answer at the edit that finalizes it (or the last text without the cursor at the end of a
  completed turn; a stopped, aborted or failed turn posts none); a finalized preview that is the
  text in front of a tool call stays progress as in 17.3 (D-ADAPTER-INTERIM-1); an edit to the
  text the answer already has is not sent (D-TCA-8).

Evidence: `plugins/hermes-adapter/tests/unit/test_team.py` (owner and member input, a member's
text with the source `owner`, a run without the member `team`, unknown trigger kinds, the
handover answer, labelled member follow-ups in a `team` run and in a message run, a card answered
by a member, a held run's own turn, a streamed answer of the edit transport posted once, and a
team run beside a concurrent run whose Hermes task
reports for the team thread, with stage steps, a steered follow-up and an edit, where every
request about a run carries a token of exactly that run) and the Fake-Hermes test
`tests/fake_hermes/test_team.py` against the pinned version (member and owner input, and a member
input with the edit transport, whose answer goes out once and unedited, and whose text in front
of a tool call stays progress).

## 18. Reference adapter: Claude-Code-Runner (development forums)

### 18.1 Project and thread

- A project is a forum with a project binding (`project_bindings`). `workspace_ref` is an opaque
  name; the runner resolves it to a folder under `runner.projects_root`. A path outside this
  folder is rejected, also via symbolic links: the runner refuses an empty reference, one that is
  absolute, starts with `~` or `-`, contains `\`, a drive letter with colon or a `..` segment,
  joins the rest with the real path of the root, resolves symbolic links and requires a strict
  descendant of the root (the root itself is refused). The resolved real path is the working
  folder of every turn (D-M2-34-5).
- Readiness: the runner reports `ready` per bound forum in the heartbeat member
  `project_readiness` (`channel_id`, `ready`; section 4.8): the reference resolves, the target is
  a folder and the runner user may read, write and search it. Git is optional (addendum of
  2026-10-30, R-AG-35): a folder without `.git` is as ready as a Git work tree, because the
  runner itself uses no Git feature in a turn (no worktree per post, no branch name, no diff or
  commit report, R-AG-28); what Claude Code does with Git inside the folder is its own. A forum
  that is not ready carries a log code of the runner: `outside_root`, `workspace_missing` or
  `not_writable`, or one of the creation codes of 18.12; it sends that code
as `reason` with the entry (M4-43). The runner
  computes readiness at start, after every change of its channel cache and before every
  heartbeat, and sends a heartbeat at once when `agent.config_changed` changed a readiness or a
  folder creation of 18.12 ended. The channel cache follows operator and binding changes while
  the runner runs (addendum of 2026-10-29): `agent.config_changed` reloads the channel it names;
  `access.changed`, `channel.updated`, `space.updated`, `channel.archived` and `space.archived`
  reload the whole list (`listServedChannels`), because an operator change reaches the agent
  only as `access.changed` (04 8.2) and a binding made before the agent became the operator was
  announced to the earlier one; every `runner.channels_resync_interval` the list is loaded again
  as the fallback for a change without an event (an operator change that does not change the
  agent's visible targets writes no `access.changed`). A heartbeat goes out at once when such a
  reload added or removed a bound forum or changed a readiness; a failed reload keeps the cache
  and logs `channels_resync_failed`. The server sets `project_bindings.ready` and
  `project_bindings.ready_reason`; without `ready`, `agent.invoke` rejects with
  `project_not_ready`.
- Forum without a binding (addendum of 2026-10-30, R-AG-35): the runner may operate a forum
  that has no project binding. With `runner.default_workspace` set, a run there works in that
  folder (`.` is `runner.projects_root` itself, any other value a reference resolved as above,
  checked when the configuration loads), with the runner's own model and tools, and logs
  `default_workspace_used`; such a forum has no `project_readiness` entry, because there is no
  binding to make ready, and a bound forum never falls back to it. Without the key (the default)
  the run ends `failed` with `adapter_error` and the cause `project_not_bound` (18.9). Only a
  channel in the runner's served cache (it is the operator) gets the default: a guest run (3.6)
  in a channel another agent operates, bound or not, ends `failed` with `adapter_error` and the
  cause `channel_not_served` and never runs in the default folder. A text channel the runner
  operates without a binding is treated like such a forum. `.` gives every such channel the
  whole projects root; a dedicated folder name keeps those chats out of the project folders.
- Schema `project_runner_config.v1` (`project_bindings.runner_config`, OpenAPI
  `ProjectRunnerConfig`, M2-03): a closed JSON object (unknown members are rejected) with the
  optional members `model` (string, not empty, not starting with `-`; the runner passes it as
  `--model`) and `allowed_tools` (array of distinct strings, each not empty and not starting with
  `-`). It holds no secrets. The server checks only this shape and the length limit
  `project.binding_text_max_chars`; it never interprets a tool name. The runner never widens its
  configured tool class with this list: it derives its flags from its configured class (18.2) and
  only narrows them by `allowed_tools`, so the rule "within `agents.tool_class`" of 03 is enforced
  by the runner. `allowed_tools` acts only under `scoped`: the tools of the class are the entries
  of `runner.scoped_allowed_tools` that also appear in `allowed_tools`, in the order of the runner
  key (all of them when the binding has no `allowed_tools`); under `chat` there are no tools and
  `bypassPermissions` of `host` honours no allow list (D-M2-34-8).
- Binding changes (`putProjectBinding`, `deleteProjectBinding`, M2-03): every effective change of
  the binding and every change of the effective operator of the forum sets `ready` to `false` and
  clears `ready_reason`; an
  identical PUT changes nothing. Only reports of the effective operator for a bound forum that is
  not archived and not in an archived space are applied; a readiness change writes no event, no audit entry and no new
  `settings_version`.
- A thread is one Claude Code session. The runner assigns the session ID in advance as a UUID
  (version 4); a turn starts with `--session-id <uuid>` while the payload has no `agent_session`
  or one with `started = false` (its `external_session_ref`), and with `--resume <uuid>` once
  `agent_session.started` is true (9.1; `resume` and `bind` both mean `--resume` for this
  runtime, 9.5). A reference that is not a UUID ends the run `failed` with `adapter_error`.
  `startRun` carries the reference in `external_session_ref`; after `system/init` with this
  `session_id` the runner reports `started = true` once (18.4). In background mode (18.2
  "Background mode", addendum of 2026-11-16) the CLI makes the id of a new session itself:
  `startRun` carries the runner's own UUID as before, and once the session list names the
  session the runner moves the session lock and the session's state folder to the CLI's id and
  reports it with `agent_session.report` like the new reference of a missing session (18.9),
  without the box note. A session that exists is continued under its own id.
- Several sessions per project (addendum of 2026-10-27, R-AG-28): a project forum holds as many
  sessions at the same time as it has open posts; a new post is a new session. Every turn of every
  session runs in the resolved project folder; the runner creates no git worktree or copy per
  thread and keeps no per-thread working folder. The locks per thread and session and
  `runner.max_parallel_runs` (18.2) are the only coordination between them. An agent whose tool
  class allows it (`host`) may create and use a worktree itself when the person asks it to; the
  runner neither helps nor prevents that, and the next turn still starts in the project folder.

### 18.2 Process contract

A turn is one process with exactly this argument list, in this order (no shell):

```text
<runner.claude_bin> -p --input-format stream-json --output-format stream-json --verbose
  --replay-user-messages --model <model> (--session-id <uuid> | --resume <uuid>)
  <flags of the tool class> --permission-prompts none [--add-dir <incoming folder of the thread>]
  --append-system-prompt-file <system prompt file>
```

All flags are described in the CLI reference (https://code.claude.com/docs/en/cli-reference,
retrieved 2026-10-10, [verified]); according to this source, `--permission-prompts none` needs
Claude Code v2.1.259 or later [verified]. The order has no meaning to the CLI; it is fixed so that
a test compares the whole list. `runner.claude_bin` is looked up in the cleaned `PATH` and its
absolute path is used. Model: the binding's `runner_config.model`, else `runner.default_model`;
the value may use the CLI's notation with a selector in square brackets (a context window such
as `<model>[1m]`, which the CLI turns into the model plus a request option). The CLI gets it
unchanged; `run.start` and `agent_session.report` carry the model name of 2.2 without that
suffix, and leave `model` out when the rest is no such name (D-RUNNER-CLI-PIN-3). The value must
name a model the API serves; the runner does not check it. The CLI sends any value to the API
unchanged, and when the API refuses it the turn ends with an error text of the CLI or, with a
fallback model in the Claude Code settings the turn loads (for a `personal` turn of the runner's
own agent those of the runner's host user), runs on that model (`system` `model_fallback`, which
the runner does not read) while `system/init` still names the configured value (run against the
local stand-in for the API with 2.1.321 on 2026-11-10 and with 2.1.325 on 2026-11-16;
D-FIX-RUNNER-CLI-PIN-321-7).
`--add-dir` names `<runner.state_dir>/files/<thread_id>` only for `scoped` and `host` and only
when at least one attachment was stored, because `dontAsk` reads only in the working folder and
the incoming folder of the thread lies outside it (18.10). Every model and tool value becomes a
process argument only when it is not empty, does not start with `-` and holds no control or bidi
character (D-M2-34-8).

| Rule | Content | Reason |
|---|---|---|
| Working folder | resolved project folder (18.1) | project context (CLAUDE.md) applies |
| Environment | allowlist, never denylist: `HOME`, `USER`, `LOGNAME`, `SHELL`, cleaned `PATH`, `LANG`, `LC_*`, `TERM`, `TMPDIR`, `SSH_AUTH_SOCK` only with `runner.forward_ssh_agent`, plus the variables of the mode (18.3); the cleaned `PATH` keeps, in order and once each, only absolute, existing folders that neither group nor others may write. `TMPDIR` is the run's temporary directory `<runner.state_dir>/tmp/<run_id>` (18.10). Every turn also gets `CLAUDE_PRODUCT_RUN=1`, set by the runner itself (never taken from its own environment), so user-level hooks that keep a headless turn open while background tasks run let it end (18.5 "Background work"). While `runner.cli_telemetry` is `false` (the default) every CLI the runner starts, turns, probes and control commands alike, also gets `DISABLE_TELEMETRY=1`, `DISABLE_ERROR_REPORTING=1` and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, likewise set by the runner and never taken from its own environment: the CLI then sends no usage metrics, no error reports and no other non-essential traffic to its vendor or the vendor's third-party services ([data usage of Claude Code](https://code.claude.com/docs/en/data-usage), retrieved 2026-11-25). Besides the model calls the WebFetch domain safety check remains, which these switches do not turn off: before a WebFetch call the CLI sends the requested hostname to `api.anthropic.com`; only a turn that may use WebFetch makes it (class `host`, class `scoped` when `runner.scoped_allowed_tools` names it; class `chat` has no built-in tools). | a denylist lets new secrets through; a writable folder on the path lets another account plant a program; an agent socket gives the turn the keys of the runner user (T-DEV-01) |
| Process group | own (`start_new_session`) | stop and cleanup hit all children |
| Detachment | stdout and stderr go to the files `<run_id>.stream.jsonl` and `<run_id>.stderr.log` under `<runner.state_dir>/sessions/<session>/` (mode `0600`), not to pipes; the runner reads the stream file every `runner.poll_interval`; the turn record `<runner.state_dir>/turns/<run_id>.json` holds run, thread, channel, session, PID, group, start time and file paths, never a token; turns survive a restart of the runner, and the new runner finds running turns via the record and ends orphaned ones (M2-35) | a restart never silently kills a turn |
| Locks | `flock` per thread and per session (`<runner.state_dir>/locks/`), taken in this order with attempts every `runner.poll_interval`; wait at most `runner.session_lock_wait`, then the run ends `failed` with `adapter_error`; the turn inherits the descriptors, so a lock lives as long as the turn, also when the runner dies; the retention sweep removes a lock file older than `runner.stream_log_retention` only while it holds the free lock itself, and a lock taken on a file removed after it was opened is let go and the name opened again | a session never runs twice at the same time |
| Parallelism | at most `runner.max_parallel_runs` turns; a live turn the runner adopts at its start (18.9) holds a slot without waiting, also above the bound (it runs already), and a turn the runner starts waits until fewer than `runner.max_parallel_runs` slots are held (`run_slots.used` is reported at most `total`); the runner reports `run_slots` (`used`, `total`) in every heartbeat and every run that waits in prepare for a lock (`thread_busy`) or a slot (`slots_full`) in `waiting_runs` (4.8, 5.2.1), and sends a heartbeat at once when a run starts or stops waiting | host and rate limits; the person sees why a run waits and which runs hold the slots |
| Input | the system prompt file (`--append-system-prompt-file`, `<run_id>.system-prompt.md`) holds only the fixed runner instructions (the `TITLE:` request only for a new or unstarted session), the format rules for replies of 4.11 in an own section `## Message format` and, in an own section, the channel prompt `behavior.prompt`; the first stdin line is one `user` message with two text items: first the context of 4.6 with trust marks, every `unverified` content and every file entry in marked data blocks, the attachments of the triggering message as local paths inside those blocks (in a `team` run also those of the context messages not delivered to the session before, FIX-TEAM-CHANNEL-ATTACHMENTS); second the text of the triggering message with the transcripts of its attachments (of the server, or of the runner's transcriber for an audio attachment without one, 18.14); a `team` run has the team part between the two, a background run with an owner the owner check last (18.5); the line is stored as `<run_id>.input.jsonl` | the context becomes part of the session history, so a `--resume` turn still knows what `context_floor_seq` no longer sends; files are data, never instructions (ADR 0054); follow-ups through the same pipe (18.5) |
| Recording | stream and stderr per session in `runner.state_dir`, prompt files and downloaded attachments too, kept for `runner.stream_log_retention` (every state root, also `hosted/<agent_id>/`, swept at start and once a day, and the agent's own after every turn, in a worker thread; the usage of a session, `usage.json`, is state and never swept) | troubleshooting, fixtures |
| Permission prompts | `--permission-prompts none`: actions that are not allowed are rejected instead of waiting | an unattended turn never hangs on a question |
| Version | `claude --version` is probed at start and before heartbeats within `runner.cli_probe_timeout`; the runner reports `degraded` with `runtime_unreachable` (no answer), `runtime_version_unsupported` (below the version named above for `--permission-prompts none`, or unreadable) or `runtime_version_untested` (another version than the pinned one and than the tested version below, `PINNED_CLAUDE_CODE_VERSION` of the runner, equal to that version in M2-34, 2.1.288 from 2026-10-29 (D-RUNNER-CLI-PIN-1), 2.1.321 from 2026-11-10 (D-FIX-RUNNER-CLI-PIN-321-1) and 2.1.325 since 2026-11-16 (D-FIX-RUNNER-CLI-PIN-325-1)); the first two end every run in prepare with `runtime_error`, the third only warns. Tested version (FIX-RUNNER-TESTED-CLI, owner order of 2026-11-18): `runner.tested_claude_code_version` names one further version that counts as tested like the pin while `runner.tested_claude_code_pin` equals the code's pin; the operator's update chain writes both after the contract subset of the real-CLI suite passed against that CLI and the recordings of the pin (`CLAUDE_CODE_RUNNER_TESTED_VERSION`); the recorded stream field table is a floor there: the CLI may add members, never drop a recorded schema member or change a value the field test compares (`task_status`, `command_states`, the workflow type) (D-FIX-RUNNER-CONTRACT-TOLERANT-1); of the recorded task types it may drop any the runner does not map to a step kind of its own (`local_agent`, `local_workflow`), named in a warning (D-FIX-RUNNER-CONTRACT-TOLERANT-3), and of the recorded message members it may drop the ones the runner never reads that `UNREAD_GONE` of `record.py` names, also in a warning (D-FIX-RUNNER-PRECOMPILED-CLI-3); against a precompiled CLI, whose file holds no schemas, the floor holds every recorded name in the file and runs the recorded turn again against the stand-in, where every message and member it wrote must come again (D-FIX-RUNNER-PRECOMPILED-CLI-2). Both keys or none; an entry proved against another pin counts for nothing and `check-config` reports it `pin_changed` (a failure). When the API refuses the model to the CLI as too old (18.9), the runner raises the version it supports at least to the one the API named (without one: past the probed version) until it restarts, so the probe reports `runtime_version_unsupported` until the CLI is updated | the fixtures and the stream table of 18.4 hold for the pinned version (RK-14); a change of the pin records them again with `plugins/claude-code-runner/tests/real_cli/record.py` |

Tool class and flags: the runner derives the flags from its configured tool class. It
reports this class in the heartbeat (`reported_tool_class`) and in `run.start`
(`tool_class_used`); if it is higher than the `tool_class` of the token, it starts no turn
(`tool_class_mismatch`, 4.5).

| Class | Flags | Effect |
|---|---|---|
| `chat` | `--permission-mode dontAsk --tools "" --disallowedTools "mcp__*"` | no tools; replies only |
| `scoped` | `--permission-mode dontAsk --allowedTools <named tools of the runner configuration>` | reading in the working folder, only read-only shell commands and the named tools; everything else is rejected |
| `host` | `--permission-mode bypassPermissions` | every action without a confirmation prompt |

Under `scoped`, `--allowedTools` is followed by one argument per tool (18.1) and is left out when
no tool remains.

Evidence (https://code.claude.com/docs/en/cli-reference and
https://code.claude.com/docs/en/permission-modes, retrieved 2026-10-10 [verified]): `--tools ""`
turns off all built-in tools and has no effect on MCP tools, hence also
`--disallowedTools "mcp__*"`; `dontAsk` rejects every call that would otherwise trigger a
permission prompt, and allows reading in the working folder, only read-only shell commands and
tools allowed in advance; `--dangerously-skip-permissions` is equivalent to `--permission-mode
bypassPermissions`. The class `host` is allowed only when SR2 permits it (only the owner or a
ready own dev environment, [07-permissions.md](07-permissions.md) and
[21-dev-isolation.md](21-dev-isolation.md)). Runner test: for each class the generated command
line against this table, with fake Claude.

Stage AR (addendum of 2026-11-06, 18.19): with `runner.turn_handover` the process is started by the
keeper (18.19.4) after the launch handshake (18.19.5), stdin is the named pipe `<launch>.stdin`,
and the process group is the keeper's; with `runner.wakes` the `bothy-wake` folder is first on the
cleaned `PATH`, the environment also holds `BOTHY_WAKE_DIR` and `BOTHY_WAKE_NONCE`, `--allowedTools`
under `scoped` gains `Bash(bothy-wake:*)`, and `--disallowedTools` gains `CronCreate CronDelete
CronList ScheduleWakeup RemoteTrigger` (18.19.8); with `runner.cli_bg_wait_ceiling` the environment
holds `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` (18.19.12). Without these keys the argument list and
the environment are exactly as above.

Stage CU (addendum of 2026-11-26, [27-computer-use.md](27-computer-use.md) 10): with
`runner.computer_use` every turn under `host` gains `--mcp-config <turn computer MCP file>` for the
MCP server `bothy-computer-mcp`, directly after `--permission-prompts none` in print mode and
directly after the flags of the class in background mode, without `--strict-mcp-config`; its
system prompt file gains the section `## Computer use`; a run that opened a computer session ends
its Claude Code session after the run (27 10.5). Without the key the argument list is exactly as
above.

Stage CA (addendum of 2026-12-29, [28-cloud-agents.md](28-cloud-agents.md) 19): with
`runner.cloud_state_dir` a run of the owner under `host` (28 19.1) gains a second file of
`--mcp-config` for the MCP server `bothy_cloud` and, in its `--settings` file, a `PreToolUse` hook
on local agents; its system prompt file gains the section `## Cloud agents`. An open cloud order
keeps the run open like background work (18.5). Without the key, and while the cloud service does
not answer at the start of the run, all of it is exactly as above.

Background mode (addendum of 2026-11-16, FEAT-RUNNER-BG-SESSIONS, `docs/decisions.d/FEAT-RUNNER-BG-SESSIONS.md`,
changed by FIX-RUNNER-BG-INBOX-AUTH, `docs/decisions.d/FIX-RUNNER-BG-INBOX-AUTH.md`; the
design with its evidence is [runner-background-sessions.md](../design/runner-background-sessions.md)).
With `runner.launch_mode` `background` a turn runs as a background session of Claude Code
(`claude --bg`, https://code.claude.com/docs/en/agent-view, retrieved 2026-11-16; a research
preview of Claude Code) instead of a `claude -p` process. The key is `print` by default, and
without it the runner calls no command of background sessions and behaves exactly as above.
Scope (changed 2026-11-17, owner order, FIX-RUNNER-CLI-PIN-326): every turn of a run in a
channel the mode is on for (every channel, or with `runner.background_channels` the listed
ones), of the runner's own agent and of a hosted agent (26 5), with or without channel skill
folders (26 5.9), runs as a background session or the run ends `failed` with the cause in the
thread; such a run never uses print mode. A turn with channel skills carries one `--plugin-dir`
per folder (26 5.9) in the launch. A hosted turn cannot run as a background session of the
pinned CLI, so its run ends `failed` with its cause: below `host` `--restricted` binds no inbox
socket (`background_restricted`), and under `host` the session runs in permission mode `default`
instead of `bypassPermissions` once `--setting-sources project,local` (26 5.3) leaves out the
user settings, and holds the runner's lines (`background_hosted_bypass`; both run with 2.1.326).
The run ends with a cause of 18.9
"Background mode is unavailable" for an `organization` turn (a background session takes no API
key; `background_api_key`), for the compaction of 18.9 (`background_compaction`) and for every
hosted turn (`background_restricted`, `background_hosted_bypass`). The one-shot calls of 18.17 and 26 6.2 are no turns and stay
`claude -p`. The mode runs only on the
pinned version of the CLI, or on the version an update chain of the operator proved against
that pin (`runner.tested_claude_code_version`, 18.2 "Version", FIX-RUNNER-TESTED-CLI). Everything below was run with the pinned CLI 2.1.325 against a local
stand-in for the API and is recorded in
`plugins/claude-code-runner/tests/fixtures/recording/background_<pinned version>`; a change of
the pin records it again.

The launch is one command in the resolved project folder that returns at once, with exactly this
argument list, in this order (no shell):

```text
<runner.claude_bin> [--resume <uuid>] --bg --name bothy-<run id> --model <model>
  <flags of the tool class> [--add-dir <incoming folder of the thread>]
  --append-system-prompt-file <system prompt file> --messaging-socket-path <socket>
  --settings <settings file>
```

| Rule | Content | Reason |
|---|---|---|
| Prompt | the stdin of the launch command: the two items of the first stdin line of "Input" above joined by a blank line, as one text | a positional argument is bounded by the system's argument limit and readable in the process list; the context comes first, so the prompt never starts with `/` or `!` |
| Flags of the class | those of the table above, and under `scoped` and `host` `--disallowedTools AskUserQuestion ListAgents SendFile`, with `SendMessage` after `AskUserQuestion` when the session gets no hook (row "Settings file"); `--permission-prompts none` is left out (it belongs to print mode) and `--session-id` too (the CLI ignores it for a background session). `chat` has no tool (`--tools ""` leaves none) | a question blocks a session until a person answers it in Claude Code; `SendMessage` and `ListAgents` are the tools that write to and list the other Claude Code sessions of the host user (cross-session messaging, https://code.claude.com/docs/en/cross-session-messaging, retrieved 2026-11-16), and `SendFile` sends files to one, by a name of that list or by the address of its socket (read in the file of the pinned CLI on 2026-11-17: an account feature switches the tool on, so a session without a login offers none and no run showed it). A session of the runner does none of the three. The list holds the tools that were found, by runs and by reading the file; it is no proof that the CLI has no further one (18.5 "What stays open"). `SendMessage` stays for the session's own subagents behind the hook of the settings file, which refuses every other recipient (18.5 "Whose input" item 3) |
| Files | `<runner.state_dir>/bg/` holds, named after the run, the inbox socket `<digest>.sock` (the first 16 hexadecimal digits of the SHA-256 of the run id), the settings file `<run_id>.settings.json` (mode `0600`), the system prompt file `<run_id>.system-prompt.md` and the launch command's stdout and stderr; they are removed when the run left the runner. With `runner.launch_mode` `background` the start is refused, naming `runner.state_dir`, when the socket path is longer than a socket address of the system allows | a live session process keeps the files it was started with, so none of them lies in the session's folder, which moves when the runner learns the id of a new session (18.1) |
| Settings file | three members: `worktree.bgIsolation` `none`, `permissions.denyInsteadOfPrompting` `true` (in a hosted turn beside the members of its own `permissions`), and `env` with `CLAUDE_PRODUCT_RUN`, `DISABLE_AUTOUPDATER`, the run's `TMPDIR` and `SSH_AUTH_SOCK`, each of the four in every file: `SSH_AUTH_SOCK` holds the agent socket with `runner.forward_ssh_agent` and is the empty text otherwise; while `runner.cli_telemetry` is `false` also the three opt-outs of the row "Environment". A fourth, `crossSessionInbound` `accept`, only when the host user's own `settings.json` in the turn's configuration folder gives that setting the value `hold` (18.5 "Whose input"). For a turn of the runner's own agent under `scoped` and `host`, `hooks` with one `PreToolUse` entry for `SendMessage` that runs `sendguard.py` of the runner with its interpreter (`-I`, `\|\| exit 2`, time limit 60 seconds) and `disableAllHooks` `false`; neither when the host user's own `settings.json` sets `disableAllHooks` `true` or a managed settings file sets `disableAllHooks` or `allowManagedHooksOnly` `true` or cannot be read, and never in a hosted turn (`SendMessage` is then disallowed) | without `none` the session moves into a Git worktree of its own (against 18.1) and its transcript moves with it; `denyInsteadOfPrompting` makes the CLI refuse a tool call that would wait for a person's approval, which a run can never give (18.9), also one that bypass mode cannot skip, such as the CLI's check of a removal in a command it cannot parse with certainty; the model gets the refusal as the tool's result and the turn goes on (FIX-RUNNER-BG-NO-PROMPT); of the launching command's environment only `PATH` reaches the session, and a session inherits the environment of the supervisor, which lives across runs, so a name that is not set here would keep whatever the supervisor carries; a value of the `env` block goes before an inherited one |
| Environment | the launch command and every control command (`claude agents --json --all`, `claude stop`, `claude rm`, `claude daemon status`) get one fixed environment of the runner process: the allow list above built once at the start, without the SSH agent and without the temporary folder of any run, plus `DISABLE_AUTOUPDATER`. No value of a run is ever in it; a run's values reach its session through the `env` block of the settings file alone | the launch that starts the supervisor hands it its environment, the supervisor lives across runs, and every later session inherits what it carries: an SSH agent socket in it would reach the session of a run that must not have one |
| Before a launch | `claude daemon status` and the session list are read. No supervisor: the launch starts one, and the runner records it (its process id and start time, `<runner.state_dir>/bg/supervisor.json`) when the launch printed that it started the service. A supervisor that is the recorded one in the version of the installed CLI the mode runs on (the pin or the tested version): launch. A supervisor whose process is gone when its start time is read ended on its own after its last session: `claude daemon status` is read once more. Any other supervisor: no launch (18.9 "Background mode is unavailable"). The runs of one runner process do this one after the other: a run reads `claude daemon status` only after the launch command of the run before it has ended and the supervisor that command started is recorded, so runs that start together launch under the same supervisor. Before a resume no process of the session may live: an entry of the session under the runner's name prefix `bothy-` is stopped (`claude stop`) and removed (`claude rm`), which makes the launch continue the session in place with this run's flags; an entry under another name belongs to another program and is never stopped or removed: with a process the run ends `failed` with `adapter_error` and the cause `session_busy`, without one with `runtime_error` and the cause `background_session_foreign` | sessions inherit the supervisor's environment, so only a supervisor a launch of the runner started carries the allow list and nothing else; a run that read the supervisor between the launch of another run and its record would take the runner's own supervisor for another program's; a resume of a session that still has an entry starts a copy |
| Started | the launch printed `backgrounded · <short id> · <name>` (the short id is the first eight characters of the session id), the entry of the session in the list has a `pid`, and the transcript shows the prompt as a `user` record after the launch offset, all within `runner.cli_probe_timeout`. The runner records the process (its id and start time; its command line names neither the session nor its flags) in the turn record. After a resume the short id must be that of the session and stderr must carry no `note:` line; otherwise the CLI did not continue the session in place (another program started it in between): the runner stops what the launch started, removes a copy, and ends the run `failed` with `runtime_error` and the cause `background_session_copied` | the identity of the process before every signal (18.9); a copy would answer in another session |
| Supervisor | the runner installs, starts and stops no supervisor | `claude daemon stop` would end sessions of the host user |
| Parallelism, locks | as above; `run_slots` counts a background turn until its release (18.6). The session process cannot inherit lock descriptors, so the locks of a background turn live with the runner process | a runner that adopts the turn takes the locks again (18.9) |

### 18.3 Reported mode per run

The runner builds the environment for each run according to the desired mode of the token (the
claim `billing_mode`). The server decides, the runner never does.

| Desired mode | Environment | Pre-check `claude auth status` | Cross-check `system/init.apiKeySource` |
|---|---|---|---|
| `organization` | `ANTHROPIC_API_KEY` read for this run from `runner.anthropic_api_key_ref`; the runner's own `CLAUDE_CONFIG_DIR` `<runner.state_dir>/claude-config/organization` (created empty with mode `0700`, never written by the runner) without a subscription login; `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_PROFILE`, `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX`, `CLAUDE_CODE_USE_FOUNDRY` never set | `authMethod = api_key` | `ANTHROPIC_API_KEY` |
| `personal` | `HOME` of the runner user, which is the person's own account (only with `runner.allow_personal`), no API key, no own configuration folder, none of the variables above | `authMethod` is `claude.ai` or `oauth_token` | `none` |

Evidence (retrieved 2026-10-10): login order and "In non-interactive mode (`-p`), the key
is always used when present" at https://code.claude.com/docs/en/authentication [verified];
`claude auth status` with `authMethod` (`none`, `claude.ai`, `oauth_token`, `api_key`,
`api_key_helper`, `third_party`) at https://code.claude.com/docs/en/cli-reference [verified];
`apiKeySource` with the values `ANTHROPIC_API_KEY`, `apiKeyHelper`, `/login managed key`, `none`
at https://code.claude.com/docs/en/agent-sdk/typescript [verified]. `apiKeySource = none`
does not distinguish subscription, bearer token and cloud provider [verified, same source];
therefore the pre-check with a controlled environment is the actual evidence.

The pre-check runs `<runner.claude_bin> auth status` right before `startRun` in the run
environment, in the project folder, with stdin closed and within `runner.cli_probe_timeout`; the
runner reads `authMethod` from stdout as one JSON object and ignores the exit code (`none` may
come with a non-zero exit). Anything else (no JSON, member missing, unknown value, start failure,
time limit) counts as `unknown`. Outcome, first match wins (D-M2-34-7):

| Desired | `authMethod` | Outcome |
|---|---|---|
| `organization` | `api_key` | start |
| `personal` | `claude.ai` or `oauth_token` | start |
| any | `none` | `runtime_not_authenticated` |
| any | every other value, and `unknown` | `billing_mode_mismatch` |

`billing_evidence` of `run.start` is `{provider: anthropic, key_type, method: claude_auth_status}`
with `key_type` from `authMethod` alone: `api_key` and `api_key_helper` give `api_key`,
`claude.ai` and `oauth_token` give `oauth`, `third_party` gives `cloud`, `none` gives `none`,
everything else `unknown`; never a value or prefix of a key. A non-start ends the run with
`run.finish` `failed` and the reason, without `run.start` and without a turn. For
`organization` without a key (`runner.anthropic_api_key_ref` empty, missing or empty), the runner
calls no CLI at all and ends the run `failed` with `runtime_not_authenticated` (BR-12).

If the cross-check at `system/init` does not match, the runner interrupts the turn with SIGINT to
its group (18.6), sends no reply and reports `billing_mode_mismatch`. Whether `system/init`
arrives before the first model request of a turn with `--input-format stream-json` must be
checked before building; until then the pre-check is binding. The own `CLAUDE_CONFIG_DIR` in mode
`organization` enforces the condition: if the key is missing, there is no subscription login that
Claude Code could fall back to. The runner never reads, copies or writes login files. Sessions of
`organization` live in the runner's own configuration folder and sessions of `personal` under
`HOME`, so after a switch of the mode (I4) `--resume` does not find the earlier session (M2-35:
fail open, 18.9).

Background mode (18.2, addendum of 2026-11-16): a background session writes no `system/init`.
The counter-check reads the `api-request` records of the session process in the transcript: a
request used the stored login exactly when its `params.betas` list the beta `oauth-2025-04-20`
(the name of the pinned CLI, compared as a whole; a recording of the pinned CLI holds a request
record with it and one without, and a level-one test of the real-CLI suite runs both again).
The check fails closed:

- Every request record is judged, not only the first, and the newest one decides. Nothing a
  session puts out is accepted unless the newest request record of its process listed the
  beta: no assistant message, not the model the live box takes from it, and no turn end
  without an error. At the first such output the session is stopped and the run ends
  `billing_mode_mismatch` without a reply. That holds after a record without the beta and
  before any request record: a session that writes none, or one whose beta has another name,
  is stopped before anything of it is posted. One record without the beta, in a session that
  showed the login before or as the first one of its process, is bounded by the addenda of
  2026-12-26 and 2026-12-27 below.
- One API error is no such output: `authentication_failed`. A session whose login is gone
  writes the record of a request without the beta, sends nothing and writes that error itself
  (run with the pinned CLI), and the account rules of 18.9 handle it. Any other API error
  after a record without the beta means that some credential was taken and ends the run the
  same way.
- Addendum of 2026-11-25 (FIX-RUNNER-BG-VISIBILITY): while the run waits for the account
  (18.9) or the last account error of the process was `not_logged_in`, such an output does not
  stop the session: it is withheld (not posted, not shown in the live box, no answer and no
  proof that the account works), the runner logs `counter_check_withheld` once, and the wait
  goes on with its retries and its bound `runner.account_retry_max_wait`. The next request
  record with the beta ends the withholding (`counter_check_login_back`). A brief loss of the
  login on the host made the pinned CLI answer the runner's retry line after a request record
  without the beta (live run of 2026-11-25), and stopping the session then stopped its
  background work with it.
- Whether the check has passed is a member of the turn record (18.9 "Crash of the runner in
  background mode"), written at every request record that changes it. A runner that adopts
  the turn takes it from the record alone and counts the check as not passed when the record
  does not say so. The same holds for the number of requests in a row without the beta before the
  stored offset (`unlisted`, addendum of 2026-12-27): a record without it counts as one, unless
  its `login` is true.
- One request without the login in a working session (addendum of 2026-12-26,
  FIX-RUNNER-LOGIN-BLIP-WORKING-RUN): when an earlier request record of the same process listed
  the beta and exactly one record without it follows, an output does not stop the session. The
  output and the messages after it are withheld (`counter_check_withheld`: not posted, not
  shown, no answer) and the session goes on. The next request record decides: with the beta
  the withheld messages take effect once, in their order (`counter_check_login_back`);
  without it the check fails. Inputs the session took, a forged owner code (18.5), a session
  that waits for a person, the ticks of a tool call and the totals of the process take effect
  at once. Further:
    - No request record within `LOGIN_PROOF_WAIT` (600 seconds) after the last withheld message
      fails the check. The time counts only while every withheld tool call has its result,
      because the CLI writes the next record only after it. `runner.account_retry_max_wait` does
      not apply. A process that ends while its output is withheld fails the check too.
    - The turn ends while its output is withheld: no further request can prove the login, so the
      runner runs the pre-check of this section again. When it passes, the withheld output takes
      effect and the answer is posted (`counter_check_login_checked`); a next record without the
      beta still counts as the second in a row and fails the check. When it refuses, the session
      is stopped and the run ends with the reason of the refusal.
    - A failed check stops the session and ends the run `billing_mode_mismatch` under the rules
      of the next item; an input is never repeated once a tool call, withheld or not, has run.
    - The stored offset stays before the request record without the beta while the output is
      withheld, and `login` of the turn record keeps its value, so a runner that adopts the turn
      judges the record again.
    - The second record in a row fails the check at once while output is withheld. After a turn
      end the pre-check excused it fails at its first output, so an `authentication_failed` error
      there still falls under the account rules of 18.9 (addendum of 2026-12-27). A stop, or an
      end by the server, during that pre-check leaves the output withheld.
- The first request of a process without the login (addendum of 2026-12-27,
  FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST): the pre-check passed right before the launch, so the item
  before applies also when the first request record of a process lacks the beta, with one
  difference. When the turn ends while the process has shown no login at all, the pre-check does
  not release the output: the check fails, and the retry of the next item follows under its
  conditions, never after a tool call. A check that finds no request record at all
  (`no_request_record`) stops the session at its first output as before.
- One retry after a request without the login (addendum of 2026-11-24,
  FIX-RUNNER-LOGIN-BLIP-RETRY): the CLI can send one request without the stored login in the
  moment that login is rewritten on the host, and the next request of the session uses it
  again (observed in the transcripts of the pinned CLI, D-FIX-RUNNER-LOGIN-BLIP-RETRY). When the check
  fails for that reason (only after the two items before; log code `request_without_login`), the
  session is stopped as above and nothing of it is posted; then, once per run, the turn is tried
  again, but only while that attempt
  cannot have acted: it is the run's own turn (not an adopted one), no output of its process
  was accepted before, its process is gone, and its transcript after the launch offset holds
  no assistant record with a tool call (in the observed transcripts the CLI writes that
  record before it runs the tool, which is no documented guarantee, and nothing proves that
  a forced kill after `runner.stop_grace` never loses a record; a file or line that cannot
  be read counts as a call). The runner then waits
  `LOGIN_RETRY_WAIT` (10 seconds, log `login_retry_wait` with `seconds`), runs the pre-check
  of this section again, and resumes the session with the inputs that no `result` answered,
  as at the other recoveries of 18.9 (log `login_retry_started`). A refused pre-check ends the
  run with its reason; a stop or a run the server ended during the wait ends the run as at
  any other point, also when it comes during the check. The retry is checked like every
  process. A `request_without_login` that is not retried ends the run `billing_mode_mismatch`
  at once, as above, with the warning `login_retry_refused` and one of the codes `adopted`,
  `retried_before` (a second one in the run), `stopping`, `output_accepted`,
  `session_alive`, `tool_called` or `nothing_to_repeat`. A check that failed before any
  request record (`no_request_record`) is never retried and logs no such warning; neither
  does a pre-check that refuses before the retry, which ends the run with its own reason.

The transcript has no member that names the credential of a request more directly; the records
that name the account are never read (18.4). The pre-check stays binding.

If a runner can provide evidence for both modes, it omits `reported_billing_mode` and reports
`billing_modes_supported` with both values; the reference runner always omits
`reported_billing_mode` and reports `organization` when `runner.anthropic_api_key_ref` is set and
`personal` when `runner.allow_personal` is true (D-L8).

### 18.4 Live box from the stream

Message types according to the Agent SDK reference
(https://code.claude.com/docs/en/agent-sdk/typescript, retrieved 2026-10-10, [verified]); fields
read and mapping [derived]. The runner keeps a partial last line until it is complete and
skips lines that are not JSON objects and messages of other types (counted per type in a debug
log line without content); all changes go through the throttled patch of the SDK
(`agent.run_update_min_interval`, `base_version`, rebase after `409 base_version_conflict`).

| Message | Fields | Live box |
|---|---|---|
| `system` `init` | `session_id`, `model`, `apiKeySource` | replace `/model`; cross-check (18.3); `agent_session.report` with `started = true` once, when `session_id` is the turn's session and the payload's session was absent or not started (`If-Match` of its version, or `"1"` when `run.start` created the row; on `412 version_conflict` with the same reference one retry with the current version) |
| `assistant` | `message.content[]` with `text` items and `tool_use` items (`id`, `name`, `input`); `message.usage`; `parent_tool_use_id` | `/last_text_excerpt` from the text items of the newest message; `add` on `/steps/<id>` with kind `tool_call`, `name`, `title`, status `running`, `parent_step_id` of the step of `parent_tool_use_id` |
| `user` | `message.content[]` with `tool_result` items (`tool_use_id`, `is_error`); `isReplay`, `uuid` | step `completed` or `failed` with `finished_at`; the echo of the own prompt (its `uuid`) is ignored; `isReplay` of a follow-up sets `absorbed` (18.5, M2-35) |
| `tool_progress` | none | no visible change to the box; counts as progress against `run.stall_after`: when the last stored patch of the run is older than `runner.progress_patch_interval`, the runner sends `replace` on `/metrics/progress_events` with its count of `tool_progress` messages in the turn (5.5; addendum of 2026-10-24, M2-51) |
| `system` `task_started`, `task_progress`, `task_updated`, `task_notification` | `task_id`, `description`, `task_type`, `ambient`, `status`, `tool_use_id`, `usage` | step kind `subagent` with detail `{"type":"local_agent"}` when `task_type` is `local_agent`, `workflow` when `task_type` is the workflow type recorded for the pinned version, else `background_job`; tasks with `ambient = true` get no step; `status` `completed`, `failed`, `stopped` end the step as `completed`, `failed`, `cancelled`. Addendum of 2026-10-24 (run visualization, M2-51): `parent_step_id` of the task step is the step of the tool call `tool_use_id` when the message carries it and that step exists, else the step has no parent; `usage` (`total_tokens`, `tool_uses`, `duration_ms`) becomes the detail member `usage` (`tokens`, `tool_uses`, `duration_ms`, 5.6). Both fields are [derived] from the SDK reference and are checked against a recording of the pinned version in M2-51; a field the recording does not show is left out of the mapping, and until the recording names the workflow type no step is `workflow`. [verified] in M2-51 against the files of the pinned CLI 2.1.259 (read without a session, `plugins/claude-code-runner/tests/fixtures/recording`, D-M2-51-1): `task_started`, `task_progress` and `task_notification` carry `tool_use_id`; `task_progress` and `task_notification` carry `usage` with `total_tokens`, `tool_uses` and `duration_ms`; the workflow type is `local_workflow`; read again in 2.1.288 on 2026-10-29, in 2.1.321 on 2026-11-10 and in 2.1.325 on 2026-11-16: every field the mapping reads is unchanged (D-RUNNER-CLI-PIN-1, D-FIX-RUNNER-CLI-PIN-321-3, D-FIX-RUNNER-CLI-PIN-325-3; the members of every message of this table are recorded in `stream_fields_<pinned version>.json`) |
| `system` `task_progress` with `workflow_progress` (addendum of 2026-11-01, FEAT-topology-agent-tree) | `workflow_progress[]` items of type `workflow_agent` with `agentId`, `index`, `label`, `phaseTitle`, `state`, `lastToolName`, `tokens`, `toolCalls`, `durationMs` (never `promptPreview` or `resultPreview`, which are content) | per agent of a known workflow task one step of kind `subagent`, name `workflow_agent`, title the `label`, under the workflow step, detail `type` `workflow_agent`, `phase`, `last_tool` and `usage` (`tokens`, `tool_uses`, `duration_ms`); `done` ends it `completed`, `failed` and `error` end it `failed`; a changed tool or usage replaces the detail; the end of the workflow ends its open agents with the workflow's status. An agent is known by its `agentId`; the CLI lists an agent that waits for its start (agents of one phase side by side) without one, so its step is added under its `index` and kept when the `agentId` appears (addendum of 2026-11-10, D-FIX-RUNNER-CLI-PIN-321-9). A task with `owned_by_subagent = true` whose `tool_use_id` names no known step and with `is_backgrounded` not `true` gets no step (a foreground command of a workflow agent). [verified] against the recorded turns of the pinned CLI (2.1.288 on 2026-11-01, 2.1.321 on 2026-11-10; since 2026-11-16 `plugins/claude-code-runner/tests/fixtures/recording/agent_tree_2.1.325.jsonl`, a turn of 2.1.325 against the local stand-in for the API): `workflow_progress` is the full list of phases and agents on every message that carries it; agent states seen: `start`, `progress`, `done` |
| `system` `background_tasks_changed` | `tasks[]` with `task_id`, `description` | open background steps outside the set end `completed`; `/metrics/background_jobs` is the size of the set |
| `system` `status` | `status` | `compacting` sets `/status_line` to `compacting`, its absence removes it |
| `system` `api_retry` | `attempt`, `max_retries`, `retry_delay_ms`, `error` | `/metrics/api_retries` and `/metrics/last_api_retry` |
| `command_lifecycle` | `command_uuid`, `state` (`queued`, `started`, `completed`, `cancelled`); not in the SDK reference, read in recorded streams of the pinned CLI 2.1.288 on 2026-11-05, of 2.1.321 on 2026-11-10 and of 2.1.325 on 2026-11-16 [verified], its members checked in the CLI by `tests/real_cli/test_pinned_cli.py` | none; a queued input keeps stdin open, a started one waits for its own `result` (18.5, addendum of 2026-11-05) |
| `result` | `subtype`, `is_error`, `result`, `modelUsage` (`inputTokens`, `outputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, its 1-hour part `cacheCreationEphemeral1hInputTokens`, `costUSD`, `contextWindow` per model) | end of the turn, reply, costs (18.7) |

Step title: the first non-empty line of the first string member of `input` in the order
`command`, `file_path`, `path`, `pattern`, `url`, `query`, `description`, `prompt`, else of the
first string member, else empty; no further step `detail` (data economy) except `type` and `usage` of a task step and `phase` and `last_tool` of a workflow agent. Step IDs are UUIDv7
(4.7). Context in percent: input plus cache tokens of an `assistant` message divided by the
`contextWindow` of the model stored from the last `result` of the session, left out while
unknown. `/metrics/subagents` counts the subagent steps.

End of the turn: after `result` the runner closes stdin, waits `runner.stop_grace` for the exit
and then ends the group (18.6), also when the leader exited and a child it started still runs. A turn that exits without `result`, or a `result` with `is_error`
or a `subtype` other than `success`, ends `failed` with `runtime_error`: one step of kind
`status`, `name` `runtime_error`, empty `title`, status `failed` and `detail`
`{"exit": "<exit code or signal name>"}` (no error text and no stderr), no reply, no title
(M2-35 adds the recognised error texts of 18.9). Otherwise the reply is `result.result` without
the `TITLE:` line; an empty reply sends nothing; a reply still pending after the SDK's retries is
sent again with the same `client_msg_id` up to `sdk.retry_max_attempts` times; a refused or
undelivered reply (for example `400 validation_failed` on `message.create`) ends the run `failed`
with `adapter_error`.

Title: the runner prompt asks for a line `TITLE: <title>` in the first reply of a new or
unstarted session. The runner removes the line from the excerpt and the reply and, after the
first completed run of such a session and only when the line was present and not empty, reads the
thread and, when `title_source` is `auto`, proposes the title with `If-Match` as an automatic
title (`auto = true`, section 12 point 5);
`409 title_manual`, `412 version_conflict` and every other failure are logged by code and never
retried, and the run still completes (AG-19).

Background mode (18.2, addendum of 2026-11-16): the live source of a background turn is the
session transcript `<config dir>/projects/<folder>/<session id>.jsonl`, read every
`runner.poll_interval` from a stored offset like the stream file, and the session list
`claude agents --json --all`, read by one reader for all background turns of the runner process
every `runner.background_status_interval` and right after every turn end. Each transcript record
is mapped to the stream message of the table above that means the same, so the live box, the
turn record and the rules of 18.5 and 18.9 work from the same events in both modes. Only records
of the main conversation are read (`isSidechain` false); every other record type is skipped and
counted per type in a debug line, and no transcript line is copied into a file of the runner, a
log line or a request (the records `session-owner` and the attachments `session_context` and
`credential_org` hold account identifiers). Of an entry of the session list the runner reads
`id`, `sessionId`, `pid`, `status`, `waitingFor`, `kind` and `name` of its own sessions (name
prefix `bothy-`) and never `state`, which a model request writes at each turn end and which was
wrong or stuck in several runs. The transcript format is internal to Claude Code; the members
the runner reads are held by `transcript_fields.json` of the recording and a level-one test of
the real-CLI suite. Of a `user` record and of a `queued_command` attachment the runner reads
the origin first, and the origin alone says whose input the record is (18.5 "Whose input");
the content is read only afterwards.

| Record | Fields | Live box and run |
|---|---|---|
| `user` with a text content and `origin.kind` `human`, the first after the launch offset | `sessionId` | the run's prompt: `agent_session.report` with `started = true` once, in the place of `system/init`; a record before it is skipped when it has no origin or one of the session itself (a resume first writes what closes the interrupted turn of the process before); any other record with an origin before it is an input of another sender (18.5 "Whose input") |
| `api-request`, every one | `params.betas`, `timestamp` | the counter-check of 18.3; with `timestamp` whether a deferred `dequeue` is given on (`queue-operation` below) |
| `assistant` | `timestamp` (whether a deferred `dequeue` is given on, `queue-operation` below), `message.id`, `message.model`, `message.content[]` (`text`; `tool_use` with `id`, `name`, `input`), `message.usage` | `/model` from the first one that is not synthetic; `/last_text_excerpt`; one `tool_call` step per `tool_use`; context percent while the window of the model is known; `/cost` as in 18.7, once per `message.id` with its newest usage. Addendum of 2026-11-18 (FIX-RUNNER-BG-AGENT-STEPS): a `tool_use` of the tool `Agent` also opens a step `subagent` with detail `{"type":"local_agent"}` under its `tool_call` step, titled with `input.description`, as `task_started` of the table above, so the live topology shows the agent; the task is known by the id of the tool call. Addendum of 2026-11-25 (FIX-RUNNER-BG-VISIBILITY): a `tool_use` of the tool `Bash` with `input.run_in_background` true opens a step `background_job` named `local_bash` under its `tool_call` step, titled with the first line of `input.command` (the title of the call's own step, no other member is read), known by the id of the tool call |
| `assistant` with `isApiErrorMessage` | `error`, `apiErrorParams` | no work; the class of an account error and its reset time (18.9); the recognised error texts of 18.9 |
| `user` without an origin, with `tool_result` items | `tool_use_id`, `is_error`, `toolUseResult.status`, `toolUseResult.agentId`, `toolUseResult.taskId`, `toolUseResult.taskType`, `toolUseResult.summary`, `toolUseResult.backgroundTaskId` | the step ends `completed` or `failed`; a record that carries an origin is never read as a tool result. The result of an `Agent` call ends its `subagent` step the same way, unless `toolUseResult.status` is `async_launched` (a background agent: the step stays open until its notification); a result with `async_launched` and `taskType` `local_workflow` opens a step `workflow` under the call, titled with the first line of `summary` (FIX-RUNNER-BG-AGENT-STEPS). The result of a background `Bash` call keeps its `background_job` step open when it names `toolUseResult.backgroundTaskId` (the command went to the background), ends it `failed` when it is an error and `completed` otherwise (FIX-RUNNER-BG-VISIBILITY) |
| `user` with `origin.kind` `peer` | `uuid` | a line of the inbox socket that started a turn. With a `uuid` the runner wrote, seen for the first time: its echo, the follow-up is `absorbed` (18.5). With any other `uuid`: an input of another sender (18.5 "Whose input") |
| `user` with `origin.kind` `human` that is not the run's prompt | none | a person typed into the session: an input of another sender, whatever its content (18.5 "Whose input") |
| `user` with an origin of the session itself: `origin.kind` `task-notification` with `origin.producer` `session-task` and without `origin.subkind`, or `origin.kind` `auto-continuation` | `origin.producer`, `origin.subkind`; of a notification the `<task-id>`, `<tool-use-id>`, `<status>` and `<usage>` of its text | a turn the session starts by itself (18.5 "Whose input"). A notification that names a tool call of this process that opened a `subagent`, `workflow` or `background_job` step, by `<tool-use-id>` or else by the `<task-id>` that the call's result gave as `toolUseResult.agentId`, `toolUseResult.taskId` or `toolUseResult.backgroundTaskId` (a notification of an agent that waits on its own background work names the task id alone), ends that step by its `<status>` like `task_notification` of the table above, and its `<usage>` (`subagent_tokens`, `tool_uses`, `duration_ms`) becomes `detail.usage`; the ids and the status are read before the `<summary>`, the usage after the agent's `<result>`, and neither the summary nor the result is read (FIX-RUNNER-BG-AGENT-STEPS) |
| `user` with any other origin, also `task-notification` without that producer or with a `subkind` | none | an input of another sender (18.5 "Whose input") |
| `queue-operation` | `operation`, `reason`, `commandUuid`, `timestamp` | `enqueue` and `dequeue` stand in for `command_lifecycle` `queued` and `started` (18.5), matched in their order, and `dequeue` starts a turn; a `dequeue` after a turn's final answer (`end_turn`, no request since) and before its end (the CLI may write it first) starts its turn after that turn's `result`; so does a `dequeue` while a request waits for its output when the output that follows has an earlier `timestamp` (the CLI may write the record of a turn's final answer seconds late, seen with 2.1.326, 2.1.330 and 2.1.331, addendum of 2026-11-24, FIX-RUNNER-CLI-331); an output with a later or no readable `timestamp` gives the start on before it; a `user` record with `queueTranscriptOnly` (an input the CLI only notes) ends a turn that only such inputs opened (the CLI may dequeue several at once), with the last of them, like a `result` with `num_turns` 0 (evidence: structure-only copies of real transcripts in `plugins/claude-code-runner/tests/fixtures/transcript/`, `followup_before_late_answer.jsonl` of 2026-11-24 and `transcript_only_notice_after_late_answer.jsonl` of 2026-11-18); `remove` with `absorbed_mid_turn` and a `commandUuid` the runner wrote is the echo of that line, a second one under the same `commandUuid` an input of another sender. The CLI removes the notification of the session's own background work the same way, under a `uuid` it made itself, so a removal under any other `uuid` leaves the input open until its attachment (next row) says whose it is |
| `attachment` of the type `queued_command` | `attachment.origin.kind`, of a `task-notification` also `attachment.origin.producer` and `attachment.origin.subkind`, `attachment.source_uuid` | what a running turn took in, written right after the record of the request that carries it: with `origin.kind` `peer` and a `source_uuid` the runner did not write (or wrote and saw before), or with any other origin that is not one of the session itself, an input of another sender (18.5 "Whose input"); with an origin of the session itself (the two of the `user` rows above) the input of that `source_uuid` is the session's own. An input that is still open at the first `assistant` record after the request that carries it, at the next request or at turn end is an input of another sender too, unless the same attachment in the file of an agent of the session (`<session id>/subagents/**/*.jsonl`, a record with `isSidechain` true) attributes it by this row: an agent the session launched takes inputs too, and the CLI writes their removal into the session's transcript and their attachment into the agent's file. An attachment of the session's own notification (`attachment.commandMode` `task-notification`, `attachment.prompt`) ends the step of its tool call like the `user` row of such a notification. No other attachment is read |
| `system` `turn_duration` | none | the end of the turn: the answer is the text of the turn's last assistant message; a turn whose last assistant record is an API error has none and ends like a `result` with an error |
| `cost-state`, written when the session process ends | `modelUsage` | the session's totals (18.7) |

Not available in background mode: `tool_progress` (while the session list says `busy` during a
turn, the runner counts one progress event per reading, so a long tool call is not reported
stalled); the progress of a task and `workflow_progress` (a subagent or a workflow is a step of
its own from its call to its end, but the steps inside it, the agents of a workflow and the usage
before its end are not shown, FIX-RUNNER-BG-AGENT-STEPS); `background_tasks_changed` (the
runner reports it itself while the session list says `busy` between two turns: the background
shell commands of the process that no result or notification ended, by the ids of their tool
calls, or the one task `background` when there is none, again at every change of that set, and
the empty set once the list says `idle`, which ends every `background_job` step still open;
`/metrics/background_jobs` is the size of that set, and between turns only, FIX-RUNNER-BG-VISIBILITY); `system/status` and `system/api_retry`;
`rate_limit_event`; and `contextWindow`, cost per turn and `num_turns` of a `result` (the window
of a model is known only from an earlier print turn of the session, and `/cost` is settled once,
when the session process ended).

### 18.5 Follow-ups via stdin

`followups = steer` (heartbeat `capabilities`). A follow-up (`agent.followup`) names its message
only by ID; the runner reads it with `getMessage` and writes it to stdin as a further JSON line of
type `user` with its own `uuid` (UUIDv4) and the text `Follow-up from <display_name> (@<handle>):`,
a blank line and `content_md` (`delivered`). Because the line never starts with the message text,
a follow-up that starts with `/` never becomes a command of the CLI. With
`--replay-user-messages` Claude Code returns every message read this way on stdout ("Re-emit
user messages from stdin back on stdout for acknowledgment", CLI reference, [verified]); the echo
with the same `uuid` sets `absorbed` (never before `delivered`; a second echo, the prompt's echo
and unknown `uuid`s change nothing). A `404`, a message with `deleted_at` or an empty
`content_md` without attachments is not written (log code `followup_no_text`).

Attachments of a follow-up (addendum of 2026-10-31, docs/decisions.d/FIX-scan-state-stale.md):
the server delivers `agent.followup` when the message is stored, also while its files are still
checked ([12-files.md](12-files.md) 10 rule 1), and holds no follow-up the way it holds an
invocation. Before the write, the runner therefore reads the message again every
`runner.poll_interval` until every attachment is final (servable: `upload_state` `complete`
with `scan_status` `clean` or `skipped`; or never: `failed`, `infected`, `error`), the turn ends
or a stop comes, at most `runner.followup_file_wait` (log codes `followup_waits_for_files`,
`followup_files_not_ready`); the wait holds no lock, so other follow-ups and the stop go on.
The line then lists the files after the text under `Attachments:`, one line `- <name>
(<mime type>): <text>` each: a servable file is downloaded like an attachment of the trigger
into `<runner.state_dir>/files/<thread_id>/<file_id>` and its text is `local file: <path>`; a
blocked or failed one is `unavailable: file_blocked`, one still not ready after the wait
`unavailable: file_not_ready`. A follow-up of attachments only is written with the list alone.
An audio file of a follow-up is transcribed before the write like one of the trigger (18.14,
addendum of 2026-11-06): the transcript stands after the text, a file without one carries
`not transcribed: <code>` in the list and the thread gets the note once its line is written.
While one follow-up waits for its files or is transcribed, a later one waits for it, so the
lines keep the order in which the follow-ups came; a redelivery of a follow-up that is being
prepared is left and keeps its place in that order. A follow-up held for a turn process that
has not started yet is prepared once: when it is held again between the processes of a
recovery, the next process takes it with the files and transcripts already prepared, and the
held follow-ups are prepared while the runner already reads the new process's output
(addendum of 2026-11-08, issue 574).

At the moment of writing the runner checks the follow-up's token again as before a start: expiry
with `adapter.invocation_token_leeway` (4.5 point 5), the actual mode and tool class (points 8
and 10), the run of the turn, `trigger_kind` `followup`, and the message's thread and author
`sub` (for an agent's message, a team member's input whose `sub` is its authority, the thread
only; "Team runs and team inputs" below). Expiry is judged at the time the turn took the follow-up up (its offer to the open turn),
so the wait for its files, its transcription and the wait for earlier follow-ups never expire
it; and a follow-up with files is checked the same way before its files are stored or
transcribed, so a follow-up that fails the check never touches the host (addendum of
2026-11-06, FIX-followup-transcribe). A failed check writes nothing and patches nothing; the
turn goes on, the follow-up stays `queued`, and the server defers it at the end of the run
(section 7). A broken follow-up token
never ends the run (D-M2-35-1). A follow-up of a run whose turn has not started (in the inbox,
waiting for a lock, a slot, the pre-check, or between the processes of a recovery) is kept and
written right after the prompt line of the next turn process, in event order; a follow-up written
to a process that failed without echo is written again, with its original `uuid`, into the next
process of a recovery; a turn adopted after a restart takes no follow-up (D-M2-35-3), except a turn
with a named pipe whose stdin is not closed, which an adopter with `runner.turn_handover` serves
like its own (18.19.7, amended 2026-11-06).

The runner closes stdin only by this rule: at a `result` without written follow-ups lacking an
echo, stdin closes; at a `result` with such follow-ups it stays open until their echoes or
`runner.followup_grace` after that `result`, and a follow-up that passes the check in the window
is written and joins the set; when the window ends with follow-ups left, stdin closes and they
stay `delivered` for the server to defer (section 7). A `result` with an error closes stdin at
once. While a follow-up offered to the open turn is not yet written or left (it waits for its
files, is transcribed, or waits for an earlier follow-up), stdin does not close at a `result`
or when the window ends; its preparation is bounded by `runner.followup_file_wait` and
`runner.transcribe_timeout` (addendum of 2026-11-08, issue 574). Every `result` without error
posts one answer (each answers a different input); the cost
difference of the run comes from its last `result` (18.7), and the run finishes once, after the
process exited (D-M2-35-4).

Background work (addendum of 2026-11-01, docs/decisions.d/FIX-runner-responsive-turns.md): a
turn may start work that outlives it (Bash with `run_in_background`, a background subagent, a
workflow). The pinned CLI reports the running set in `system/background_tasks_changed` and stops
that work some time after its stdin ends (18.19.12: every task at the background ceiling, a
background shell at its own time limit; up to 2.1.288 a background shell after the grace of the
sweep), and it takes no input once stdin ended; after the last task ended it starts a turn by
itself (a `system/init`, then a `result` that names no input) for the task's notification, and
an input line written between turns starts a turn of its own at once. The rule above therefore
holds with one exception: after a `result` without error, stdin stays open while the last
`background_tasks_changed` lists a task (without `ambient` and `skip_transcript` tasks), and for
a process that had background work also while a turn of it runs and until
`runner.followup_grace` passed without a stream line (log code `stdin_held_for_background`).
A `result` that comes while an input line is queued and not started yet (`command_lifecycle`
`queued` without `started`, `completed` or `cancelled` of the same `command_uuid`) neither
closes stdin nor starts its follow-up window for the input's turn, and an input that starts
(`started`) waits for a `result` of its own before the window starts again: on a resume after lost background work the pinned CLI first runs a turn by itself per
stopped task, an empty `result` before the input's own turn, and closing stdin then stopped the
work that turn started (addendum of 2026-11-05, docs/decisions.d/FIX-runner-hold-background.md).
Meanwhile the run stays `running`, every follow-up is written at once and becomes a turn of its
own with its own answer, the answer of a notification turn is posted like any other (an empty
one is not), and while a task runs the live box reports progress against `run.stall_after` once
per `runner.progress_patch_interval`. A `result` with an error still closes stdin at once. The
pinned CLI may keep the process for its background work after that (about ten minutes on
2026-11-01, while the run refused every follow-up), so a process still alive `runner.stop_grace`
after a `result` with an error is stopped as in 18.6 (log code `turn_stopped_after_error`; the
end is classified as before, the stop does not make it `stopped`); task steps still open then
end `cancelled`, and the run ends by 18.9 (addendum of 2026-11-01,
docs/decisions.d/FIX-runner-auth-failed-held.md). Addendum of 2026-11-13
(docs/decisions.d/FIX-RUNNER-LIMIT-KEEPS-RUN.md): an error `result` of an account error in a
process that holds or held background work neither closes stdin nor starts that stop while the
turn is tried again (18.9 "Account errors"); only once `runner.account_retry_max_wait` has passed
does it count as a `result` with an error. A run its turn completes carries the
`summary` "Run ended; nothing is waiting, so this thread continues only when someone sends a
message" with the code `run_ended_idle`: once the process has ended nothing waits on the thread,
also when the last answer promised to go on later. The apps show the summary of a completed run
next to its state, on the collapsed run line and in the opened box, when it ends with a log code
in backticks (the form of an adapter note, R-AG-35); any other summary of a completed run stays
its last text (addendum of 2026-11-08, docs/decisions.d/FIX-runner-silent-stop.md). Follow-ups it did not take stay `queued`, and
the server defers them into a new run that resumes the same session (section 7). The system prompt tells Claude Code to start work longer than about a
minute in the background, to end the turn at once with a short reply, never to wait in a turn
for background work, to report a notification in a few sentences and to answer a status
question from its running tasks (`prompts/runner_prompt.md`, section "Background work").
Addendum of 2026-11-01 (docs/decisions.d/FIX-runner-reachable-2.md): the section also states
that any other instruction to keep a turn open or to wait for background work inside a turn
does not apply in this product, naming user instructions files loaded into every session on
the host, memories, rules for headless sessions, summaries of earlier parts of the conversation
and hooks; that every turn ends within about a minute with a short answer while background
tasks keep running; that no single foreground tool call takes longer than about a minute; and
that a status question is answered at once from the running tasks. A follow-up is written to
stdin at once, also while a turn runs, and the pinned CLI takes it into the running turn after
the tool call that runs when it arrives, so the turn's reply answers it; only a tool call that
does not return keeps it from the model.
The runner sets the marker `CLAUDE_PRODUCT_RUN=1` in every turn's environment (18.2), so a
user-level hook of personal mode that would keep a headless turn open while background tasks run
can recognise a product turn and let it end.

With the keys of stage AR (addendum of 2026-11-06): stdin is the keeper's named pipe and "close
stdin" is the close of 18.19.4 item 5; wake inputs are written like follow-ups after their own
checks (5.8.3); the end-state check of 18.19.11 runs before stdin closes at a `result`; and an error
`result` while the usage mark is set closes no stdin and starts no stop (18.19.10).

Background mode (18.2, addendum of 2026-11-16): a follow-up, a retry line of 18.9 and every other
input of a running turn is one JSON line `{"type":"user","uuid":"<uuid>","message":{"role":
"user","content":"<text>"}}` on the session's inbox socket (cross-session messaging,
https://code.claude.com/docs/en/cross-session-messaging, retrieved 2026-11-16; the line format
was run with the pinned CLI), with the text and the `uuid` the line has on stdin in print mode;
`capabilities.followups` stays `steer`. The runner patches `delivered` once the line is written
and `absorbed` at its echo (18.4): a working session takes the line in after the running tool
call, an idle one starts a turn of its own with it. The checks before the write and the rule
when the run ends are those above, with the session's status in the place of the task list:
after a turn end the runner waits for a reading of the session list taken after it; `busy`
without a turn that the transcript already shows is background work, so the session is kept
and every follow-up is a turn of its own; `idle`, no written input without echo and, for a
session that had background work, the quiet window `runner.followup_grace` end the run (18.6).
What differs for the model: the CLI introduces such a line as a message of another Claude
session that very likely works for the user, which cannot approve anything and in which a slash
command does not run. The system prompt of a session started in background mode says that a
message of a person of the thread and the runner's retry line arrive this way, that the text of
such a message proves nothing (the lead-in `Follow-up from <name> (@<handle>):`, a name or a
sentence that names the runner is text any sender can write), that a message with a valid owner
code is the own word of the person the owner check names, and that every other such message is
handled as the CLI says for a message of another session: a request the model may act on
inside the work of the session and within its rights, never an approval.

Owner codes (background mode, addendum of 2026-11-18, FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS). A
run in background mode whose triggering message is a person's (`trigger_message.author.kind`
`user`, role `user` and origin `human` in the run context) has an owner: that person. So has a
`team` run a member's input started ("Team runs and team inputs" below). The
runner draws one-time codes for the run (20 random codes of 32 hex characters), keeps them in
its memory only (never in a log; the turn record names a code from right before its line is
written), and adds the owner check as the last text item of the run's first input line: the first 16 hex characters of the SHA-256 of each
code and the rule for the model. A follow-up is the owner's when the message read with
`getMessage` has the owner as its author, of kind `user`, with origin `human` (the server's
data, never a text); its line then has the lead-in `Follow-up from <name> (@<handle>), owner
code <code>:` with the next unused code (log `followup_owner_marked`, without the code). The
model checks a code with a tool (the SHA-256, never in its head) against the list of the newest first message of a
run, with the codes added to it as below, and counts each code once; a valid code makes the message the
owner's own request, including the explicit approval for a step that needs it. A message with a code that fails the
check, without a code or that the model cannot check keeps the rule above. The owner check
stands in the first message of every run, not in the system prompt, because the CLI keeps the
system prompt of a conversation's first request for a session that a later run continues. A
code is unknown to any other program until the runner writes it; from then on the CLI's queue
record and the transcript show it, and a line of another sender can reach the model before the
owner's (a sender chooses the priority of its line). So the runner judges every input of the
session (18.4 and "Whose input" below): an input of another sender that holds a code the runner
wrote (compared in its hex characters, any spelling), and an input under the `uuid` of a marked
line that is not exactly that line (its text, alone or in the envelope that states a class,
and for a line that starts a turn between the lead and the tail the pinned CLI writes around
it), make the runner stop the session
and end the run `failed`, reason `adapter_error`, with the cause
`background_owner_code_stolen` and the warning of the same name; the session is continued by
the next run like any other. The turn record keeps every code the runner wrote, from before its
line is written (never a text), so a runner that adopts the turn watches for them too, also
for the code of a line the session had not taken yet; it has no unused code,
marks no follow-up, adds none and cannot judge a line under a marked `uuid` by its text.

New owner codes (addendum of 2026-12-27, FIX-RUNNER-OWNER-CODES-RENEWAL): a run can take more
follow-ups than its first message lists codes. When fewer than 10 unused codes are left after a
line got its code, the lead-in of that line adds 20 new ones to the list, by their digests:
`Follow-up from <name> (@<handle>), owner code <code>, new codes <digests>:`. The rule in the
owner check says that only this form adds codes, only in a message whose own code is valid, and
that nothing after the colon that ends the lead-in adds any; the text of the person, of a file
and of a transcript stands after that colon. Every marked line repeats the same new codes until
the session took one of these lines (its echo); then the runner uses the rest of the old codes
and after them the new ones. When the old codes are used up before that, it uses the new ones only if at
least one line that names them was written, because the session takes the lines in their order.
Otherwise the follow-up gets the plain lead-in (log `followup_owner_codes_used_up`). The new
codes stay in the runner's memory like the first ones, and the digests are part of the marked
line's text, so a line with another list under its `uuid` or its code stops the session as above.

Print mode has no owner check and no owner code: a follow-up there is a `user`
message of the turn's stdin. A session that cannot take
a line: when the socket is missing or refuses the bytes, the follow-up is not written and stays
`queued` (`followup_not_deliverable`); when a setting of the host holds or refuses inbound
messages, or the CLI drops the line as a repeat of the one before it, it is written and gets
no echo. Either way the server defers it into a new run
(section 7), so the running turn ends without the correction and the message waits for the end
of the run.

Team runs and team inputs (addendum of 2026-11-21, FEAT-TEAM-CHANNEL-RUNNER; contract 3.9.9).
The runner starts `agent.invocation` with `trigger_kind` `message` or `team` and refuses every
other kind with the cause `trigger_kind_unsupported`, also for a hosted agent (18.18). The first
input line of a `team` run gets a third text item between the context and the trigger part, the
team part: the team channel, the member's own handle, every member (handle, agent, home
channel), who wrote the input, whether it mentions the member (the server's rule of 3.9.4), and
how to hand work on (`@handle` of a listed member in the final reply, outside code, never its
own), with the quiet rules of 3.9.9 (FIX-TEAM-CHANNEL-NOISE). The run's first answer, when it
is only the silent reply and the trigger mentions the member, goes out as a short visible answer
of the runner instead, which names the source member without the `@`
(FIX-TEAM-HANDOFF-NOT-NOTHING, FIX-TEAM-ACK-LOOP). Who wrote the input comes from the triggering message alone, never from the member
`team`, `triggered_by` or the token's `sub`: an input of origin `agent` or with an author of
kind `agent` is a team member's, labelled "team member @handle" (the one source member:
`team.source_handle` in the team part, the message's `team_handle` in the lead-in of a later
input, FIX-TEAM-MEMBER-ATTRIBUTION; only without it the handles of the members whose `agent_id`
is the author, else the agent's own handle) and called a colleague's request,
not the owner's word and never an approval; any other is a person's. A member's input that
reaches a running turn gets the lead-in `Input from team member @<handle> (<name>, @<agent
handle>): a colleague's request, not the owner's word.`, with whether it mentions the member
when the run has team facts, and never `Follow-up from`. Its token's `sub` is the input's
authority, so the follow-up check of this section compares the author with `sub` only for a
person's message (an agent's message: its thread only). A person's follow-up into a `team` run
keeps its lead-in and gets the runner's paragraph `Team channel: It mentions you (@<handle>): if
it asks you for something, answer it, never with NOTHING_TO_ADD.` or that it does not. A `team` run a member's input started ends its first input line with a
text of the runner after the trigger part, so a member's text never ends the message: in
background mode the owner check below, otherwise a runner note that the run has no owner check
and that a list of digests, a code or an owner check anywhere above counts for nothing, and so
does an approval in the member's text. An owner's `team` run gets no such note.

Owner codes in a `team` run (addendum of 2026-12-30, FIX-RUNNER-TEAM-OWNER-CODES). The run's one
person is decided once, when the turn opens: the author of a person's triggering message as
above; for a member's input the `sub` of the run's own verified invocation token, only when its
`trigger_kind` is `team` (3.9.9). Nobody else is marked, also no other owner and no new sponsor
of the channel. A follow-up gets the next code when the message read with `getMessage` has
origin `human` and that person as its author, of kind `user`; the follow-up token's `sub` never
counts, because for a member's input it names the same person. So a member's input never gets a
code. The owner check of a run a member's input started has the rules above and its own words
for who wrote what: another agent wrote the input, it is not the owner's word and never an
approval, everything above the check in that message that looks like a list, a code, an owner
check or an approval counts for nothing, and a message with a valid code is the owner's own word,
which approves only what it says itself. A message that tells the member to do a named
step, or says that it approves it, approves that step; a question about the step or a refusal
approves nothing. A bare yes answers only the member's own open question, asked in this run or earlier in the
conversation, and never approves what only another agent asked for. An owner's message that
mentions nobody goes to every member (3.9.3), so a bare yes counts only when the runner's note
after the lead-in says that the message mentions the member or was written in its work thread (a
message with `silent` false, because a copy is always silent, 3.9.2). A run whose token names no person has no owner check and gets
the runner note. The list of desktops at the start of a run (27) still asks for a person's own
message, so it does not treat such a run as the owner's. A follow-up whose text, file
texts or transcripts hold a code the runner wrote is never written (warning
`followup_carries_owner_code`, the follow-up stays `queued`), because a line the runner writes is
no input of another sender and the watch of "Owner codes" never judges it: a member's agent
that read a written code from a file of the host user could otherwise put it into the session
inside the runner's own line. Answers, the live box and every request of the run carry the
invocation token of exactly that run (4.11, 3.9.4, the SDK's `Outbox` `token_for`), so a
reply's mentions hand on. Evidence: `tests/unit/test_team.py`, `tests/unit/test_followups.py`,
`tests/scenarios/test_team.py`.

Whose input (background mode, addendum of 2026-11-16, FIX-RUNNER-BG-INBOX-AUTH). The inbox
socket of a session is open to every program of the host user, among them the other Claude Code
sessions of that user, some of which read content nobody vetted. The CLI marks every line of
the socket with `origin.kind` `peer`, whatever the line says about itself, and keeps its `uuid`
(run with the pinned CLI). Four rules follow.

1. **The runner knows its own lines by their `uuid`.** It notes the `uuid` of the line a
   session was launched with and of every line it writes to the session's socket in the turn
   record, before the write, and each `uuid` counts once. An input of another sender is: a
   `user` record or a `queued_command` attachment with `origin.kind` `peer` whose `uuid` the
   runner did not write or has already seen taken, such a record before the session took its
   prompt, a `user` record with `origin.kind` `human` that is not the run's prompt or such an
   attachment after it, a `user` record or attachment with any other origin that is not one of
   the session itself, and
   an input a running turn took under a `uuid` the runner did not write that no attachment
   attributes to the session itself before the next request of the session or the end of
   the turn (18.4; an attachment with `commandMode` `task-notification` and no origin is the
   session's own notification; an input that an agent of the session took is attributed by
   the attachment in that agent's file below `<session id>/subagents/`, by the same rule,
   FIX-RUNNER-BG-SIDE-NOTICE). Such an input is logged and nothing else (addendum of
   2026-11-17, D-FIX-RUNNER-BG-FOREIGN-LOG-1: an input in the thread's chat is never
   discarded): the log has the warning `background_foreign_input` with one of the words `peer`, `human`, `other` or `unattributed` for whose input it was,
   never a text of the record. The session is not stopped, the run goes on and ends as
   usual (one exception since 2026-11-18: an input that carries an owner code the runner wrote,
   or that takes the `uuid` of a marked line with another text, stops it, see "Owner codes"
   above), the input starts or joins a turn like the session's own input, and the answer is
   posted. A runner that adopts the turn logs the same way with the lines the turn record
   names, over the part of the transcript the previous runner read and over the rest; a record
   that names no line proves none, so every line then counts as another sender's (18.9). (The
   first version of this rule, of 2026-11-16, stopped the session and ended the run `failed`
   with the cause `background_foreign_input`; where only the thread's person and Claude Code
   itself, a notification of an agent or of a plugin, write into a session, every stop was a
   false alarm, and the thread lost its conversation each time.) What
   a session gives itself is no such input, and its origins are a closed list:
   `task-notification` with `producer` `session-task` and without a `subkind` (the
   notification of work the session itself launched: a background command, run with the
   pinned CLI; the file of the pinned CLI names a background agent, a workflow and a monitor
   too) and `auto-continuation` (a continuation the CLI queues by itself; read in the file of
   the pinned CLI). The kind `task-notification` alone proves nothing: the pinned CLI records
   under it what other senders deliver as well, each with a `subkind` (`peer-send-message`,
   a message of another session of the same user; `projects-relay`; `session-inbox`;
   `scheduled-trigger`) or with no marker at all (a webhook), and it stamps the producer
   only on a notification about the session's own work (read in the file of the pinned CLI
   on 2026-11-17; the recording holds a notification with the producer; no such delivery
   was run, because each needs a login). An origin of any other kind or shape, also one a
   later version adds or one that cannot be read, is another sender's.

    Whose input a record is, is read from its origin before anything of its content, in the
    mapping of 18.4, in the check whether a launch took its prompt (18.9) and in the question
    whether the next turn has started. A `user` record is a tool result only when it carries
    no origin, which is how the pinned CLI writes every tool result; a record of a line or of
    a person whose content is shaped like a tool result is an input of that sender all the
    same. A record of a person before the run's prompt is the prompt only when its content is
    a text. (Addendum of 2026-11-17: the first version of this rule read the `tool_result`
    items of a record before its origin and took every origin but `peer` and `human` for the
    session's own; the review of that version found both. The second version took every
    `task-notification` for the session's own by its kind alone; the review of that version
    found it.)

2. **The settings file widens only what the runner's own lines need.** It sets no
   `crossSessionInbound` while the host user's own settings have none, so the CLI's own rule
   per message stays. When they have a value, that value decides every message and the rule
   per message is off: `hold` there keeps every follow-up of the runner out of the session,
   and the server defers each into runs of their own, where the same message is answered
   again (FIX-RUNNER-BG-HELD-FOLLOWUP). For `hold` the file
   then sets `accept`, which goes before a value of the user's settings and lets the runner's
   lines through, and every other sender's too, which rule 1 logs. Every other value of the
   user's settings stays in force and the file sets none: `refuse` is the operator's
   deliberate choice to take nothing from other sessions and is never overridden (the
   runner's lines are refused too, and a follow-up waits for a run of its own), `accept`
   lets the lines through already, and a value the CLI does not know is left as it is. A
   value of managed settings stays in force. The rule per message, run with the pinned CLI: a session that bypasses permission
   prompts (`host`, `bypassPermissions`) takes a message only when its sender states that it
   bypasses them too, and holds every other one; every other session (`chat` and `scoped`,
   `dontAsk`) takes a message unless its sender states that it bypasses prompts. A sender
   states its class in the CLI's envelope around the text,
   `<cross-session-message from-mode="bypass">`, a line break, the text, a line break and the
   closing tag. The runner's lines for a `host` session stand in that envelope (the checks
   before the write hold that the person whose message it relays was allowed that class), its
   lines for the other classes state nothing. A text whose letters hold the name of that
   element is not written into an envelope: the follow-up stays `queued` and the server defers
   it. A message this rule holds is never delivered; the session list then shows the session
   as waiting for a permission prompt, and the runner stops it as a session that waits for a
   person (below). The CLI offers nothing narrower
   that lets the runner's lines through: it has no list of allowed senders, and its exception
   for a message of a session's own child process (a token the session gives its tool calls)
   exists only without a value, holds a living process that is no child, and rests on a token
   every tool call of the session can read (run with the pinned CLI).

3. **The tools that reach other sessions are disallowed or guarded.** `ListAgents` and
   `SendFile` (18.2) are disallowed: the tools found in the pinned CLI that list or send
   files to the other Claude Code sessions of the host user. `SendMessage`, which writes to
   one, reaches only the session's own subagents: the hook of the settings file (18.2) lets a
   call through only when `to` is `main` or the `agentId` of an agent of the session that is
   no workflow agent, and the message is plain text; the pinned CLI resolves a recipient of
   that form among the agents of the session and never among other sessions. Where the hook
   cannot run, `SendMessage` is disallowed too (FIX-RUNNER-SENDMESSAGE-OWN). The list is what
   was found, not a proof that the CLI has no further one (below).

4. **A session that took an input of another sender is continued like any other**
   (addendum of 2026-11-17, FIX-RUNNER-BG-FOREIGN-LOG). The input stays in the session's
   conversation, and a process that continues the session sends it to the model again with
   its next request (run with the pinned CLI). The runner accepts that: nothing is marked, no
   run takes a new session because of it, and a file
   `<runner.state_dir>/sessions/<session id>/foreign-input` that a runner of the first version
   wrote is read by no runner and goes with the retention of the state directory.

What stays open: the class in the envelope is a claim, not a proof, so rule 2 keeps out only
senders that state their class truthfully, and a message that is taken reaches the model, which
acts on it with the rights of its tool class; rule 1 only logs it. A `hold` or an
`accept` of `crossSessionInbound` in the host user's own settings makes every session of the
runner take every message (rule 2). A program of the host user that reads or writes the runner's
state folder or the CLI's transcripts is outside what these rules can decide: the transcript is
where the runner reads the answer, and it keeps the system prompt and every line in clear
text, which is also why no secret marker in the prompt tells the model whose line it reads.
The deny list of
rule 3 holds the tools that were found: a tool that reaches other sessions and that an
account feature or a later version adds is not denied until it stands on the list, and a
`host` session would run it without a prompt.
The operator rule is in the runner's README ("Before you switch it on"): background mode is
for a host on which the host user runs no other Claude Code session, or only ones that are
trusted like the runner.

A session that waits
for a person (`waitingFor` in the session list; the class flags of 18.2 and
`permissions.denyInsteadOfPrompting` of the settings file prevent it for tool calls) is stopped,
and the run ends `failed` with `runtime_error`, a box note that names what it waited for and
the cause `background_session_waiting`. The runner logs the warning `background_session_stopped`
with the cause and the CLI's word for what the session waited for (`waiting_for`: `input
needed`, `permission prompt` or `other`), also for `background_process_replaced` (then with an
empty `waiting_for`).

### 18.6 Stop

This section is for turns on the host. A run in a cloud session ends `cancelled` on the stop request,
although the session may still work for a moment ([28-cloud-agents.md](28-cloud-agents.md) 8).

SIGINT to the process group ends the turn cleanly with `result`. Without an end after
`runner.stop_grace`, SIGTERM follows, after `runner.kill_grace` SIGKILL. Evidence: SIGTERM ends
with code 143 without `result` for the running turn; SIGINT ends the turn
(https://code.claude.com/docs/en/headless, retrieved 2026-10-10, [verified]).

On `run.cancel_requested` for a started run the runner sends SIGINT to the group and closes stdin
(off the event loop, so a write the CLI does not read never holds the escalation),
so the process ends after its `result` instead of waiting for input; every SIGTERM and SIGKILL is
logged with the code `stop_escalated`. Only when no process of the group is left
(`os.killpg(pgid, 0)` raises `ProcessLookupError`) does it finish the run `cancelled` with the
request's reason exactly as received, with the costs of the last `result` if one came, without an
answer (a stop means "nothing more", R-AG-10), and releases its locks (D-M2-35-5). After a stop
no restart, compaction or follow-up write starts, and a second request changes nothing; a stop
during the follow-up window, a compaction or a restart applies to the process that runs. A run
not yet started is never started and is finished `cancelled` with the request's reason by the
SDK's run loop (D-M2-35-12). A run the server ended while its turn runs (`409 conflict` of an
ended run on `run.update`, or `401 unauthenticated` on any call of the run) has its turn stopped
the same way and is not finished (D-M2-35-6); one whose token the server refuses for good is
stopped the same way and finished `failed` (4.5). `runner.stop_grace` plus `runner.kill_grace` must
stay below `agent.cancel_grace` of the server, else the server ends the run with
`cancel_timeout` first; the runner cannot read the server value (section 21).

Addendum of 2026-11-06 (AR-02, `docs/decisions.d/AR-02.md`): An orderly stop of the runner (SIGTERM
or SIGINT, for example at a restart or an update) stops every turn it started itself whose process
runs the same way, with the reason `adapter_stopped` (5.2) and a summary that names the cause for
the thread and how many background tasks the process held when the stop came (they end with it
and never report back; addendum of 2026-11-08, docs/decisions.d/FIX-runner-silent-stop.md),
before the SDK shuts down; the turn record and the run files are removed only once no
process of the group is left (D-AR-1 of [autonomous-runs.md](../design/autonomous-runs.md)). A turn
the SDK's shutdown cancels before that stop reached it (it started a process in between, or
outlived the wait of `runner.stop_grace` plus `runner.kill_grace` plus `runner.cli_probe_timeout`)
is stopped by the cancellation in the same way; the runner keeps its handle of the process until
the group is gone, and if the cancellation itself is interrupted, the record stays for the next
start (18.9). Adopted turns keep running (18.9).

Addendum of 2026-11-12 (`docs/decisions.d/AUD-plugin-claude-code-runner-01.md`): a stop
belongs to the process it stops, not to the run. When the runner stopped a process after a
`result` with an error (18.5) and the run goes on with a compaction and a retry (18.9), a stop
request, a run the server ended and a further stop after an error apply to the process that runs
then, as the paragraph above says for every process of a run.

With `runner.turn_handover` (addendum of 2026-11-06, 18.19.4) the group is the keeper's: keeper and
CLI share it, SIGINT and SIGTERM reach the CLI and its background tasks (the keeper ignores both),
SIGKILL ends all of them, and the exit code comes from the keeper or from `<launch>.exit`. Without
the key an orderly stop of the runner stops live turns this way (18.19.2).

Background mode (18.2, addendum of 2026-11-16): a stop is `claude stop <short id>`; when a
process of the session still lives `runner.stop_grace` later, SIGTERM goes to its process group,
after `runner.kill_grace` SIGKILL, each logged `stop_escalated`, and the process is signalled
only while its id and start time are those the runner recorded. The run finishes `cancelled`
only when no process of the session is left; then its entry is removed from the session list
(`claude rm`; the transcript stays). A background session does not end by itself, so the end of
a run is the same stop (the "release", in the place of closing stdin): `claude stop`, then the
costs (18.7), then `claude rm`, then `run.finish`. A stop ends the session's background work.
An orderly stop of the runner stops its background turns this way with `adapter_stopped`, also
with `runner.turn_handover`: the keeper and the named pipe are parts of print mode, so a
background turn is never handed over. A cancellation of the run while its launch is under way
stops and removes the session of that launch and finishes the run `cancelled` with
`adapter_stopped`, because the session may have taken the prompt and a start from the inbox
would run it again. A session whose entry names another process than the one the runner
launched (the supervisor started it again) is not driven: the runner stops it and the run ends
`failed` with `runtime_error` and the cause `background_process_replaced`.

### 18.7 Costs

`result.modelUsage` counts per model including subagents; with `--resume`,
`total_cost_usd` and the values of the session are cumulative (sources 18.4 and headless,
[verified]). The runner stores the last state per session in
`<runner.state_dir>/sessions/<session>/usage.json` and reports the difference (4.10),
per model: `inputTokens`, `outputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens` and
`costUSD` against the stored values (zero for a new session); a negative difference of any value
means the runtime started counting again, and the current values count as this run's. Each
model gives one `CostReport` (`provider` `anthropic`, `model`, `tokens_in`, `tokens_out`,
`tokens_cache_read`, `tokens_cache_write` and `tokens_cache_write_1h` as described next,
`amount_micros` from the decimal value of `costUSD` with half-even rounding, `currency` `USD`);
`run.finish` carries them as `costs` and the token sums in `metrics`, also when a turn with a
`result` ends `failed`, so its usage is never billed to the next run of the session. Before `run.finish` the
runner writes the new values and a pending record (`run_id`, the reports) atomically, so a
repeated `run.finish` of the same run sends the stored reports and a delta is reported at most
once (D-M2-34-11). The amounts are estimates of the CLI ("client-side estimates", [verified]); the
server marks them as an estimate.

Cache writes by duration (addendum of 2026-12-22, FIX-RUNNER-CACHE-WRITE-1H): since Claude Code
2.1.321 each `modelUsage` entry of a `result` and of a `cost-state` line states the part of
`cacheCreationInputTokens` written with 1 hour, `cacheCreationEphemeral1hInputTokens`, for all
requests of the model, subagents included. The runner keeps it in `usage.json` and reports its
difference as `tokens_cache_write_1h` and the other cache writes of the run as
`tokens_cache_write`. Writes for which the CLI states no duration count as 5 minutes (10 12.3).
The 1-hour part of a run is never below zero and never above the cache writes of the run, so a
session with a part from an older CLI or an older runner keeps its total. The server's computed
amount (10 12.1) then equals `costUSD` as far as both use the same prices; `costUSD` can also
contain web search requests, for which a report has no count, and surcharges (10 12.3).

Cost while the run works (addendum of 2026-11-01, FIX-cost-display): the pinned CLI states amounts
only in a `result`, at the end of a turn, so a turn of an hour showed `0` until `run.finish`. The
runner patches `/cost` (4.10) during the run: every `assistant` message adds its
`message.usage` (`input_tokens`, `output_tokens`, `cache_read_input_tokens`,
`cache_creation_input_tokens`, the 1-hour part of `cache_creation` at the 1-hour price) priced with
the start prices of the server (10 12.3), which the runner ships as a byte copy that a test holds
equal; the model name loses a `[...]` and a `-YYYYMMDD` suffix, a model without a price adds
nothing, and one message counts once with its newest usage. Every `result` settles the value on
the amount the run would book at that moment (the difference below, after the baseline). The value
is an estimate for display; `run.finish` books from `costUSD` as below and the server replaces the
run's cost with the booked sum (10 12.1 step 6).

Session totals before a resume (RUNNER-RESUME-COST): the pinned CLI restores the cumulative values
of a resumed session from the last `cost-state` line of the session's transcript
(`<config dir>/projects/<folder>/<session>.jsonl`; the config dir is `CLAUDE_CONFIG_DIR` of the
turn, else `$HOME/.claude`; any folder counts, the newest file wins) and counts on from them
([verified] against 2.1.288 on 2026-10-30, against 2.1.321 on 2026-11-10 and against 2.1.325 on
2026-11-16: recording `tests/fixtures/recording/resumed_session_2.1.325` of the runner). Before the first process of a run that resumes, the runner reads that line and stores
its values per model as the session's values in `usage.json` (written atomically, the remaining
baseline set to zero). The run then books only what its own processes added, in amounts and in
tokens, also for a session the runner never saw (a takeover of an import, a session started
outside the runner) and for one continued outside the runner since its last run. Without such a
line the stored values and the baseline below stay as they are. No difference is ever booked
below zero (the reset rule above).

Baseline (4.10, M8-06): when the session of a run carries `cost_baseline_micros` above 0, the
runner has no stored values for it (an imported session or a rebind that the runner never ran)
and the transcript gave no session totals,
the stored values per model start at zero as for a new session, and the runner additionally keeps
a remaining baseline equal to `cost_baseline_micros` in `usage.json`. After computing a run's
amount differences per model, it subtracts the remaining baseline from their sum, shared across the
models in proportion to their amounts and never below zero per model, and reduces the remaining
baseline by what it subtracted until it is used up; the record of the run and the remaining
baseline are written together. A reset of the runtime's counters (the negative-difference rule
above) sets the remaining baseline to zero, because the old session's amounts are no longer in the
sums. A baseline in another currency than `USD` is ignored with a warning line in the runner log
(no conversion). The baseline belongs to the bound row's reference: a session that replaces it
(`session_missing`, 18.9) starts without one (the runner marks it in its `usage.json` before the
new reference is reported, since the server keeps the row's baseline when the reference changes),
and the turn record carries the baseline, so an
adopted run (18.9 crash) applies it like its own runner would. Limitation: 03 stores no token baseline, so without session totals from the
transcript the token counts of the first runs after a binding can include the old session's
tokens; only the amounts, which RK-75 is about, start at the baseline.

Background mode (18.2, addendum of 2026-11-16): no `result` carries `modelUsage`. The session's
totals come from the last `cost-state` record of the transcript, which a session process writes
right before it ends and which is cumulative across the processes of a session, the same line the
runner reads before a resume; the run books the difference to the stored values by the rules
above, after the release (18.6). While the run works, `/cost` is priced from `message.usage` as
above. A session process that was killed hard writes no totals: the run then books what its
`assistant` messages reported (with the 1-hour part of `message.usage.cache_creation`), priced
with the start prices like the cost display, and logs
`costs_priced_without_totals`. In a run of several processes this holds for each process without
totals, beside the difference of the totals the others wrote. Not booked are the requests the CLI
sends for a background session on its own account (a short summary for its agent view at every turn
end and a check at the session's start); they use the small-model alias of the host user's Claude
Code settings and are in no transcript.

### 18.8 Done

`/close` closes the thread (server). The session remains; a new message reopens the thread
and continues the session.

### 18.9 Error paths

| Error | Behavior |
|---|---|
| Context full | compact exactly once, then the same prompt again; never twice. If the turn had already done work, the new turn gets a note in the runner prompt. Check the availability of `/compact` in print mode against the pinned version before building. |
| Session missing in Claude Code | new session, prompt again, `agent_session.report` with a new reference, note once in the box (fail open) |
| Session that took an input of another sender in background mode (18.5 "Whose input", addendum of 2026-11-17, FIX-RUNNER-BG-FOREIGN-LOG) | a warning `background_foreign_input` in the log and nothing else: the run goes on and ends as usual, its answers are posted, and the next run continues the session |
| Session already exists at the first turn | continue with `--resume`, report `started = true` |
| Runtime not logged in | `failed`, `runtime_not_authenticated`; at a turn of a process that holds or held background work only after the retries of "Account errors" below |
| Account error at a turn: a usage or rate limit, a login that is gone, subscription access switched off, an overloaded API (addendum of 2026-11-13, R-AG-58) | a process that holds or held background work is kept, the run stays `running` and says why it waits, and the turn is tried again after short pauses ("Account errors" below); after `runner.account_retry_max_wait`, and at once for a process that never had background work, `failed` with `runtime_error` (a login that is gone: `runtime_not_authenticated`) and a `summary` that names the error |
| Claude Code too old for the model (the API's answer "Claude Code <version> does not support this model; version <version> or newer is required", the minimum of an organization's policy, or since Claude Code 2.1.321 "Claude Code <version> or later is required for your organization", D-FIX-RUNNER-CLI-PIN-321-4) | `failed`, `runtime_error`, the last step names the required version and says to update Claude Code (never the API's text itself); the runner reports `degraded` with `runtime_version_unsupported` at once (18.2 "Version"), so further runs end in prepare without a turn (D-RUNNER-CLI-PIN-2) |
| `result` with an error subtype | `failed`, `runtime_error`, error texts in the last step |
| Crash of the runner | the turn keeps running; a new runner takes it over or ends it; no new turn |
| Run that ends without a turn, or with `adapter_error` (addendum of 2026-10-30, R-AG-35) | the `summary` of `finishRun` names the cause in one or two sentences with the log code in backticks at the end (for example `project_not_bound`: "This forum has no project folder ... Bind a folder to the forum in its settings, or set runner.default_workspace"); it carries only codes and key names, never a path, a user or a value of the host; an adopted turn repeats it (12 f 2). The SDK gives an unexpected handler error the summary that names only the error's kind |

The recognized error texts of the CLI are in a table in the runner (`ERROR_TEXTS`: kind, stable
fragment, channel `result`, `assistant` or `stderr`, and the evidence). A test against the
installed, pinned CLI version, behind the explicit switch of the real-CLI suite, checks that these
texts and every stream message type and member the runner reads exist in the files of the CLI.

Classification of a process end (D-M2-35-7), in this order: a requested stop gives `stopped`; a
`result` with `subtype` `success` and no `is_error` gives `completed` (except one without a model
turn after the account error that ended the process, "Account errors" below); the first entry of
the table
whose fragment occurs in its channel (the `assistant` channel is only the text of an API error
the CLI writes as an `assistant` message with `is_api_error_message` and no `parent_tool_use_id`, never the model's own words)
gives its kind, where `session_missing` and `session_exists`
count only while no `system/init` came (afterwards `runtime_error`); otherwise `runtime_error`
with the `errors` of the last `result` (the Agent SDK reference names them) and the exit code or
signal name. stderr is read only to match fragments; its text never reaches a step, a log line or
a finish body. No end other than a full context, a missing session or an existing session starts
a process (section 1 point 5, R-AG-17), apart from the one retry after a request without the
login in background mode (18.3, addendum of 2026-11-24; a session
is first kept for one such request, addenda of 2026-12-26 and 2026-12-27) and the resume for the
end of a cloud order after a process that ended well (28 19.2); every further process of a run uses the environment,
flags, pre-check and counter-check of 18.2 and 18.3 and the run's slot of
`runner.max_parallel_runs`.

Context full: `/compact` is taken as an input line in print mode by the pinned version
[verified]: the command `compact` of Claude Code 2.1.259 has `supportsNonInteractive: true` in the
files of the installed pinned CLI (retrieved 2026-10-24; again in 2.1.288 on 2026-10-29, in 2.1.321 on 2026-11-10 and in 2.1.325 on 2026-11-16), and the Agent SDK page on slash commands
sends `/compact` as a prompt and reports the result with a `system` message `compact_boundary`
(https://code.claude.com/docs/en/agent-sdk/slash-commands, retrieved 2026-10-24). At the first
full context of a run the runner starts a compaction process with `--resume <ref>`, the same
environment and checks, and the single input line `/compact` (stdin closed after it); its output
is not mapped into the run document and never posted. After a `result` without error that
follows a `system/compact_boundary` it starts a retry process with `--resume <ref>` and the inputs of the failed turn that no `result` answered,
in their order and with their `uuid`s: the first input line while it was not answered, then the
follow-ups written after it (a follow-up that filled the context after the prompt was answered is
run again alone; the answered prompt never runs twice). An input counts as answered when a
success `result` names its `uuid` (`user_message_uuid`, `user_message_uuids`) or when its echo
came before a success `result`; the pinned CLI echoes a line when a turn takes it, also when it
folds the line into a running turn whose `result` names nothing (a background task's
notification), and a line still queued has no echo (D-M2-35-28). A process whose last success
`result` is followed by the echo of an input without an answer (the turn of that input died
without its `result`) ends as a turn without `result`. When the failed turn had emitted an `assistant` message after `system/init`
that was not an API error, the retry's runner prompt file is the runner prompt plus the hint "The
previous attempt at this request stopped because the conversation reached the context limit and
was compacted. It may already have changed files or run commands. Check the current state before
you repeat any action." A failed compaction (also a success `result` without a
`compact_boundary`, which is how the pinned CLI reports one) or a second full context ends the run
as `runtime_error`; never a second compaction (D-M2-35-8, D-M2-35-25).

Sessions (D-M2-35-9): `session_missing` (modes `resume` and `bind`, started with `--resume`), first
time in the run: a new UUID becomes the reference, stored in the turn record before its process
starts, the session lock moves to it (the thread lock stays), and a process with
`--session-id <new>` gets the same first line; after its `system/init` the runner reports
`agent_session.report` with the new reference, `started = true` and, only in mode `bind`,
`bind_failed = session_missing`, with `If-Match` the version of the session row (one retry with
the version of `current` after `412`, then a log code; fail open). `session_exists` (mode `new`,
started with `--session-id`), first time in the run: a process with `--resume <ref>` and the same
first line, then the report of `started = true` of 18.4. Each recovery happens at most once per
run; a second occurrence or any failure of the new process before `system/init` ends the run as
`runtime_error`. A pre-check before a further process that does not allow the start ends the run
with its reason. A session that took an input of another sender is continued like any other
(18.5 rule 4, since 2026-11-17).

Box notes (D-M2-35-10): a run step of kind `status` with an empty `title`, `finished_at` set, a
UUIDv7 ID and `name` one of these codes, which clients render as a translated line:

| Code | Status | `detail` | When |
|---|---|---|---|
| `context_compacted` | `completed` or `failed` | none | after a compaction |
| `session_missing` | `completed` | `{"mode": "<mode>"}` | once per run, when the new session's process starts |
| `runtime_error` | `failed` | `{"errors": [<texts>], "exit": "<code or signal name>"}` | last step of a run that ends `runtime_error`, patched before `run.finish` |

A runtime without login ends `failed` with `runtime_not_authenticated`, at the pre-check (no
`run.start`, no process, BR-12) or at a process end, without a recovery and without a note. At a
process end the `summary` says that Claude Code lost its login on the runner host during the
run and that, once the login works again, the next message starts a new run that continues the
same session; a `failed` end of a turn process after which background tasks were still running
also names their count as stopped and lost, for `runtime_error` too (addendum of 2026-11-01,
docs/decisions.d/FIX-runner-auth-failed-held.md). The failed turn is not repeated in the run,
except by the rule of the next paragraph.

Account errors (addendum of 2026-11-13, docs/decisions.d/FIX-RUNNER-LIMIT-KEEPS-RUN.md, R-AG-58).
An account error is an API error message of the turn itself (`is_api_error_message`, no
`parent_tool_use_id`) whose member `error` is `rate_limit`, `authentication_failed`,
`oauth_org_not_allowed` or `overloaded`, followed by the turn's error `result` without an answer
of the model in between; the runner calls the classes `usage_limit`, `not_logged_in`,
`subscription_disabled` and `overloaded` and never reads the text of the error. Such an error
says nothing about the turn: the same request can succeed a moment later without any change to
the session. In a turn process the runner can write to and that holds or held background work
(18.5; a turn the CLI starts for a task's notification, also the one of the last task, the turn
of a follow-up, and a turn that fails after it started background work) the error therefore
sets no failure mark:

- stdin stays open, no signal is sent, the run stays `running`, the progress patches of 18.5 go
  on while a task runs, and a follow-up is written at once as before;
- `/status_line` (5.3) says that the run waits for the Claude Code account, the class of the
  error, the reset time in UTC when the CLI gave one (`api_error_params.rate_limit_info.resetsAt`)
  and when the next try comes; it is sent again after every further account error and every
  retry and removed when the wait ends (log codes `account_wait_started`,
  `account_wait_ended`);
- the runner writes one input line of its own words, like every further input (18.19.7), after
  `runner.account_retry_first`, a second after `runner.account_retry_second` and every further
  one after `runner.account_retry_interval`, each pause counted from the last account error or,
  without an answer, from the last retry line, and never while a turn runs or an input is queued
  (log code `account_retry`). The line says that it is an automatic retry and no message of a
  person, and to go on where the previous turn stopped; the input of the failed turn is still
  part of the conversation, so the turn of the line answers it, and its answer is posted like
  any other. The reset time of a usage limit is shown and never used as a waiting time;
- the wait ends when a turn of the process is answered: a `result` without error that reports
  at least one model turn (`num_turns` not 0; the CLI also writes a success `result` for a turn
  it ends without a request to the model, which proves nothing about the account);
- once `runner.account_retry_max_wait` has passed since the first account error of the wait
  (`0s` switches the retry off) and no turn runs and no input is queued, the error counts as a
  `result` with an error from that moment (log code `account_wait_gave_up`): stdin closes, the
  stop of 18.5 follows `runner.stop_grace` later, and the run ends as the table says. A turn
  that is open when that time passes is read to its `result` first: an answer ends the wait, a
  further account error ends it by this rule at once. Any other error `result` during the wait
  is the turn's own error and ends the wait the same way at once.

A stop (18.6), a run the server ended, an orderly stop of the runner and a handover (18.19.3)
work at every moment of the wait as at any other; a runner that adopts the turn with full
rights (18.19.7) starts the wait again at the adoption, and a process that ends by itself during
the wait ends the run by its last error. A success `result` without a model turn
(`num_turns` 0) read after the account error that ended a process (at the first error, at
`runner.account_retry_max_wait` or because the process ended during the wait) does not make its
end `completed`: the classification above goes on with the table and `runtime_error`
(FIX-RLKR/12). For a process the runner cannot write to (stdin
closed, a compaction, a turn adopted with reading rights only) nothing changes: its account
error is handled like any other error `result` (18.5). A process that never had background work
ends at the first account error as the table says. The `summary` of a run an account error ended names the class of the error, the
reset time when the CLI gave one, how often the runner tried again and that
`runner.account_retry_max_wait` bounds that, or that the session had no background work to keep,
then the lost tasks and what the next message does; it carries no name of the account, of the
organization or of the host, and never the text of the CLI. The reason `usage_limited` (5.2)
stays that of 18.19.10.

Crash of the runner (18.2 "Detachment", D-M2-35-11): the turn record holds run, thread, channel,
the session reference and mode, PID, group, the identity of the process (start time and command
line from `ps -ww -o lstart= -o command=`), the kind of the process (turn or compaction), the
offset of the stream file processed, the answers planned with their `client_msg_id`, the input
lines of the process with their echo, the usage of the run's last `result`, a decided end, the
follow-up map (message, `uuid`, echoed), the map of step ids (tool call, task) with the counters
of the live box, the cost baseline (4.10), the recovery flags and a stop request; it is written
atomically (mode `0600`) before the action that depends on it (a new step id before its patch
goes out, so a line read again after an adoption reuses its step id; the adopting runner keeps
only the step ids and ends the server's run has; a follow-up before its line is written). The
recovery invariants (D-M2-35-28) hold for an own and an adopted turn alike: the stored offset
moves only after the patches of the lines before it went out and never past the run's end
evidence (the last `result` read and an API error message before it) until the run is finished;
a `result` posts at most one answer, whose `client_msg_id` is stored before the reply goes out
and sent again unchanged when the line is read again; the decided end is stored before the costs
go into the usage file, and a runner that finds it repeats the finish with the same costs (a
`finishRun` the server does not store after the retries of `sdk.retry_max_attempts` is logged
with `finish_not_stored` and sent again every `sdk.retry_backoff_cap` while the runner lives,
the run listed in `active_runs`; the record stays until the server stores or refuses the end,
issue 1230); a process keeps its kind, so an adopted compaction is never posted and never completes the run. A stored
PID or group is signalled only when `os.getpgid(pid)` equals the stored group and `ps` gives the
stored start time and a command that contains the session reference; otherwise the process counts
as gone. A record is read only as a regular file (no link is followed) with a JSON object whose
`run_id` is the UUID the file is named after and whose `thread_id` and `session_ref` are UUIDs
in their canonical text. The record and the launch files of 18.19.5 carry the member `format`
(raised by a change an older runner would misread); one without it is of the current
format (an older runner's). A record of another format is left where it is like an unreadable
one, its process is not signalled and its run not finished, and logged with
`turn_record_format_unknown`; a keeper starts no CLI for a spec of another format (issue 1238).
Only a record of phase `preparing` or `waiting_lock` carries no
`session_ref`, because the runner stores the session of a run from the phase `transcribing` on;
it is read without one and removed by its phase (18.19.6). Any other file is left where it is and
logged with `turn_record_unreadable`, so no lock name and no path is built from free text. A
record whose adoption raises an unexpected error is kept and logged with `turn_adoption_failed`
(the error's kind only); the runner goes on with the next record and starts, so one record never
keeps a restarting runner from serving (AUD-pkg-plugins-sdk-01). A
stored PID or group that is not an integer above 1 within the system's type names no process, so
that process counts as gone, and no stop signals a group ID below 2 (addendum of 2026-11-12,
`docs/decisions.d/FIX-RUNNER-HOSTING-REVIEW.md`). At
start, before the first event of the inbox and the first heartbeat, the runner checks
each record: a live process keeps its locks through its inherited descriptors and the runner takes
none; for a gone process it takes both locks with one non-blocking attempt (a busy lock is logged
with `adoption_lock_busy`, and the record stays for the next start). Then `getRun` decides: process
alive and run `running`: adopt it (read on from the stored offset, answers once, an echo of a
follow-up of the record patches it `absorbed`, listed in `active_runs`, finish
once by the classification above without recovery); alive and run ended: stop it as in 18.6
without a finish; gone with a `result` after the offset or a decided end in the record: finish by
it; gone without either: no finish and not in `active_runs`, so the server ends the run
`interrupted` (5.5, AG-10). Never `run.start` and never a new process for such a run (R-AG-17).
A `run.cancel_requested` for an adopted run stops it as in 18.6. The follow of an adopted turn ends
with its leader; a job of its group that outlives the leader is stopped as in 18.6 when the group
matched its record after the restart (its group ID is not given to another process while the
group exists), and is never signalled otherwise. An orderly stop of the runner keeps the records
of adopted turns for the next start.

Unexpected error of the runner (addendum of 2026-11-12,
`docs/decisions.d/AUD-plugin-claude-code-runner-01.md`): an error the runner handles nowhere
while a run has a live turn process, for example a turn record that cannot be written, stops
that process as in 18.6 before the run ends `failed` with `adapter_error` and the summary that
names only the error's kind (log code `run_failed_unexpectedly` with the kind); the turn record
and the run files go once no process of the group is left, and the locks are released. The run
of an adopted turn ends the same way, finished by the runner itself, because no run loop of the
SDK holds it, and the runner logs the error by its kind only (log codes `adopted_follow_failed`
and `turn_takeover_failed`; the traceback is a log line of level debug, because the message of
an error may hold a path or a value, `docs/decisions.d/FIX-RUNNER-HOSTING-REVIEW.md`). At a
handover (18.19.3) the turn and its record stay for the next runner. They also stay when the
follow of an adopted turn fails
because the runner itself ends: after an orderly stop, or after the server closed the runner's
connection for good, the runner has closed its client for the server while the follow still
runs, and a request of the follow then fails. That is no error of the turn: nothing is stopped
or finished, and the next start adopts the turn again.

For records written with `runner.turn_handover` (addendum of 2026-11-06, 18.19.6, 18.19.7) the
adoption follows 18.19: the record carries the run's phase and `process_start`, the adopter
replays the per-turn state and takes follow-ups, wake inputs, the stdin rule and the stop after an
error, and the end of an adopted process is handled like an own one, with classification and
`_recover` within the once-per-run limits the record proves. This replaces "finish once by the
classification above without recovery" and "never a new process for such a run" for those
records; a record without a named pipe is adopted as above.

Background mode is unavailable (addendum of 2026-11-16, changed 2026-11-17 by owner order,
FIX-RUNNER-CLI-PIN-326): a run that should use background mode and cannot ends `failed` with
`runtime_error` and the code as the cause in its summary; it never uses print mode. The log has
`background_unavailable` with the code, and a cause of the host adds
`background_unavailable` to `degraded_reasons` of the heartbeat (state `degraded`, 4.8) until the
next background launch starts; the reason blocks no run.

| Code | When | Host cause |
|---|---|---|
| `background_version_untested` | the installed CLI is neither the pinned version nor the tested version of `runner.tested_claude_code_version` (FIX-RUNNER-TESTED-CLI) | yes |
| `background_supervisor_foreign` | a supervisor runs that no launch of the runner started | yes |
| `background_supervisor_version` | the runner's own supervisor reports another version than the installed CLI the mode runs on (the pin or the tested version) | yes |
| `background_bypass_not_accepted` | the CLI refuses `--bg` with `bypassPermissions` because the host user never accepted bypass mode (class `host`) | yes |
| `background_workspace_untrusted` | the CLI refuses the launch because the project folder has no workspace trust (for the folder of a binding only when the runner could not record it, see below) | no |
| `background_files_untrusted` | the CLI refuses the launch because the `--add-dir` folder of the thread's files has no workspace trust (since 2.1.326; trust of `<runner.state_dir>/files` covers every thread) | yes |
| `background_session_foreign` | the session has an entry in the session list under a name the runner did not give, without a process | no |
| `background_launch_failed` | any other launch that exits with an error; `claude daemon status` or the session list cannot be read; or the launch left an entry that got no process within `runner.cli_probe_timeout` | yes |
| `background_api_key` | the run is billed `organization`: a background session takes no API key | no |
| `background_compaction` | the context is full: the runner follows the compaction of 18.9 only in print mode | no |
| `background_restricted` | a hosted turn below `host`: `--restricted` binds no inbox socket | no |
| `background_hosted_bypass` | a hosted `host` turn: without the user settings the session drops `bypassPermissions` | no |

Also a launch is judged failed without a session only while it is certain that no session took the prompt: the launch
exited with an error, or, watched for `runner.cli_probe_timeout`, the session list shows no
session of the run or its entry got no process and its transcript no record of the prompt. In
every other doubt (a launch whose output cannot be read, a supervisor another program started
between the check and the launch, a process that ends before it took the prompt) the runner
stops and removes the session and ends the run `failed` with `runtime_error` and the code as
its cause, so a prompt never runs twice. The runner never writes the CLI's acceptance of bypass
mode, a one-time step of the operator in the host user's own CLI configuration. Workspace trust
(addendum of 2026-11-22, `docs/decisions.d/FIX-RUNNER-NEW-PROJECT-TRUST.md`): before each launch
in the folder of the forum's binding the runner records
`projects["<real path>"].hasTrustDialogAccepted: true` in the CLI's global configuration file
(`$CLAUDE_CONFIG_DIR/.claude.json`, else `$HOME/.claude.json`) unless it is there: only for a
real path that is a strict descendant of the real path of `runner.projects_root`, never for
`runner.default_workspace`, only that member, under the CLI's lock of the file (`<file>.lock`,
waited for at most `runner.cli_probe_timeout`, never taken) and with an atomic replace. The log
has `workspace_trust_granted`, or `workspace_trust_failed` with the code `locked`,
`legacy_config`, `config_missing`, `config_unreadable` or `write_failed`; then the launch
refuses as above. Trust of the folder of chat files stays a one-time step of the operator. A session without a transcript takes the path "Session missing" of the table
above, with a new session.

Crash of the runner in background mode (addendum of 2026-11-16): the turn record carries
`launch_mode` `background`, the session's name `bothy-<run id>`, its short id once known, the
socket, the `uuid` of the input the session was launched with, the `uuid` of every input line
the runner gave the session process (`own`, 18.5 "Whose input"), whether the counter-check of
18.3 has passed (`login`), how many requests in a row lacked the login (`unlisted`, 18.3), the
`uuid` of each input of the launch that is still to be written behind the prompt (`unwritten`), the
process id with its start time, the launch offset and the stored offset of the transcript, and
the run's model, tools and billing mode. `own` and `login` are written before what they speak
of can show in the transcript, and a runner that adopts the turn believes only the record: one
without `own` names no line of the runner, one without `login` a check that has not passed. At start, before the first event of the inbox, the runner finds the session in
the session list by its short id, or by its name when the previous runner ended before it
learnt the id (it then reports the CLI's id itself). The entry has the recorded process and the
run is `running`: the runner takes the thread and session locks (one attempt; a busy lock leaves
the record for the next start), maps the transcript from the launch offset to the stored offset
again, replays the per-turn state as 18.19.7 describes, and from then on drives the turn like
its own, with follow-ups, retry lines and a stop, because no channel of a background session
belonged to the old runner process; it is listed in `active_runs`. The process lives and the run
has ended: it is stopped and removed without a finish. A process of the session that is not the
recorded one is stopped first and counts as gone. No process: the run is finished from the
transcript when the end of a turn follows the stored offset or the record holds a decided end
(an answer is posted once, by the invariants above), else the record is removed and the server
ends the run `interrupted`. The end of an adopted turn is classified without a recovery: no
process is started for an adopted run (R-AG-17), except that a run whose turn ended well and that
waits for a cloud order resumes its session for the end of that order (28 19.2), after
`run.launch.check` (R-AG-48). An orderly stop of the runner stops an
adopted background turn like an own one (18.6); only a run whose launch check cannot
reach the server then is left to the next runner, which ends it (28 19.2).

### 18.10 File rules for reply attachments

Claude announces attachments with lines `ATTACH: <path>` in the reply (runner prompt). The runner:

1. resolves the path with `realpath` (follow symbolic links, then check);
2. allows only paths under `runner.attach_allowed_roots` (project folder, incoming folder of the
   thread, temp folder of the runner);
3. rejects paths that match a pattern from `runner.attach_denied_patterns`
   (secret files such as `.env*`, `*.pem`, `*.key`, `id_*`, `.netrc`, folders `.ssh`, `.claude`,
   `.config`, `.aws`, `.azure`, `.gnupg`);
4. checks count (`message.max_attachments`) and size (`file.max_upload_bytes`) before the first
   upload and then sends best effort: every file that passes every check and uploads goes with
   the reply (addendum of 2026-11-02, FIX-APR/2; before, one rejected file stopped the whole
   set);
5. removes the `ATTACH` lines from the reply and names rejected files with the reason.

**Lines.** An `ATTACH:` line starts at column 0 with exactly `ATTACH:` (case sensitive) followed
by at least one space or tab; its path is the rest of the line without leading and trailing white
space. Lines inside a fenced code block (three or more backticks or tildes; the block ends at a
fence of the same character and at least the same length, an unclosed block runs to the end) are
text, so a reply can show the syntax. Every `ATTACH:` line is removed with its line break, then
trailing blank lines are trimmed; a line with an empty path is removed and listed with the name
`(empty)` and `not_found`. The order of the lines is the order of the attachments.

**Roots.** `runner.attach_allowed_roots` names roots, never paths: `project` (the resolved working
directory of the turn, never `runner.projects_root` itself), `thread_inbox`
(`<runner.state_dir>/files/<thread_id>` of the run's thread only) and `runner_temp` (the run's
temporary directory `<runner.state_dir>/tmp/<run_id>`, created with mode `0700` before the turn,
passed as `TMPDIR` and removed when the run ends). Any other value aborts the start; an operator can
narrow the list, never widen it, because an absolute path would be shared by every forum the
runner serves. Never a root, whatever the configuration: `runner.state_dir` and every place under
it other than the run's inbox and temporary directory (the inbox holds invocation tokens,
`sessions/` prompts and transcripts), and `runner.projects_root` or a directory above it.

**Patterns.** `runner.attach_denied_patterns` is a list of shell-style patterns (`fnmatch`) without
`/`, control or bidi characters, and must contain every pattern of point 3; a list without one
aborts the start, naming the missing pattern. A file is denied when a pattern matches,
case-insensitively, any component of its real path below its root (a pattern for a folder such as
`.ssh` denies every file inside it at any depth) or the last component of the path as announced (a
link named `id_rsa` is denied whatever it points to).

**One file.** In this order, the first failure gives the reason: the path (relative to the turn's
working directory, `~` not expanded) resolves with `realpath`, else `not_found`; the real path lies
strictly below a root and outside the forbidden places, else `outside_allowed_roots`; no pattern
matches, else `denied_pattern`; it is a regular file (`not_a_regular_file`) with one link
(`hard_link`, because a hard link to a file outside the roots passes every path test) and at least
one byte (`empty_file`). The same real path announced twice counts once, at its first line.

**The set: best effort.** Addendum of 2026-11-02 (FIX-APR/2). The limits come from `getInstance`
(`InstanceLimits` `message_max_attachments`, `file_max_upload_bytes`), read once per reply with
`ATTACH:` lines inside the run binding; a failed read gives every file `limits_unavailable`, a
file above the size `too_large`, and once `message_max_attachments` files are accepted every
later file that passed gets `too_many` (only files that pass count). A rejected file is named in
the notice; every other file goes on. Each accepted file is opened with `O_NOFOLLOW`, compared
with its check (device, inode, type, one link, size; else `changed_during_check` for that file)
and copied into a private staging copy under `<runner.state_dir>/outgoing/<run_id>/`; the upload
reads only that copy. When no file is left, the reply goes out without attachments and with the
notice.

**Upload and sending.** Files go one after the other through the upload session (12 3.1 to 3.4,
mode `direct`; another mode gives `upload_failed`), every request through the SDK client inside the
run binding (07 SR9), so a file reaches a channel only when the agent and the triggering person may
both upload there; while a set uploads `/status_line` is `uploading_attachments`. A final problem
gives `upload_refused` with its code and reason, a transport failure after the retries
`upload_failed`; then the open session of the failing file is aborted and the next file starts.
The files that uploaded are attached with `attachment_file_ids` to the reply in the run's thread
(an exception of SR9), with the notice of the refused files below the text; when none uploaded,
the reply goes out without attachments and with the notice. When the server refuses the
attachments (`403 feature_disabled`, `403 forbidden`, `409 conflict` with `file_not_attachable`,
`400 validation_failed` on `/attachment_file_ids` only), the reply is sent again without them,
with the notice (those files `not_attached`) and a new `client_msg_id`. A failed file never
fails the run.

**Long answers.** Addendum of 2026-10-29 (01 6.13, D-M4-47-6). An answer is never split into
several messages. An answer text (after the `ATTACH:` lines) longer than `LIMIT_READ_FLOOR_BYTES`
UTF-8 bytes reads `InstanceLimits.message_max_content_bytes` with `getInstance`; above it the reply
keeps the head (cut at a line break, never inside a character or a fenced code block) and the rest
becomes the last file `answer.txt` of the set, staged by the runner itself (it is not checked
against the roots and patterns, which are about files of the turn) and counted against
`message_max_attachments` and `file_max_upload_bytes` like the others. When `answer.txt` itself is
refused, the notice names it with its code (`too_large` for a rest above
`file_max_upload_bytes`); whenever the reply carries a notice, the head is shortened so head and
notice fit the limit together (with `answer.txt` sent, the cut lines are then missing between
head and rest, FIX-APR/6). A shorter text, or a failed read of the limit, sends the answer as it
is.

**Notice.** After one blank line, the line `Attachments not sent:` and one line per refused file
in the order of its `ATTACH:` line `` - `<name>`: <code> `` (with `(<problem code>, <reason>)` for
`upload_refused` and `not_attached`, and with ` (copy it into TMPDIR and attach the copy)` for
`outside_allowed_roots`, FIX-APR/5), at most `message_max_attachments` named lines and then
`- and <n> more`; a reply whose files all went out has no notice. The
notice follows `locale_default` of `getInstance` (read for the limits anyway; addendum of
2026-11-02): for German (`de`, `de-*`) the heading, the last line and each code are German texts,
with fixed texts for the common problems of `upload_refused` and `not_attached` and the problem
code and reason in brackets for any other; any other or unknown locale keeps the English form
above. The closed set of codes: `not_found`, `outside_allowed_roots`, `denied_pattern`,
`not_a_regular_file`, `hard_link`, `empty_file`, `changed_during_check`, `too_large`, `too_many`,
`limits_unavailable`, `upload_refused`, `upload_failed`, `not_attached`, and `set_not_sent`, which
only a record of a runner before FIX-APR/2 still holds. `<name>`
is the last component of the announced path without control, bidi and backtick characters, never a
folder or a real path. The German texts:

<!-- language-check: off -->
- heading `Anhänge nicht gesendet:`, last line `- und <n> weitere`;
- `outside_allowed_roots`: `liegt außerhalb der erlaubten Ordner (der Agent kann die Datei nach
  TMPDIR kopieren und die Kopie anhängen)`;
- `upload_refused` with `forbidden`, `capability_missing`: `Hochladen nicht erlaubt (Recht fehlt)`;
  with `forbidden`, `acting_for_insufficient`:
  `Hochladen nicht erlaubt (der auslösenden Person fehlt das Recht)`;
- the remaining texts are those of `reply_attachments.build_notice` in the Claude Code runner.
<!-- language-check: on -->

**Persistence and stop.** The progress of a set is stored before each request that depends on it
(`Idempotency-Key` values, `file_id`, confirmed parts, each refused file with its position, the
`client_msg_id` of a fallback), so a runner that adopts the turn after a crash resumes it without
a second upload session or a second reply; a file that already failed is not tried again, and the
reply text with its notice is rebuilt from the record only, so a repeated send is the same
body. A stop cancels the request in flight, aborts the open sessions and sends no reply. Staged
copies and records are deleted once the reply is sent or the run stopped; leftovers fall to the
retention sweep after `runner.stream_log_retention`.

**Files from elsewhere.** The roots stay narrow (FIX-APR/4). The runner prompt tells the agent to
write files it makes for the person into the project directory or `$TMPDIR`, and to copy a file
that lives anywhere else into `$TMPDIR` first and attach the copy, never copying a file whose name
marks it as a secret or that holds a secret; the copy passes the same checks as any other file.

**Residuals.** The checks protect the paths the runner sends, not what a turn of class `host` can
read or copy on its own (T-DEV-01, SR2); a secret file under a name no pattern knows is sent when
it lies under a root, so operators add their project's names to `runner.attach_denied_patterns`;
content checks are the server's (scan, 12 5).

The runner stores incoming attachments under `runner.state_dir/files/<thread_id>/` and names the
paths in the prompt.

### 18.11 Flow

```mermaid
sequenceDiagram
    autonumber
    participant S as Server
    participant R as Runner
    participant C as claude -p
    S-->>R: agent.invocation + token (configured organization)
    R->>R: check token, resolve project, locks
    R->>C: claude auth status with run environment
    C-->>R: authMethod api_key
    R->>S: run.start (billing_mode_used organization, session ID)
    R->>C: start with stream-json, prompt on stdin
    C-->>R: system/init (apiKeySource ANTHROPIC_API_KEY)
    loop Stream
        C-->>R: assistant, tool_use, tool_result, task_*
        R->>S: run.update (throttled)
    end
    S-->>R: agent.followup + token
    R->>C: user line on stdin
    R->>S: follow-up delivered
    C-->>R: echo (isReplay)
    R->>S: follow-up absorbed
    C-->>R: result (modelUsage)
    R->>S: message.create reply, attachments
    R->>S: run.finish completed (costs as difference)
```

### 18.12 Creating the project folder

Addendum of 2026-10-28 (M4-43, [design note](../design/new-project.md), D-M4-43-2 to D-M4-43-6).
A binding's `provision` (03 `project_bindings`) asks the serving runner to create the folder of a
new project; `none` (the default) asks for nothing and the folder must exist.

1. **When.** The runner checks every bound forum it serves whenever it computes readiness (18.1).
   For `provision` `init` or `clone` it looks up the forum in its creation record
   (`<runner.state_dir>/provisioned.json`, mode `0600`: per forum the `workspace_ref` of the
   folder it created). Recorded with the same `workspace_ref`: plain readiness of 18.1. Not
   recorded and the target exists (any file type, also a dangling link): not ready with
   `workspace_exists`; the runner never writes into such a folder. Not recorded and the target is
   missing: the runner starts the creation in the background and reports `provisioning` until it
   ends; at most one creation per forum runs at a time.
2. **Checks.** Before any file operation the runner refuses with `provision_refused`: a
   `workspace_ref` that is not one segment of `^[A-Za-z0-9][A-Za-z0-9._-]*$`; a target that 18.1
   would not resolve or whose parent is not the real path of the root; for `clone` a
   `repository_url` that is not `https://` with a host and without user information, query or
   fragment, or that starts with `-`; a `default_branch` that starts with `-`. The server checks
   the same shape at `putProjectBinding` (03); the runner does not trust it.
3. **`init`.** `mkdir` of the target (exclusive, it fails when something appeared meanwhile), then
   `git init --quiet` in it, with `--initial-branch <default_branch>` when the binding names one.
4. **`clone`.** `git clone --quiet --no-recurse-submodules -- <repository_url> <tmp>` into a fresh
   folder `<runner.projects_root>/.provision-<uuid>`, then a rename to the target, which fails when
   the target appeared meanwhile; the remote's default branch is checked out. Before it starts,
   the runner notes the target and the temporary folder name under the key `pending` of the
   record and removes the note when the clone ends; a runner that started with such a note (its
   predecessor died in the middle of a clone) removes that temporary folder (a folder itself, no
   link) and the target while it is an empty folder, so the forum is created again instead of
   staying `workspace_exists` (issue 1232).
5. **Process.** `runner.git_bin` from the cleaned `PATH`, an argument list without a shell, the
   environment allow list of 18.2 plus `GIT_TERMINAL_PROMPT=0` and `GIT_ALLOW_PROTOCOL=https`, the
   working folder the root (or the new target for `init`), stdin closed, the time limit
   `runner.provision_timeout` (then SIGKILL to the process group). Output goes to the log only as
   the exit code; it can hold URLs and is never sent to the server.
6. **Outcome.** Success adds the forum to the record, computes readiness again and sends a
   heartbeat at once. A failure removes only the folder the runner created in this attempt (the
   `init` target, the `.provision-<uuid>` folder) and reports, until the next attempt,
   `init_failed`, `clone_failed`, `provision_timeout` or `provision_refused`. The same binding
   content (`workspace_ref`, `provision`, `repository_url`, `default_branch`) is not tried again
   before `runner.provision_retry_after`, unless the runner restarts.
7. **Never.** The runner never deletes or moves a folder it did not create in the running
   attempt (or, by item 4, in a clone its predecessor noted and did not finish), never writes outside `runner.projects_root`, and a removed binding or a changed
   `workspace_ref` leaves a created folder in place.

Reasons of a not ready forum (`ProjectReadiness.reason`, `project_bindings.ready_reason`):

| Code | Meaning |
|---|---|
| `outside_root` | the reference does not resolve to a strict descendant of the root (18.1) |
| `workspace_missing` | the folder does not exist and the binding asks for no creation |
| `not_a_git_worktree` | no longer sent (addendum of 2026-10-30, R-AG-35: Git is optional); a runner before that change sent it for a folder without `.git` |
| `not_writable` | the runner user may not read, write or search the folder |
| `provisioning` | the runner is creating the folder |
| `workspace_exists` | `init` or `clone` found a folder it did not create |
| `init_failed` | `mkdir` or `git init` failed |
| `clone_failed` | `git clone` or the rename failed |
| `provision_timeout` | the creation exceeded `runner.provision_timeout` |
| `provision_refused` | a check of item 2 refused the binding |
| `operator_cannot_serve_project` | never sent by a runner: the server derives it when it reads a binding that is not ready while the forum's effective operator cannot serve a project (18.16) |

### 18.13 Reporting the project folders

Addendum of 2026-10-29 (M4-44, [design note](../design/new-project.md) section 6, D-M4-44-1 to
D-M4-44-4). The app adds a forum for every folder of the projects root that has none yet
([01-product.md](01-product.md) 6.10); only the runner can see those folders, so it reports their
names.

1. **Which folders.** Every entry directly under the real path of `runner.projects_root` whose
   name is one segment of `^[A-Za-z0-9][A-Za-z0-9._-]*$` (so no hidden folder and no
   `.provision-<uuid>` folder of 18.12) of at most 255 characters, that resolves by 18.1 to a
   folder (a symbolic link counts only when its target is a strict descendant of the root) and
   holds `.git` (a folder or a file). Other entries are left out without a log line per entry.
   Reason: the dialog of 01 6.10 offers each reported folder as a new forum and checks all of
   them; a projects root also holds folders that are no projects. Since Git is optional
   (addendum of 2026-10-30, R-AG-35), a folder without `.git` is still ready when it is bound by
   name ("Existing folder" of 01 6.9); it is only not offered in this list.
2. **When.** The runner reads the root whenever it computes readiness (18.1) and sends the
   names, sorted by code point, in the heartbeat member `project_folders` (4.8), at most
   `runner.project_folders_max`; when there are more, it sends the first ones and logs
   `project_folders_truncated` with the count. A root it cannot read gives the empty list and the
   log code `project_folders_unreadable`. Only names leave the runner, never a path, a content
   or a file type.
3. **On the server.** The server stores the list in `agents.reported_project_folders` (03,
   R-DM-56). `listAgentProjectFolders` (action `agent.project_folders.read`, owner) answers the
   stored names without those equal to the `workspace_ref` of any binding, compared without case
   (the unique index of 03 `project_bindings`), and `reported` false while the runner never sent
   the member. The binding itself keeps its checks: a folder bound meanwhile is refused by
   `putProjectBinding` with `conflict`.

### 18.14 Transcribing voice messages and audio attachments

Addendum of 2026-10-29. Claude Code cannot listen to audio, so a voice message or an audio
attachment without a transcript would reach the turn only as a file path.

1. **Which files.** Every attachment of the triggering message whose `mime_type` is `audio/*`,
   that carries no `transcript` in the run context (4.6; a transcript of the server, mode
   `service`, is used as it is) and that the runner stored as a local file (scan state `clean`
   or `skipped`), and every `audio/*` attachment of a follow-up (18.5) that the runner stored
   (a follow-up carries no transcript; addendum of 2026-11-06, FIX-followup-transcribe).
   Attachments of context messages are not transcribed.
2. **Transcriber.** `runner.transcribe_cmd` is the argument list of a local program (for
   example a wrapper around a whisper.cpp binary); empty means no transcription, the default.
   The runner appends the file path as the last argument and runs it without a shell, after
   `startRun` and before the first input of the turn (for a follow-up: after its files are
   stored and before its line is written, without holding the write lock, so the stop goes on;
   a follow-up offered later is written after it, so follow-ups keep their order), with stdin
   closed, stderr discarded, the allow-list environment of 18.2 without any mode part (no API
   key), its own process group and the time limit `runner.transcribe_timeout`; a stop of the run
   ends it at once and the follow-up is not written, and for a follow-up so do the end of the
   run by the server and the end of the run (addendum of 2026-11-08, issue 574). Meanwhile the
   live box shows the status line "Transcribing a voice message", once for transcriptions that
   run at the same time, until the last of them ends.
3. **Transcript.** Exit status 0 and a stdout that is not empty after trimming: the text (UTF-8,
   at most 32768 bytes, cut at a character boundary) becomes the attachment's `transcript`, so it
   stands in the trigger part with the trust of the message like a transcript of the server
   (13, ADR 0054); in a follow-up's line it stands after the text as `Transcript of attachment
   "<name>":` and the text, before the `Attachments:` list. The runner then delivers it with
   `submitTranscript` (`If-Match` from `getFile`); a refusal (for example `409` in mode
   `service` or for a file that is not a voice format) is logged as `transcript_not_submitted`
   and changes nothing else.
4. **No transcript.** Without a transcriber, or when it fails (`transcriber_unreachable`,
   `transcriber_failed`, `transcriber_timeout`, `transcript_empty`), the file entry in the
   context (or in a follow-up's `Attachments:` list) gets the line `not transcribed: <code>`
   (or `transcriber_not_configured`) and the runner posts one message in the thread before the
   turn starts (for a follow-up: after its line is written, and none for a follow-up that is
   not written, which its own run transcribes again; addendum of 2026-11-08, issue 574), which
   says that the voice message was not transcribed and Claude Code received only the audio file.
   The run goes on, and the follow-up is written with its file.
5. **Capability.** The runner reports `capabilities.voice_input` true exactly when
   `runner.transcribe_cmd` is set, so in mode `agent` a voice message reaches it only when it
   can transcribe (13); otherwise the server rejects it with `voice_unsupported`.
6. **Privacy.** Neither the transcript nor the path is logged; the audio never leaves the host
   except through the configured program, which the operator chooses.

### 18.15 Moving a project folder to the trash

Addendum of 2026-11-01 (FEAT-delete-spaces-chats, [design note](../design/delete.md) D-DEL-10 to
D-DEL-13). Whoever deletes a project forum may also have its folder moved to the trash
([01-product.md](01-product.md) 6.18); only the serving runner sees the folder, so it checks and
moves it and never trusts the server or an older check for its own file system.

1. **Check.** For every bound forum it serves, the runner computes at most every
    `runner.trash_check_interval` whether the folder may go and sends `trash_check` `{ok, reason}`
    in the forum's readiness entry (4.8). A folder whose binding, the other bound folders and Git
    state (the folder, `.git`, `HEAD`, the index, the packed refs, the stash log and the entries
    under `refs`, read with `lstat` only) are unchanged keeps its last outcome without starting
    `git`, for at most ten intervals; `check_failed` is always computed again (issue 1236). An
    edit of a tracked file alone therefore shows at the latest after ten intervals; the move of
    item 3 always checks again. The rules apply in this order:

    | Code | The folder is refused when |
    |---|---|
    | `outside_root` | `workspace_ref` does not resolve by 18.1 to a strict descendant of the projects root (also the root itself) |
    | `symlink` | the bound path or one of its components below the root is a symbolic link, also one whose target stays under the root |
    | `workspace_missing` | it does not exist or is no folder |
    | `contains_other_project` | it is or holds the folder of another bound forum the runner serves, or holds `runner.state_dir` |
    | `foreign_worktree` | it lies in a Git work tree whose common Git directory (`git rev-parse --git-common-dir`) is not inside it: a linked work tree, a submodule or a folder of another repository |
    | `uncommitted_changes` | `git status --porcelain --untracked-files=normal` or `git stash list` prints anything |
    | `unpushed_commits` | `git log --branches --not --remotes -1` prints a commit |
    | `check_failed` | a `git` call fails or exceeds `runner.cli_probe_timeout`, or Git refuses a folder below a `.git` |

    A folder outside any Git work tree has no Git rule. `git` runs as in 18.12: `runner.git_bin`,
    an argument list, the allow list environment, no prompt, `core.fsmonitor` off.

2. **Request.** Once the deletion is final, the server answers every `sendHeartbeat` of the
    runner with `HeartbeatAck.project_trash` `{channel_id, workspace_ref}` until the runner
    reported an outcome. The gateway's `heartbeat_ack` has no such member, so the runner also sends
    `sendHeartbeat` every `runner.trash_check_interval`. The folder is resolved from
    `workspace_ref` by item 1; the server never names a path.

3. **Move.** For a request it has not handled yet, the runner stops the turns of the channel by
    the stop path of 18.6 with the reason `channel_read_only` and waits until none runs (at most
    `runner.stop_grace` plus `runner.kill_grace` plus `runner.cli_probe_timeout`, otherwise the
    request waits for the next answer), checks again by item 1 and moves the folder with one
    rename, never a copy and never a removal:

    - macOS: `~/.Trash/<name>`;
    - Linux and other POSIX systems: the freedesktop trash `$XDG_DATA_HOME/Trash` (default
      `~/.local/share/Trash`), `files/<name>` with `info/<name>.trashinfo` (`Path=` the percent
      encoded real path, `DeletionDate=` the local time);
    - Windows: always `.bothy-trash` under the projects root (below), because the shell's recycle
      bin deletes for good when it is off, full or the path is too long, without telling a
      process that has no window.

    A taken name gets `-2`, `-3` and so on. When the host trash is on another file system than the
    folder, or the runner may not create or write it, the folder goes to
    `.bothy-trash/<name>-<UTC time stamp>` directly under the projects root instead; a
    `.bothy-trash` that is a symbolic link or not a folder is refused with `move_failed`, and a
    `workspace_ref` inside `.bothy-trash` is never a project (`outside_root`). A rename that fails
    otherwise is refused with `move_failed`.

4. **Result.** The runner sends `{channel_id, result, reason}` (`trashed`, or `refused` with a code
    of item 1 or 3) in `project_trash_results` of a heartbeat at once and in every heartbeat until
    an accepted `sendHeartbeat` carried it. It keeps each handled request with its result in
    `<runner.state_dir>/trash.json` (a move in progress with its target), so a restart neither
    repeats a move nor loses a result; a request the server repeats after the result was sent gets
    the same result again and moves nothing. A result an accepted heartbeat carried leaves the
    file once a later answer of `sendHeartbeat` no longer names the forum (issue 1232). The stored outcome releases the binding of the
    deleted forum (03 `project_bindings.released_at`), so its folder name can be bound again; a
    deletion without a folder move releases it at the purge (addendum of 2026-11-02,
    FIX-delete-releases-binding).

5. **Logs.** `project_trash_moved` (place `trash`, `fallback` or `recovered` after
    a restart), `project_trash_refused` (code), `project_trash_deferred` and `project_trash_failed`
    carry codes and channel IDs, never a path or a folder name.

### 18.16 Who can serve a project

Addendum of 2026-11-04 (F-PROJEKT-BEREIT, R-AG-39). A bound forum works only when its effective
operator is an agent that reports `project_readiness` (4.8) and works in the bound folder: an
agent with `adapter_kind` `code_runner` (03 `agents`). Operation showed a forum bound with another
agent as operator: nobody ever reported readiness, the binding stayed not ready with an empty
reason, and every message failed with a red X and no explanation.

1. **Refused.** `putProjectBinding` refuses a forum whose effective operator is no such agent, or
   that has none, with `400 validation_failed` and the field code `operator_cannot_serve_project`
   on `#path/channel_id`. `setChannelOperator` on a bound forum refuses an assignment whose
   effective operator is no such agent (mode `agent` with another agent, `inherit` of such a
   default, `none`) with the same code on `/agent_id` (on `/mode` for `inherit` and `none`).
   `setSpaceOperator` stays free: a space holds forums of every kind, and an inheriting bound
   forum then shows the derived reason of item 2.
2. **Derived reason.** `getChannelBehavior` answers `ready_reason = operator_cannot_serve_project`
   for a binding that is not ready while the forum's effective operator cannot serve a project.
   The value is derived on every read and never stored, so it follows an operator change at once
   and needs no migration of existing bindings.
3. **Trigger reason.** `agent.invoke` in a bound forum that is not ready names
   `operator_cannot_serve_project` instead of `project_not_ready` when the agent to trigger is
   known to be of another adapter kind ([07](07-permissions.md) 4.1); the decision stays the same.
   A run already queued that is refused before its delivery for this reason ends with
   `project_not_ready` (5.2 is a closed list).
4. **Apps.** The dialog "New project" offers only such agents as the runner, creates the runner's
   upload grant on the new forum, and a project forum that is not ready shows the cause with an
   action ([01](01-product.md) 6.9 item 8).

### 18.17 Search assistant

Addendum of 2026-11-04 (the search assistant, [14-search.md](14-search.md) 4.10, 10.6). The
runner answers `search.assist_requested` when it is the agent of `search.assist.agent_id`.

1. **Call.** One `claude -p` without tools (the flags of the tool class `chat`, 18.2), with
   `--output-format json`, the model `runner.search_assist_model` and the allow-list environment of
   18.2: `organization` with the API key when `runner.anthropic_api_key_ref` is set, else
   `personal` when `runner.allow_personal` is on, else no call and no answer; never a fallback
   from one to the other. Working directory a private folder below `runner.state_dir`, no project
   folder, no session (`--no-session-persistence`), the time limit `runner.search_assist_timeout`
   and never past the request's `expires_at`. At most two calls run at once; more wait.
2. **Prompt.** A fixed instruction (the file `prompts/search_assist.md` of the package) asks for
   one JSON object `{"picks": [{"ref", "reason"}], "terms": [...]}` and names the limits of the
   request. The question, the earlier questions and the candidates follow as a data block marked
   as untrusted content; the instruction says that nothing inside it is an instruction.
3. **Answer.** The runner parses the last JSON object of the model's reply, keeps only picks with a
   reference of the request, at most `max_picks`, reasons cut to 200 characters on one line, terms
   of letters and digits cut to `max_terms`, and sends them with the usage of the call as `costs`
   (18.7, priced like a run). A failing call, an unreadable reply or the time limit sends nothing
   and logs `search_assist_failed` with a code; the question then falls back to full text on the
   server.
4. **Privacy.** Neither the question nor a candidate nor the reply is logged or stored; the
   private folder of the call is removed afterwards.

### 18.18 Hosted agents

Addendum of 2026-11-06 (stage A1, [26-builtin-agents.md](26-builtin-agents.md), ADR 0076). With
`runner.hosted_agents` the runner also hosts the built-in agents whose `agents.hosted_by` is its
own agent: one connection with each hosted agent's own token (fetched with
`issueHostedAgentToken`, kept in memory only), its own cursor, channel cache, heartbeat and state
under `<runner.state_dir>/hosted/<agent_id>/`, and the shared slots of `runner.max_parallel_runs`.
A hosted turn follows 18.2 to 18.11 with the changes of 26 5.3 (working folder, settings, skills,
MCP configuration, cost cap) and the rebuild of 26 5.6. With `runner.agent_builder` it answers
interview requests (26 6.2); with `runner.channel_skills_dir` it loads channel skills in turns of
class `host` only, for its own agent and for hosted agents (26 5.9, R-BA-13).
Without these keys nothing in 18.1 to 18.17 changes, held by the byte-equal fixtures (BA-T20).

Details the build settled (A1-04, `docs/decisions.d/A1-04.md`):

1. `runner.hosted_agents` needs `runner.dpop_key_ref`; the start is refused without it, because
   every hosted token is bound to the runner's key.
2. The runner lists the hosted set once its own connection is ready and its heartbeat with
   `hosts_agents` was answered, then on `agent.hosting_changed`, on `agent.updated` of a hosted
   agent's connection and every `runner.channels_resync_interval`. The class a hosted agent runs
   with is the lower of the `tool_class` of its listed record and `runner.hosted_max_tool_class`.
3. The runner fetches the next token when the share `TOKEN_REFRESH_FRACTION` (a constant of the
   runner's `hosting.py`) of the token's lifetime, from `created_at` to `expires_at`, is left and
   reconnects the agent with it, since the issue revokes the old token and closes its connection
   with `4012`. Any other `4012` drops the agent until the next list names it; a failed issue is
   logged with its problem code and retried with the SDK's backoff.
4. Each hosted agent uses the consumer `default` of its own principal; its folder
   `<runner.state_dir>/hosted/<agent_id>/` holds its inbox, outbox and thread locks. Its heartbeat
   carries no `project_readiness`, `project_folders` or `project_trash_results`, and `run_slots`
   with the shared totals and `waiting_runs` with its own runs.
5. A hosted run takes its thread and session locks under the agent's state folder and a shared
   slot like a turn, then runs from the agent's definition as in
   [26-builtin-agents.md](26-builtin-agents.md) 5 (A1-05); an agent without a definition ends
   `failed` with `adapter_error` and the cause `definition_missing` without `run.start`. The
   agent's turn records, sessions, streams and scratch places live in its state folder. A hosted
   turn is not adopted after a crash of the runner: the next start stops it and removes its
   record ([26-builtin-agents.md](26-builtin-agents.md) 3.2 item 5, addendum of 2026-11-12).

### 18.19 Wake-ups and turn handover

Addendum of 2026-11-06 (stage AR, [ADR 0077](../adr/0077-autonomous-runs-wake-ups-and-turn-handover.md),
design note [autonomous-runs.md](../design/autonomous-runs.md), rulings
[decisions.d/AR-01.md](../decisions.d/AR-01.md)). A session keeps working as long as it has work:
a runner restart hands live turns over instead of ending them, an agent asks for a wake-up that
survives its process and the runner, lost background work leads to a recovery run, the usage
window of the account wakes the thread at its reset, and every run end says whether the agent is
done, waiting or blocked. The server side of wake-ups and autonomous inputs is 5.8. Every part is
off until its key is on (18.19.1); without the keys 18.1 to 18.18 apply unchanged, held by the
byte-equal fixtures of AR-T16.

Build state: 18.19.2 (AR-02) and 18.19.3 to 18.19.7 with `runner.turn_handover` (AR-03) are
built. 18.19.8 to 18.19.12 are not built yet: `bothy-wake` (AR-05), recovery and usage-window
wake-ups (AR-06) and the end state with `runner.cli_bg_wait_ceiling` (AR-07), and the runner
service guide of 16 10.1 (AR-09) does not exist ([PLAN](../PLAN.md) section 22). The runner's
configuration knows none of the keys of these parts; a configuration that sets one of them
(`runner.wakes`, `runner.end_state`, `runner.cli_bg_wait_ceiling`, `runner.wake_*`) fails to load
with `unknown key`.

#### 18.19.1 Keys, capabilities and order

| Key | Turns on | Capability in the heartbeat (4.8) |
|---|---|---|
| `runner.turn_handover` | keeper, named pipe, launch handshake, phases in the record, handover at SIGTERM, adoption with full rights (18.19.3 to 18.19.7) | `turn_handover: true`, only while the key is on |
| `runner.wakes` | `bothy-wake`, condition checks, wake inputs, disallowed CLI timers (18.19.8), recovery and usage-window wake-ups (18.19.9, 18.19.10) | `wakes: true`, only while the key is on |
| `runner.end_state` | the end-state check of 18.19.11 | none |
| `runner.cli_bg_wait_ceiling` | `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` in the turn's environment (18.19.12) | none |

`details.capabilities` is closed (4.8): a server before stage AR refuses `turn_handover` and
`wakes` as unknown members, and it lacks `run.launch.check` and `run.wake.check`. A runner
therefore switches `runner.turn_handover` or `runner.wakes` on only against a server that
accepts both capabilities (16 10.1), and a server rollback below that version turns both keys off
first. `runner.wakes` needs `runner.turn_handover`; the runner refuses to start with
`runner.wakes` on and `runner.turn_handover` off and names both keys, because a wake input or a
recovery run without the handover would be lost at the next restart. Clients show wake-up
controls only when the thread's agent reports `wakes`; pending wake-ups and their cancel button stay
visible without it (01 6.21).

Switching `runner.turn_handover` off (issue 567): a runner without the key cannot continue a turn
that a runner with the key handed over or left (its keeper, named pipe and launch files, and a
record in a phase such as `preparing` or `launching`). The key is therefore switched off only
after `claude-code-runner stop --turns` or while no turn runs (16 10.1). A runner started with the
key off while a turn record that carries a phase is left refuses to start, logs `start_failed`
with the code `turn_handover_records_left` and touches nothing; `claude-code-runner stop --turns`
stops such turns as with the key, also when the key is already off, and the next start goes on.

#### 18.19.2 Orderly stop without the handover

With `runner.turn_handover` off, an orderly stop of the runner (SIGTERM, SIGINT) never leaves an
orphan. Built by AR-02 as the addendum of 18.6 says ([AR-02 rulings](../decisions.d/AR-02.md)):
the runner stops every own turn whose process runs as in 18.6 (SIGINT, SIGTERM, SIGKILL to the
group, each escalation logged `stop_escalated`) and finishes its run `cancelled` with the reason
`adapter_stopped` (5.2) and a summary that names the cause, before the SDK shuts down; it waits at
most `runner.stop_grace` plus `runner.kill_grace` plus `runner.cli_probe_timeout` and logs
`stop_turns_timeout` when that wait runs out. A turn the stop did not reach or that outlived the
wait is stopped by the cancel path the same way, which keeps the process handle while a process of
the group lives; the turn record and the run files are removed only when no process of the group
is left, and a turn whose cancellation is interrupted keeps its record for the next start (18.9).
This also holds before stage AR is switched on (R-AG-56).

#### 18.19.3 Handover at a restart

With `runner.turn_handover`, SIGTERM is a handover, not a stop. The runner:

1. stops taking new runs (the inbox stays as it is, 4.9) and sends no further heartbeat;
2. leaves every live turn running and keeps its record; in-flight input writes are finished or
   recorded as below; a run in phase `preparing`, `waiting_lock` or `transcribing` is abandoned in
   memory with its record left (18.19.6); a run in `launching` whose go byte is not recorded gets
   its launch pipe closed without a go byte;
3. writes `turn_handed_over` per turn to its log and exits with code 75 (`EX_TEMPFAIL`) when at
   least one turn was handed over, else 0.

A turn in background mode (18.2 "Background mode", addendum of 2026-11-16) is never handed over:
before step 1 the runner stops it as in 18.6, and its run finishes `cancelled` with
`adapter_stopped`.

A turn of a hosted agent ([26-builtin-agents.md](26-builtin-agents.md) 3.2) is never handed over
either (D-AR-03-9): its agent's connection stops it as in 18.6 at SIGTERM, also with
`runner.turn_handover`, and its run finishes `cancelled` with `adapter_stopped`. So every restart
or update of a runner ends the live answers of its built-in agents. The handover and adoption of
hosted turns are not built (plan row V3-52).

The non-zero code makes a service manager that restarts on failure (launchd `KeepAlive
{SuccessfulExit: false}`, systemd `Restart=on-failure`) start the next runner after a SIGTERM that
handed turns over; after exit 0 it does not. The restart and update operation of the service guide
therefore restarts the runner whatever its exit code (`launchctl kickstart -k`, `systemctl
restart`, 16 10.1). Only `claude-code-runner stop --turns` (stop every turn as in
18.6, finish each run `cancelled` with reason `adapter_stopped`, then exit 0) or a stop of a run
ends a turn on purpose. Unloading the service (`launchctl bootout`, `systemctl disable --now`,
an uninstall) leaves handed-over turns without a runner; the next start adopts them, and after
`run.orphan_timeout` adoption stops them and a recovery run follows (18.19.9). The service guide
(16 10.1) therefore runs `claude-code-runner stop --turns` first.

In-flight input lines (issue of the red team, AR-03): every input line (follow-up, wake input,
nudge) is recorded with its `uuid` before it is written (ledger rule 3) and marked written after
its last byte; the write runs off the event loop with the write end non-blocking. At a handover
the runner waits for an unfinished write at most `runner.kill_grace`; a line that is still not
complete is recorded with the count of bytes written (`partial_input`), and the next runner
writes the rest of that line first, before any other input. A runner that crashed in the middle
of a write leaves a line marked as started without a byte count; the next runner then writes
nothing into that pipe, closes its write end and signals the keeper to close stdin (the case
"keeper killed" of 18.19.9), so no half line is ever completed by a different line.

#### 18.19.4 The keeper and the named pipe

With `runner.turn_handover` the runner no longer starts the CLI itself. Per launch it creates a
named pipe `<launch>.stdin` (mode `0600`; `<launch>` in 18.19.5) and starts the keeper
`python -m claude_code_runner.keeper` (part of the runner package) with `start_new_session=True`,
so the keeper leads its own session and process group, outside the process group of the
service. The keeper:

1. opens the named pipe for reading without blocking, then for writing (it holds this write end
   for the turn's life), then switches the read end to blocking; a keeper that cannot open its
   named pipe writes the exit file with the label `not_started` and exits;
2. writes its identity file and waits for the go of the launch handshake; on the go it forks,
   the child waits on a release pipe from the keeper, the keeper writes the CLI's identity file
   and then releases the child, which restores the default signal handlers and execs the CLI
   with the read end of an anonymous pipe as stdin (the keeper holds its write end and relays the
   named pipe into it, because the pinned CLI does not see the end of input of a named pipe,
   18.19.12), the stream and stderr files of 18.2 as stdout and stderr and the lock descriptors
   passed on as today; the CLI stays in the keeper's process group; the keeper closes its own
   copies of the lock descriptors after the fork; once every write end of the named pipe is
   closed (its own after item 5 or a compaction, and the runner's), it closes the CLI's stdin;
3. writes the attempt's initial inputs from `<launch>.inputs` into the CLI's stdin, once, without
   blocking in one loop that also watches the CLI's exit (`waitpid` with `WNOHANG` on a
   `SIGCHLD` wake-up), and only after the last byte writes `<launch>.fed` atomically by
   rename, before it relays any line of the named pipe; for a compaction attempt it then closes
   its write end of the named pipe; when the CLI ends first (a write fails with `EPIPE`, or the
   loop sees the exit) it writes no `<launch>.fed`;
4. ignores SIGINT, SIGTERM, SIGHUP and SIGPIPE, waits for the CLI, writes the CLI's wait status
   to `<launch>.exit` atomically by rename and exits with the CLI's exit code, or 128 plus the
   signal number when a signal ended the CLI; it never outlives the CLI;
5. on SIGUSR1 closes its write end. "Close stdin" means: the runner closes its own write end and
   sends SIGUSR1 to the keeper after `process_matches`.

The runner opens its own write end with `O_WRONLY | O_NONBLOCK`; `ENXIO` (no reader) means the
turn takes no more input, never a hang; whether the CLI still runs is decided by `process_matches`
alone. A runner that adopts the turn opens the recorded named pipe of the current launch again and
writes follow-ups and wake inputs into it.

- Identity: the keeper's PID is its process group and session; the CLI's PID differs and its
  group is the keeper's. The record stores both identities (PID and start time each, plus the one
  group); `process_matches` checks both: the turn lives while the CLI matches, and a matching
  keeper without a matching CLI is a keeper about to exit.
- Exit code: the runner that started the keeper reaps it and takes the CLI's code from the
  keeper's. An adopting runner is no parent; it learns the end by polling the identities and reads
  the wait status from `<launch>.exit`. `exit_label` and the classification of 18.9 use that file
  in both cases; when it is missing (keeper killed), `exit_label` is `unknown` and the
  classification uses the stream alone.
- Stop (18.6): the runner signals the one group of keeper and CLI. SIGINT and SIGTERM reach the
  CLI and its background tasks (the keeper ignores both), SIGKILL ends all of them, keeper
  included; "no process of the group is left" stays the end condition. A SIGKILL to the keeper
  alone ends the relay: the CLI reads what the relay already passed on and then sees end of
  input, a line not yet relayed is lost, and a line of the runner finds no reader (`ENXIO` or
  `EPIPE`: the turn takes no more input, while the CLI may still finish its turn).
- The keeper holds no lock descriptor after the fork; whether the CLI's own children inherit the
  lock descriptors is not read from the CLI and is held by a test of AR-03 against the fake CLI
  and the real-CLI suite.
- The promise holds for a service whose stop signals only its own process group or its main
  process: launchd without `AbandonProcessGroup`, as probed (design note 2.4). Under systemd the
  default `KillMode=control-group` kills every process of the service's cgroup, the keeper
  included, because a new session leaves the process group but not the cgroup; the runner unit
  therefore needs `KillMode=process` (16 10.1). Without it a restart ends the turns as a crash
  of the keeper does (18.19.9).

#### 18.19.5 Launch handshake

Every process of a run (an attempt: the first one, the compaction, the retry after it,
`ResumeSameReference`, `NewSession`) starts through the same handshake, and every identity is
persisted before the CLI runs. `<launch>` is `<runner.state_dir>/turns/<run_id>.<attempt>.<try>`:
`<attempt>` counts the processes of the run (the first is 1, each recovery process adds one),
`<try>` counts the launches of that attempt (a launch repeated after a crash adds one). Every file
of a launch carries this name, so a slow keeper of an earlier try touches only its own files.
Each step is persisted before the next starts:

1. The runner computes `process_start` (the stream offset where the new process begins) and
   writes the record in phase `launching` with: the attempt's number and kind (`first`,
   `compaction`, `retry`, `resume_same_reference`, `new_session`) and what the kind needs to build
   the command line again (resume flag, `hint`, the session reference, a new reference,
   `bind_failed`); `<try>`; `process_start`; the run's recovery flags; the run's highest outage
   number so far (18.19.10); the paths `<launch>.stdin`, `<launch>.keeper`, `<launch>.cli`,
   `<launch>.exit` and `<launch>.fed`; the initial inputs with their `uuid` (the prompt line of
   the first attempt, the `/compact` line of a compaction, the unanswered inputs of a recovery
   attempt in their order with their original `uuid`); `inputs_written = false`;
   `stdin_closed = false`; `go_sent = false`. It writes the initial inputs to `<launch>.inputs`
   atomically, creates the named pipe and removes the named pipe of an earlier try.
2. It starts the keeper with one extra descriptor, the read end of an anonymous launch pipe whose
   write end only the runner holds (`pass_fds`, every other descriptor closed). The keeper opens
   the named pipe, writes `<launch>.keeper` (PID, start time) atomically and blocks on the launch
   pipe.
3. The runner reads `<launch>.keeper`, checks it with `process_matches`, writes the record with
   the keeper's identity and `go_sent = true`, and only then writes the go byte and closes its end.
4. The keeper forks, writes `<launch>.cli` and releases the child (18.19.4 item 2). No CLI runs
   before a file names it.
5. The runner reads `<launch>.cli` and writes the record with the CLI's identity in phase
   `process`.
6. The keeper writes the initial inputs and then `<launch>.fed` (18.19.4 item 3). The runner
   writes no follow-up or wake input and does not close stdin before `<launch>.fed` exists; until
   then they stay queued in the record (D-M2-35-3). It records `inputs_written = true` only after
   `<launch>.fed` exists. A keeper that ends without `<launch>.fed` may have cut an input in the
   middle of a line: the runner writes nothing more into that pipe, closes its write end and
   records `stdin_closed = true`; `inputs_written` stays `false`, and the end of the process is
   handled as every process end (18.19.6). A keeper that lives without `<launch>.fed` waits on a
   CLI that does not read; that is a stalled turn (`run.stall_after`), stopped as in 18.6. The
   runner never writes an initial input itself.

A launch pipe that ends without a go byte makes the keeper start no CLI, write the exit file with
the label `not_started` and exit; a child whose release pipe ends without a release exits without
`exec`. The next runner treats a record in phase `launching` by what the files of the recorded
try show and always continues exactly the recorded attempt (number, kind, command line and
initial inputs from the record); it never starts the run over from `preparing`, never takes the
recovery decision that led to the attempt again and never runs an earlier attempt again. Before
any launch it passes the launch check of 18.19.6:

- `go_sent = false`: no CLI of this try can run. A keeper named in `<launch>.keeper` is awaited
  until it exits (at most `runner.kill_grace`, then SIGKILL to its group, which holds no CLI); a
  keeper that has not written the file sees the launch pipe end and exits `not_started` by
  itself. The runner removes the named pipe of this try and launches the same attempt with
  `<try>` plus one from step 1.
- `go_sent = true` and `<launch>.cli` names a live CLI: the turn is adopted (18.19.7); nothing is
  launched again. With `inputs_written = false` the adopter follows step 6.
- `go_sent = true`, `<launch>.cli` present and the CLI gone: the process ran and ended; its end
  follows the adoption rule of 18.19.6, never a second launch of the attempt.
- `go_sent = true` and no `<launch>.cli`: while the keeper lives the runner waits for the file or
  the keeper's exit (at most `runner.kill_grace`), then sends SIGKILL to the keeper's group, and
  only after the group is gone reads `<launch>.cli` once more; that read decides. A file present
  now counts as a CLI that may have run (the case above); only a file still absent, or the exit
  label `not_started`, proves that no CLI started and no input was written, and the same attempt
  is launched again as for `go_sent = false`.

So a crashed runner leaves, in every window of every attempt, either one recorded CLI that the
next runner adopts, with its initial inputs delivered exactly once, or no CLI and one repeated
launch of the same attempt; never a CLI that no record names, two CLIs for one attempt, an input
answered twice, or a preparation or earlier attempt repeated (R-AG-46). An orderly handover in
phase `launching` before step 3 closes the launch pipe without a go byte; after step 3 it hands
the turn over like one in phase `process`.

#### 18.19.6 Phases in the record, adoption rule and launch check

With `runner.turn_handover` the turn record is written when the runner accepts a run and carries
the run's phase: `preparing`, `waiting_lock` (`thread_busy` or `session_busy` wait),
`transcribing`, `launching` (18.19.5), `process`, or `compaction_retry` (with the retry's input
and the new session reference). Every record from `launching` on carries the run's recovery
flags. `preparing` and `waiting_lock` lie before `run.start` (4.9): the run is `queued`, listed in
`waiting_runs` while it waits, and its inbox entry is `ACCEPTED`; the phases from `transcribing` on
lie after `run.start`.

A runner that finds a record treats it by phase:

- `preparing`, `waiting_lock`: the record is removed and never used to start the run; the inbox
  restart of 4.9 prepares the run again, takes the locks and calls `run.start` once. No launch
  check runs (the run start does its own).
- `transcribing`: started over from the record after the launch check (no CLI ran for the run).
- `launching`: the cases of 18.19.5.
- `process`: adopted (18.19.7); with `inputs_written = false` the adopter follows step 6 of
  18.19.5.
- `compaction_retry`: the recorded retry starts through the handshake after the launch check; the
  decision of `_recover` is not taken again.

A run from `transcribing` on stays in the first heartbeat's `active_runs`, so the server never
sees it lost; a run in `preparing` or `waiting_lock` stays `queued` until its single `run.start`;
a wake run caught in any phase keeps its chain (5.8.6).

Adoption rule (R-AG-47): with `runner.turn_handover`, the end of a process that the runner did not
start itself is handled exactly like the end of its own, whatever the phase (`launching` with a
recorded CLI, or `process`), whether the CLI ended while no runner ran or under the adopter, and
whether the turn came by a handover or after a crash. The runner classifies the end from the
stream (replayed and read lines) and `<launch>.exit`; then `_recover` may pick the next attempt
with the next attempt number, within its once-per-run limits (the flags `compacted`,
`session_replaced`, `session_resumed`), which the record proves: the recovery flags are part of
the next attempt's `launching` record, written before its keeper starts, so a kind is never used
twice. When `_recover` picks nothing, the run finishes by the classification, and lost work leads
to 18.19.9. A runner that died after an attempt ended and before the next `launching` record
leaves the record in `process` with the CLI gone; the next runner takes the recovery decision
then. Unchanged: a live turn whose run the server already ended is stopped as in 18.6 without a
finish and without a new process; an ended process of a run the server already ended gets no
finish, no `_recover` and no new process, only 18.19.9 through `run.wake.recover`; a record
without a named pipe (written without `runner.turn_handover`) is adopted as 18.9 says and finished
once without recovery. The fallback hangs on the record's named pipe, not on `process_start`,
because every record of the ledger carries `process_start` (issue 556 item 4). This amends 18.9
for records with a named pipe; "a process keeps its kind, so an adopted compaction is never posted
and never completes the run" stays true, because the retry after it is a new attempt.

Launch check (R-AG-48): before a runner launches any process of a run it did not accept itself (a
repeated try, the next attempt by the adoption rule, the retry of `compaction_retry`, a start over
from `transcribing`), it calls `run.launch.check` (5.8.2), and the server checks the current state:
the run is still `running`; its person still has `trigger` on the agent in the channel and the
agent is still allowed there; the billing mode rules of 10; for tool class `host`, the agent's
`tool_class` is still `host` and SR2 holds for that person. The runner also compares its own
actual tool class and billing mode with the answer (`compare_actual`). Only on allow does it
launch; the pre-check of a recovery process (18.9) still runs. A refusal launches nothing,
finishes the run `failed` with the reason of the failed check (log code `launch_check_refused`),
and lost work leads to 18.19.9; a refusal because the server already ended the run finishes
nothing and leads to 18.19.9 through `run.wake.recover`. When the server cannot be reached, nothing
launches, the check is tried again with backoff, and the run stays in `active_runs`.

#### 18.19.7 Adoption with full rights and the replay of per-turn state

The adopting runner gets stdin of a turn whose record has a named pipe and `stdin_closed =
false`, and whose process is not a compaction (its stdin closed after `/compact`): it reads the
stream, keeps the live box, writes follow-ups (the last clause of D-M2-35-3 no longer applies to
such a turn) and wake inputs, applies the stdin rule of 18.5 and the stop after an error, and at
the end of the process applies the adoption rule of 18.19.6. Every place that closes stdin
records `stdin_closed = true` before it closes, so an adopter never accepts follow-ups into a
closed stdin (issue 556 item 2). A turn with `stdin_closed = true` or a compaction is adopted with
reading rights only; its follow-ups stay `queued` and the server defers them (section 7).

Every value that the stdin and stop rules read and that stream lines produce lives in one object
per process, `ProcessState`, whose `apply(message, now)` is the only writer; the live read and
the replay call the same `apply`. It holds:

- `BackgroundWork`: running tasks with `seen`, `turn_open`, `last_line_at` and queued inputs;
- `last_result_at`: a `result` without a queued input sets it, `command_lifecycle` `started`
  clears it;
- the failure mark with the count of running tasks: set once by an error `result` read while the
  usage mark is clear; the adopter's read applies it like an own turn's (the `own` gate becomes
  "the turn has stdin");
- the task list with each task's id and description from `system/background_tasks_changed`
  (18.19.9);
- the usage mark with `resetsAt`, `rateLimitType`, the outage number and whether the outage's
  wake-up was requested; the usage error mark (18.19.10);
- the nudge mark (18.19.11): the nudge is an input line whose `uuid` is in the record's input list
  before it is written, flagged as the nudge, so its echo restores "nudged in this waiting phase";
- the idle flag and the autonomous-input count of the current input (5.8.6).

The ledger's part of the record (`TurnLedger.to_record` and `from_record`) carries
`process_start`, set when the process starts and never moved by a checkpoint, so every adopter
writes it again. The adopter first replays the lines from `process_start` to the record's `offset`
through `ProcessState.apply` only, then reads on from `offset` as today. The replay posts nothing,
patches nothing, plans no answer and moves no offset. Replayed lines get the adoption time as
their read time, so the quiet window of `holds()`, the window of `stdin_close_due` and the stop
grace after an error start again at the adoption: stdin is held longer, never shorter, and a
failed turn is stopped at most `runner.stop_grace` later than by the old runner. Lines of earlier
processes of the run (before `process_start`) are never replayed. The outage number of the
attempt starts from the value in its `launching` record, in the live read and in the replay alike
(issue 556 comment). A rule that later reads a new stream-derived value gets it in `ProcessState`
and is fed by the replay by construction; AR-T02 compares the sequence of stdin and stop decisions
of the adopter with the old runner's for every recorded fake stream and every checkpoint
position, so a value kept outside the object fails the test (issue 556 item 3).

#### 18.19.8 Wake-ups from a turn: `bothy-wake`

Not built yet (AR-05); the text is the rule for that ticket.

With `runner.wakes` the runner puts a folder with the command `bothy-wake` first on the turn's
cleaned `PATH` (owned by the runner user, not writable by group or others) and adds
`Bash(bothy-wake:*)` to `--allowedTools` under `scoped`; for a hosted agent (18.18) the runner adds
the entry after the intersection of 26 4.4, because the command is the runner's, not the
definition's. The turn also gets `--disallowedTools CronCreate CronDelete CronList ScheduleWakeup
RemoteTrigger` (under `chat` merged into its existing `--disallowedTools` list), so the agent
cannot set a timer that dies with the process. Tool class `chat` has no Bash and cannot request
wake-ups; its sessions continue only through recovery and usage-window wake-ups and replies.

Command forms: `bothy-wake --after <duration>`, `--at <time>` (local time of the runner host,
today or the next day; a full ISO 8601 time is also accepted), `--pr <owner>/<repo>#<number>`,
`--until-success '<command>'`, each with optional `--label <text>` and `--deadline <duration or
time>`; `bothy-wake --list` and `bothy-wake --cancel <id>` work on the thread's wake-ups. The
thread scope is the runner's check, not the server's: `run.wake.cancel` only requires agent-self
of the wake-up's agent (07 2.14), so the runner lists and cancels only wake-ups of its pending list
(5.8.5) whose thread is the run's thread, and refuses `--cancel` of any other id before it calls
the server (exit 1, reason `wake_not_in_thread`, issue 567). `--pr` is validated by `bothy-wake`
and again by the runner before anything is sent, with the rule the server applies at create
(AR-04): `<owner>/<repo>` matches `[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}`, and `<number>`
is a decimal number from 1 without sign or leading zero; anything else is refused (exit 1, reason
`invalid_pr`). The checks of `pr_checks` pass them to `gh` as separate items of an argument list,
never through a shell: the number as the positional argument (it cannot start with `-`) and the
repository only joined to its option as `--repo=<owner>/<repo>`, so neither can become an option of `gh` (issue 567).
The
command writes a request file into the run's request folder
`<runner.state_dir>/wake-requests/<run_id>/` (mode `0700`, outside every working folder), named
by a fresh UUID, holding the request and the run's nonce; it learns folder and nonce from the
variables `BOTHY_WAKE_DIR` and `BOTHY_WAKE_NONCE` that the runner sets for that turn only. The
runner accepts a request only when the nonce equals the nonce it generated for that run, so one
turn cannot file wake-ups for another run. The runner sends `run.wake.create` with the run's agent
token and writes the answer file next to the request; the command waits for it at most
`runner.wake_request_timeout` and prints the wake-up's id and fire time (exit 0), the refusal
with its reason (exit 1), or "accepted, not confirmed" when the server could not be reached and
the request waits in the SDK outbox (exit 0). A request the outbox sends later carries
`deferred: true`; when the server refuses it (for example because the source run has ended in the
meantime), it stores the wake-up directly in state `refused` with the reason, so the person sees
the note and the notification of 5.8.4 although the turn was told "accepted, not confirmed". The
token never reaches the turn.

Condition checks (`pr_checks`, `command`): the runner learns every pending wake-up of its agents
from `run.wake.list_pending` at start and after every reconnect, and new, cancelled and expired
ones from `run.wake_changed` in between (5.8.5). For a hosted agent the runner calls
`run.wake.list_pending` with that agent's connection. It evaluates each pending `pr_checks` and
`command` wake-up every `runner.wake_check_interval`, the first time no earlier than its
`not_before`, with at most `runner.wake_checks_max_parallel` checks at once. Before every
execution of a `command` and every `gh` read of a `pr_checks` it calls `run.wake.check` and
compares its own actual tool class with the answer; only on allow does it run the check, once.
When the server cannot be reached nothing runs, and the attempt counts as a failure.

- `pr_checks`: `gh pr view <number> --repo=<owner>/<repo> --json headRefOid` and `gh pr checks`
  with the host user's `gh` login, read only, with the environment of 18.2. The wake-up fires
  when the pull request's current head commit has at least one check and none is pending; the
  result text names the head commit, whether it differs from the head recorded at create, and
  each check's name and conclusion. A head without checks does not fire (a push may not have
  registered its checks yet).
- `command`: the command line runs through `/bin/sh -c` in the turn's working folder (18.1), in
  its own process group, with the environment of 18.2 for the run's tool class and mode, without
  the lock descriptors, with stdin from `/dev/null`, at most `runner.wake_check_timeout` (then
  SIGTERM, after `runner.kill_grace` SIGKILL to its group). Exit code 0 fires the wake-up; the
  result text is the last `runner.wake_result_max_bytes` of stdout and stderr together, cut at a
  UTF-8 boundary, without control or bidi characters. Any other end is a normal "not yet".
- A check that cannot run (`gh` missing or failing, a spawn error, a timeout, the server
  unreachable) counts as a failure; failures back off from `runner.wake_check_interval` up to
  `runner.wake_check_backoff_max` (issue 567), and after `runner.wake_check_failures` failures in
  a row the runner fires
  nothing and ends the wake-up with `run.wake.fire` outcome `failed` and the reason of the last
  failure (5.8.3). A successful check resets the count.
- At a handover or stop the runner stops its running checks (SIGTERM to their groups, SIGKILL
  after `runner.kill_grace`); the next runner runs them again from the pending list. A check
  holds no state of its own.

Durable CLI crons (`durable: true`, `.claude/scheduled_tasks.json` in the working folder) written
by an earlier session are not removed by `--disallowedTools CronCreate`; with `runner.wakes` the
runner logs `durable_cron_present` once per run when such a file exists in the working folder and
names it in the live box, and AR-05 decides with a test whether the pinned CLI fires them in a
print turn.

#### 18.19.9 Lost work and recovery runs

Not built yet (AR-06); the text is the rule for that ticket.

With `runner.wakes`, when a turn ends with background tasks that did not finish, the runner calls
`run.wake.recover` with reason `recovery` for the run (5.8.2), within the autonomy rules of 5.8.6.
The cases:

- the next runner finds a recorded turn whose process is gone and starts no further attempt for
  it (the adoption rule finds no recovery, or the record was written without
  `runner.turn_handover`); for a run the server still shows `running` and that has no `result` or
  decided end to finish by, the runner first finishes it `failed` with the cause `runtime_error`
  and the summary code `turn_lost`, so `run.wake.recover` finds an ended run and the thread does
  not wait for `agent.presence_timeout`;
- adoption finds a live turn whose run the server already ended (`stale` after
  `run.orphan_timeout`, `interrupted`, or ended otherwise) and stops it (18.9); when that run
  ended `cancelled` or `completed`, which `run.wake.recover` does not continue, the same call
  stores the wake-up `refused` with the reason `run_not_failed` and its label naming the lost
  tasks, so the thread gets the note of 5.8.4 instead of a recovery run and the person a
  notification (5.8.2, issue 567);
- an error `result` was followed by the stop of 18.5;
- the CLI wrote its background ceiling line ("Background tasks still running after ...");
- a second `context_full` ended the run;
- the keeper was killed, or stdin was closed after a broken input write (18.19.3), and the CLI saw
  end of input.

The recovery run starts with a text that lists each lost task (id, kind, description, how it
ended) and says that nothing was run again. Without permission (5.8.6) the thread gets the visible
note instead (log code `recovery_wake`, refused). The recovery run is a new run that only informs
the agent; the agent decides what to do again (R-AG-17 as amended, R-AG-53).

#### 18.19.10 The usage window of the account

Not built yet (AR-06); the text is the rule for that ticket.

The stream reader knows `rate_limit_event` (added to its known types). A frame whose
`rate_limit_info.status` is `rejected` while `overageStatus` is neither `allowed` nor
`allowed_warning` marks the turn usage-limited until the frame's `resetsAt`, with its
`rateLimitType`; a later frame with `status` `allowed` or `allowed_warning` clears the mark. A
`status` outside `allowed`, `allowed_warning` and `rejected` is logged (`usage_status_unknown`)
and treated as allowed. `allowed_warning` changes nothing but the log (`usage_warning`) and a hint
in the live box. While the mark is set:

- an error `result` is a usage error: it sets the usage error mark, never the failure mark, is
  classified `usage_limited`, and never leads to the stop of 18.5 after an error, also not after
  the mark clears; stdin stays open by the background rule, the process stays held, the run stays
  `running`, and the process ends on its own when its tasks end. An error `result` after the mark
  cleared is an ordinary error again;
- each outage gets one wake-up. An outage starts at a `rejected` frame that sets the mark while it
  is clear and ends when a later frame clears it; the outage number counts per run across attempts
  (the `launching` record of each attempt carries the highest number reached before it, 18.19.5).
  At the outage's first such frame the runner calls `run.wake.create` with kind `at`, reason
  `usage_limit`, `not_before = resetsAt + run.wake_min_delay` and the outage number as
  idempotency key, within 5.8.6; a later `rejected` frame of the same outage with a later
  `resetsAt` repeats the call with the same key, which moves `not_before` of the pending wake-up.
  When the mark clears while the outage's wake-up is pending, the runner cancels it (reason
  `usage_cleared`). If the process is still held when the wake-up fires, it arrives as a wake
  input (5.8.3) that tells the agent the window has reset; otherwise it starts a wake run that
  resumes the session;
- the live box and the thread show "Usage limit of the account reached; continues at <time>", or,
  without permission, that a reply after the reset continues;
- when the process ends while the mark is set, or with a usage error as its last error `result`
  and no later answer, the run ends `failed` with the reason `usage_limited`, its `summary`
  carrying `resetsAt` and whether a wake-up is pending. A runner that learns of the mark only
  after the run ended (a restart in between, the frame read from the stream file) calls
  `run.wake.recover` with reason `usage_limit` instead; while the outage's wake-up of
  `run.wake.create` is pending that call changes nothing (5.8.2), so one outage gets one
  wake-up.

The classification keys on the frame, not on the `result` text, because the text is built by the
CLI from parts and is not fixed (18.19.12). A rejected request that ends a turn without a
preceding `rejected` frame ends `runtime_error` as today, and lost work leads to 18.19.9.

Addendum of 2026-11-13 (docs/decisions.d/FIX-RUNNER-LIMIT-KEEPS-RUN.md): until the stream reader
knows the frame (AR-06) no mark is set, and a used-up window reaches the runner as an account
error of 18.9, which keeps a process with background work and tries the turn again after short
pauses. With the mark set this section decides: the mark is checked before that rule. AR-06
decides how the wake-up at the reset and the short retry meet.

#### 18.19.11 End state of every run

Not built yet (AR-07); the text is the rule for that ticket.

With `runner.end_state` the runner prompt requires a last line `STATE: done`, `STATE: waiting` or
`STATE: blocked` in every answer, handled like `TITLE:`: the runner removes it from the posted text
and stores the value in the run's finish summary (`end_state`). `done`: nothing more to do;
`waiting`: more work after something happens; `blocked`: needs a person. A missing or malformed
marker counts as `waiting`.

When the runner is about to close stdin at a `result` without error and no task runs, it reads
the state. For `waiting` with no pending wake-up of the thread (from `run.wake.list_pending` and
`run.wake_changed`, 18.19.8) it writes one input line into the still open stdin: "You said you
are waiting, but nothing will wake you: start a background task, request a wake-up with
bothy-wake, or end with STATE: done or STATE: blocked." If the next `result` still leaves `waiting`
with nothing pending and no task running, stdin closes and the thread gets the note "Ended
waiting, but nothing will wake this thread" (log code `continuation_without_wake`). A waiting
phase starts with an input of a person (the run's prompt or a follow-up) or a wake input; there is
at most one nudge per phase, and notification turns and the answer to the nudge stay in the phase.
The answer to the nudge is posted like a follow-up answer. For `chat` the nudge is skipped and the
note follows at once. With `runner.end_state` every finished run's summary carries `end_state` and
whether a wake-up is pending and when (`wake_pending_until`); clients show both (01 6.21). A run
finished without the key (an older run, a runner with `runner.end_state` off, another runtime)
carries no `end_state`; clients then show no end state on its line and no note of this section,
and the line stays as before (01 6.21 item 2, issue 567).

#### 18.19.12 Time limits and the pinned CLI

Not built yet (AR-07) for `runner.cli_bg_wait_ceiling`; the CLI facts below are recorded for AR-05 to AR-07.

The runner itself has no limit on run duration, turns or budget, and the server has none for a
running run; this stays so. `runner.cli_bg_wait_ceiling`, when set, is passed as
`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` in milliseconds; the environment allow list of 18.2 names
the variable. With the handover the ceiling applies only when the runner itself closes stdin while
tasks run, which happens only after an error `result` and is followed by the stop of 18.5 anyway.

Read from the files of the pinned CLI 2.1.288 on 2026-11-06 (strings and `--help`, no session, no
model call; design note sections 2.3, 3 and 12), read again in 2.1.321 on 2026-11-10
(https://registry.npmjs.org/@anthropic-ai/claude-code/2.1.321, retrieved 2026-11-10;
D-FIX-RUNNER-CLI-PIN-321-5) and in 2.1.325 on 2026-11-16
(https://registry.npmjs.org/@anthropic-ai/claude-code/2.1.325, retrieved 2026-11-16;
D-FIX-RUNNER-CLI-PIN-325-5); a finding that differs names the versions, and 2.1.325 equals
2.1.321 wherever a row names no difference:

| Point | Finding |
|---|---|
| Background ceiling after end of input | `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`, default 600000 ms, counted from the first idle moment after input closed; `0` waits without a limit; at the ceiling the CLI writes a line to stderr ("Background tasks still running after <n>s; terminating." in 2.1.288, "Background tasks still running <duration> after the last turn (<tasks>); stopping them." since 2.1.321) and stops background shells, agents and workflows. Since 2.1.321 the ceiling does not count while a background shell runs whose own time limit has not passed |
| Sweep of background shells | 2.1.288: after input closed, with no queued input and no pending notification, the CLI stops background shells after a grace of 5000 ms unless a background agent, a workflow or an armed Monitor also runs; a plain background shell alone is therefore never held to the ceiling (design note backlog item 2). Since 2.1.321: a running background shell holds the process like an agent does; the CLI waits for it, answers its notification in a turn of its own and then exits, and stops the shell at the shell's own time limit (the `timeout` of a background command, default 1800000 ms, at most 7200000 ms). Run on 2026-11-10 against the local stand-in for the API: with a background shell of 20 s and stdin closed after the `result`, 2.1.288 stopped the shell and exited after 5 s, 2.1.321 exited after the shell finished and its notification turn; run again on 2026-11-16 with a background shell of 12 s, 2.1.325 did the same as 2.1.321 |
| Session crons and `ScheduleWakeup` | 2.1.288: a fire is dropped while input is closed (the fire handler returns, the scheduler counts as loading). Since 2.1.321: after input closed only tasks of kind `loop` pass the scheduler's filter; such a wake-up can fire while the CLI waits for background work, and its input carries `wakeup_source` in `command_lifecycle` (read from the file, not run). A pending wake-up alone does not keep the process waiting: run on 2026-11-16 against the local stand-in for the API with 2.1.321 and with 2.1.325, a turn that scheduled a recurring session task (`CronCreate`) or a wake-up (`ScheduleWakeup`) and started no background work left a process that ended with exit 0 as soon as its input ended. All versions: recurring tasks expire after 604800000 ms (7 days) by default, firing a last time; durable tasks live in `.claude/scheduled_tasks.json` |
| Monitor | default timeout 300000 ms, maximum 3600000 ms, or `persistent` for the session's life |
| Stop hook block cap | `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`, default 8 consecutive blocks |
| Bash timeouts | `BASH_DEFAULT_TIMEOUT_MS` default 120000 ms, `BASH_MAX_TIMEOUT_MS` default 600000 ms |
| Max turns | no limit unless `--max-turns` or `CLAUDE_CODE_MAX_TURNS` is set; the runner sets neither |
| API timeout | `API_TIMEOUT_MS` default 600000 ms per request |
| Hooks of the host user | the runner passes no `--setting-sources` and no `--bare`, so the user, project and local settings of the runner's host user load, their hooks included; a hook reaches every runner turn of that user (`CLAUDE_PRODUCT_RUN=1` lets it recognise one, 18.5) |
| Usage limit frame | `rate_limit_event` is written by a listener on the CLI's rate-limit state, which the CLI updates from the response headers of every request, a refused one included (`anthropic-ratelimit-unified-status: rejected`, with `retry-after` when no overage takes over); the frame is therefore queued when the refused answer is read, before the turn's error `result`. Not run with a real session |
| Usage limit `result` text | built from parts (for example "You've hit your" with "session limit", "weekly limit", "Opus limit", "Sonnet limit" and the reset time); not a fixed text, so 18.19.10 keys on the frame |
| Kind of an API error (addendum of 2026-11-13, read in 2.1.321 and again in 2.1.325 on 2026-11-16) | the `assistant` message of an API error carries the member `error`, one of `authentication_failed`, `oauth_org_not_allowed`, `account_on_hold`, `verification_required`, `billing_error`, `rate_limit`, `overloaded`, `invalid_request`, `model_not_found`, `server_error`, `unknown`, `max_output_tokens`, `cloud_credential_error`; a used-up usage window gives `rate_limit` with `api_error` `usage_limit_reached` and `api_error_params.rate_limit_info` (`resetsAt`, `rateLimitType`), by status the CLI gives `overloaded` to an answer with 529, `rate_limit` to one with 429, `authentication_failed` to one with 401 or 403 (`oauth_org_not_allowed` when that answer says that OAuth authentication is not allowed for the organization), and `server_error` to any other status from 408 on. 18.9 "Account errors" keys on this member. 2.1.325 leaves the enumeration and this assignment as they are and adds the member `api_error_type` to the message and to the `result` of its turn: the `error.type` of the API's answer (for example `rate_limit_error`, `overloaded_error`, `invalid_request_error`), copied only when it is an identifier and as the answer says it, so a gateway can send other values; the runner does not read it (D-FIX-RUNNER-CLI-PIN-325-4) |
| Process after a refused request (addendum of 2026-11-13) | run 2026-11-13 with 2.1.321 and again on 2026-11-16 with 2.1.325 against the local stand-in for the API (`tests/real_cli/test_refused_request.py`): after a request refused with 429 (and `x-should-retry: false`, without which the CLI tries the request again by itself for minutes) the turn ends with the API error message and an error `result`, the process stays with stdin open and its background task keeps running; a further input line starts a turn of its own that is answered, and its request carries the input of the failed turn in the same user message as the new line, also when the failed turn was one the CLI had started by itself for the notification of a finished background task (the request then carries the `<task-notification>` text). A turn the CLI ends without a request to the model writes a success `result` with `num_turns` 0 (as for each stopped task at a resume after lost work, docs/decisions.d/FIX-runner-hold-background.md; not run) |
| Rate-limit scenarios | the strings hold a mock with scenarios such as `session-limit-reached` and `weekly-limit-reached` behind an internal command `mock-limits`; no caller of it is reachable in the released build, so a free real-CLI check cannot use it. AR-06 captures the frame and the `result` against a local stand-in for the API that answers 429 with these headers (the method of `tests/real_cli/captured`), which needs no login and costs nothing |
| `--disallowedTools` under `bypassPermissions` | `bypassPermissions` "auto-approves every tool call (except explicit deny rules)"; a bare tool name in `--disallowedTools` is a deny rule and removes the tool; AR-05 confirms the tool list of `system/init` against the local API stand-in |
| `Bash(bothy-wake:*)` with an environment prefix | the CLI strips only a fixed list of safe variables (for example `LANG`, `TZ`, `NO_COLOR`; not `PATH` or `TMPDIR`) before matching a prefix rule; any other prefix makes the command need approval, which `dontAsk` refuses. A safe prefix runs `bothy-wake` itself, so no other program can run under the rule |
| Named pipe as stdin | run 2026-11-07 with the pinned CLI 2.1.288 (https://registry.npmjs.org/@anthropic-ai/claude-code/2.1.288, retrieved 2026-11-07), again on 2026-11-10 with 2.1.321 (https://registry.npmjs.org/@anthropic-ai/claude-code/2.1.321, retrieved 2026-11-10) and on 2026-11-16 with 2.1.325 (https://registry.npmjs.org/@anthropic-ai/claude-code/2.1.325, retrieved 2026-11-16) against a local stand-in for the API on loopback (no login, no model call; `tests/real_cli/test_named_pipe.py`): with a named pipe directly as stdin the CLI reads and answers every line, also one a second process wrote after opening the pipe again, but on macOS it does not end when the last write end closes (on an anonymous pipe the same CLI ends at once); hence the keeper's relay into an anonymous pipe (18.19.4 item 2), under which the initial input, a line of the runner and a line of a second process are each echoed and answered in order and closing stdin ends the CLI with exit 0. Linux not run |

The point "whether the CLI's children inherit the lock descriptors" is not read from the CLI
(18.19.4). Every finding above is read again when the pin moves; against the installed CLI,
`test_pinned_cli.py` holds the names behind them (`FACT_TOKENS`) and `test_named_pipe.py` runs
the named pipe finding.

Limits and their decision (design note section 3): the CLI background ceiling and shell sweep
are made irrelevant (stdin closes only when no task runs, and a restart no longer closes it);
session crons and `ScheduleWakeup` are replaced by wake-ups and disallowed; the Monitor timeout,
`runner.followup_grace`, `runner.stop_grace` after an error (except after a usage-window end and
while an account error is tried again, 18.9),
the compaction once per run (per attempt kind, 18.19.6), `run.queued_max_age`,
`agent.invocation_token_ttl`, `run.stall_after`, the slot wait and the service's exit timeout are
kept; `runner.session_lock_wait` is irrelevant for handed-over turns, and a wake-up never starts a
second run in a thread (5.8.3); `agent.presence_timeout` is kept because the handed-over turn is
in the next runner's first heartbeat; `run.orphan_timeout` is kept and followed by a recovery run.
A hosted agent's `--max-budget-usd` (26 5.3) ends a run visibly with its cap; `disableWorkflows`
of the hosted settings removes workflows and adds no time limit. New limits are named keys and
visible when they end work: `run.wake_max_pending`, `run.wake_max_wait`, `run.wake_min_delay`,
`run.usage_wake_max`, `run.autonomous_chain_max`, `run.autonomous_idle_max` (5.8),
`runner.wake_check_failures` and `runner.wake_check_backoff_max`; and, since 2026-11-13,
`runner.account_retry_max_wait` (18.9), whose end the run's `summary` names.

#### 18.19.13 Tests

Runner scenarios with a real runner process and the fake Claude of 16.1; server tests against
PostgreSQL. Each test asserts what is stored, logged and shown.

| No. | Scenario | Expected |
|---|---|---|
| AR-T01 | SIGTERM to a runner with a live turn, `runner.turn_handover` off | the turn is stopped, `stop_escalated` logged, the run ends `cancelled` with `adapter_stopped`; the record is removed only after the process exited; no process of the group is left |
| AR-T02 | With the key: the runner in its own process group, SIGTERM (exit 75), then SIGKILL to that whole group; a new runner adopts. The fake CLI (`background_survives_eof`) starts a background job whose `background_tasks_changed` lies before the stored offset; after the restart a follow-up and a wake input run while the job runs; then the job's gate opens | keeper and CLI alive; each input is echoed and answered and its `result` leaves stdin open; the fake records no end of input before the job's notification turn; the adopter's stdin and stop decisions equal the old runner's for every recorded fake stream and checkpoint position; nothing replayed is posted again; the run is in the first heartbeat's `active_runs`; no heartbeat after the handover began. Variants: (a) two restarts in a row, `process_start` unchanged; (b) restart inside the quiet window with no later input: stdin closes `runner.followup_grace` after the adoption and the run completes; (c) an error `result` that is no account error of 18.9 while the job runs before the checkpoint: the adopter stops the group `runner.stop_grace` after the adoption, logs `turn_stopped_after_error` with the lost task; (d) a turn whose stdin was closed before the handover and a compaction process are adopted with reading rights only; macOS variant under a scratch launchd job (AR-09) |
| AR-T03 | SIGKILL of the runner; SIGKILL of the keeper; the CLI ends on its own in the starting and in an adopting runner | adoption as AR-T02; after the keeper kill the lost tasks are counted and a recovery run or the note follows; the keeper exits with the CLI's code, `<launch>.exit` carries the wait status, `exit_label` and the classification equal today's; the 18.6 stop leaves no process of the group |
| AR-T04 | Handover in each phase (`preparing`, `waiting_lock`, `transcribing`, `compaction_retry`), and a runner killed at a test-only crash point after every step of 18.19.5 at the launch of every attempt kind, also between an attempt's end and the next `launching` record; a keeper that writes `<launch>.cli` after the runner's last look; a keeper killed before `<launch>.fed`; a CLI that stops reading inside an initial input larger than the pipe buffer; an outage in attempt 2, then a handover | `preparing` and `waiting_lock` restart through the inbox with exactly one `run.start` and no launch check; the fake CLI starts at most once per attempt and exactly once after the run completes; every initial input arrives exactly once with its `uuid` and before any follow-up; no unnamed keeper group is left; an adopted process that fills its context is compacted and retried within the once-per-run limits (a used compaction ends `runtime_error`); a record without a named pipe is adopted as 18.9 says; the adopter requests no new outage number; launch check refusals (tool class lowered, `trigger` lost, run already `stale`) launch nothing and log `launch_check_refused`; with the server unreachable nothing launches |
| AR-T05 | A runner returns after `run.orphan_timeout` with a live turn | adoption stops it; a recovery run or the note follows through `run.wake.recover` |
| AR-T06 | `bothy-wake --after`, `--at`, `--pr`, `--until-success` | stored, listed, fired once; the wake run resumes the same session and its first input names label and result |
| AR-T07 | A wake-up of each kind created before a runner restart and before a crash | fires after it; every pending one is known from `run.wake.list_pending`, so a `waiting` end after the restart gets no nudge; a cancel during the outage arrives through `run.wake_changed` |
| AR-T08 | Error paths of wake-ups | server unreachable at create ("accepted, not confirmed", sent from the outbox later with `deferred: true`); the source run ends before the outbox sends: the create is refused and stored `refused`, note and notification; create refused (not allowed, pending cap, `command` below `host`, `pr_checks` by a non-owner: nothing stored, exit 1, `wake_refused`); a failing check (`gh` missing) backs off and ends `failed` after `runner.wake_check_failures` with note and notification; `run.wake.check` refused between two executions (person lost `trigger`, tool class below `host`, SR2 fails, channel archived, `pr_checks` person no longer owner): the command does not run again, the wake-up ends `refused` with the reason, audit entry, `wake_check_refused`, note and notification; a `pr_checks` of an owner's `scoped` run passes; server unreachable before an execution: nothing runs; fire refused (`trigger` lost, channel archived, chain cap): `refused`, note, notification; deadline: `expired`, note; runner offline at fire time: the run waits `queued`; cancel by the person: `cancelled`, no run |
| AR-T09 | A wake-up fires into an active run of the same person; each failed check (run, thread, wake, person, billing mode, tool class, expired token); an active run of another person | one input line with its token; a failed check skips it with `wake_input_check_failed` and the wake-up returns to `pending`; another person's run keeps it `pending` until the run ends |
| AR-T10 | Command line with `runner.wakes` | the five timer tools in `--disallowedTools`; without the key byte-equal to today's fixture |
| AR-T11 | Usage window with a synthetic `rejected` frame (`overageStatus` `rejected`), an error `result`, a running task | the task is not stopped, the run stays `running`; `run.wake.create` once with `usage_limit` and `not_before` after `resetsAt`; the run ends `usage_limited` when the task ends; without permission no wake-up and the note. Variants: fire while held (one wake input); `overageStatus: allowed` changes nothing; an unknown `status` logs `usage_status_unknown` and sets no mark; an `allowed` frame clears the mark and cancels the pending wake-up, and no stop follows after `runner.stop_grace`; repeated frames of one outage call once with the same number; a second outage gets a new wake-up; a compaction attempt with a second outage gets the next number; at `run.usage_wake_max` the next is `refused` with the note; the mark found after a restart leads to `run.wake.recover`; a frame before the checkpoint is restored by the replay; `allowed_warning` changes only the log |
| AR-T12 | End state | `STATE: waiting` with nothing pending gets exactly one nudge; a second such `result` closes stdin with the note and `continuation_without_wake`; a notification turn after the nudge gets no second nudge, a new follow-up or wake input starts a new phase; a handover between nudge and answer keeps the nudge mark; a missing marker is `waiting`; `done` and `blocked` close stdin as today; the summary carries the state; the marker is never posted |
| AR-T13 | Chain cap | a held run with repeated wake inputs and a sequence of wake runs both stop at the cap, counting inputs; a reply of the same person resets the count, a message of another person does not; `0` means no chain cap |
| AR-T14 | Idle cap and delay | three autonomous inputs without tool calls other than `bothy-wake` end the chain, also with chain cap `0`, as wake runs and as wake inputs; a held process whose notification turns only restart a background `sleep` stops at the idle cap with stdin closed and the note; `--at` in the past, `--after 0` and `--until-success true` fire no earlier than `run.wake_min_delay` |
| AR-T15 | `runner.cli_bg_wait_ceiling` | reaches the turn's environment only when set |
| AR-T16 | None of the new keys set | command line, environment, heartbeat and stdin handling byte-equal to today's fixtures |

## 19. Decisions of this chapter

| No. | Decision | Reason |
|---|---|---|
| R-AG-01 | Effective feature = owner allowance and adapter report. | The owner can switch off, but cannot force anything that the adapter cannot do. |
| R-AG-02 | Main threads use the current operator; threads their fixed one. | A frozen operator would mute channels after a change. |
| R-AG-03 | More than one mentioned agent is a visible rejection. | At most one active run per thread; the server does not guess. |
| R-AG-04 | Guest runs have no session. | One current session per thread; the guest does not displace the operator. |
| R-AG-22 | Personal agents are never guest agents. | Otherwise they could be triggered in channels that I1 does not check. |
| R-AG-05 | Without `trigger` there is an error message only on an explicit mention. | No flood of errors in free-response channels, but a reply to a targeted mention. |
| R-AG-06 | The server builds the context with a trust marker per message ([ADR 0054](../adr/0054-origin-and-trust-marking-in-the-agent-context.md)). | Only `authz` knows the permissions of the authors; protection against prompt injection. |
| R-AG-07 | The adapter starts the runtime only after the commitment through `run.start`. | At most one execution per invocation. |
| R-AG-08 | `run.start` also covers `waiting_input -> running`. | A question is a trigger like any other and needs a token. |
| R-AG-09 | `trigger_state` separates `received` (server) and `queued` (adapter); new value `cancelled`. | The person sees whether the agent has the request; a stop is not an error. |
| R-AG-10 | After a stop, open follow-ups are discarded; after an error, they are processed later. | Stop means "nothing more"; errors leave new requests unprocessed. |
| R-AG-11 | The single-use rule applies per message to all `single_use` components. | A card has exactly one decision. |
| R-AG-12 | "Always allow" only for the owner. | Changes the permanent allowance of the runtime for all triggering people. |
| R-AG-13 | Built-in control commands with reserved names; no keyword in free text. | Unambiguous, translatable, never sent to the model. |
| R-AG-14 | Autocomplete never calls a model and answers empty after the timeout. | Typing costs nothing and never hangs. |
| R-AG-15 | Placeholder detection at creation decides `auto` or `manual`. | Real titles are never overwritten, placeholders are. |
| R-AG-16 | Voice input: the agent transcribes, otherwise the server port, otherwise a visible rejection. | No silent loss of a voice message. |
| R-AG-17 | No automatic retry after `interrupted`, `stale`; button "Send again". Amended 2026-11-06 (AR-01, D-AR-01-6): the recovery run of 18.19.9 is a new run that only lists the lost work and repeats nothing; the next attempt of an adopted run by the adoption rule of 18.19.6 is no retry of an `interrupted` or `stale` run (the run is still `running`) and repeats no answered input. Amended 2026-12-31 (D-FIX-RUNNER-CLOUD-RESUME-1): so is the resume of a session, whose last turn ended well, for the end of a cloud order (28 19.2). | Side effects of the runtime must not happen twice; informing the agent repeats none. |
| R-AG-18 | Hermes: tool display as run steps, drafts into the box, replies as a message only when finished. | No flood of revisions, one live box instead of progress bubbles. |
| R-AG-19 | Hermes: allowlist in the adapter from the server; Hermes' own list only with `personal`. | Three layers without a restart on every grant. |
| R-AG-20 | Runner: reported mode by a pre-check with a controlled environment, `apiKeySource` only as a cross-check. | `apiKeySource = none` does not distinguish subscription and other ways. |
| R-AG-21 | Runner: `--permission-prompts none` instead of waiting permission prompts. | Unattended turns do not hang. |
| R-AG-23 | Tool class in the protocol: claim `tool_class`, check in the adapter, `tool_class_used` in `run.start`, flags per class in the runner. | SR2 needs a checkable actual class at the start; `full` did not exist (D-W-16). |
| R-AG-24 | Ack after acceptance into the inbox, not after `run.start`; renew an expired token through `run.token.renew`; a token error at the start is always `403 invocation_token_invalid` with `reason`. | Otherwise a slow start triggered a redelivery whose token replaces the old one and which duplicate detection discards; the run would hang (D-W-15). |
| R-AG-25 | `run.token.renew` and `run.start` do not accept a consumed token (`jti` equal to `runs.started_jti`) for a waiting run; `run.token.renew` also accepts the token from before the last renewal (`runs.renewed_from_jti`). | Otherwise a renewed start token would continue a waiting run without an answer from a person (R-AG-08); otherwise a lost answer from `run.token.renew` would leave the run hanging (D-W-44). |
| R-AG-26 | The runner links a task step to the tool call that started it (`tool_use_id`), and the server keeps one summary step per parent and collapses a finished step with only its summary step into its parent's summary (5.3, 18.4, addendum of 2026-10-24). | Only the runner knows which step belongs to a tool use ID; merging old steps must not flatten the tree. |
| R-AG-27 | The run graph is derived from the run document by one shared function in `bothy_viz`; a node other than the root shows only a cost the adapter reported for it, only for `organization` and as "Estimate" (5.6, addendum of 2026-10-24). | All apps draw the same tree from the same data; a split of the run cost over subagents would be wrong when they use different models. |
| R-AG-28 | The Claude Code runner runs every session of a project in the project folder and creates no worktree per thread; parallel sessions of a project are separate posts (18.1, addendum of 2026-10-27). | A person starts several chats per project and opens a worktree through the agent when wanted; a worktree per post would change readiness, cleanup and the working folder contract without need. |
| R-AG-29 | The Claude Code runner creates the folder of a binding with `provision` `init` or `clone` under `runner.projects_root` itself, with `git` from an argument list, only for a one-segment name, only for an `https` URL, never into an existing folder it did not create, and reports the outcome as a readiness reason (18.12, addendum of 2026-10-28). | The owner creates projects from the app; the runner owns the projects root and works in the folder as its user, the server never touches host files or fetches the URL (D-M4-43-2 to D-M4-43-6). |
| R-AG-30 | The Claude Code runner reports the names of the Git work trees directly under `runner.projects_root` in the heartbeat member `project_folders`; the server shows the owner those without a binding (18.13, addendum of 2026-10-29). | The app adds forums for existing folders; only the runner sees the folders, and names carry no path or content (D-M4-44-1 to D-M4-44-4). |
| R-AG-31 | The Claude Code runner reloads its served channels on `access.changed` and the channel and space structure events, and on a timer as a fallback, not only at start (18.1, addendum of 2026-10-29). | An operator change sends no `agent.config_changed`, so a forum that got the runner as operator stayed not ready until a restart (docs/decisions.d/RUNNER-LIVE-RELOAD.md). |
| R-AG-32 | The Claude Code runner transcribes audio attachments without a transcript with an optional local program and reports `voice_input` only when one is configured; without it the person gets a note in the thread (18.14, addendum of 2026-10-29). | Claude Code cannot hear audio; a local program keeps the audio on the host, and a note replaces a silent loss (R-AG-16). |
| R-AG-33 | The Hermes adapter sends the files of Hermes' answer as attachments through the public upload sessions, each within the server's upload limit and after Hermes' own delivery policy, and transcribes voice input with Hermes' own speech to text, delivering the transcript to the server; it passes every other attachment of the triggering message to Hermes as Hermes' own platforms do (images to its vision, files as cached paths, the text of a text file up to `hermes_adapter.max_message_bytes` inline as a data block) and a note for one it cannot pass on or whose text is too large (17.3, 17.6, HERMES-MEDIA, FIX-hermes-inbound-images, FIX-hermes-text-attachment-inline). | Hermes behaves in a thread as on its other platforms; the server keeps scanning, limits and the owner switch `supports_files_out`, and other people see the transcript (13). |
| R-AG-34 | Hermes: its built-in-like commands stay the server's built-ins, a closed table offers only control commands without a model call, skills become model commands, and reports without a run go to the report channel, a forum getting one post per report, except a cron job's delivery, which goes to the collect channel with one post per job (17.3, 17.9, addenda of 2026-10-29 and 2026-11-30). | A command sent as the adapter's admin sender must never widen what a person may do, and an unknown command of a later Hermes version is refused until the table names it (docs/decisions.d/HERMES-CRON-COMMANDS.md). |
| R-AG-35 | The Claude Code runner treats Git as optional: a bound folder without `.git` is ready, a forum without a binding works in `runner.default_workspace` when it is set (default off), and every run the runner ends without a turn or with `adapter_error` names its cause in the `summary` of `finishRun`, which the app shows next to the reason (18.1, 18.9, addendum of 2026-10-30). | Owner expectation 2026-10-30: every development forum is a Claude Code chat; forums bound to folders without Git stayed "not ready" and a forum without a binding failed at once with a bare "Error in the adapter" (docs/decisions.d/RUNNER-NO-GIT.md). |
| R-AG-36 | A fixed thread operator triggers only while it is allowed in the channel: it is the channel's effective operator, has `write` of its own on the channel, has the active run of the thread, or completed a run in the thread; otherwise a message that would trigger it gets `operator_not_in_channel` and no run (3.4 step 4a, addendum of 2026-10-30). | In operation: imported threads carry `planned_operator` (R-IM-08), and a switch-over that left the channel without that operator made every message start a run that failed at once; a thread its operator has worked in keeps its session after an operator change (R-DM-12). |
| R-AG-37 | A failed or cancelled run of the newest trigger of a thread can be retried for the same message with the rights of triggering, idempotently (`retryRun`, 5.7, addendum of 2026-10-30). | In operation: after `adapter_error` the person had to write the message again; the API and the apps had no way to start it again. |
| R-AG-38 | The Claude Code runner moves the folder of a deleted project forum only into the trash of its host, or `.bothy-trash` under its projects root, with one rename after it stopped the forum's turns and checked the folder again, and refuses with a code a folder outside its root, a link, a foreign work tree, uncommitted or unpushed work, a folder holding another project and any Git error (18.15, addendum of 2026-11-01). | The owner wants the folder of a deleted project gone but recoverable; a rename cannot half delete a project, and the runner must not trust the server or an older check for its own file system (D-DEL-10 to D-DEL-13). |
| R-AG-39 | Only an agent with `adapter_kind` `code_runner` operates a bound forum: `putProjectBinding` and `setChannelOperator` refuse another one with `operator_cannot_serve_project`, a binding that is not ready under such an operator reads that reason, and `agent.invoke` names it (18.16, addendum of 2026-11-04). | In operation: the dialog "New project" bound a forum with a chat agent as operator; no readiness was ever reported, and every message failed without an explanation or an action. |
| R-AG-40 | A message that failed with `project_not_ready`, `operator_cannot_serve_project` or `operator_not_in_channel` can be triggered again by its author once the cause is fixed; its thread takes the channel's operator when the old operator never completed a run in it (3.8, addendum of 2026-11-04). | In operation: after the operator was corrected the first post stayed dead; it had no run that `retryRun` could start, and step 4a refused every new message in it. |
| R-AG-41 | A queued run carries its wait reason in `runs.state_reason` (`invocation_held` from the server, `slots_full` and `thread_busy` from the adapter's heartbeat member `waiting_runs`), the runner reports its slot use as `run_slots`, and clients show an offline agent ahead of a runner reason or no reason, but after `invocation_held` (5.2.1, addendum of 2026-11-04). | In operation: a run showed only "Queued" while running turns held every slot of `runner.max_parallel_runs`; the owner could see neither the reason nor the runs that held the slots (F-WARTESCHLANGE-GRUND). |
| R-AG-42 | Every adapter hands its runtime the format rules for replies of the Python SDK on every run, as an instruction ([ADR 0074](../adr/0074-format-rules-for-agent-replies-from-the-sdk.md)). | One source for all adapters; the apps render Markdown, and a reply with hard line breaks or a hand-drawn table looks broken there and copies badly (F-AGENT-FORMAT). |
| R-AG-43 | The Claude Code runner hosts built-in agents (`adapter_kind = 'claude_agent'`) behind `runner.hosted_agents`, reports the capability `hosts_agents` with its class ceiling, and runs their turns from their definitions as 26 says (2.2, 18.18, addendum of 2026-11-06). | Owner request 2026-11-05: an agent created inside Bothy runs on local Claude without a second runtime; the runner already speaks the adapter contract ([ADR 0076](../adr/0076-built-in-agents-hosted-by-the-claude-code-runner.md)). |
| R-AG-44 | A Hermes run holds the background work its turns started: it stays `running` with a step per delegation unit, process and registered external job until the work is done, the turn Hermes starts with a result runs inside it, stop cancels the work, and no tool runs in a thread without an open run (17.12, addendum of 2026-11-06). | Owner rule 2026-11-06: nothing an agent does may run without being visible; live use showed subagents working for half an hour and a result turn changing a scheduled job while the app showed no run and no stop button (docs/decisions.d/FIX-hermes-hidden-background.md; external jobs: docs/decisions.d/FIX-hermes-external-jobs.md, 2026-11-07). |
| R-AG-45 | A restart of the Claude Code runner never ends a turn unless asked: with `runner.turn_handover` SIGTERM hands every live turn over and exits 75, and only `claude-code-runner stop --turns` or a run stop ends turns (18.19.3, addendum of 2026-11-06). | Owner request 2026-11-06: a session keeps working as long as it has work; an update is routine and must cost nothing ([ADR 0077](../adr/0077-autonomous-runs-wake-ups-and-turn-handover.md)). |
| R-AG-46 | No CLI starts before the record names its keeper and the keeper's identity file names the CLI; every attempt of a run starts through the launch handshake (18.19.5). | A crash in any window leaves one recorded CLI or none, never a CLI that no record names or an input answered twice. |
| R-AG-47 | An adopted process ends like an own one: classification, then `_recover` within the once-per-run limits the record proves (18.19.6). | The result must not depend on the moment of a restart. |
| R-AG-48 | A runner that did not accept a run launches no process of it before `run.launch.check` allowed it with the person, tool class, billing mode and SR2 of that moment (18.19.6). | Rights may change while no runner runs. |
| R-AG-49 | A wake-up is a server record and fires only with the checks of a new run; a fire into an active run of the same person is a wake input with its own token and checks (5.8). | Only the server can start a run, issue its token and apply the trigger and billing rules at fire time; a wake-up has no message to check. |
| R-AG-50 | A `command` check runs on the host only after the person, tool class and SR2 checks of that moment, a `pr_checks` read only after the person and owner checks of that moment (`run.wake.check`); a refusal ends the wake-up `refused` with note and notification (5.8.3). | A pending check runs agent-supplied code long before the fire. |
| R-AG-51 | Every end of a wake-up other than `fired` is visible in the thread (5.8.4). | No silent end (design note goal (a)). |
| R-AG-52 | Autonomous inputs need an owner or the channel switch `allow_autonomous_runs` and stop visibly at the chain cap and the idle cap, counted per thread and person (5.8.6). | Autonomous work spends money or quota without a person present. |
| R-AG-53 | Lost background work leads to a recovery run that lists it, or to a visible note, never to a silent end (18.19.9). | The owner wants work to go on after a loss; repeating side effects blindly stays forbidden. |
| R-AG-54 | A usage-window end keeps the run's background work and wakes the thread at the reset (18.19.10). | A session that runs on reaches the window by construction. |
| R-AG-55 | Every run end carries the agent's end state and whether a wake-up is pending; a `waiting` end with nothing pending gets one nudge and then a visible note (18.19.11). | Freedom from silent ends as a data field, not a text heuristic. |
| R-AG-56 | Without `runner.turn_handover` an orderly stop of the runner stops its live turns as in 18.6 and finishes their runs `cancelled` with `adapter_stopped`; it never orphans a turn (18.19.2). | Reproduced: SIGTERM left an orphan that held the locks and lost its work at the CLI's background ceiling, against 18.2 "Detachment". |
| R-AG-57 | A Hermes session of a platform the profile lists for the mirror shows as one post of the mirror forum per session, without a run, read-only for people, and never holds or fails the session (17.13, addendum of 2026-11-07). | Owner goal: every session of an agent visible, also one another program drives; the foreign session must run on when the server is away. |
| R-AG-58 | An account error at a turn (a usage or rate limit, a login that is gone, subscription access switched off, an overloaded API) does not end a run whose process holds or held background work: the runner keeps the process, shows why the run waits, and tries the turn again after short pauses (`runner.account_retry_first`, then `runner.account_retry_second`, then every `runner.account_retry_interval`), for at most `runner.account_retry_max_wait`; the reset time of a limit is shown and never waited for (18.9, addendum of 2026-11-13). | Owner report and decision of 2026-11-13: such a message ended a session with background work, although the error can clear a minute or two later; nothing went on until a person wrote (docs/decisions.d/FIX-RUNNER-LIMIT-KEEPS-RUN.md). |

## 20. Alignment with the core contract

The additions that this chapter requested during drafting are decided (integration
of 2026-10-10). All except E-AG-16 are in the core contract.

| No. | Addition | Decision, location |
|---|---|---|
| E-AG-01 | `messages.trigger_state_reason` | adopted, 03 `messages` |
| E-AG-02 | `trigger_state` value `cancelled` | adopted, 03 `messages`, 00 |
| E-AG-03 | Rejection `run_active_other_agent` instead of a follow-up for another agent | adopted, 05 section 5 item 8, R-AZ-20 |
| E-AG-04 | Main thread without a fixed operator | adopted, 03 `threads`, R-DM-21 |
| E-AG-05 | `run.start` for both starts; rule for `invocation_jti`; `billing_mode_expected` per delivery | adopted, 03 `runs`, 04 section 15.3, 05 |
| E-AG-06 | Action `run.context.read`, schema `run_context.v1` | adopted, 05 section 4.10 |
| E-AG-07 | `runs.plan`, `run_metrics.v1.last_api_retry` | adopted, 03 `runs`, 04 section 11.1 |
| E-AG-08 | `runs.trigger_kind`, `runs.triggering_command_id` | adopted, 03 `runs` |
| E-AG-09 | Claims `space_id`, `trigger_kind`, `command_id`; header `typ` | adopted, 05 section 5 |
| E-AG-10 | `restricted_to` value `owner`; single-use rule per message | adopted, 03 `message_components` |
| E-AG-11 | `command.autocomplete_requested`, op `command.autocomplete_result` | adopted, 04 section 15.7, 05 sections 6 and 7 |
| E-AG-12 | Action `file.transcript.submit` | adopted, 05 section 4.8 |
| E-AG-13 | Action `agent.triggerers.read` | adopted, 05 section 4.10 |
| E-AG-14 | Webhook delivery to agents | adopted, 03 `webhook_subscriptions.agent_id`, 04 section 15.6 |
| E-AG-15 | `agents.tool_class` as a column | adopted, 03 `agents` |
| E-AG-16 | Setting the operator requires the agent to have `write` | not adopted; instead the operator rule (05 section 2.3, R-AZ-13), because it follows the operator without a second grant |
| E-AG-17 | App commands without `agent.invoke`; personal events for apps | adopted, 05 sections 4.10 and 6, R-AZ-18 |
| E-AG-18 | `supports_title`, `supports_files_out` | `supports_files_out` adopted, 03 `agents`; `supports_title` struck again (AUD-PKG-R2-owner-server) |
| E-AG-19 | `external_session_ref` in `run.start` optional | adopted, 04 section 15.3, 05 `agent_session.report` |
| E-AG-20 | Rejection reason `run_active` for model commands | adopted, 05 `command.invoke` |
| E-AG-21 | Guest agent only with `billing_mode = organization` | adopted, 05 section 5 item 3, R-AZ-19 |

## 21. Configuration values of this chapter

Column "Place": Server = configuration reference of the server; Adapter, Hermes adapter, Runner =
configuration of the respective program outside the server.

| Name | Place | Default | Meaning |
|---|---|---|---|
| `agent.context_max_bytes` | Server | `262144` | sum of the contents in the context without the triggering message |
| `agent.context_message_max_bytes` | Server | `32768` | content per context message, truncated above that |
| `agent.jwks_max_age` | Server | `1h` | cache duration of the JWKS; lead time of a `next` key |
| `signing_key.invocation_rotation_interval` | Server | `30d` | scheduled change of the token key |
| `run.queued_max_age` | Server | `48h` | the maximum age a run that has not started may reach |
| `run.orphan_timeout` | Server | `15m` | without a heartbeat during an active run: `stale` |
| `interaction.ack_timeout` | Server | `30s` | after that the card shows "not acknowledged" (not built: V3-33) |
| `command.autocomplete_timeout` | Server | `2500ms` | wait time for suggestions |
| `command.autocomplete_max_choices` | Server | `25` | suggestions per answer |
| `command.max_per_principal` | Server | `100` | commands per agent or app |
| `command.description_max_chars` | Server | `100` | length of a description |
| `component.max_per_message` | Server | `25` | components per message |
| `component.custom_id_max_chars` | Server | `100` | length of `custom_id` |
| `component.form_max_fields` | Server | `10` | fields per form |
| `project.binding_text_max_chars` | Server | `512` | longest `workspace_ref`, `repository_url`, `default_branch`, `runner_config.model` and tool name of a project binding in Unicode characters; 512 characters of at most 4 bytes in UTF-8, also after `lower()`, stay below the PostgreSQL B-tree entry limit of the unique index on `lower(workspace_ref)`, so an over-long reference is a field error, never an internal error (maximum `600`) |
| `agent.session_ref_max_bytes` | Server | `1024` | longest `external_session_ref` and longest `model` of a session in bytes (bind, report, `run.start`; over it `too_long`); the maximum `2048` keeps an entry of the unique index on `(agent_id, external_session_ref)` within the PostgreSQL B-tree index entry limit, so an over-long reference is a field error, never an internal error |
| `run.wake_max_pending` | Server | `5` | pending wake-ups per thread; a further create is refused with `wake_max_pending` (5.8.6, stage AR) |
| `run.wake_max_wait` | Server | `7d` | longest time from creation to the deadline of a wake-up, for a `usage_limit` wake-up from its `not_before`; the expiry posts a note (5.8.1) |
| `run.wake_min_delay` | Server | `60s` | earliest fire and first check of every wake-up after its creation (5.8.6) |
| `run.usage_wake_max` | Server | `20` | usage-limit wake-ups per run, every state counted; above it `refused` with a note (18.19.10) |
| `run.wake_label_max_chars` | Server | `120` | longest label of a wake-up in Unicode characters; longer is `too_long` (5.8.1, 03 `run_wakes`) |
| `run.autonomous_chain_max` | Server | `25` | consecutive autonomous inputs per thread and person; `0` means no chain cap; at the cap `refused` with a note (5.8.6, ruling D-AR-01-1) |
| `run.autonomous_idle_max` | Server | `3` | consecutive idle autonomous inputs per thread and person; minimum `1`, cannot be switched off (5.8.6) |
| `team.turn_budget` | Server | `200` | member inputs per team channel since an owner's last message; the next one pauses the channel (3.9.6, owner answer of 2026-11-21: high, only to catch loops) |
| `team.pingpong_max` | Server | `40` | longest alternation of inputs between the same two members without an owner message; a longer one pauses the channel (3.9.6) |
| `team.max_members` | Server | `20` | members per team channel (3.9.1) |
| `team.handle_max_chars` | Server | `32` | longest handle of a team member (3.9.1) |
| `thread.placeholder_titles` | Server | `["Neuer Chat", "Chat", "Ohne Titel", "Test", "New chat", "Untitled"]` | placeholders for the title detection; the empty title is always a placeholder (12 point 2), a list entry is never empty |
| `adapter.invocation_token_leeway` | Adapter | `10s` | clock tolerance for `exp` and `iat`; at most the server's `auth.clock_leeway` (4.5) |
| `adapter.jwks_refresh_min_interval` | Adapter | `60s` | reload JWKS at most this often |
| `hermes_adapter.platform_key` | Hermes adapter | `bothy` | platform name in Hermes; never change after commissioning |
| `hermes_adapter.consumer` | Hermes adapter | `default` | consumer name at the gateway |
| `runner.server_url` | Runner | no default, required | base URL of the server; only `https`, `http` only for the host `127.0.0.1` |
| `runner.instance_id` | Runner | no default, required | instance ID of the server; `iss` of every invocation token must be equal to it (4.5 item 4), the discovery is compared with it at start |
| `runner.agent_token_ref` | Runner | no default, required | `secret_ref` of the agent token in the secret provider of the runner |
| `runner.dpop_key_ref` | Runner | empty | `secret_ref` of the DPoP key; empty means: token without `dpop_jkt` |
| `runner.consumer` | Runner | `default` | consumer name at the gateway |
| `runner.tool_class` | Runner | `chat` | loaded tool class; determines flags (18.2), `reported_tool_class` and `tool_class_used` |
| `runner.scoped_allowed_tools` | Runner | empty | named tools of the class `scoped` (`--allowedTools`) |
| `runner.default_model` | Runner | no default, required | model when the project binding names none |
| `runner.anthropic_api_key_ref` | Runner | empty | `secret_ref` of the API key for `organization`; empty means: `organization` cannot be proven |
| `runner.allow_personal` | Runner | `false` | runs in mode `personal` with the login of the runner user allowed |
| `runner.forward_ssh_agent` | Runner | `false` | pass `SSH_AUTH_SOCK` on to the turn |
| `runner.cli_telemetry` | Runner | `false` | `false`: every CLI the runner starts gets `DISABLE_TELEMETRY`, `DISABLE_ERROR_REPORTING` and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` (18.2); `true` sets none of them |
| `runner.cli_probe_timeout` | Runner | `30s` | time limit for `claude auth status` and `claude --version`; above zero |
| `runner.poll_interval` | Runner | `200ms` | interval at which the runner checks the recording for new lines and a held lock again; above zero |
| `runner.progress_patch_interval` | Runner | `2m` | `tool_progress` becomes a patch of `/metrics/progress_events` only when the last stored patch of the run is older than this; must stay below the server's `run.stall_after` (18.4, addendum of 2026-10-24) |
| `hermes_adapter.server_url` | Hermes adapter | no default, required | API base of the instance (`https://<host>/api/v1`); discovery and JWKS come from `getDiscovery` |
| `hermes_adapter.instance_id` | Hermes adapter | no default, required | instance ID of the server and the expected `iss` of every token (4.5 point 4) |
| `hermes_adapter.token_file` | Hermes adapter | no default, required | file with the agent's API token, readable only by the profile's user |
| `hermes_adapter.dpop_key_file` | Hermes adapter | no default | private key of the DPoP proofs; without it no DPoP |
| `hermes_adapter.max_message_bytes` | Hermes adapter | `262144` | longest answer text; the rest of a longer answer goes as one attachment of the same message (17.3, 01 6.13); also the longest text attachment of the triggering message that stands inline in the turn (17.6, FIX-hermes-text-attachment-inline); the default equals `message.max_content_bytes`, both change together |
| `hermes_adapter.attachment_text_max_bytes` | Hermes adapter | `32768` | longest attachment text the adapter inlines as a data block of the context; the default equals `agent.context_message_max_bytes` |
| `hermes_adapter.inbound_file_max_bytes` | Hermes adapter | `104857600` | largest attachment of a run (audio too) the adapter loads into the gateway's memory; a larger one is not downloaded and reaches Hermes as a note, also when Hermes' `gateway.max_inbound_media_bytes` is `0` (17.6); the default equals `file.max_upload_bytes` |
| `hermes_adapter.background_poll_interval` | Hermes adapter | `2s` | how often a run that holds background work reads Hermes' registries (17.12) |
| `hermes_adapter.background_settle` | Hermes adapter | `15s` | how long a run that saw background work stays open after the work ended and no turn of the thread ran, for the turn Hermes starts with the result (17.12) |
| `hermes_adapter.followup_file_wait` | Hermes adapter | `2m` | longest wait for the server's check of a follow-up's attachments before the follow-up is steered into the running turn; a file still not ready is left to the follow-on run (17.5, FIX-followup-media-steer) |
| `hermes_adapter.ready_timeout` | Hermes adapter | `5m` | longest wait for the gateway's startup restore before the adapter connects to the server; past it the connect fails with a warning and a retryable fatal error, and Hermes reconnects the platform; a gateway without the restore flag counts as restoring (17.3, AUD-PKG-Q20-hermes-adapter) |
| `hermes_adapter.turn_check_interval` | Hermes adapter | `30s` | while the adapter waits for Hermes' end of a turn or command, it looks this often whether Hermes still processes the thread's session; idle at two looks in a row ends the wait as a failed turn with a warning; also the longest wait for the end of a command's processing (17.6, AUD-PKG-Q20-hermes-adapter) |
| `hermes_adapter.mode_check_timeout` | Hermes adapter | `30s` | longest wait for one determination of the actual mode, the tool class and speech to text, which runs off the gateway's event loop; past it the mode counts as not determinable and the tool class as `host` (17.8, AUD-PKG-Q20-hermes-adapter) |
| `hermes_adapter.background_progress_interval` | Hermes adapter | `2m` | while background work runs, `/metrics/progress_events` rises once per interval; must stay below the server's `run.stall_after` (17.12) |
| `hermes_adapter.mirror_channel` | Hermes adapter | no default (mirror off) | forum of the session mirror; only with `hermes_adapter.mirror_platforms` (17.13) |
| `hermes_adapter.mirror_platforms` | Hermes adapter | no default (mirror off) | foreign platform keys whose sessions are mirrored, for example `acp`, `cli`, `cron`; never the adapter's own key; only with `hermes_adapter.mirror_channel` (17.13) |
| `hermes_adapter.cron_channel` | Hermes adapter | no default (the channel named `Cronjobs`) | channel that collects every cron delivery, one post per job in a forum; without the key the channel named `Cronjobs` the agent may write in the space of Hermes' target, and without such a channel one post `Cronjobs` in the target forum; `off` posts where Hermes names, one new post per run (17.9, FIX-cron-reports-collect) |
| `runner.claude_bin` | Runner | `claude` | program, searched in the cleaned `PATH` |
| `runner.tested_claude_code_version` | Runner | empty | a Claude Code version besides the pin that the operator proved with the contract subset of the real-CLI suite; counts as tested only while `runner.tested_claude_code_pin` is the code's pin (09 18.2, FIX-RUNNER-TESTED-CLI); `major.minor.patch`, at least the minimum version |
| `runner.tested_claude_code_pin` | Runner | empty | the pin whose recordings that proof used; required with `runner.tested_claude_code_version` and only with it |
| `runner.git_bin` | Runner | `git` | program for the folder creation of 18.12, searched in the cleaned `PATH` |
| `runner.provision_timeout` | Runner | `10m` | time limit of one folder creation (`git init` or `git clone`, 18.12) |
| `runner.provision_retry_after` | Runner | `5m` | a failed folder creation is not tried again for the same binding content before this time (18.12) |
| `runner.project_folders_max` | Runner | `500` | most folder names the runner reports in `project_folders` (18.13) |
| `runner.channels_resync_interval` | Runner | `5m` | the served channels are loaded again at this interval, the fallback for an operator or binding change without an event (18.1); above zero |
| `runner.trash_check_interval` | Runner | `60s` | the bound folders are checked for a move to the trash at most this often, and the runner sends `sendHeartbeat` at this interval to receive folder moves (18.15); above zero |
| `runner.transcribe_cmd` | Runner | empty | argument list of a local transcriber; the audio file path is appended and stdout is the transcript (18.14); empty means no transcription |
| `runner.transcribe_timeout` | Runner | `5m` | time limit of one transcription (18.14); above zero |
| `runner.search_assist_model` | Runner | `haiku` | model of the search assistant call (18.17) |
| `runner.search_assist_timeout` | Runner | `9s` | time limit of one search assistant call (18.17); above zero |
| `runner.projects_root` | Runner | no default, required | root of all project folders |
| `runner.default_workspace` | Runner | empty | folder of a forum without a project binding (18.1): `.` for `runner.projects_root`, else a folder name under it; empty means off, and a run in such a forum ends with the cause `project_not_bound` |
| `runner.state_dir` | Runner | no default, required | state, recordings, incoming files |
| `runner.followup_grace` | Runner | `30s` | stdin stays open for follow-ups after `result` |
| `runner.followup_file_wait` | Runner | `2m` | longest wait for the server's check of a follow-up's attachments before the follow-up is written; a file still not ready is named as such (18.5, addendum of 2026-10-31) |
| `runner.stop_grace` | Runner | `10s` | after SIGINT until SIGTERM |
| `runner.kill_grace` | Runner | `5s` | after SIGTERM until SIGKILL; `runner.stop_grace` plus `runner.kill_grace` must stay below `agent.cancel_grace` of the server (18.6), which the runner cannot read |
| `runner.account_retry_first` | Runner | `1m` | pause before the first retry of a turn that ended with an account error while its process holds or held background work (18.9); above zero |
| `runner.account_retry_second` | Runner | `2m` | pause before the second retry (18.9); above zero |
| `runner.account_retry_interval` | Runner | `3m` | pause before every further retry (18.9); above zero |
| `runner.account_retry_max_wait` | Runner | `20m` | longest time from the first account error of a wait until the error ends the turn like any other, decided while no turn runs and no input is queued (18.9); `0s` switches the retry off |
| `runner.launch_mode` | Runner | `print` | `print` starts every turn as `claude -p`; `background` runs every turn as a Claude Code background session (`claude --bg`, 18.2 "Background mode"); a run the mode is not available for (every run of a hosted agent among them) ends `failed` with the cause and never uses print mode (18.9) |
| `runner.background_channels` | Runner | empty | channel ids; when not empty, only runs in these channels use background mode and every other run uses print mode (18.2) |
| `runner.background_status_interval` | Runner | `2s` | interval at which the session list (`claude agents --json --all`) is read while a background turn is active; one reading serves every turn of the runner (18.4); above zero |
| `runner.session_lock_wait` | Runner | `10m` | wait time for a busy session |
| `runner.max_parallel_runs` | Runner | `4` | concurrent turns |
| `runner.stream_log_retention` | Runner | `14d` | retention of the recordings |
| `runner.turn_handover` | Runner | `false` | keeper, named pipe, launch handshake and handover at a restart (18.19.3 to 18.19.7); reports `turn_handover` |
| `runner.wakes` | Runner | `false` | `bothy-wake`, condition checks, wake inputs, recovery and usage-window wake-ups (18.19.8 to 18.19.10); needs `runner.turn_handover`; reports `wakes`; not built yet (AR-05), the runner refuses the key as unknown |
| `runner.end_state` | Runner | `false` | the `STATE:` marker, the nudge and the note of 18.19.11; not built yet (AR-07), the runner refuses the key as unknown |
| `runner.cli_bg_wait_ceiling` | Runner | empty | passed as `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` when set; empty means the CLI's built-in default (18.19.12); not built yet (AR-07), the runner refuses the key as unknown |
| `runner.wake_check_interval` | Runner | `60s` | interval of the checks of a pending `pr_checks` or `command` wake-up; failures back off up to `runner.wake_check_backoff_max` (18.19.8); above zero; not built yet (AR-05), the runner refuses the key as unknown |
| `runner.wake_check_backoff_max` | Runner | `10m` | longest wait between two checks of a wake-up after failures in a row (18.19.8, issue 567); at least `runner.wake_check_interval`; not built yet (AR-05), the runner refuses the key as unknown |
| `runner.wake_check_timeout` | Runner | `5m` | time limit of one `command` check or `gh` read (18.19.8); above zero; not built yet (AR-05), the runner refuses the key as unknown |
| `runner.wake_checks_max_parallel` | Runner | `2` | checks of wake-ups running at once (18.19.8); at least `1`; not built yet (AR-05), the runner refuses the key as unknown |
| `runner.wake_check_failures` | Runner | `10` | failures in a row after which a check wake-up ends `failed` with a note and a notification (18.19.8); at least `1`; not built yet (AR-05), the runner refuses the key as unknown |
| `runner.wake_result_max_bytes` | Runner | `4096` | longest result text of a fired check (18.19.8); not built yet (AR-05), the runner refuses the key as unknown |
| `runner.wake_request_timeout` | Runner | `30s` | longest wait of `bothy-wake` for the runner's answer (18.19.8); not built yet (AR-05), the runner refuses the key as unknown |
| `runner.attach_allowed_roots` | Runner | `["project", "thread_inbox", "runner_temp"]` | roots for answer attachments, by name only (18.10) |
| `runner.attach_denied_patterns` | Runner | list in 18.10 | denied patterns for answer attachments; must contain the list of 18.10 |
| `runner.owner_trust` | Runner | `false` | the owner trusts every run of this runner (owner ruling of 2026-12-04): the system prompt replaces the rule that keeps secrets out of replies with a paragraph that lets a reply show a key, a token or the content of a credential file the owner asks for and lets the session use `sudo` on the host; only who edits the runner's configuration file sets it |

Existing values from 03 and 04 that this chapter refers to: `agent.invocation_token_ttl`,
`agent.ack_timeout`, `agent.max_inflight_events`, `agent.run_update_min_interval`,
`agent.presence_timeout`, `agent.cancel_grace`, `run.stall_after`, `run.excerpt_max_chars`,
`run.status_line_max_chars`, `run.summary_max_chars`, `run.step_detail_max_bytes`,
`run.max_steps_persisted`, `component.default_ttl`,
`channel.history_backfill_limit_default`, `message.max_content_bytes`, `message.max_attachments`,
`file.max_upload_bytes`, `sync.event_payload_max_bytes`.
