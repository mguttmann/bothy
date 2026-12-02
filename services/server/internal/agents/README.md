# Module `agents`

Status: agent records, backend policy, credential holder and tool class built (M1-51); consumer cursors with fencing, the op `ack` and the REST consumer operations built (M2-07); presence and heartbeat built (M2-20); the read of persisted heartbeats for the stall check built (M2-09); the slash command register built (M2-16) and extended for apps (M2-25: the port `OwnedCommands`, app commands listed and resolved through the app-owner guard of `authz`); agent sessions per thread built (M2-12); the session sum of a booking built (M2-22); the allow list of the adapter (`getAgentTriggerers`) built; the definitions of built-in agents built (A1-02); the template catalogue built (A1-06); the package split by subject area with start-checked late bindings built (V3-74); dev environments follow with the tickets of the milestone.
The normative source is [docs/spec/02-architecture.md](../../../../docs/spec/02-architecture.md); if this file differs, the chapter applies.

## Purpose

Agents, backend policy and tool class (configured), reported state, consumer cursors with fencing, command register, agent sessions, definitions of built-in agents (stage A1), dev environments (milestone).

## Code

- `internal/agents` (`agents.go`): the port. `Agents` (M1-51) with `List`, `Get`, `Create`,
  `Update`, `Disable`, `Enable`, `SetBillingMode`, `SetBillingModeAll`, `SetCredentialHolder` and
  `SetToolClass`; the DTOs `Agent` (its field `Presence` is a `PresenceStatus`), `AgentPage`, `Page`, `Precondition` (the parsed
  If-Match) and one command per body; the in-transaction event `AgentDisabled{AgentID}`;
  `Register` declares the durable event `agent.updated`.
- `domain/`: the record `Agent` of 03 section 4.4 (every change bumps `Version`), the backend
  policy `Policy` with `To` (10 section 9: organization always and without holder, personal only
  with a holder, the same target is no change), `ToolClass` with the order `chat < scoped < host`
  (the effective class, the higher of target and reported class of 07 section 2.11, is
  `authz/domain.EffectiveToolClass`), the schema `agent_operator_config.v1` (`ParseOperatorConfig`,
  `OperatorConfigFromStore`, which ignores keys it does not know, upgrade.md rule M8, `Allows`;
  09 section 2.2) and the checks of `adapter_kind`, description and reason.
- `app/`: one package per subject area (V3-74, docs/decisions.d/V3-AGENTS-SPLIT.md), each with
  complete constructors:
  - `app/records`: `Service`, one use case per operation of the records and of hosting (load,
    `authorize` with the action of 05 section 4.10, unit of work, domain, repository,
    `agent.updated`, audit; `agents.Agents`, `agents.Hosting`), `Facts` (the reads of other
    modules without authorization: `agents.Facts`, `agents.BackendSource`,
    `identity.HostedAgents`), `TriggerSet` (`agents.Triggerers`), and the outgoing ports `Store`,
    `DefinitionStore`, `Cursors`, `TokenRevoker` and `PresenceView` (the tracker). `Config` binds
    the shared keys of the module (`api.page_size_default`, `api.page_size_max`,
    `audit.reason_max_chars`, `agents.definition.*`, `agents.mcp_stdio_runners`,
    `agents.hosted_token_ttl`, `agents.templates_dir`, `agent.max_consumers`;
    `wire.AgentsConfig`).
  - `app/builtin`: the definitions (`Definitions`, writing the agents row through the port
    `Records` of `records.Service`), the template catalogue and the interview of built-in agents.
  - `app/presence`: the presence tracker, the reader of stored heartbeats and the status source.
  - `app/reports`: the members of a heartbeat that another module or the project folders own
    (readiness, project folders, folder moves, wait reasons) and `listAgentProjectFolders`.
  - `app/sessions`, `app/commands`, `app/consumers`: the agent sessions, the command register
    and the consumer cursors.
  - `app/internal/kit` (shared helpers) and `app/internal/late` (the one mechanism of a port bound
    after construction, with `Check`).
  - Start bindings: `wire.NewAgents` builds every package at once (the presence before the
    records, which take it at construction). The ports that exist only after the agents step use
    `app/internal/late`: the readiness port of `chat` and the wait reasons of `runs` (bound in the
    chat step), the publisher of the presence, the consumer feed and the interview relay (bound by
    the gateway). `wire.Agents.CheckBound` fails the start while one is missing: the last agents
    part of the chat step checks those of every role and the command register, the presence step
    of the roles `api` and `all` those of the gateway before the tracker starts.
- `adapters/postgres/`: `queries/agents.sql`, the sqlc output in `sqlcgen/` (entry in
  `services/server/sqlc.yaml`) and `Repository` (implements `records.Store` and the stores of the
  other `app` packages). Locks and writes run
  only inside a unit of work. Error mapping: the kind trigger and the checks and foreign keys of
  `agents` become `validation_failed` with the field; no error carries SQL text, constraint names
  or values; a stored JSON value outside its schema is an internal error.
- `adapters/httpapi/`: `Agents`, the handlers of `listAgents`, `createAgent`, `getAgent`,
  `updateAgent`, `disableAgent`, `enableAgent`, `setAgentBillingMode`, `setAllAgentsBillingMode`,
  `setCredentialHolder` and `setAgentToolClass`; they set `ETag` from `version` where the
  contract declares it, and `Cursors` (the list cursors of `platform/httpserver`).
- `adapters/authzsource/`: `Source`, the `authz.AgentPolicySource` of the process (wired by
  `wire.NewAgentPolicySource` into the Authorizer and the rights hooks) and the
  `authz.AgentDirectory` of the permission hints (`AgentIDs`, every agent ascending, M6-07).
- Migration `migrations/00022_agents.sql`: the table `agents` as 03 section 4.4 states it, with the
  trigger `agents_kind_check` (an agents row only for a principal of kind `agent`, SQLSTATE
  `23514`). `bothy_app` may read, insert and update, not delete.

- Restore cursors (M7-04): the port `RestoreCursors` (`restore.go`) with `MoveCursorsTo(ctx,
  headSeq)`, implemented by `consumers.NewRestoreCursors` over the outgoing port `CursorMoveStore`
  (`adapters/postgres`, query `MoveAllConsumers`): it sets `agent_consumer_cursors.acked_seq` of every row to the
  head of the restored log inside the caller's unit of work and refuses to run outside one.
  `bothy restore finalize` calls it through `internal/wire` (`RestoreCursors`) in the transaction
  that sets the new sync epoch (docs/spec/03-data-model.md 6.7 item 1).

## Consumers (M2-07)

- Port: `Consumers` (`Take`, `AcceptAck`, `Save`, `Restart`; the gateway reaches
  `agent_consumer_cursors` only through it), `ConsumerAPI` (`State`, `Poll`, `Ack` of the three
  REST operations), the declared source port `ConsumerFeed` (`Poll`, `Acked`, `Head`), which the
  delivery engine of the gateway implements, `ConsumerKey`, `ConsumerState`, `ConsumerView`,
  `FeedPage` and `ErrConsumerReplaced` (kind conflict). `Register` declares the op `ack`.
- `domain/consumer.go`: `DefaultConsumer`, `ValidConsumerName` (the pattern of `ConsumerPath`),
  `CheckAck` (below 0 or above the head is `validation_failed` on `/seq`, at or below the
  acknowledgement no change).
- `app/consumers/consumers.go`: `Service` implements `Consumers` and `ConsumerAPI`. Every call of an
  actor authorizes `agent.events.consume` on the agent itself (agent-self, class
  `rl.agent_runtime`, no audit of allows): an owner who is a person gets `403 forbidden` with reason
  `subject_kind_not_allowed`, any other person or app `404` (visibility first). `Take` creates the
  row at the given head or writes the holder; `Save` and `Restart` are fenced by the holder and
  answer `ErrConsumerReplaced` without a row; `State` never creates a row (`404` for a consumer
  that never connected); `Poll` delegates to the feed and answers `410 resync_required` with the
  reason after a move to the head; `Ack` checks against the head of the serving process, writes
  `GREATEST` without holder condition (idempotency-exempt) and tells the feed.
- Table `agent_consumer_cursors` (migration `00045_agent_consumer_cursors.sql`, retention class
  `security`, `ON DELETE CASCADE` with the agent); queries `TakeConsumer`, `SaveConsumerAck`,
  `RestartConsumer`, `AckConsumer`, `GetConsumer` in `adapters/postgres/queries/consumer_cursors.sql`,
  run on the pool or the ambient transaction (single-row statements, no event). `TakeConsumer`
  creates a row only while the agent has fewer than `agent.max_consumers` rows; `Take` answers
  `forbidden` with the reason `consumer_limit_reached` otherwise (04 15.1 item 6, AUD-Q12).
  `adapters/postgres.ConsumerRetention` is the participant of `retention.security` that deletes
  the rows not written for `sync.event_retention` whose next event has left the event log (query
  `DeleteIdleConsumers` with `min(seq)` read through the port `RetainedLog`, which wire fills with
  the sync repository; `DELETE` granted by migration `00131_agent_consumer_cursors_delete.sql`). A
  row whose position is still in the log stays, so its consumer catches up from `acked_seq`.
- `adapters/httpapi/consumers.go`: `getConsumerState`, `pollAgentEvents`, `ackAgentEvents`.
  The poll reads through `ConsumerFeed`, the delivery engine of the gateway, so every
  invocation-bearing event of a page passes `runs.Delivery` there with the same rules as on the
  WebSocket (M2-08): an allowed one carries a fresh `invocation_token`, a refused one is not in
  `events` and `next_cursor` covers it. `agents` imports nothing of `runs`, so no source port
  `DeliverySource` is needed (D-M2-08-13).
- Configuration keys: `agent.ack_timeout`, `agent.ack_persist_interval`,
  `agent.max_inflight_events` (bound by the gateway engine), `agent.max_consumers`.
- Receive rule for apps (M2-25): the delivery check of `agent.events.consume` in filter mode also
  admits an app for the personal events whose audience it is (an active installation and
  `events:subscribe`; decided in `authz`), so `command.invoked`, `interaction.created` and
  `command.autocomplete_requested` reach an app through the gateway, `listEvents` and webhook
  subscriptions. Apps have no consumer; the consumer operations above decide in request mode and
  stay agent-only.
- Rulings: docs/DECISIONS.md M2-07.

## Sessions (M2-12)

- Port `RunSessions` (`sessions.go`, M2-13): `RunSession(ctx, threadID, sessionID)` reads one row of
  a thread (current or ended, through `ThreadSessions`) without authorization and without a lock,
  for the session mode of the run context over `runs.agent_session_id` (`runs` authorized
  `run.context.read` first); `sessions.Service` implements it.

- Port (`sessions.go`): `Sessions` with seven methods. For people and adapters through
  `adapters/httpapi` (`AgentSessions`): `List` (`listAgentSessions`, `agent_session.read`, every
  row of the thread newest first by `created_at`, then `id`, unpaginated), `Reset`
  (`resetAgentSession`, `agent_session.reset`), `Bind` (`bindAgentSession`, `agent_session.bind`)
  and `Report` (`reportAgentSession`, `agent_session.report`, agent-self). For `runs`, in the
  caller's unit of work and without authorization: `ForInvocation(ctx, InvocationSessionQuery)`
  in the transaction that appends `agent.invocation` of an operator run (returns the session row
  or none; `runs/domain` decides `session_mode` from it), and `AttachOnStart(ctx,
  AttachOnStartCmd)` at `queued -> running` of `run.start` (returns the ID of the attached row, zero for none). `CheckStartModel(model)` validates the `model` of `startRun` and `resumeRun` before the transition stores it (D-M2-12-20).
  DTO `Session` (every column `AgentSession` shows, the baseline only above 0 since M8-06),
  `SessionJSON` for the payload of `agent_session.changed`, the end reasons, `bind_failed` and the
  conflict reasons as constants.
- Declared source `RunSource` with `ActiveRun(ctx, threadID)`: the run of the thread in `queued`,
  `running` or `waiting_input`, its row locked `FOR UPDATE`. `runs` implements it in its postgres
  adapter and `internal/wire` wires it; `agents` never imports `runs`.
- In-Tx event `SessionAttached{ThreadID, RunID, AgentID, SessionID, ReplacedSessionID,
  BindFailed}`: a report created the run's row, or `bind_failed` replaced it. The subscriber
  `runs.OnSessionAttached` sets `runs.agent_session_id` and, with `BindFailed`, writes the system
  line `agent_session.resume_failed` with the run's agent as author through
  `messaging.Messages.AppendSystemLine` (it never reopens a closed thread, R-DM-42).
- Rules: a thread has at most one current row and an external session (`agent_id`,
  `external_session_ref`) is current in at most one thread (the two partial unique indexes of
  03; every insert uses `ON CONFLICT DO NOTHING` and maps the outcome, so no unique violation reaches
  a client as `500`). End reasons `reset` (reset), `rebind` (bind, take-over, `bind_failed`), `import`
  (import rows, written by the importer) and `agent_changed` (the next invocation after an
  operator change). Reset without a current row is 409 `conflict` with `reason` `no_current_session`; a reset or bind
  during a run leaves the run on its row. Bind is a compare-and-swap over
  `expected_current_session_id` (`session_changed`) and needs `take_over` for a reference current
  elsewhere (`session_bound_elsewhere`); authz checks that thread as the second target. Report is a
  compare-and-swap over `version` with `If-Match` (absent: the run has no row yet and the report
  creates it); `started` only moves forward; `bind_failed` needs a started row
  (`session_not_bound`).
- Import binding: at the first trigger of a thread that has no row other than import rows, the
  newest import row of the operator is copied into a current row with `started = true`, its
  model, cost baseline and currency, audited `agent_session.bind` with `cause` `import`; of two
  concurrent first triggers exactly one binds. Fail open: when the runtime no longer knows the
  session, the report with `bind_failed: session_missing` ends the bound row with `rebind`,
  starts a new row (created already ended when a reset or bind ended the bound row during the
  run) and leads to exactly one system line; the run continues.
- Events and audit: `agent_session.changed` for every committed change (ended rows first in
  ascending `id`, then the new row; resource `thread` without version, receive action
  `thread.read`). One allow audit entry per bind (explicit or import) with IDs and codes only,
  never the reference; reset, read and report write none.
- `domain/session.go`: the end transition, the report rules, the import-binding candidate, the
  cost baseline and the checks of `external_session_ref` (`agent.session_ref_max_bytes`,
  `textcheck.DisplayText`) and `model`, all pure.
- Data owned: the table `agent_sessions` (migration `00069_agents_agent_sessions.sql`, also the FK
  of `runs.agent_session_id`, validated by `00070`); queries in
  `adapters/postgres/queries/agent_sessions.sql`, the repository in `adapters/postgres/sessions.go`.
  Locks: run row (through `RunSource` or in `runs`) before session rows, session rows in ascending
  `id` (03 6.3).
- Configuration key: `agent.session_ref_max_bytes`.
- Test helper `adapters/agentstest`: `InsertImportedSession` writes an import row as 22 section 9
  step 1 describes for tests that place rows without an import (it skips the operator check of
  `CreateEarlier`); only tests import it.
- Rulings: docs/decisions.d/M2-12.md.

### Earlier import sessions (M8-06)

- Port `ImportedSessions` (`sessions.go`): `CreateEarlier(ctx, EarlierSession{ThreadID, AgentID,
  ExternalSessionRef, CostBaselineMicros, Currency})` in the importer's unit of work, without
  authorization (the importer decided `import.apply`), audit entry or event (the row is history;
  the binding of the first trigger audits). It returns `taken_over` after inserting the earlier
  row (`is_current = false`, `started = true`, `ended_at` = `created_at` = the clock time,
  `end_reason = import`, `model` NULL, `cumulative_cost_micros = 0`, the baseline and currency),
  `already_present` when the thread has an import row of the same agent and reference, and
  `dropped_late`, writing nothing, when the thread has a current row or a row whose `end_reason`
  is not `import` (22 9 step 6). `validation_failed` at `/agent_id` (not the thread's operator),
  `/external_session_ref` (the reference rules above), `/cost_baseline_micros` (outside 0 to
  2^53 - 1) and `/currency` (not ISO 4217, or missing for a baseline above 0).
  `sessions.Service` implements it (`app/sessions/earlier.go`) over the existing `InsertSession` query; the
  rules are `domain.CheckEarlier` and `domain.EarlierOutcome`.
- The cost baseline reaches the adapter: `SessionJSON` (the payload of `agent_session.changed` and
  the session object of `agent.invocation`) and the REST `AgentSession` show
  `cost_baseline_micros` and `currency` when the baseline is above 0.
- Rulings: docs/decisions.d/M8-06.md.

### Session sum (M2-22)

- `AddCost(ctx, AddSessionCost{SessionID, AmountMicros, Currency})`: `runs` calls it once per
  currency of a booking inside the unit of work of `run.finish`, without authorization and
  without event or audit entry (a booking is no cause of `agent_session.changed`, 05 6). It locks
  the row `FOR UPDATE` (after the run row and the price rows); while `cumulative_cost_micros` and
  `cost_baseline_micros` are both `0` the row first takes the booking's currency; the amount is
  added only in the row's currency, another currency is skipped (no conversion, 10 12.1). The
  version rises by one only when a value changed. Outside a unit of work, for an unknown row, an
  empty currency, a negative amount or a sum at or above 2^53: `500 internal_error`.
- Implementation in `app/sessions/cost.go`; the store write `SetSessionCost` (query
  `SetSessionCost`) is a compare-and-swap over `version`.

### Reconciled session totals (M2-28)

- `ApplyCostTotals(ctx, []SessionCostTotal{SessionID, AmountMicros, Currency, IsEstimate})`: the
  subscriber of `billing.CostsReconciled` in `runs` calls it in the unit of work of the job
  `billing.reconcile`, after the run rows. It locks the rows `FOR UPDATE` in ascending `id` and,
  for each row whose `cumulative_cost_micros` or `cost_is_estimate` differs from its total, writes
  both with `version + 1` (store write `SetSessionTotal`, a compare-and-swap over `version`); a row
  of another currency stays (no conversion), `cost_baseline_micros` is never touched and an
  unknown session is skipped. No authorization, no event (`agent_session.changed` has no cost
  cause, 05 6), no audit entry. Outside a unit of work, for a negative amount or one at or above
  2^53: `500 internal_error`.
- Rulings: docs/DECISIONS.md M2-22.

## Presence and heartbeat (M2-20)

- Port (`presence.go`): `Presence` with `Heartbeat(ctx, body)` (the JSON object of schema
  `Heartbeat`, the REST body of `sendHeartbeat` or the member `agent` of the gateway op
  `heartbeat`, so both transports share one decoder; the actor comes from the context) and
  `Statuses(ctx, agentIDs)` (tracked agents from memory, the others from their row; it does not
  authorize, callers pass only agents the actor may read). DTOs `PresenceStatus` (schema
  `AgentRuntimeStatus`; empty values mean "not reported") and `BillingEvidence`, the state
  constants (`unknown`, `online`, `degraded`, `offline`) and the warning codes
  (`billing_mode_mismatch`, `billing_mode_unsupported`, `billing_evidence_unknown`,
  `tool_class_mismatch`). `PresenceStatus` replaces the earlier struct `Presence`, whose name is
  now the port.
- `domain/heartbeat.go`: `DecodeHeartbeat`, the only mapping of the wire form `agent_heartbeat.v1`
  (09 section 4.8): closed top-level members and `details` keys, the forms of names, versions and
  codes, no duplicates, `protocol_version` a positive integer, `rate_limit` with `state` from its
  closed list and an optional RFC 3339 `resets_at` (M6-14, `D-M6-14-5`; stored as exactly these
  two members, cleared by a heartbeat without it, never audited on its own); it checks the
  openapi patterns itself, so both transports refuse the same bodies.
  `ReportedChange(stored, next)` decides a change of the reported mode or class and builds the
  audit details (`billing_mode_old`, `billing_mode_new`, `tool_class_old`, `tool_class_new`,
  `key_type`, `method` from `next.Evidence`); `Report.StoredDetails` and `ReportFromStore` are the
  form of `agents.reported_details`.
- `domain/presence.go`: `StoredState` (a stored online or degraded row no process tracks is offline
  at and after its last heartbeat plus `agent.presence_timeout` plus
  `agent.heartbeat_persist_interval`; `getAgent`, `listAgents`, `Statuses` and the status page use
  it), `StartRule`, `Assess` with the difference kinds (a) reported mode
  unequal, (b) configured mode not supported, (c) `key_type` unknown, and `Warnings`
  (`billing_mode_mismatch` only after `billing.mismatch_alert_after`, the others at once, nothing
  while `offline` or `unknown`).
- `app/presence/tracker.go`: `Tracker`, the process-wide presence in the roles `api` and `all`: one
  entry per agent with its lock, the last report, the state, a deadline timer, the last published
  pair and the start times of a difference. Timers run on the port `presence.Timers`
  (`RealTimers` over `time.AfterFunc`, a fake in tests); the publisher
  (`kernel/eventlog.EphemeralPublisher`, the hub) is bound late (`BindPublisher`) and the start
  of the roles `api` and `all` fails while it is unbound (`CheckBound`). `presence.New` refuses
  `agent.presence_timeout` not above `sync.heartbeat_interval` and takes the port `Reports` (the
  package `reports`), which applies the members of a heartbeat that do not belong to the presence.
- `app/presence/heartbeat.go`: the use case `Heartbeat`: `authorize` `agent.heartbeat` on the actor's own
  agent (the owner gets `forbidden` `subject_kind_not_allowed`, any other person or app
  `not_found`, D-M2-20-0), decode (one
  `validation_failed` with every field error), under the entry lock read `GetPresenceRow` on every
  heartbeat (a configured value changed in another process counts at once), project readiness
  (with the optional `reason` of M4-43: a code of at most 64 characters, only with `ready` false),
  the project folders, the waiting runs and the folder moves through `Reports.Apply` (below),
  then the change path, the entry update, the reassessment, the re-armed deadline and the event.
  `run_slots` is part of the reported state (`reported_details.run_slots`,
  `AgentRuntimeStatus.run_slots`, 09 4.8).
  `degraded_reasons` too (`reported_details.degraded_reasons`, `Reported.DegradedReasons`): the
  status carries them as `AgentRuntimeStatus.degraded_reasons` only while the state is
  `degraded`, from memory or the stored row; `agent.presence_changed` stays state and mode.
- `app/reports/reports.go` (V3-74): `Service.Apply`, called by the heartbeat under the beat lock of
  the agent, in this order: project readiness only when the list changed since this process
  applied it or that application is at least `agent.heartbeat_persist_interval` old
  (`ApplyProjectReadiness` of `chat` in its own unit of work), the project folders of M4-44
  (`project_folders`, written to `agents.reported_project_folders` with `WriteProjectFolders` in
  its own unit of work only when the list differs from the last one this process wrote; absent
  means unchanged), the waiting runs of F-WARTESCHLANGE-GRUND (`waiting_runs`, absent counts as
  empty, handed to the port `RunWaits` of `runs` when the list differs from the last one this
  process applied or that application is at least `agent.heartbeat_persist_interval` old), and
  the folder moves of D-DEL-11. The readiness port of `chat` and `RunWaits` are bound late
  (`BindReadiness`, `BindRunWaits`) and the start fails in every role while one is unbound
  (`CheckBound`).
- `app/reports/folders.go` (M4-44, migration `00084`): `ProjectFolders`, the use case of
  `listAgentProjectFolders` behind the port `agents.ProjectFolderList`: `authorize` `agent.project_folders.read` (owner) on the agent,
  `GetProjectFolders` (`reported` false while the column is NULL, `not_found` for an unknown
  agent), and the names the readiness port of `chat` answers as bound (`BoundProjectFolders`,
  compared without case) left out, so this module never reads `project_bindings` (R-DM-56). The rate limit `rl.agent_runtime` runs before, in the chain or the
  gateway.
- State rules: `unknown` before the first heartbeat, `online` or `degraded` from the latest one,
  `offline` once the deadline (last heartbeat plus `agent.presence_timeout`, inclusive) fires
  without a newer heartbeat. Only principals of kind agent have presence.
- Persistence: a change of `reported_billing_mode` or `reported_tool_class` (also from or to "not
  reported", also the first report) runs one unit of work: `LockPresenceRow`, compare again,
  `WriteReportedChange` (mode and class at once with the whole reported state and
  `last_heartbeat_at` from the clock) and the audit entry `agent.heartbeat` `allow` in the same
  transaction; equal after the lock writes nothing. Only this path writes the two audited
  columns. Every other heartbeat marks the entry dirty; the flush loop (`app/presence/flush.go`)
  writes the dirty entries at most once per `agent.heartbeat_persist_interval`, ascending agent
  id, in one unit of work, with the monotone `PersistHeartbeat` (`last_heartbeat_at IS NULL OR
  last_heartbeat_at <= $hb`), so a fresher heartbeat stored by another process is never
  overwritten. No `agents.version`, no `agent.updated`, no `permission_version`, no
  `access.changed`, no `event_log` row, no `NOTIFY`.
- Start (`Tracker.Start`, a component of the start sequence): `ListLivePresence` loads the agents
  stored `online` or `degraded`; a missing `last_heartbeat_at` or one older than
  `agent.presence_timeout` plus `agent.heartbeat_persist_interval` is `offline` at once (stored by
  the first flush), the others keep their state until the start plus `agent.presence_timeout`.
  Agents whose principal is not active are loaded inactive (no metric series, their deadline
  runs). Agents not loaded get an entry with their first heartbeat.
- Shutdown (`Tracker.Stop`, stop step `agent_presence` in the phase of the connections after the
  gateway's step): stops the timers and the flush loop without publishing and flushes every dirty
  entry within the rest of `shutdown.total_timeout`; a restart is not an agent going offline.
- Events: the ephemeral `agent.presence_changed {agent_id, state, reported_billing_mode}` when
  state or reported mode differ from the last published pair (initially the stored values), empty
  scope, receive action `agent.read`, actor the agent for a heartbeat and none for the timer; the
  last reported mode stays while `offline`. A publish error is logged and never fails the
  heartbeat.
- Configured values changed: after the commit of `SetBillingMode`, `SetBillingModeAll`,
  `SetToolClass`, `Disable` and `Enable` the records service calls `Tracker.Changed` (through its
  port `PresenceView`), which reads
  `GetPresenceRows` for the tracked agents and reassesses; `Disable` makes the entry inactive (no
  series, the deadline keeps running), `Enable` active again. No event: `agent.updated` is
  already written. `getAgent` and `listAgents` show the tracker's presence.
- Metrics: `Tracker.Samples()` (memory only, never blocking) feeds the observable gauges of
  `adapters/otelmetrics` over the registry specs: `bothy.agent.heartbeat.age` per active tracked
  agent with a known heartbeat and `bothy.agent.billing_mode.mismatch_age` per active tracked
  agent (seconds since a difference of any kind began, 0 without one); the alarm
  `BothyBillingModeMismatch` reads the second.
- `adapters/postgres/queries/presence.sql`: `GetPresenceRow`, `LockPresenceRow` (`FOR UPDATE`),
  `GetPresenceRows`, `ListLivePresence`, `WriteReportedChange`, `PersistHeartbeat`; a transaction
  of the heartbeat locks at most one `agents` row and no row of another module (03 section 6.3).
- `adapters/httpapi/heartbeat.go`: `SendHeartbeat` (`POST /agents/me/heartbeat`) encodes the
  checked body again and hands it to `Presence.Heartbeat`; it answers `HeartbeatAck` with
  `interval_ms` = `sync.heartbeat_interval`.
- Configuration keys: `agent.presence_timeout`, `agent.heartbeat_persist_interval`,
  `billing.mismatch_alert_after`, `sync.heartbeat_interval` (`presence.Config`).
- Tests: `domain/heartbeat_test.go` and `domain/presence_test.go` (decoder, forms, change,
  boundary, start rule, assessment, fuzz seed corpus), `app/presence/tracker_test.go` (the tracker
  with the reports over fakes and the fake timers), `adapters/otelmetrics/presence_test.go` (the gauges with an
  in-process reader).
- Rulings: docs/DECISIONS.md M2-20.

## Project folder moves (FEAT-delete-spaces-chats)

The heartbeat decodes `ProjectReadiness.trash_check` (ok, a reason only with ok false) and
`project_trash_results` (closed members, one entry per channel, a reason only with `refused`). The
tracker hands the check to chat with the readiness entry (applied only when different, like
readiness), hands the results to `chat.ProjectTrash` on every heartbeat that carries them (chat
stores each once and audits it) and returns the moves the runner owes as
`HeartbeatAck.project_trash`; since V3-74 the reports of the runner do this (`app/reports`), not the
tracker. The gateway heartbeat takes the results too, but its acknowledgement
carries no `project_trash`.

## Allow list of the adapter (getAgentTriggerers)

`triggerers.go` holds the port `Triggerers`; `app/records/triggerers.go` implements it as
`TriggerSet`: `authorize` `agent.triggerers.read` (agent-self, no audit entry for an allow) on the
calling agent, then the set of `authorize.AgentTriggerers`, which the `Authorizer` of `authz`
implements (both required by `NewTriggerSet`; `wire.NewAgents` refuses an `Authorizer` without the
port).
This module never derives a level. `adapters/httpapi/triggerers.go` serves `GET
/api/v1/agents/me/triggerers` as `AgentTriggerers` (`principal_ids` ascending, `permission_version`
of the request). The adapters keep it as allow list (09 17.7). Tests:
`adapters/httpapi/triggerers_test.go`; the set itself is tested in `authz`
(`app/agenttriggerers_test.go`). Rulings: docs/decisions.d/SERVER-AGENT-TRIGGERERS.md.

## Run facts (M2-05)

- Port: `Facts` with `RunFacts(ctx, agentIDs)` and the DTO `RunFacts` (handle, status, billing
  mode, credential holder exactly for personal, target tool class) for the trigger decision and
  the run metrics of runs. It never authorizes and never opens a unit of work: it reads in the
  ambient transaction of ctx.
- `app/records/facts.go`: `Facts` implements it (compile-time check `var _ agents.Facts`), with one
  read of the records (`Store.Agents`, query `GetAgents`, `principal_id = ANY` ascending, no
  lock) and one `identity.Directory.Principals` call; people, apps and unknown ids are absent.
- The effective capability `followups` (M2-11, 09 section 2.2, D-M2-11-12): `RunFacts` carries
  `FollowupsPermitted` (the owner's `operator_config.supports_followups`, nil when the key is
  absent, which allows; `OperatorConfig.Permission`) and `FollowupsReported` (the persisted
  `reported_details.capabilities.followups`, `domain.Reported.Followups`; "" when not reported).
  The heartbeat of M2-20 keeps the report current at least every
  `agent.heartbeat_persist_interval`; runs combines both. Test helper
  `agentstest.ReportCapabilities(tb, db, agentID, caps)` stores the reported capabilities.
- The effective capability `voice_input` (M3-09, 09 sections 2.2 and 13): `RunFacts` carries
  `VoicePermitted` (the owner's `operator_config.supports_voice`, nil when the key is absent, which
  allows) and `VoiceReported` (the persisted `reported_details.capabilities.voice_input`,
  `domain.Reported.VoiceInput`; true only when the adapter reported true). runs combines both into
  `AgentFacts.VoiceInput` of the trigger decision for a voice message. The brief names this
  `Capabilities.VoiceInput` of `EffectiveCapabilities`; the merged code has no
  `EffectiveCapabilities`, so the facts follow the pattern of `followups`.
  `agentstest.ReportCapabilities` with `Capabilities{VoiceInput: &yes}` sets the report.

## Persisted heartbeats (M2-09)

- Port (`heartbeats.go`): `Heartbeats` with `HeartbeatStates(ctx, agentIDs)`, the DTO
  `HeartbeatState {AgentID, LastHeartbeatAt, ActiveRunIDs, ActiveRunsReported}`. It reads only the
  stored columns `last_heartbeat_at` and `reported_details.active_runs`, ascending by id, unknown
  ids absent, in the ambient transaction of `ctx` when there is one; no authorization (the caller
  is the job `runs.stall_check` of `runs`). `ActiveRunsReported` is false when the stored heartbeat
  carried no `active_runs`, so no run counts as missing from it.
- `app/presence/heartbeats.go`: `HeartbeatReader`, built with `NewHeartbeatReader(store presence.Store)`
  over the postgres repository. It is separate from the `Tracker`, because the role `worker`
  starts no tracker and must see the same persisted state in every process (lagging the live
  heartbeat by up to `agent.heartbeat_persist_interval`). It reuses `GetPresenceRows` and the
  decoder of `reported_details` (`domain.ReportFromStore`); no new query.
- Test helper `adapters/agentstest`: `PersistHeartbeat(tb, db, agentID, at, activeRuns)` writes a
  heartbeat into the agents row as given (nil `activeRuns` stores none, an empty slice a reported
  empty list), for the integration tests of the stall check. Only tests import it;
  `TestAgentstest_NotInBinary` keeps it out of `cmd/bothy`.
- Tests: `app/presence/heartbeats_test.go` (reader over the fake store), `adapters/agentstest/agentstest_test.go`
  (helper and reader against PostgreSQL through `pgtest`).

## The use cases (M1-51)

| Operation | Action | Rights change | No effect |
|---|---|---|---|
| `listAgents` | `agent.read` per item (filter mode) | no | |
| `getAgent` | `agent.read` | no | |
| `createAgent` | `agent.create` on the instance | yes (the new agent) | |
| `updateAgent` | `agent.update` | no | no field changes |
| `disableAgent` | `agent.disable` | yes | already disabled |
| `enableAgent` | `agent.enable` | yes (I1 for the agent) | already active |
| `setAgentBillingMode` | `agent.billing_mode.set` | yes (I1) | same mode and holder |
| `setAllAgentsBillingMode` | `agent.billing_mode.set_all` on the instance | yes (I1 for all) | no agent differs |
| `setCredentialHolder` | `agent.credential_holder.set` | yes (I1) | same holder |
| `setAgentToolClass` | `agent.tool_class.set` | yes | same class |

- Every mutation is owner only with a fresh step-up (05 section 4.10); a personal token of an
  owner has no owner role (SR5), so the agent is invisible to it. Visibility follows 07 section
  4.3: the owner, the agent itself and a principal with `read` on a channel the agent serves;
  missing and invisible agents give the same `404`.
- The changes with "Rights change" = yes run in two units like the owner changes of identity: a first unit
  loads, authorizes, checks reason, If-Match and the body and records a call without effect
  (`no_change: true`, no version, no event, no rights version, 06 section 2); a second unit
  declared with `txn.DeclareRightsChange` locks the record, checks again and writes. The rights
  hook of authz raises `permission_version`, verifies I1 over every active personal agent and on
  a violation rolls everything back with `409 i1_violation` (problem body with `conflicts`); its
  deny entry is written in its own transaction (07 section 4.4).
- `createAgent` creates the principal (kind `agent`, status `active`) through
  `identity.PrincipalWriter` with the handle and display name rules of M1-26 and the record with
  `organization`, `chat`, `unknown`, version 1. A handle taken by any principal is `409 conflict`
  on `/handle`.
- `disableAgent` disables the principal (`disabled_at`), revokes every active API token of the
  agent through identity (`RevokeAllForPrincipal`), publishes `AgentDisabled` in the transaction
  and bumps the version. `enableAgent` does not restore tokens.
- `setAllAgentsBillingMode` locks the rows in ascending id (with `agent_ids` the listed ones and
  the runners of listed built-in agents, without them every personal agent, disabled ones included), switches every agent whose policy
  differs and writes one audit entry with `agent_ids`, `from_billing_modes`, `held_agent_ids`,
  `from_credential_holder_ids`, `to_billing_mode`, `to_credential_holder_id` and the reason.
- Audit details are ids and codes (10 section 14): old and new mode, old and new holder, old and
  new class, the changed fields, the number of revoked tokens and the reason; never names or
  values of the configuration.
- `agent.updated` (payload `AgentPayload` with the full agent, resource `agent` with its version,
  empty scope, receive action `agent.read`) follows every mutation including the creation, so the
  badge (`billing_mode`) reaches every client and the agent itself.
- `AgentPolicySource`: `PersonalAgents` lists the personal agents whose principal is active (a
  disabled agent cannot be triggered, so `agent.enable` checks it again); `AgentPolicy` reports
  mode, holder, target and reported tool class, authz reckons with the higher class;
  `DevEnvironmentReady` is false until V2.
- No credential, key or subscription value is stored or logged: `operator_config` has no key
  that could carry one (B10, I5).

Rulings: docs/DECISIONS.md M1-51.

### Switch to organization (M2-21)

`applySwitchToOrganization` (`app/records/switch.go`) is the one apply step of every switch to
`organization`: `SetBillingMode`, `SetBillingModeAll` and `SwitchToOrganization` write the same row
(holder NULL, `billing_mode_changed_at`, `billing_mode_changed_by`, version + 1) and the same
`agent.updated`; each caller keeps its own audit entry (one per agent for the single switch and the
guided flow, one with the list for `set_all`). `SwitchToOrganization` is the use case behind
`authz.AgentPolicySwitch` (`adapters/authzsource.Switch`): only authz calls it, after authorizing
every agent, inside the unit of work of the outer action; it locks the rows in ascending id, gives
an agent already on `organization` an entry with `no_change`, switches disabled agents too and
reads no If-Match. The reasons of `BillingModeSet`, `BillingModeSetAll` and `CredentialHolderSet`
have at most `audit.reason_max_chars` characters (`Config.ReasonMaxChars`). The tracker learns a
mode changed by the guided flow with the agent's next heartbeat; `billing_mode_matches` in
`getAgent` and `agent.updated` compares the reported mode with the desired mode of that read
(docs/DECISIONS.md D-M2-21-7).

### Tests

`domain/domain_test.go` (operator config, policy transitions, tool class, presence),
`app/records/facts_test.go` (`TestRunFacts`), `app/records/service_test.go` (the use cases on the fake-source harness of authz, AZ-M22 with Assistent
serving Research and Notizen), `adapters/postgres/repository_test.go`,
`adapters/authzsource/source_test.go` (`TestAgentPolicySourceContract` against the authz fake and
this source), `adapters/httpapi/*_test.go` over PostgreSQL 18 with the full chain and response
validation against openapi.yaml (BR-01, BR-03, BR-08, AZ-M22, the owner, step-up and audit table,
If-Match, tokens, visibility, badge) and `migrations/agents_test.go`.

## Slash command register (M2-16)

`Commands` (`commands.go`, implemented by `app/commands/commands.go`, `commands.Service`) is the register of
09 section 10 over the table `commands` (migration `00057`, queries `adapters/postgres/queries/commands.sql`).
The handlers of `registerCommand`, `updateCommand`, `removeCommand`, `getCommand` and
`listChannelCommands` are `adapters/httpapi/commands.go`.

- `domain/command.go` holds the pure rules: the built-in names of 09 10.1 (a test reads the
  chapter), the definition and option rules with their field codes (detail never repeats a
  value), scope coverage and the shadowing of `MostSpecific`.
- `Register`: rules, then `authorize(command.register)` with the command facts of the submitted
  definition (the target rule of `authz`), then the reserved names (`409` with
  `command_name_reserved`), the lock of the owner's `principals` row (`identity.PrincipalWriter.LockPrincipal`)
  and the count against `command.max_per_principal` (`400 validation_failed`, field code `limit_reached`), the insert (`409` without
  reason on a taken name) and in the same unit one audit entry and one `command.changed`.
- `Update`: rules, load, `command.read` on the stored command, `command.register` on the new
  definition, `If-Match`, reserved names, a no-op for an identical definition, otherwise a
  compare-and-swap on `version`. `Remove` sets `removed_at`; a removed command answers `204`
  without a write. The audit details carry the change, the scope, `control`, `required_level` and
  the version, never name, description or options (SEC-AUD-5).
- `command.changed` has the scope of the scope target (none, the space, or space and channel),
  the resource `command` with its new version and the receive action `command.read`.
- `ListForChannel` authorizes `command.read` on the channel, reads the live commands whose scope
  covers it, keeps the most specific per owner and name, asks `command.read` per owner in filter
  mode with the offered channel (09 10.3) and orders the channel's effective operator first.
  Built-in commands are not part of it (the client list, 09 10.1). For an app owner `authz`
  applies the app-owner guard (`AppOwnerReachable`, on the facts of the owning app, not of the
  request): the installation is `active`, `commands:write` is granted and the app holds `write`
  on the offered channel; otherwise the app's commands are left out (M2-25; 11 4.2 "inactive",
  4.3 "hidden").
- `Get` of an app command decides `command.read` in request mode; without a channel the guard
  checks only the active installation and `commands:write`. A false guard gives `404` like an
  unknown command (R-AZ-01); the owning app itself skips the guard.
- `Resolve` gives the execution and the autocompletion of `runs` the usable command of an agent or
  an app without authorizing; `command.invoke` and `command.autocomplete` then apply the guard with
  the channel. Until M2-25 app commands were neither listed nor resolved (D-M2-16-20); the guard
  of `authz` replaces that filter.
- The owner kind is read from `agents`: an owner with an agents row is an agent, any other an app.
- `OwnedCommands` (M2-25, implemented by `commands.Service` in `app/commands/owned.go`) serves the owner
  actions of `apps` on the commands of an app's manifest. `apps` authorized the action, so its
  methods call no `authorize` and write no audit entry of their own (the owner action is audited
  by `apps`); they join the ambient unit of work:
  - `UpsertOwned(ctx, ownerID, def)` creates the owner's command, or replaces the fields of the
    owner's command with `scope_kind = instance` and the same name compared case-insensitively;
    `version + 1` and `command.changed` only on a real change, which it reports. The definition
    rules, the reserved names and `command.max_per_principal` hold as for `registerCommand`.
  - `RemoveOwned(ctx, ownerID, names)` and `RemoveAllOwned(ctx, ownerID)` set `removed_at` on the
    named or on every live command of the owner and write `command.changed` as `removeCommand`
    does; both return the IDs of the removed commands.
  - Callers: `installApp`, `upgradeAppManifest` and `uninstallApp` of `apps`.

## Definitions of built-in agents (A1-02)

A built-in agent (`adapter_kind = 'claude_agent'`, `agents.AdapterKindBuiltin`) has a versioned
definition, schema `agent_definition.v1` of
[26-builtin-agents.md](../../../../docs/spec/26-builtin-agents.md) 4.2, stored as one row of
`agent_definitions` per version (R-DM-59); the highest version is the current one.

- `domain/definition/` (pure): the types, `Validate` and `Parse` with every rule of 26 4.2 and
  4.3 (one `FieldError` per finding with JSON Pointer and field code), `Decode` for a stored
  version, `NeedsHost` (a `stdio` MCP server), `Parts` and `AllParts` (the changed top-level
  parts for the audit) and `Intersect` (26 4.4 item 2, for the runner). Every limit comes from
  `Limits`, bound from `agents.definition.*` and `agents.mcp_stdio_runners`
  (`records.Config.DefinitionLimits`). The shared corpus `tests/agent-definitions` holds the same
  rules for the runner, the template gate and the interview.
- `app/builtin/definitions.go`: `Definitions` with `PutDefinition` (`agent.update`: owner, step-up, audit; the agents row is
  locked first, `If-Match` of the current definition version, absent only for the first;
  `409 conflict` `not_a_builtin_agent` for another agent; then insert, `agents.version` raised with
  `agent.updated`, the audit entry with `definition_version` and `changed_parts`, and the durable
  personal event `agent.definition_changed {definition_version}` to the agent, all in one unit of
  work), `GetDefinition` (`agent.definition.read`: owner or agent-self; owners may read an older
  version for undo) and `ListDefinitionVersions` (newest first, keyset cursor, no text). The port
  is `agents.Definitions`, the store `records.DefinitionStore` (`adapters/postgres/definitions.go`,
  `queries/definitions.sql`), the agents row is read, locked and written through the port
  `builtin.Records` of `records.Service`, the handlers are `adapters/httpapi/definitions.go`
  (`getAgentDefinition`, `listAgentDefinitionVersions`, `putAgentDefinition`).
- `SetToolClass` (`app/records/policy.go`, through the narrow `records.DefinitionReader`) refuses a
  class below `host` while the current definition has a `stdio` server
  with `409 conflict`, `definition_needs_host`, and an audit `deny` of that reason (R-BA-06).
- A definition never appears in an event, a log line, telemetry or an audit entry; only owners
  and the agent itself read it, and the canary test carries it as the class `definition`. The
  rulings are [decisions.d/A1-02.md](../../../../docs/decisions.d/A1-02.md).

## Hosted agents (A1-03)

Built-in agents (`adapter_kind` `claude_agent`, [26-builtin-agents.md](../../../../docs/spec/26-builtin-agents.md)
3) are hosted by a Claude Code runner named in `agents.hosted_by` (R-DM-58, migrations 00094 to
00096). The rules live in `domain/hosting.go`, the use cases in `app/records/hosting.go` behind the port
`agents.Hosting`, the handlers in `adapters/httpapi/hosting.go`.

- **Create.** `createAgent` takes `hosted_by` exactly with `claude_agent` (else `400` on
  `/hosted_by`, `required` or `not_allowed`); the runner must be an active `code_runner` that is not
  hosted itself and whose last stored heartbeat reports the capability `hosts_agents`, else
  `host_not_capable`. The second unit locks the runner row and checks again; the runner gets the
  durable event `agent.hosting_changed` (resource the runner itself, receive action
  `agent.hosted.list`, payload only `agent_id`).
- **Heartbeat.** `details.capabilities.hosts_agents` (`chat`, `scoped`, `host`) is the ceiling of a
  runner; a change of it is stored at once, not with the delayed flush. A built-in agent's own
  heartbeat with it is `400` on `/details/capabilities/hosts_agents` (`not_allowed`).
- **Visible to owners (A1-03b).** `getAgent` and `listAgents` show an owner the stored ceiling as
  `presence.hosts_agents`, so the apps offer "New agent" only when an active runner reports it
  (26 8.1). `Service.isOwner` reads the caller's owners row through `identity.Directory`;
  readers of a served channel, the agent itself, `agent.updated`, the `412` body and the
  heartbeat answer carry no such member.
- **Stage AR (AR-04, 09 18.19.1).** `details.capabilities` also takes `turn_handover` and `wakes`
  (booleans, closed list), which a Claude Code runner sends only while `runner.turn_handover` or
  `runner.wakes` is on; both are kept in `reported_details` (`Capabilities.TurnHandover`,
  `Capabilities.Wakes`). A server before AR-04 refuses them as unknown members.
- **Ceiling.** `agent.tool_class.set` above the runner's ceiling and `agent.host.set` to a runner
  below the agent's class are `409 conflict` with reason `host_tool_class_ceiling`; a runner without a reported ceiling
  admits only `chat`.
- **Billing (10 10.3, BR-14).** `checkHostedBilling` runs after the write in the same unit of
  `agent.billing_mode.set` (and its `set_all` form and the guided switch),
  `agent.credential_holder.set` and `agent.host.set`: a `personal` built-in agent needs a
  `personal` runner with the same holder that reports `personal`, and a runner may not leave a
  `personal` hosted agent with another holder (`409 conflict` with reason `hosted_holder_mismatch`). It locks the runner
  row, so a change of the agent and one of its runner serialize.
- **Move.** `setAgentHost` (owner, step-up, If-Match) refuses an agent that is not built in
  (`409 conflict` with reason `not_a_builtin_agent`) and moves it; in the same unit identity revokes the agent's tokens
  that the old runner holds, and both runners get `agent.hosting_changed`.
- **List.** `listHostedAgents` (agent-self) pages the active agents whose `hosted_by` is the
  caller; it does not ask for `hosts_agents`, so a runner may read it before its first heartbeat
  is stored.
- **Token.** `issueHostedAgentToken` authorizes on the target as a resource owned by its
  `hosted_by`, then requires a built-in target hosted by the caller, active, and a caller that is
  an active runner reporting `hosts_agents`; every other case is the `404` of an unknown agent,
  audited as a denial. The write unit is a rights change (it revokes tokens): identity revokes the
  runner's older tokens of the agent and issues one bound to the `dpop_jkt` of the calling token,
  expiring after `agents.hosted_token_ttl`; the allow entry names the agent, the runner, the token
  id and the expiry, never the value. The handler marks the one-time secret, so the
  Idempotency-Key stage stores no part of the answer.
- **Revocation.** `agent.disable` also revokes every token the agent issued as a runner
  (`revoked_hosted_tokens` in the audit) and tells a built-in agent's runner; `agent.enable` tells
  it too. A revoked runner token takes the hosted tokens of its key inside identity. The gateway
  closes the connections of revoked tokens with `4012` through its existing revocation path.
- **identity.** `IsHostedAgent` implements `identity.HostedAgents`, bound by `internal/wire`, so
  `createToken` refuses a built-in agent (`409 conflict` with reason `hosted_agent_token`).

- **Lock order.** The change frame (`runWrite`) and the listed form of `setAllAgentsBillingMode`
  lock a built-in agent together with its runner, and `agent.host.set` also the new runner, in one
  statement in ascending id (`lockWithRunners`, 03 section 6.3 item 2), the order the presence
  flush writes them in; `checkHostedSide` and `moveHost` then find the runner row already locked.
  The runners are read without a lock first; only a runner set by a concurrent `agent.host.set`
  in between is locked later, and a lock cycle there ends with `40P01` and a repeated unit in
  `platform/pg` (docs/decisions.d/AUD-PKG-Q01-server-runs-agents.md AUD-Q01/10).

Tests: `domain/hosting_test.go`, `app/records/hosting_test.go`, `test/integration/hosting_test.go` (also
the lock order against the flush),
`internal/wire/serve_hosted_test.go` (the `4012` closes) and `migrations/agents_hosted_by_test.go`.

## Interview (A1-07)

The interview of "New agent" ([26-builtin-agents.md](../../../../docs/spec/26-builtin-agents.md)
6.1, R-BA-09): the owner's client sends the interview so far, the builder agent named in
`agents.builder_agent_id` answers with one or two questions or a draft, and nothing of it is
stored.

- `domain/interview/` (pure): `CheckTurns` (at most `agents.interview.max_turns` turns of at most
  `agents.interview.answer_max_chars` characters, role `builder` or `owner`, display text with line
  breaks), `Payload` (the event payload with the turns, `want_draft`, the template catalogue, the
  definition limits and `expires_at`; `ErrPayloadTooLarge` at `sync.event_payload_max_bytes`),
  `ParseAnswer` (the builder's answer decoded strictly; a draft is checked with
  `domain/definition` for the class of its `settings.tool_class_wish` and against the catalogue
  with `SameServer`), `Estimate` and the state machine `Request` (open, answered, invalid,
  expired).
- `app/builtin/interview.go`: `Interviewer` implements `agents.Interviewer`. `Interview` authorizes
  `agent.interview` (owner, effect `write`: "view as" and the maintenance mode refuse it), checks
  the turns, sends `agent.interview_requested` through the bound `agents.InterviewRelay` to one live
  connection of the builder and waits at most `agents.interview.timeout`. `AnswerInterview`
  authorizes `agent.interview.respond` on the builder the request was sent to (every refusal is
  `404` like an unknown request), answers `410` after `expires_at` and `409 conflict` with reason `already_answered` for a
  second answer, and either accepts the answer or refuses it with `400` (a draft that reaches a
  surface of 26 5.5, a text that is no display text; the request validation of the API already refuses a member or a count outside the schema), which ends the
  request with `builder_invalid`; the costs of a refused answer, when they pass their own checks,
  still go into the audit entry (issue 842). The fallbacks are `builder_not_configured`, `builder_offline`,
  `builder_timeout` and `builder_invalid`.
- Every request that reaches the builder step writes one audit entry `agent.interview` (outcome,
  `fallback_reason`, `turns`, `draft_errors`, `cost_micros`) and one log line `agents: interview`
  with the same counts, never a question, an answer or a draft; a refusal before (authorize, the
  turns, the payload size) writes no allow entry and no such log line and reaches no builder (the
  Authorizer records its own denial).
- `adapters/httpapi/interview.go`: `interviewAgent` and `answerAgentInterview` (`Interview`
  handlers). internal/wire builds the interviewer in the agents step (`NewAgents`), binds the
  relay in the gateway step (the start of the roles `api` and `all` fails while it is unbound) and
  gives `interviewAgent` the deadline `agents.interview.timeout`
  plus `http.request_timeout` (`InterviewDeadline`). The template catalogue is the
  `builtin.CatalogueSource` of the templates of A1-06: the agents step passes its `TemplateService`,
  so a drafted MCP server passes when it equals a server of a shipped or private
  template except its name; without a source the catalogue is empty and every drafted MCP server
  is `mcp_not_in_catalogue`.
- The rulings are [decisions.d/A1-07.md](../../../../docs/decisions.d/A1-07.md).

## Templates of built-in agents (A1-06)

The shipped templates live at the repository root under `templates/agents/<slug>/`
([README](../../../../templates/agents/README.md)); the template gate `make templates-check`
holds them generic and closed ([26-builtin-agents.md](../../../../docs/spec/26-builtin-agents.md)
7.3). The server lists them with the private templates of `agents.templates_dir` (26 7.2).

- `adapters/templates/` (generated): the copy of `templates/agents/` that `go generate` writes
  with `tools/templatecopy` and `//go:embed` embeds (Go embeds only below its module);
  `make codegen-check` and `TestCopyEqualsTheShippedTemplates` hold it equal to the source. It
  stands below `adapters/` because go-arch-lint attaches only the layers of a module.
- `adapters/templatefs/`: `Read` checks one template folder with the structural rules of the gate
  (layout of 26 7.1, schema `agent_template.v1`, `SKILL.md` frontmatter of `name` and
  `description` only, the draft through `domain/definition` for its tool class wish) and returns
  the template with its draft as `agent_definition.v1` (`origin.kind` `template`); `Load` reads
  the shipped templates (one that fails stops the start) and then the private folder: a slug a
  shipped template has is skipped with the log reason `template_slug_taken`, a folder that fails
  or whose name is no slug with `template_invalid`, a template folder whose files cannot be read
  with `template_unreadable` (attributes `bothy.reason`, `bothy.template.slug`, for an invalid
  one `bothy.template.findings` with every `<file>: <rule>`, for an unreadable one `error.type`
  `permission_denied`, `not_found` or `io_error`); a file larger than the largest text of the
  definition limits is a finding and is never read; a file at its root is ignored, and a private
  folder that cannot be read stops the start naming `agents.templates_dir`. The folder is read once at start; a change needs a restart. The gate's
  content rules (hosts, paths, names, secret-looking values, deny lists) run in the repository
  only.
- `app/builtin/templates.go`: `TemplateService` implements the port `agents.Templates`:
  `ListTemplates` authorizes `agent.templates.read` on the instance (owner, no step-up, no audit
  of an allow) and returns a copy of the catalogue, shipped by slug, then private by slug.
- `adapters/httpapi/templates.go`: `listAgentTemplates` (`GET /api/v1/agent-templates`);
  `wire.NewAgents` loads the catalogue at start. The
  rulings are [decisions.d/A1-06.md](../../../../docs/decisions.d/A1-06.md).

## Port (root package `internal/agents`)

- Inbound: `Agents` (administration, policy, tool class; M1-51), `Definitions` (definitions of built-in agents; A1-02), `Templates` (the template catalogue; A1-06), `Interviewer` (the interview of "New agent"; A1-07), `Facts` (run facts of runs; M2-05), `Presence` (heartbeat and presence; M2-20), `ProjectFolderList` (`listAgentProjectFolders`; M4-44, implemented by the reports since V3-74), `Consumers` (cursor, ack, takeover with fencing), `Commands` (register), `OwnedCommands` (the commands of an app for the owner actions of `apps`; M2-25), `Sessions`, `StatusAgents` (M7-09: the active agents with their stored presence for the status page, `presence.StatusSource`; a stored online or degraded state older than `agent.presence_timeout` plus `agent.heartbeat_persist_interval` counts as offline; never authorized).
- Declares the source ports `ConsumerFeed` (M2-07), `InterviewRelay` (A1-07, implemented by `gateway/adapters/interviewrelay`) and `RunSource` (M2-12).
- Emits in-tx events: `AgentDisabled`, `SessionAttached` (M2-12).
- Subscribes to in-tx events: none.
- Implements source ports and cross-cutting ports: `authz.AgentPolicySource` (policy, tool class, readiness of the dev environment; M1-51), `chat.SessionCounter` (`adapters/postgres`, the sessions of `DeletionInfo`, FEAT-delete-spaces-chats), kernel `personaldata.Participant`.

## Dependencies

May use the ports of these modules: `identity`, `authz`, `chat`.

Reason: create the agent principal, the credential holder is a person; implements `AgentPolicySource`; thread for sessions, where commands apply.

In addition, for all modules: `internal/kernel`; `internal/platform` and `api/` only in `adapters/`.
Checked by go-arch-lint (ADR 0008).

## Tables

`agents`, `agent_definitions`, `agent_consumer_cursors`, `commands`, `agent_sessions` (`dev_environments` is planned and not built).

Only this module writes and reads these tables by SQL (03-data-model.md, principle 12).

## Actions (05-actions.md)

`agent.read`, `agent.create`, `agent.update`, `agent.disable`, `agent.enable`, `agent.billing_mode.set`, `agent.billing_mode.set_all`, `agent.credential_holder.set`, `agent.tool_class.set`, `agent.heartbeat`, `agent.events.consume`, `agent.triggerers.read`, `agent.project_folders.read`, `agent.definition.read`, `agent.host.set`, `agent.hosted.list`, `agent.hosted_token.issue`, `agent.interview`, `agent.interview.respond`, `agent.templates.read`, `agent_session.read`, `agent_session.reset`, `agent_session.bind`, `agent_session.report`, `command.read`, `command.register`, `command.remove`, `dev_environment.read`, `dev_environment.manage`, `dev_environment.report`.

## Events and WebSocket ops

- Durable: `agent_session.changed`, `command.changed`, `agent.updated`, `agent.definition_changed`, `agent.hosting_changed`.
- Ephemeral: `agent.presence_changed`, `agent.interview_requested`.
- WebSocket ops (client to server): `ack`.

## Notes for the build

- `acked_seq` is stored at the latest after every `agent.ack_persist_interval` (04, 15.2); with several nodes, with fencing (02, section 16).
- Several api nodes (M7-17): the fencing is this module's guarded `Save` (`ErrConsumerReplaced`
  when the row holds another session); the gateway sends a takeover signal over
  `NOTIFY ephemeral`, and the other nodes call `Save` for their connections of that agent at once
  and close with `4015` on `ErrConsumerReplaced` (the gateway README, "Several api nodes"). The
  presence of an agent is decided from its stored row, the newest heartbeat of every node: a node
  stores the first heartbeat it receives for an agent it did not feed at once and announces the
  state again; before its deadline sets an agent `offline` it reads the row, and when the row is
  newer it adopts it and waits until the stored heartbeat is older than `agent.presence_timeout`
  plus `agent.heartbeat_persist_interval`; reads take the row whenever it is newer than the
  node's memory (docs/decisions.d/M7-17.md D-M7-17-10).
- Rebinding an agent session is a compare-and-swap over the current row (`expected_current_session_id`); `agent_session.report` is the compare-and-swap over `agent_sessions.version` (M2-12).

## Chapters

[02-architecture.md](../../../../docs/spec/02-architecture.md), [09-agents.md](../../../../docs/spec/09-agents.md), [10-backend-policy.md](../../../../docs/spec/10-backend-policy.md), [26-builtin-agents.md](../../../../docs/spec/26-builtin-agents.md)

## Backend source of stats (M6-14)

`agents.BackendSource` (`backends.go`), implemented by `records.Facts.BackendStates`: for a set of
agent IDs the configured mode, the reported mode, the supported modes and the stored `rate_limit`
of `reported_details`, read from the rows (they lag the live heartbeat by up to
`agent.heartbeat_persist_interval`). It never authorizes and carries no adapter kind, runtime
name or version, evidence or credential holder (ruling T8, I5; `D-M6-14-4`). The backend view of
stats (`getStatsBackends`) is its only user.

## Personal data (M7-06)

`adapters/postgres.PersonalData` (`NewPersonalData(pool)`) is the participant of agents in the privacy requests (`kernel/personaldata`, docs/spec/20-privacy.md sections 2, 4.4 and 5.2). Tables: `agents`, `agent_definitions`, `agent_sessions`; `dev_environments` does not exist yet and is not listed.

- Export: the section `agents_held` of `access.json`, the agents whose credentials the person holds (`credential_holder_id`), each with its `agent_id` only: the table records no time from which the person holds them (`docs/api/gdpr-export/v1/sections/access.agents_held.schema.json`).
- Erase: nothing in any step. Agents stay (20 section 2), the holder ID becomes pseudonymous with the principal; agent sessions go with their thread; the versions of a built-in agent's definition (`agent_definitions`) stay as configuration of the instance and are never changed (R-DM-59), `created_by` becomes pseudonymous with the principal. They are not part of the export: the package has no section for configuration of the instance that a person wrote, as for the spaces and channels a person created.
