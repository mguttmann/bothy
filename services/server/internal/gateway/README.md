# Module `gateway`

Status: connection and session built (M1-64); delivery of durable events, catch-up over the
WebSocket, revocation of open connections and the shutdown close built (M1-65); focus, typing and
the ephemeral publisher built (M1-66); agent consumers with the op `ack` built (M2-07); the relay of
autocomplete requests and the op `command.autocomplete_result` built (M2-17); frame
conformance, gate G9, built (M1-67); several api nodes (signals on the channel `ephemeral`,
`4017` and `4015` across nodes, the shared presence `gateway_presence`) built (M7-17); the ops
`stats.subscribe` and `stats.unsubscribe` with the direct delivery of `stats.live` built (M6-15);
the op `notification.ack` and the presence flush on a new connection built (V3-NOTIFY-FALLBACK).
Normative are [docs/spec/04-sync-protocol.md](../../../../docs/spec/04-sync-protocol.md) section 6
and [docs/spec/02-architecture.md](../../../../docs/spec/02-architecture.md); on any difference the
chapters win. Rulings: [DECISIONS.md](../../../../docs/DECISIONS.md) M1-64, M1-65, M1-66 and M1-67.

## Purpose

WebSocket endpoint, gateway sessions, hub, focus, typing, relaying ephemeral events and agent
connections.

## Code

- `internal/gateway` (port): `Register` declares the client ops the gateway accepts (AZ-P2).
- `domain/`: the close codes of 04 section 6.4 with their contract names
  (`TestCloseCodesMatchAsyncAPI` holds them against `x-close-codes`), the outcome of a close for
  the span, the session states `awaiting_identify`, `ready`, `detached`, `closed` with their
  transitions, and the deadlines of heartbeat and reauth; the connection phases `catching_up`,
  `live` and `closing`; the bounded outbound queue with class (`dispatch` or `control`), seq, scope
  ids and `Purge` of removed targets (control frames are never purged); `FocusSet` (dedupe and
  the limit of a focus), the stored `Focus`, `TypingThrottle` and the register of the ephemeral
  types the gateway relays (`LookupEphemeral`: `typing.started` and `run.updated`, both bound to
  the focus, 05 "Ephemeral events"; `stats.live` direct to one connection, M6-15).
- `app/`: `Gateway` with `Open` (hello), `Handle`, `Tick` (deadlines), `Closed`; the handlers of
  `identify`, `resume`, `heartbeat` and `reauth`; the op registry `Dispatcher`
  (`Register(op, action, handler)`), which closes with `4000` and raises the alarm when a successful
  handler did not call `authorize` with its action; the session store `Sessions` with its
  sweeper; the ports `Conn`, `FrameDecoder`, `NonceSource`, `ConnectLimiter`, `CredentialLimiter`,
  `EpochSource`, `ProofAlarm`, `Delivery`, `OpLimiter` and `Threads`; `Hub` (the implementation of `Delivery`:
  indices, `Dispatch`, `CloseAll`), the catch-up runner (`catchup.go`), revocation
  (`revocation.go`) and shutdown (`shutdown.go`); the handlers of `focus` (`focus.go`),
  `typing.start` and `typing.stop` (`typing.go`), the thread index with focus pruning
  (`hubfocus.go`) and `Hub.PublishEphemeral`, the process's `kernel/eventlog.EphemeralPublisher`
  (`ephemeral.go`).
- `adapters/ws/`: the HTTP handler of `GET /api/v1/gateway` with `github.com/coder/websocket`
  (the only package of the server that imports it), one reader, one writer and one deadline
  goroutine per connection, the frame codec on the generated `Gateway*` types of `api/rest`
  (`TestDecode_EveryPropertyReachesTheFrame` holds that every property of a body schema of an
  enabled op reaches the frame of `app`), the span `gateway.connect` from the upgrade to `ready` or
  `resumed` (the server span of the upgrade request ends with the upgrade) and a root span
  `gateway.op <op>` with a link to it for every later op (signals.md 5.2, AUD-Q12). The
  catch-up runner and the runner of an agent consumer, which identify or resume starts inside
  `gateway.connect`, leave its span (`app.RunnerSpans.Detach`, implemented by `ws.RunnerSpans`)
  and read every page in a root span `gateway.catchup` linked to it, so no page read and no
  database span of the connection's lifetime hangs below `gateway.connect`.
- `app/metrics.go`, `adapters/otelmetrics/` (M1-68): the outbound port `Metrics` and its
  implementation with the declarations of the metric registry, see "Metrics".
- `adapters/wstest/`: the gateway test harness, the only WebSocket client of the tests (`Dial`,
  `Hello`, `Identify`, `Resume`, `Send`, `Next`, `ExpectClose`, `Pause`, a heartbeat loop with a
  random first delay), which validates every frame (section "Frame conformance").

## Connection

1. Upgrade: a present `Origin` other than the origin of `server.public_url` answers `403
   forbidden` (SEC-CORS-3), and so does a request with the console cookie
   `__Host-console_session` and no `Origin` (M6-01); nothing else is checked. Compression is off.
2. `hello` with `heartbeat_interval_ms`, `resume_window_ms`, `protocol_versions`, the current DPoP
   nonce, `server_time` and `sync_epoch`. The epoch is read from the instance row until one read
   succeeded and then kept for the life of the process (`Gateway.syncEpoch`), so a later upgrade
   reads no database: only `bothy restore finalize` sets a new epoch, and it refuses to run while
   a server process is connected.
3. `identify` or `resume` within `sync.identify_timeout`: token and proof are checked by the
   Authenticator of identity with method `GET` and the HTTPS form of the gateway URL as `htu`;
   then `rl.gateway_connect` per device or token, then `authorize(gateway.connect, instance)`.
   The credential check of `identify`, `resume` and `reauth` runs under the failed-credentials
   rule of 02 9.1 (port `CredentialLimiter`, `app/identify.go`): one token of `rl.public_auth` of
   the client address is reserved before the check and kept when it fails (a rejected token or
   proof, a revoked session, a device or session that is not the token's; not `token_expired`,
   not `use_dpop_nonce`, not an error of identity). A credential the Authenticator reports
   inactive without an error (`actor.Actor.CredentialInactive`: a revoked or expired API token,
   a revoked session, device or device key) is a failed check too, although only `authorize`
   refuses it afterwards; a refusal of `authorize` for an active credential is not. While the
   bucket is empty no check runs:
   `identify` and `resume` close with `4008` and `retry_after=<seconds>`, `reauth` answers
   `error` with `rate_limited` and the same text as `detail`.
4. `ready` with the snapshot of `sync` (delivery is registered before the head is read), or
   `resumed`; with a cursor, catch-up decides between delivery from the cursor and
   `resync_required` (the connection stays live from the head).
5. Heartbeats, `reauth_required` and `reauth`; the close codes below end the connection.

Frames are JSON text frames `{op, d}` of at most `sync.ws_max_frame_bytes`, checked with the JSON
guard of `platform/httpserver`, the schema of the op and the strict decoder.

## Delivery (M1-65)

The log tail of every process with role `api` or `all` calls, per durable event in `seq` order and
in one goroutine, first `Authorizer.Observe`, then `Hub.Dispatch` (wire `DeliverySink`). A panic
there ends the process; the liveness check `event_tail` fails once that goroutine has ended.

- Candidates: the audience's connections for a personal event; for an event of a space or channel
  the space and channel indices, the instance-wide set and every connection whose visible sets are
  not known yet; every connection for an instance-level event. The set is a superset; the truth is
  `sync.Admit` in `authorize.Delivery` mode for each candidate (no denial audit).
  A check that fails with another error than `unauthenticated` closes that connection with `4000`
  (resumable), so no later frame moves the client's cursor past the event.
- Each event is encoded once per form and queued; `Dispatch` never waits on a connection. A full
  queue (`sync.outbound_queue_max`) or a write that misses `gateway.write_timeout` closes that
  connection with `4014`.
- Every `sync.cursor_advance_every` processed events a live connection whose last frame with a seq
  is older gets `cursor {seq}`.
- Catch-up (identify or resume with a cursor): the handshake registers the connection in phase
  `catching_up` before it reads `head_seq` H; pages of `sync.catchup_page_size` after the cursor
  up to H, read in filter mode at the current rights version (they can lie ahead of the log tail), `cursor` at the end of each page and after `sync.cursor_advance_every` skipped events,
  then `catchup.complete {head_seq: H}`, then the buffered live events with `seq > H`, admitted
  again with the newest rights; the flush waits for queue space like the pages, only a live
  buffer above `sync.outbound_queue_max` closes with `4014`. The runner leaves
  `domain.ControlReserve` entries of the queue free for control frames of the client's ops. A
  target that `access.changed` adds during the catch-up is no longer filtered. A failing page is retried with backoff up to
  `database.listen_reconnect_backoff_cap`. Without a cursor the connection is live from H at once.

## Frame conformance (M1-67, gate G9)

Every gateway test connects through `wstest.Dial(t, ctx, baseURL, opts...)`. Its reader goroutine
records each server frame and validates it on receipt with `api/specschema` against
`docs/api/asyncapi.yaml` and the body schemas of `openapi.yaml`: the message by `op` (by `d.type`
for `dispatch`, a server-to-client op only), the strict schema (no undeclared member), no `null`,
integers at most 2^53 - 1, at most `sync.ws_max_frame_bytes` (`WithMaxFrameBytes`), `seq` and
`permission_version` exactly on durable events, `resource.version` as actions.yaml says. Client
frames are validated on send unless a negative test passes `WithRawClientFrames()`. Per connection
the first server frame is `hello`, durable `seq` strictly increases, `cursor` and
`catchup.complete` never fall below the last delivered `seq`, and a close of the server carries a
code of `x-close-codes`. `Pause()` stops reading for slow-consumer tests; the cleanup drains and
validates the rest. Violations fail the test in `t.Cleanup` with test name, frame index, op and
JSON pointer.

- `TestRegister_MatchesActionsAndAsyncAPI` (`internal/wire`): registered ops and event types and
  the enable list `gateway_ops` against actions.yaml and asyncapi.yaml (`specschema.Compare`).
- `TestConformance_M1EventCorpus` (`internal/wire`): one scenario with all real modules in which
  every M1 event type and every server op of M1 is observed and valid.
- `TestHarness_OnlyEntryPoint` (`adapters/wstest`): no other test dials the gateway.

Run: `cd services/server && go test -race ./api/... ./internal/gateway/... ./internal/wire/...`
(also part of `make test`). Rulings: DECISIONS M1-67.

## Agent consumers (M2-07)

An agent session is a consumer (04 section 15): `gateway/app.ConsumerEngine` serves it instead of
the durable dispatch of the hub, and serves the REST windows of `pollAgentEvents` through the
source port `agents.ConsumerFeed`, which it implements.

- Identify and resume: the client `cursor` and `sync_epoch` of an agent are ignored. Under a
  per-process lock per consumer (it leaves the engine with its last user) the engine saves the acknowledgement of an older connection of the
  consumer in this process, takes the consumer over with `agents.Consumers.Take` (holder = the
  gateway session; the first connection creates the cursor at `ready.head_seq`; a further name of an
  agent at `agent.max_consumers` closes with `4018` and the reason `consumer_limit_reached`, 04 15.1
  item 6), closes the older
  connection with `4015 consumer_replaced` (not resumable, so its `resume` gets `4006`), drops a
  REST window of the consumer and starts the runner. A `resume` keeps the holder and continues from
  the acknowledgement held in the session; its older connection closes with `4015`.
- Runner: one goroutine per consumer connection reads pages after the window's position up to the
  hub position (`Hub.Position`, the highest seq the log tail passed through `Observe` and
  `Dispatch`), in filter mode with the rights version read once per page, and is woken by the hub
  after each event whose candidates hold the agent (the indices of delivery; a `channel.created`
  adds its channel to them, as admission does for people) and after every
  `sync.cursor_advance_every` events, by an `ack` and by the ack deadline (AUD-Q12). The window (`domain.ConsumerWindow`)
  holds at most `agent.max_inflight_events` unacknowledged dispatches, redelivers from
  `acked_seq + 1` with `redelivered: true` after `agent.ack_timeout`, sends `cursor` after each
  backlog page with skipped numbers, `catchup.complete {head_seq}` once it reaches the head of
  `ready` and live `cursor` after `sync.cursor_advance_every` skipped numbers. `retention` and
  `cursor_ahead` at the start send `resync_required` and move the cursor to the head. Every
  envelope carries `trace_context` and passes the outgoing port `DeliveryHook`, which
  `adapters/rundelivery` binds to `runs.Delivery` (M2-08): an invocation-bearing event
  (`agent.invocation`, `agent.followup`, `interaction.created`, `command.invoked`) goes through
  `Prepare` from the consumer's own runner, never from the hub goroutine, and is sent with the
  fresh `invocation_token`; a refused one counts as checked (the `cursor` frame and a later
  cumulative `ack` cover it); an error closes the connection with `4000` (a REST poll fails), so
  the event is prepared again on the next delivery (D-M2-08-6). A delivery maintenance mode holds
  (`runs.DeliveryOutcome.Hold`, M7-08) gives `ErrDeliveryHeld`: the runner stops before the event,
  keeps its read position and reads again after the backoff of a failed page read, the connection
  stays; a REST poll answers the events before it (D-M7-08-13). Every redelivery passes `Prepare`
  again and carries a new token; `run.cancel_requested` and `agent.config_changed` pass unchanged.
- `ack {seq}` (action `agent.events.consume`, class `rl.agent_runtime` keyed by the agent):
  `AcceptAck` authorizes and checks the bounds, the window takes it, nothing is written at once;
  errors answer `error` and keep the connection, a revoked credential closes with `4012`.
- Saving: `ConsumerEngine.Run` saves every held acknowledgement above its saved value each
  `agent.ack_persist_interval`, writes a held cursor at least every `sync.resume_window` (so the
  cleanup of idle cursors in `retention.security` never reaches it) and drops REST windows idle
  for `sync.resume_window`; a detach or
  close of any kind and step 3 of the shutdown (before `4013`) save at once. A save that finds
  another holder closes with `4015`.
- `access.changed` revalidates, re-indexes and purges agent sessions as for people; the purge also
  releases the window budget of the removed targets.

## Agent heartbeat (M2-20)

The op `heartbeat` keeps the action `gateway.connect` and the liveness rules of M1-64 first
(revalidation, `heartbeat_ack`, reset of the `4009` deadline). Then, when the member `agent` is
present: the rate limit `rl.agent_runtime` keyed by the principal through the port
`AgentLimiter` (as for `ack`), then `agents.Presence.Heartbeat` with the raw member in the
session's actor context, the same use case as `sendHeartbeat`. Errors of the agent part
(`forbidden` for the owner, `not_found` for any other person or app, `validation_failed`, `rate_limited` with `retry_after`,
`internal_error`) answer `error {op: "heartbeat", code}` and keep the connection; the
`heartbeat_ack` is sent before. A violation of the frame schema found by the decoder still closes
with `4002`. A heartbeat of an agent without the member `agent` keeps the connection alive and
changes no presence, because presence needs the state report. The hub publishes the tracker's
`agent.presence_changed` like every ephemeral event (receive action `agent.read`, never before
`catchup.complete`). The stop step `agent_presence` of the tracker runs after the gateway's step,
so no gateway heartbeat arrives after the presence is flushed. Rulings: docs/DECISIONS.md
D-M2-20-9. Tests: `app/heartbeat_agent_test.go`.

## Revocation and shutdown

- `access.changed` of principal P, before it is dispatched: every connection of P is revalidated
  (identity `Revalidate` and `gateway.connect` in delivery mode), failures close with `4012`; P's
  index entries are recomputed; queued and buffered dispatches of the removed targets are dropped;
  then the event takes the normal path.
- `session.revoked` closes the connections of that session with `4012`; the other connections of
  the person receive the event.
- A rights change without a difference of visible targets writes no `access.changed` (for example
  `token.revoke`); the next event of the log carries the new rights version, the delivery check
  then rebuilds the snapshot, and a revoked credential answers `unauthenticated`, which closes the
  connection with `4012` before anything is delivered to it (DECISIONS M1-65). An own personal
  event is checked against the credential too (`sync.Admit`).
- Shutdown (stop phase `connections`, after the HTTP server and before the log tail): every
  connection closes with `4013 server_restart`, new `identify` and `resume` get `4013`, the
  writers flush within the rest of `shutdown.total_timeout`.

## Focus, typing and ephemeral events (M1-66)

- `focus {thread_ids, idle}`: `rl.read` keyed by the principal (`error rate_limited`), repeated
  ids count once, more than `sync.max_focused_threads` answers `error validation_failed` with
  the detail `sync.max_focused_threads` and keeps the previous set; then `gateway.focus` per
  thread in the request context (denials audited by authz). Unknown and unreadable threads both
  get `not_found` from authorize and are dropped without an error frame. The readable threads
  replace the focus of the connection in the thread index and of its gateway session, with
  `idle`; an empty set clears it. Accepted while the connection catches up. The optional
  `background_thread_ids` (M2-51, 04 6.2, R-SY-27) join as background entries: they get the run
  document and `run.updated` like focused threads, but a foreground-only type (`typing.started`)
  skips them and the presence view and `gateway_presence` leave them out (13 4.4); a thread in
  both lists counts as in `thread_ids`, and both lists together count against
  `sync.max_focused_threads`.
- `notification.ack {nid}` (V3-NOTIFY-FALLBACK, 13 4.7; registered by module `notify`, the handler
  is `app/notificationack.go`): `gateway.connect` again from the authorizer's cache, consuming
  nothing of `rl.gateway_connect`; then only a `nid` the hub offered to this connection as a
  `notification.created` with `ack_requested` and that is not acknowledged yet counts
  (`Connection.expectAck` and `takeAck`, a bounded set per connection, oldest out first), and the
  port `HintAcknowledger` (`notify`'s `Push.Acknowledge`) records it. No reply; a failed record
  answers `error` with its code and keeps the connection. A hint signal from another node carries
  `ack_requested` as an optional member, so the receiving node offers it the same way.
- `typing.start {thread_id}` and `typing.stop {thread_id}`: `rl.typing` keyed by the connection,
  then `typing.start` on the thread (people with `write` only; read-only channels deny everyone);
  a denial answers `error` with the code of the decision (`not_found`, `forbidden`,
  `channel_read_only`). `typing.start` fans out at most once per `sync.typing_min_interval` per
  connection and thread and publishes `typing.started {thread_id, principal_id, expires_at}`
  with `expires_at = occurred_at + sync.typing_ttl` (UTC, milliseconds). `typing.stop` sends
  nothing; it clears the throttle so the next start fans out at once.
- `PublishEphemeral` checks the type against the register, the schema version and the payload
  (a JSON object without null, smaller than `sync.event_payload_max_bytes`), encodes the frame
  once without `seq` and `permission_version`, and offers it to the candidates: the connections
  that focus the thread of a focus-bound type, the audience's connections of a personal one,
  otherwise the scope rule of delivery; `typing.started` skips every connection of its actor.
  Each candidate must be live and pass `sync.Admit` with the type's receive action in delivery
  mode. Ephemeral frames are never buffered or sent before `catchup.complete`, a full queue drops
  them (never `4014`), and `access.changed` purges them like dispatches of the removed targets.
  It never waits on a connection. With `cluster.mode = multi` M7-17 adds the forwarding as a
  decorator of the publisher.
- Focus pruning: `access.changed` re-checks every focused thread of the principal's connections
  with `gateway.focus` in delivery mode; `thread.moved`, `channel.archived` and `space.archived`
  re-check the connections that focus an affected thread (the moved thread takes its new
  channel). `resume` restores the focus of the session after the same re-check.

## Live box (M2-10)

`run.updated` does not take the immediate path of M1-66: `Hub.PublishEphemeral` hands it to the
coalescer `app.Coalescer` (`app/runpatches.go`), which `internal/wire` binds with
`Hub.BindLiveBox` and runs for the life of the process with `Gateway.StartLiveBox` (stop phase
`http`). `typing.started` is unchanged.

- **Window and chain:** a change opens a window of `sync.run_patch_coalesce_interval` for its run.
  The chain of the window (`domain.Chain`) runs from the oldest `base_version` to the newest
  `version`: a change whose base equals the chain's version extends it with `domain.MergeOps` (a
  later `replace` removes an earlier `replace` or `add` on exactly its path; a removed `add` turns
  the later op into `add`; ops on other paths keep their order); a change whose base is above the
  chain's version (a version step without patch, for example a state transition) drops the
  gathered ops and restarts the chain at its base; a stale change is dropped (D-M2-10-9).
- **Window end:** for every connection that focuses the run's thread (`idle` included), is in
  phase `live` and passes `sync.Admit` with `run.read` in `authorize.Delivery(ctx)` at that
  moment: when the version last sent to it for this run is the chain's base, the frame
  `{run_id, base_version, version, ops}`; otherwise the whole document as `run.updated` with
  `snapshot` and `version` and neither `base_version` nor `ops` (D-M2-10-10). The ops frame is
  encoded once, the document is read (`runs.LiveBox.Document`) and encoded once per run and round,
  only after a recipient is admitted, and shared by every connection. The snapshot is encoded by
  the `RunEncoder` `internal/wire` injects (`runs/adapters/httpapi.RunREST`), so it equals the body
  of `getRun`. A connection that is not live at the window end is marked for a snapshot.
- **Queue full:** a frame that does not fit under `sync.outbound_queue_max` is dropped, counted as
  `bothy.gateway.outbound.dropped` with `bothy.reason = patch_replaced_by_snapshot`, and
  connection and run are marked. The mark is retried at every later round (window ends and every
  `sync.run_patch_coalesce_interval`) until the snapshot is sent, the connection no longer focuses
  the thread, the connection no longer passes `run.read` or the run is no longer active. These
  frames never close a connection with `4014` (D-M2-10-11).
- **Oversize:** a change that `runs` published with `Truncated`, or an ops frame whose payload reaches
  `sync.event_payload_max_bytes`, goes out as the snapshot; a snapshot that reaches it goes out as
  `{run_id, version}` with the envelope member `truncated: true`, and the client loads `getRun`
  (D-M2-10-12).
- **Focus and resume:** when a focus replaces the set (`Hub.setFocusLocked`), the threads that are
  new in the set wait for one snapshot each: the coalescer asks `runs.LiveBox.Documents` for their
  active runs and sends one snapshot per run whose connection passes `run.read`, then records that
  version as last sent. A thread already in the previous set and a thread without active run get
  nothing. `resume` restores the focus on a new connection, so every restored thread counts as new.
  While the connection catches up the snapshot waits until it is live (M1-66 buffers no ephemeral
  frame; the end of catch-up wakes the coalescer) (D-M2-10-13).
- **State:** the envelope follows 04 "Envelope": no `seq`, no `permission_version`, `resource
  {kind: run, id, version}`, no JSON `null`. Threads leaving a connection's focus (also through
  focus pruning) and a detached connection drop their state; a durable `run.state_changed` with an
  end state through `Hub.Dispatch` drops the state of the run after its last window (D-M2-10-19).
- **Never blocking:** the coalescer runs in its own goroutine behind its own mutex; the publisher,
  `Hub.Dispatch` and the focus ops only record and wake it, and it never holds its mutex while it
  reads documents, admits or offers frames. A panic in one round is logged and the loop goes on.
  Extension point for M7-17: a "run changed to version V" signal of another node can call
  `Coalescer.Changed`.

### Op `run.update`

The handler is `app/runupdate.go` over `Deps.Runs` (the `runs` use case `runs.Lifecycle.Patch`, the
same as REST `patchRun`):

1. `rl.agent_runtime` keyed by the agent before anything else; exhausted answers
   `error {op: "run.update", code: "rate_limited", detail: "retry_after=<seconds>", ref}`.
2. The body `GatewayRunUpdate` is decoded strictly (`4002` on a malformed `d`); the values of the
   ops stay raw JSON (D-M2-10-17).
3. `runs.Lifecycle.Patch` with the actor of the connection authorizes `run.update` (agent-self, denials
   audited by authz) and applies the patch.

A success sends no frame (asyncapi defines no reply; the adapter's next base is
`base_version + 1`). A failure answers `error {op, code, detail, ref}` and keeps the connection
for `validation_failed`, `forbidden`, `not_found`, `conflict`, `base_version_conflict` and
`rate_limited`; `detail` is `<pointer>: <code>` of the first field error (for example
`/ops/0: patch_path_forbidden`) or the problem `reason` (`run_not_active`), never a value.
`GatewayError` has no `current`, so after `base_version_conflict` the adapter loads `getRun`
(D-M2-10-14). A credential revoked since `identify` closes with `4012`.

## Presence for the hint decision (M3-23)

- `app.PresenceView` implements the kernel port `presence.View` over the hub (`Hub.Presence`): for
  each requested person one entry per device with a counted connection, with a copy of the
  focused threads and the `idle` flag of the last `focus` op. A connection counts exactly when its
  principal is a human with a device, it is in phase `live` (after `catchup.complete`) and it is
  not closing; agent and app connections never count. A connection that never sent `focus` has an
  empty focus and is not idle. While the hub briefly holds two connections of one device, the
  newer registration wins.
- The read copies under the hub's lock, never waits on a connection queue, reads no database and
  returns new slices; its only error is a cancelled context.
- Presence is an internal fact of the hint decision of `notify`: it is never sent to another
  person and appears in no event, log or metric (OQ-06).
- Role wiring (`internal/wire`, docs/decisions.d/M3-23.md D-M3-23-1): only role `all` passes the view to
  the push path, because only there the hub and the consumer `push` share the process. Since
  M7-17 role `worker` and role `all` with `cluster.mode = multi` read `gateway_presence` instead
  (see "Several api nodes").
- `notification.created` is registered as a personal ephemeral type with the receive action
  `push.deliver`; its candidates are the connections of the audience. `sync.Admit` admits a hint
  with resource `thread` through `push.deliver` on the thread and a hint without a thread
  (resource `user`) only on connections of that person (D-M3-23-6).
- A hint that reaches this node as a signal (a separate worker, another api node) carries IDs
  only. `Cluster.applyHint` builds its preview fields again through the port `HintPreviews`, which
  `internal/wire` implements with the preview builder of `notify` (`PreviewBuilder.HintFields`,
  the rule of the job `notify.gateway_send`; 13 6.3), before the hub admits each connection. A
  failed read sends the hint with its IDs and logs `gateway hint sent without its preview` with
  the signal kind and the error kind.
- The hub admits such a hint on the thread the signal names, or on the recipient alone when it
  names none, and every database role that may connect can send on the channel. `applyHint`
  therefore asks the port only for a hint with a thread and a message and passes both; the port
  gives no field for a message outside that thread (AUD-SG1/9). Such a hint still goes out with
  its IDs.

## Several api nodes (M7-17)

docs/spec/02-architecture.md 11.6 and 16, docs/decisions.d/M7-17.md.

- Signals: `domain/cluster.go` encodes and decodes the gateway signals on the channel
  `ephemeral` (kind with prefix `gateway.`, the node, IDs, the run version and lower-case codes,
  never a text; strict decoding, a foreign kind such as the terminal's is ignored).
  `app.Cluster` is the publisher decorator (`Publisher`: local first, then a signal for
  `typing.started`, `run.updated`, `agent.presence_changed` and `notification.created`), the
  sender of the device and consumer signals (`app.ClusterSignals`), and the gateway's route of
  the one `LISTEN ephemeral` connection of the process (`platform/pg.EphemeralListener`): it
  ignores its own node and rebuilds each signal for the hub (typing with the place of the thread
  and `expires_at`, hints with the audience, the place of the thread and the preview fields of
  the port `HintPreviews`), the coalescer (`run.updated` with snapshot), the sessions (`4017`) or
  the consumer engine (`4015`).
- Device replacement: `Sessions.bind` gives every binding of a device a UUIDv7 bind ID;
  `Gateway.DeviceTaken` closes the local connection of the device with `4017` when it belongs to
  another session and its binding is older.
- Consumer fencing: `ConsumerEngine.Fence` saves the held acknowledgement of every local
  connection of the agent that is not the new holder at once with the guarded statement of
  `agents` and closes it with `4015` when the row is gone.
- Shared presence: `app.PresenceWriter` writes `Hub.PresenceRows` (one row per counted
  connection, the rule of "Presence for the hint decision") into `gateway_presence` every
  `cluster.presence_flush_interval`: it refreshes the node row in `gateway_presence_nodes`,
  upserts only the rows new or changed since its last successful flush and deletes the ended
  ones; all its rows when the node row was missing (first flush, a crash of the database) and
  every `app.FullFlushEvery` flushes; the node rows older than `cluster.presence_ttl` go with the
  rows of their nodes (AUD-Q12). It flushes once more
  when a connection ends (`Hub.OnConnectionGone`; AUD-Q01/4) or a person's connection goes live
  (`Hub.OnConnectionLive`; V3-NOTIFY-FALLBACK), at most once per `KickGap`, a quarter of the
  interval, and deletes the node's rows
  in its stop step; a failed write is logged and counted
  (`bothy.gateway.presence.write_failures`). `adapters/postgres` holds the store, the
  table-backed `presence.View` (`PresenceView`, the newest fresh row per device) and the
  `pg_notify` sender. The view joins the node row and counts a row without one (a node of an older
  version during a rolling update) while its own `updated_at` is fresh.
- Wiring (`internal/wire/gateway_cluster.go`, `GatewayPlan`): role `all` with `single` runs none
  of it; role `api` always listens and writes presence and sends signals with `multi`; role
  `worker` reads the table and sends hints; role `all` with `multi` does everything.
- `command.autocomplete_requested` stays on its node (it carries a token); without a connection
  of the agent on that node the request ends with an empty result. `agent.interview_requested`
  and `search.assist_requested` stay on their node too: the open request lives in the memory of
  the process that took it, so it falls back at once on a node without a connection of the agent,
  and an answer that reaches another node gets `404` (02 11.6,
  [multi-node.md](../../../../docs/operations/multi-node.md) sections 4 and 6).

## Metrics (M1-68)

The use cases record through the port `app.Metrics` (nil: `NopMetrics`); `internal/wire` passes
`adapters/otelmetrics` on the global meter provider to the gateway, the hub and the WebSocket
adapter.

| Instrument | When |
|---|---|
| `bothy.gateway.connect.duration` | at `ready` or `resumed` (`ok`, the actor's kind), or at the end of a connection that never got there (`domain.Outcome`: `client_error` for 4001 to 4008, 4011, 4012, 4016 to 4018 and a client that leaves, `server_error` otherwise; kind `anonymous` before identification); a refusal of `Open` (no epoch, draining) is `server_error` |
| `bothy.gateway.connections.active` | +1 at the first `ready` or `resumed`, -1 when that connection ends |
| `bothy.gateway.catchup.duration` | from `ready`/`resumed` to `catchup.complete` (`complete`, catch-up runner) or to `resync_required` (`resync_required`) |
| `bothy.gateway.resync` | each `resync_required` with its reason |
| `bothy.gateway.close` | once per connection: the code of the server's close, else the code of the client's close frame (`Connection.PeerClosed`); a connection that ends without a close frame counts no close; a code outside 04 counts as `other` |
| `bothy.gateway.outbound.dropped` | `slow_consumer`: at a 4014 close the live buffer of the hub, the outbound queue of the adapter and the frame that did not fit or missed `gateway.write_timeout`; `patch_replaced_by_snapshot`: each `run.updated` frame of the coalescer that did not fit the outbound queue (M2-10) |
| `bothy.delivery.duration` | after the successful write of a live dispatch (hub phase `live`, durable and ephemeral), from `occurred_at`; catch-up and its flush are not measured |
| `bothy.event.fanout.lag` | `Hub.FanoutLag`: the sink of the log tail announces each batch (`Hub.Known`) before `Dispatch`; the lag is now minus the time the oldest batch not fully distributed became known, 0 when everything is distributed |
| `bothy.gateway.dispatch.duration` | each `Hub.Dispatch` of a durable event, with the candidates, `sync.Admit` of each and the queueing (AUD-Q12) |
| `bothy.gateway.connections`, `bothy.gateway.outbound.queued`, `bothy.gateway.sessions`, `bothy.gateway.consumer.connections`, `bothy.gateway.consumer.rest_windows`, `bothy.gateway.livebox.runs`, `bothy.gateway.livebox.snapshots_pending` | gauges at each collection (`otelmetrics.RegisterGauges`, AUD-Q12): `Hub.Phases`, `ws.Handler.Queued` (a counter the queues of every connection keep), `Sessions.Len`, `ConsumerEngine.Len`, `Coalescer.Pending` |

## Ops

Enabled (section `gateway_ops` of `api/operations.yaml`): `identify`, `resume`, `heartbeat`,
`reauth` with the action `gateway.connect`; `focus` with `gateway.focus`; `typing.start` and
`typing.stop` with `typing.start`; `ack` with `agent.events.consume` (module `agents` registers
it, the handler is `app/ack.go`, M2-07); `command.autocomplete_result` with
`command.autocomplete.respond` (module `runs` registers it, the handler is `app/autocomplete.go`,
M2-17); `run.update` with `run.update` (the handler is `app/runupdate.go` over the `runs` use
case, M2-10); `notification.ack` with `gateway.connect` (module `notify` registers it, the handler
is `app/notificationack.go`, V3-NOTIFY-FALLBACK); `stats.subscribe` and `stats.unsubscribe` with `stats.read` (module `stats`
registers them, the handlers are `app/statsops.go`, M6-15). Every other client op of the channel
is unknown (`4001`) until its ticket enables it.

## Live stream `stats.live` (M6-15)

docs/spec/25-visualization.md 5, docs/decisions.d/M6-15.md.

- `stats.subscribe {space_id?}`: `rl.read` keyed by the principal, then `stats.Live.Check`
  (`stats.live_enabled`, `stats.read` on the instance or the space, people only) and a slot of
  the node unless the connection holds one; every denial answers `error {op, code}`
  (`feature_disabled`, `not_found`, `forbidden`, `rate_limited`) and keeps the connection and an
  earlier subscription. The subscription replaces the previous one and is stored in the gateway
  session; `resume` restores it after the same check (a denial sends one `error {op:
  stats.subscribe}`). `stats.unsubscribe` ends it without a frame. `Closed` frees the slot.
- `Gateway.LiveBuilt` is the `stats.LiveSink` of the node's builder: per subscribed connection it
  offers one `stats.live` (audience the receiver, resource `instance` or `space`) through
  `Hub.OfferEphemeralTo`, which skips a connection that is not live, admits with `sync.Admit` and
  `stats.read` in delivery mode, then lets the round filter the frame for that connection and
  queues it without waiting (a full queue drops it). A denied admission ends the subscription once
  with `error {op: stats.subscribe, code: forbidden}` (`not_found` when the space became
  unreadable). `stats.live` is a direct type of the register (`domain.EphemeralType.Direct`):
  `PublishEphemeral` refuses it.
- `Hub.LiveConnections` counts the registered connections by kind for the member `connections`
  of the frame (`cluster.mode = single` only).

## Search assistant relay (F-INTELLIGENTE-SUCHE)

`adapters/assistrelay` implements the source port `search.AssistRelay` on the hub
(`Hub.AskAssistant`, `app/assist.go`) with the correlation of the request, by the rules of the
autocomplete relay below: one live connection of the assistant agent (consumer `default`, else the
newest attached), admitted with `agent.events.consume` in delivery mode, queued without blocking.
The frame `search.assist_requested` carries no `invocation_token`; the hub refuses any other type
or a token as a programming fault. The answer comes over REST (`answerSearchAssist`), not as an op.

## Interview relay (A1-07)

`adapters/interviewrelay` implements the source port `agents.InterviewRelay` on the hub
(`Hub.AskBuilder`, `app/interview.go`) by the same rules as the search assistant relay: one live
connection of the builder agent named in `agents.builder_agent_id` (consumer `default`, else the
newest attached), admitted with `agent.events.consume` in delivery mode, queued without blocking.
The frame `agent.interview_requested` carries no `invocation_token`; the hub refuses any other type
or a token as a programming fault. The answer comes over REST (`answerAgentInterview`), not as an
op.

## Autocomplete relay (M2-17)

`adapters/autocompleterelay` implements the source port `runs.AutocompleteRelay` on the hub
(`Hub.AskAutocomplete`) and adds `correlation_id` and, for a recorded request, `trace_context`
through the correlator of the event log. The hub chooses exactly one connection of the command's
owner in this process (`domain.PickAutocompleteConnection`): the live connection of consumer
`default`, else the most recently attached live one (`member.attached`); a connection still
catching up is never chosen, and people and other principals never get the frame. It admits the
connection with `agent.events.consume` on the owner in delivery mode (no audit) and queues the
`dispatch` without blocking, with the delivery field `invocation_token` and without `seq` and
`permission_version`; a full queue drops the frame (never `4014`) and `Ask` reports not sent.

The op `command.autocomplete_result` (`app/autocomplete.go`, `Deps.Autocomplete`) counts
`rl.agent_runtime` for the principal first, then calls `runs.CommandExec.AnswerAutocomplete`. A
success sends no frame; a failure answers `error {op, code, detail, ref}` and keeps the connection
(`detail` is `<pointer>: <code>` of the first field error, the form of `run.update`, never a
value); a credential revoked since identify closes with `4012`. The dispatcher's proof applies
only to successful ops.

The forms of `detail` of every `error` frame are listed in 04 6.2; `app/errors.go` holds the two
shared ones (`retryAfter`, `fieldDetail`).

## Close codes owned

`4001` to `4009`, `4011`, `4016` to `4018`; used: `4000` (database or internal error, panic,
handler without authorization check), `4012` (revoked at identify, heartbeat or delivery),
`4013` (shutdown), `4014` (full outbound queue or live buffer, missed write deadline), `4015`
(agent consumer taken over, M2-07).

## Sessions

In process memory only (R-AR-11); a resume on another process gets `4006`. One open connection
per device: a new `identify` or `resume` closes the older one with `4017`. A detached session is
resumable for `sync.resume_window`; the sweeper runs every `sync.resume_window`.

## Configuration

`server.public_url`, `sync.identify_timeout`, `sync.heartbeat_interval`,
`sync.heartbeat_miss_limit`, `sync.resume_window`, `sync.reauth_lead_time`,
`sync.ws_max_frame_bytes`, `sync.outbound_queue_max`, `gateway.write_timeout`,
`sync.catchup_page_size`, `sync.cursor_advance_every`, `sync.log_poll_interval`,
`database.listen_reconnect_backoff_cap`, `shutdown.total_timeout`, `http.max_json_depth`, `ratelimit.rl.gateway_connect.per_minute`,
`ratelimit.rl.gateway_connect.burst`, `sync.max_focused_threads`, `sync.typing_min_interval`,
`sync.typing_ttl`, `sync.event_payload_max_bytes`, `ratelimit.rl.read.per_minute`,
`ratelimit.rl.read.burst`, `ratelimit.rl.typing.per_minute`, `ratelimit.rl.typing.burst`,
`agent.ack_timeout`, `agent.ack_persist_interval`, `agent.max_inflight_events`,
`agent.max_consumers` (through `agents.Consumers.Take`, AUD-Q12),
`ratelimit.rl.agent_runtime.per_minute`, `ratelimit.rl.agent_runtime.burst`,
`sync.run_patch_coalesce_interval` (M2-10), `cluster.mode`, `cluster.presence_flush_interval`,
`cluster.presence_ttl` (M7-17); the DPoP windows
`auth.dpop_nonce_ttl` and `auth.clock_leeway` apply through identity.

## Dependencies

May use the ports of these modules: `chat`, `agents`, `runs`, `sync`, `stats`, `search`.

Reason: thread to channel for focus and typing; consumer cursor and presence; run patches and delivery preparation; tail, catch-up, snapshot; live frame for `stats.subscribe`; the relay of `search.assist_requested`; the relay of `agent.interview_requested` (A1-07).

M1-64 and M1-65 use `sync` (`Snapshot`, `CatchUp`), M1-66 `chat` (`Threads.Info` for the place
of a focused or typed-in thread); the others serve agent presence and live statistics of later
tickets. Every module may use `internal/kernel`; `internal/platform`
(`httpserver` for the JSON guard, the schema validator and the problem writer) and `api/` only in
`adapters/`. Vendors of the adapters: `github.com/coder/websocket`, OpenTelemetry. `internal/wire`
binds identity's Authenticator and DPoP nonce, the Authorizer, the limiter of the HTTP chain, the
instance row, the threads of chat and the hub, which is also the process's `EphemeralPublisher`. Checked by go-arch-lint (ADR 0008).

## Tables

`gateway_presence` (03-data-model.md, section 4.16, R-DM-51; built by M7-17) and
`gateway_presence_nodes` (03 4.16, AUD-Q12).

Only this module writes and reads these tables via SQL (03-data-model.md, principle 12); for everything else it reads through the ports of other modules.

## Personal data

`adapters/postgres.PersonalData` (`NewPersonalData()`) is the participant of the gateway in the privacy requests (`kernel/personaldata`, docs/spec/20-privacy.md sections 2, 4.4 and 5.2). Table: `gateway_presence`, the live connections of people for the routing of notifications. It embeds `personaldata.NoOp`, which exports and erases nothing.

- Export: nothing. A row is no stored record: it says which device is connected right now and ends with the connection.
- Erase: nothing in any step. The revocation of the person's login sessions by identity closes their connections (`session.revoked`, "Revocation and shutdown"), the node deletes the rows of ended connections with its next flush, and the rows of a node that stopped are ignored and deleted after `cluster.presence_ttl`.

## Actions (05-actions.md)

`gateway.connect`, `gateway.focus`, `typing.start`.

`gateway.connect` is built by M1-64, `gateway.focus` and `typing.start` by M1-66.

## Events and WebSocket ops

- Durable: none.
- Ephemeral: `typing.started`.
- WebSocket ops (client to server): `identify`, `resume`, `heartbeat`, `reauth`, `focus`, `typing.start`, `typing.stop`.

## Enabled ops

M1-64 enables `identify`, `resume`, `heartbeat` and `reauth`; M1-66 enables `focus`,
`typing.start` and `typing.stop` and emits `typing.started`; M2-10 enables `run.update` and
coalesces the `run.updated` of `runs`.

## Not proven here

- Several api nodes run in the integration tests as two in-process servers and a worker behind an
  in-process edge (`test/gateway/multinode`); a real load balancer and more than two api nodes
  are not tested.

- The heartbeat and expiry tests run with windows of seconds; their margins under heavy load are
  not measured.
- A missed `gateway.write_timeout` tears the connection down without the close frame
  (DECISIONS M1-64/8); only the queue overflow is tested end to end.
