# sync_engine

Gateway connection, catch-up, outbox, reconciliation, run documents and focus, without Flutter.

Status: the gateway connection with focus and typing (M4-13), catch-up and reconciliation
(M4-14), the outbox (M4-15), the run documents of the live box (M4-16), the composition root
`SyncEngine` (M4-17) are built; the fake server of the integration tests lives in
[`packages/fake_server`](../fake_server/README.md). Kind: pure Dart package, a member of the Dart
workspace at the repository root (`resolution: workspace`, `publish_to: none`).

## Dependencies

Allowed members (docs/spec/15-client-architecture.md, 3.1; `tools/arch-check/rules.yaml`): `local_store`, `auth`, `api_client`, `domain` (arrows of the diagram).
Every other member is out of reach; `make arch` fails on a dependency or an import of it.

Further rules checked by `make arch`:

- no import of `package:flutter/`, `dart:ui` (rule 1).
- no native source (rule 4).
- the fake server `package:fake_server/testing.dart` is test support (rule 10): this package
  lists `fake_server` only under `dev_dependencies` and imports it only from `test/`.

## Gateway connection (M4-13)

`GatewayConnection` holds the one WebSocket of the device (04 6.1): it never opens a second
socket while one is open or opening. It answers `hello` through `GatewaySession` with `resume`
(stored gateway session and cursor, last disconnect within `resume_window_ms`, and this engine
reached `ready` before: a new engine identifies, because only the snapshot of `ready` seeds its
counters, D-M4-30-11) or `identify` (cursor and epoch only when stored), both with a gateway DPoP proof of `auth`
(`DpopProofFactory.forGateway`: `htm` `GET`, `htu` the HTTPS form of the gateway URL, the
`hello` nonce, `ath`). `ready` stores `gateway_session_id`, `permission_version` and `head_seq`
through `SyncStateDao`; the `sync_epoch` stays in memory, because M4-14 stores it with the
cursor. `reauth_required` renews the token (`RefreshCoordinator.refreshNow`) and sends `reauth`
with a proof over the nonce of `reauth_required`. Heartbeats go every `heartbeat_interval_ms`,
the first after a random fraction; a missing `heartbeat_ack` within one interval closes with
`1000` and reconnects. Waits are full jitter in `[0, min(cap, base * 2^n)]`
(`sync.reconnect_backoff_base`, `sync.reconnect_backoff_cap`), reset after `ready` or
`resumed`; a network change or the foreground starts an attempt at once without raising `n`.
An attempt that has not reached `ready` or `resumed` within `client.sync.connect_timeout` (a
stalled connect, no `hello`, no answer to `identify` or `resume`) is dropped and waits the
backoff like a failed connect; the transport gets the same deadline and aborts a stalled open,
so it never runs on beside the next attempt.
A server frame that does not decode is counted (`decodeErrors`) and skipped; unknown ops and
fields are ignored.

### States

`connection.states` publishes `ConnectionState(phase, reason)`. Phases (15 7.2): `offline`,
`connecting`, `identifying`, `catchingUp`, `live`, `resyncing`, `backoff`, `suspended`,
`signedOut`, `updateRequired`. Reasons: `none`, `networkUnavailable`, `devicePending`,
`deviceReplaced`, `forbidden`, `rateLimited`, `revoked`, `protocolUnsupported`,
`closedByServer(code)`. On mobile the connection closes with `1000` in the background
(`suspended`) and resumes in the foreground; with `keepConnectedInBackground` (desktop) it
stays connected; no reconnect path (backoff timer, token renewal, approved device) opens a
socket in the background on mobile.

### Close codes

One table, `closeCodeTable`, resolved by `reactTo(code, reason, foreground:)` (docs/DECISIONS.md
D-M4-13-2). "Next frame" is the answer to the next `hello`.

| Code | Phase, reason | Next frame | Wait |
|---|---|---|---|
| `1000` | foreground: `backoff`; background: `offline`, `closedByServer(1000)` | `resume` | backoff; in the background until the foreground |
| `1001`, `4000` to `4003`, `4005`, `4009`, `4014` | `backoff`, `closedByServer(code)` | `resume` | backoff |
| `4004` | `backoff` after one `refreshNow`; failed refresh: `signedOut` | `resume` | none (a second renewal before `ready` or `resumed`: backoff) |
| `4006` | `backoff` | `identify` | backoff |
| `4007` | `updateRequired`, `protocolUnsupported` | none | never |
| `4008` | `backoff`, `rateLimited` | `resume` | `retry_after=<seconds>` of the reason, else backoff |
| `4011` | `backoff` after one `refreshNow`; failed refresh: `signedOut` | `resume` | none (a second renewal before `ready` or `resumed`: backoff) |
| `4012` | `signedOut`, `revoked`; `AuthSession.sessionRevoked` (`SignedOut.deleteLocalData`) | none | never |
| `4013` | `backoff`, `closedByServer(4013)` | `resume` | uniform in `[0, base]`, counter unchanged |
| `4015` | `offline`, `closedByServer(4015)`, logged as unexpected | none | `connectNow` |
| `4016` | `offline`, `devicePending` | `resume` | until `pollPendingDevice` reports `active` |
| `4017` | `offline`, `deviceReplaced` | `resume` | foreground or `connectNow` |
| `4018` | `offline`, `forbidden`; no token renewal | `resume` | `connectNow` |
| other `4000` to `4099`, other codes, a drop | `backoff` (a drop without network: `offline`, `networkUnavailable`) | `resume` | backoff |

### Ports

| Port | Production implementation | Tests |
|---|---|---|
| `GatewayTransport`, `GatewayChannel` | `IoGatewayTransport` on `web_socket_channel` (this package) | a fake transport that records frames and closes with any code |
| `NetworkStatus` | connectivity of the platform (M4-18) | a switchable fake |
| `AppLifecycle` | lifecycle of the Flutter app (M4-18) | a switchable fake |
| `RandomSource` | `SystemRandomSource` (`Random.secure`) | a seeded source |
| `Clock` (of `auth`) | `SystemClock` | a clock with `elapse` |

### What M4-14 and M4-15 plug in

`SessionListener` (`onReady`, `onResumed`, `onFrame`, `onDisconnected`) receives the frames in
order (the control frames `heartbeat_ack` and `reauth_required` act outside that queue, so a long
listener step cannot delay them); M4-14 applies the snapshot, catch-up pages, `cursor`, `catchup.complete` and
`resync_required`, and sets `catchingUp`, `resyncing` or `live` through `SessionControl`,
which also sends frames, sets `lastProcessedSeq` for the heartbeat and, with `reconnect`, closes
the connection from the client side and connects again after a wait (a commit that failed,
AUD-pkg-sync-engine-01). M4-15 (outbox) reads
`connection.states` to know when the gateway is live. `connection.focus` (`FocusManager`, at
most `sync.max_focused_threads`, the complete set per frame with `idle`, and from M4-39 the
background threads of the control room and the run graph in `background_thread_ids` within the
same limit after the visible ones) and
`connection.typing` (`TypingThrottle`, `sync.typing_min_interval`) are called by the interface.

## Catch-up and reconciliation (M4-14)

`CatchUpListener` is the `SessionListener` of the connection (15 7.3, 04 7):

- `ready` without a stored cursor (the first connection, or a cursor dropped by a failed
  resync) empties the mirror and applies the whole snapshot in one transaction with
  `cursor = head_seq` and the epoch, the `active_threads` of the held channels included, so the
  sidebar lists the open threads without a list request per channel (R-SY-28, M4-40); after the
  commit each forum of the snapshot loads every page of its open posts in the background
  (`listChannelThreads` with `state=open`, D-M4-46-5, a stored follow-up read), since the sidebar lists every open post of
  a forum and `active_threads` carries only the unread, running and recently active ones; then goes
  `live` at once (no catch-up follows an `identify` without a cursor); with a cursor only what is
  not an event (counters, agent presence, feature flags, active run summaries) and the catch-up
  delivers the rest, the threads included: the snapshot's state stored before the replayed older
  `thread.*` events could be undone by one of them.
- A gateway page is the run of `dispatch` frames up to the next `cursor` frame or
  `catchup.complete`; it is applied with `SyncStateDao.commitPage` and the cursor of that frame
  (never below the stored one) and the epoch. Pages above `client.sync.parse_offload_bytes`
  decode in a background isolate (`decodeEnvelopes`). A failing page leaves rows and cursor as
  they were; the listener applies nothing more of that session and asks the connection to
  reconnect (`SessionControl.reconnect`), so the phase is `backoff` and the next session repeats
  the page from the stored cursor. The waits follow `sync.reconnect_backoff_base` and
  `sync.reconnect_backoff_cap`, counted over failed commits and started again by a commit that
  works. A page that fails again at the same cursor (an event that breaks its mapping) is passed
  by a snapshot: the mirror is replaced as after `resync_required`, on the same connection,
  with the notice `Resynced` and the reason `page_failed`. A snapshot of `ready` that cannot be
  mapped or stored, and a resync snapshot that cannot be stored, reconnect the same way
  (`test/catch_up/page_failure_test.dart`).
- After `catchup.complete` the phase is `live` and `onLive` runs; every live durable event is its
  own transaction with `cursor = seq`; ephemeral events go to the `EphemeralStore` (typing capped
  at `sync.typing_ttl`, presence seeded from `ready`), raw to `onRunUpdated`, or as a
  `NotificationCreated` to the `notifications` stream (13 6.3, never stored). Ephemeral events
  inside a catch-up page run after the commit of the page.
- A hint with `ack_requested` is acknowledged on receipt with `notification.ack {nid}` before the
  app sees it, while the app can show it: the desktop (`keepConnectedInBackground`) always, a phone
  only in the foreground, because a phone in the background shows no banner and the hint must
  become its fallback push (13 4.7, `GatewayConnection.acknowledgeHint`,
  `test/connection/hint_ack_test.dart`).
- `resync_required` (any reason) keeps the connection: `getSnapshot`, then in one transaction
  `clearMirror` (outbox, drafts and share inbox stay) and the snapshot with its cursor and epoch;
  the threads in focus load their newest page and each forum its open posts, as on the first
  connection; phase `live`, notice `Resynced`. A snapshot brings no `access.changed`: here and
  on a `ready` without a stored cursor, `clearMirror` gets the channels of the snapshot, deletes
  the file cache rows of the files of every other stored channel, and their bytes go through
  `FileCacheEraser` after the commit (04 8.3 item 3). Frames that
  arrive meanwhile wait and pass the duplicate rule afterwards. When the snapshot cannot be
  loaded, mirror and cursor stay and the snapshot is retried after the reconnect backoff on the
  same connection. Every attempt, the first included, runs outside the frame queue, so the
  close of the socket is handled while a snapshot read is on its way, and checks its session
  after its awaits, so a session that started meanwhile is never set live by it (the follow-up
  reads of a committed snapshot still run); a drain of held frames of
  an ended session does not hold the frames of the next one.
- Every REST read of the engine (`ApiFetcher`) has the deadline `client.sync.read_timeout`
  (15 22): it goes out as the request option `requestTimeoutExtra` of `auth`, which the DPoP
  interceptor of the session's client sets as the connect, send and receive timeout. A read
  without an answer fails like a network error and is retried like one, so it cannot hold the
  chain of background reads for good (`test/scenarios/read_deadline_test.dart`). Writes of the
  outbox and `getRun` have no deadline.
- REST reads after a commit store nothing for a target removed meanwhile (the channel row must
  exist and no removal of the channel, its space or the thread may have happened). The guards
  behind that rule (`SyncContext.removedTargets`, `deletedVersions`) change inside a page only
  through `markRemoved`, `markVisible` and `setDeletedVersion`, which record their undo in the
  page's `AfterCommit`: a page that rolls back reverts them with its rows. A snapshot that
  replaces the mirror drops the deletion versions at once and the removed targets it does not
  list behind every background read that started before it (`mirrorReplaced`,
  `dropStaleGuards`), so a read already in flight still cannot store a target removed
  meanwhile; the counted threads start again from every snapshot (AUD-PKG-Q18-client-sync-engine, #1633;
  `test/catch_up/guard_rollback_test.dart`).
- Follow-up reads are durable (AUD-PKG-Q18-client-sync-engine, #1502): the REST reads that
  belong to a page or snapshot and run after its commit are stored in `pending_reads` of
  `local_store` (kind, target, `seq`, arguments) in the transaction of the page and its cursor
  (`recordFollowUp`, `follow_ups.dart`). The kinds: the structure of a target in
  `access.changed` `added` or of an undone deletion, the view of a target in `changed`, a
  truncated message (with `client_msg_id`), thread, channel, space, draft (`listMyDrafts`) or
  instance event, `instance.updated`, and the newer drafts, read states per channel with unread
  threads, instance information (with the flags of the snapshot), agent names and open forum
  posts of a snapshot. Each runs after the commit as before, through the read retry of
  `api_client`; it deletes its row when it stored its result or the server refused it for good
  (`isFinalFollowUpError`: a `4xx` other than `401`, `408`, `429`, or an answer that cannot be
  mapped, also a `2xx` whose body the generated client cannot deserialize), and only up to its
  `seq`, so a read asked for again by a later event stays. Any other failure keeps the row; a
  local database error (`SqliteException`) counts as passing and keeps it too, so a read that
  fails on a broken database is tried once per session until the database is wiped or replaced; every row runs again when the next session goes live (after
  `catchup.complete`, a `ready` at the head, a resync), also in a later process. A row is queued
  once per process for its `seq`. A snapshot that replaces the mirror drops the rows of the old
  one and stores its own (`test/catch_up/follow_up_reads_test.dart`). Not stored, because they
  heal otherwise: the access load of a row learned by `*.created` (every `ready` from a cursor
  queues it again, FIX-access-on-created), gap fills (`GapFiller.recover` on focus), the load of
  an unknown thread (the next message of the thread, the thread view through `loadThread`), the
  wake-ups of a thread (the thread view through `loadThreadWakes`) and the newest page of the
  open threads after a resync (the thread view loads its page).
- Bounds of what the listener holds in memory (AUD-PKG-Q18-client-sync-engine, #1634): the
  events of one catch-up page (`client.sync.max_page_events`) and the frames that wait for a
  resync snapshot (`client.sync.max_held_frames`). Above a bound the session ends with what it
  held, nothing of it is applied, and the connection reconnects after the backoff of failed
  commits, so the next session starts again from the stored cursor
  (`test/catch_up/buffer_bounds_test.dart`).
- `access.changed` stores `permission_version`; `removed` deletes the targets with
  `removeTargets` inside the page (rows, files, search entries, drafts; outbox entries stay),
  then deletes the file bytes through `FileCacheEraser` and emits `TargetsRemoved`; `added`
  loads the structure through `Fetcher.loadStructure`; `changed` reloads the view with the new
  level and capabilities. The rest of the page applies after it.
- Deletion (01 6.18 item 8, D-DEL-5): a `space.*` or `channel.*` event whose object carries
  `deleted_at` (sent as `space.archived` and `channel.archived`) and a `thread.*` event with it
  remove the item as a removed target, with the person's order rows kept (`removeTargets`
  `keepOrder`, D-DEL-8), drop the unread counters of its threads and emit
  `TargetsRemoved(deleted: true)`. `SyncContext.deletedVersions` keeps the version of the
  deletion: a later version without `deleted_at` is the undo (a space or channel is stored and
  its structure loads through `Fetcher.loadStructure` as on `added`; a thread is stored and its
  history loads on open), an older one is stale. An `*.updated` of a space or channel the
  device does not hold and did not remove for access loss counts as an undo too (a process that
  started after the deletion). No snapshot, `loadStructure`, thread list or view read stores an
  object with `deleted_at`; a single thread of a deleted chat answers `404` (D-DEL-3).
- `4012` (`ConnectionState` `signedOut`/`revoked`, watched with `watchConnection`) and
  `session.revoked` of this device's session wipe the database, stop the page and emit
  `SignedOutNotice(deleteLocalData: true)`; `session.revoked` of another session of the person
  changes nothing.
- A new message that does not continue the loaded range of its thread is stored, the gap is
  recorded and loaded with `Fetcher.range`; `MessagesDao.watchContiguous` hides it until then. A
  failed fill stays recorded; `onFocus` retries it. The record lives in memory: after an app
  start `onFocus` finds the gap again from the stored messages behind the newest loaded range
  (`GapFiller.recover`).
- A `message.created` of a thread the database does not hold queues one `getThread` after the
  commit (R-SY-28, M4-40): `SyncContext.threadLoads` keeps it to one load per thread while it is
  queued or running, the thread is stored only while its channel is held, and a failed load is
  logged without content, so the next message of the thread tries again.

### Appliers

Rule "version": `resource.version` must be greater than the stored version (the conditional
upsert of `local_store`); "seq": no `resource.version`, applied in `seq` order with absolute
values (04 9 item 3). A `truncated` durable event loads its message, thread, channel or space
through the `Fetcher` instead, a truncated draft the person's drafts and a truncated instance
event the instance information, as stored follow-up reads; a truncated `run.state_changed` has
no read and is only logged (the snapshot of every `ready` brings the active runs).

| Event type | Local tables | Rule |
|---|---|---|
| `message.created`, `message.updated` | `messages`, `principals` (author), `files`, `message_attachments`, `reactions_summary`, `message_components`, `my_mentions`, `search_index`; `loaded_ranges` for `created`; for `created` the thread through `getThread` when it is not held; a tombstone clears content and search row | version |
| `message.deleted` | `messages` (tombstone), `reactions_summary`, `my_mentions`, `message_components`, `message_attachments`, `search_index` | version |
| `reaction.added`, `reaction.removed` | `reactions_summary` | seq |
| `pin.added`, `pin.removed` | `messages.pinned` | seq |
| `thread.created`, `thread.updated`, `thread.closed`, `thread.reopened`, `thread.moved` | `threads`, `thread_tags`, `search_index` (title); a new channel moves the stored messages, attachments, runs, read state, drafts and search rows along (`moveContent`); with `deleted_at` the removal (D-DEL-5) | version |
| `thread.moved_out` | everything of the thread (`removeTargets`) when it is still in the source channel, so the `thread.moved` before it (04 8.1) did not reach this device | seq |
| `space.created`, `space.updated`, `space.archived` | `spaces`; with `deleted_at` the removal, the undo reloads the structure (D-DEL-5) | version |
| `channel.created`, `channel.updated`, `channel.archived` | `channels` (`project_bound` included, R-DM-54), `channel_operators`; with `deleted_at` the removal, the undo reloads the structure (D-DEL-5) | version |
| `run.state_changed` | `runs` | version |
| `user.updated` | `principals` | seq |
| `agent.updated` | `agents`, `principals` | version |
| `read_state.updated` | `read_states` (`mergeReadState`), counters | version of the read state |
| `draft.updated` | `drafts` (not the echo of this device, not while typed here); one row per thread and per forum: a draft with another ID replaces the stored one of its target unless that one was written later (FIX-COMPOSER-DRAFT-LOST) | version under one ID, `updated_at` across IDs |
| `draft.deleted` | `drafts` (not while typed here), with the older drafts of its thread or forum | seq |
| `settings.updated` | `user_settings` (`deleted: true` removes the key) | version of the setting |
| `sidebar.updated` | `user_space_states` (`channel_order` included, M4-51; not the echo of this device) | version of the state |
| `sidebar_channel.updated` | `user_channel_states` (the own thread order of a channel, M4-51, its personal archive `hidden_at`, PROJ-ARCHIVE, and its personal pins `pinned_at` and `pinned_threads`, FEAT-PIN-CHANNELS; not the echo of this device) | version of the state |
| `notification_pref.updated` | `notification_preferences` | version of the preference |
| `quiet_hours.updated` | `quiet_hours_rules` (rules missing from the payload are deleted) | version per rule |
| `file.updated` | `files` | seq |
| `command.changed` | `commands` (`removed` deletes) | version |
| `instance.updated` | `instance` (reloaded with `getInstance`) | seq |
| `host.updated`, `terminal_session.changed`, `computer_session.changed` | none: announced on `hostEvents` after the commit (M4-36, the app reloads through REST; CU-07 for computer sessions) | version |
| `status.updated` | none: announced on `statusUpdates` after the commit (M7-21, the status view reloads `getStatus`) | seq |
| `agent_session.changed` | none: the thread announced on `agentSessionChanges` after the commit (issue 775, the session column reloads the sessions, costs and run count) | seq |
| `run.wake_changed` | `run_wakes`: the state and reason of a stored wake-up at once, then the thread's list reloaded with `listThreadWakes` after the commit when the thread is stored here (AR-08; the payload carries no label or condition) | seq; the reload by version |
| `access.changed` | `sync_state.permission_version`, removal, REST structure | seq |
| `session.revoked` | the whole database (wipe) | seq |

In memory: `typing.started` and `agent.presence_changed` (`EphemeralStore`), `run.updated`
(`onRunUpdated`, raw, also when truncated), `notification.created` (`notifications` of
`CatchUpListener` and `SyncEngine`), `host.presence_changed` (`hostEvents`, M4-36). Skipped, the cursor advances (no local table):
`access.expiring`, `agent.config_changed`, `agent.definition_changed`, `agent.followup`, `agent.hosting_changed`,
`agent.invocation`, `agent.wake_input`, `channel.settings_changed`, `command.invoked`,
`device.pending`, `gdpr.request_due`, `gdpr.request_updated`, `grant.changed`, `group.changed`, `import.progress`,
`interaction.created`, `run.cancel_requested`, and every type the catalogue does not know.

Host events (M4-36): `SyncEngine.hostEvents` (`HostEventsHub`) carries `HostChanged`
(`host.updated`: ID, version, state, connection, `key_changed`), `HostPresenceChanged`,
`TerminalSessionChanged` (ID, host, person, device, state, version, `close_reason`) and, from the
`access.changed` entries of kind `host`, `HostRemoved` and `HostAccessGranted`. Nothing of them
is stored and none carries content; the terminal stream never runs through the engine (15 8). `test/catch_up/catalogue_test.dart` holds
these sets equal to the catalogue.

### Ports and hooks

| Port or hook | Production (M4-17, M4-18, M4-22) | Tests |
|---|---|---|
| `Fetcher` | `ApiFetcher` over `api_client` (this package) with `client.sync.read_timeout` | `ApiFetcher` on a fake REST adapter with recorded responses |
| `LocalIdentity` | `AuthIdentity` over the `AuthSession` | `FixedIdentity` |
| `FileCacheEraser` | the file cache of M4-22 | a recording eraser |
| `DraftEditing` | the composer of the app | a switch |
| `onEcho`, `onRunUpdated`, `onLive` | outbox (M4-15), `RunStore.onRunUpdated` (M4-16), outbox start | recorders |
| `onWipe` | the app: its services let go of the database before the wipe after `4012` or `session.revoked` closes it (LDO/5) | none |

Notices on `notices`: `TargetsRemoved`, `DraftOverwritten` (from `applyDraftPutResult`, the
answer of `putThreadDraft` or `putChannelDraft`; the answer to an empty draft stores no row and
ends the stored draft of its target, and the answer to a draft stores no row while a send with
`clear_draft` for its thread or forum waits in the outbox), `Resynced`, `SignedOutNotice`. Counters: `countsOf(threadId)` and
`countChanges`, reset from each snapshot and `read_state.updated`, counted from `message.*` in
between (04 14).

## Outbox (M4-15)

`Outbox` is the one write path of the apps (15 1 principle 3, 04 13.2, 15 7.5). Every write is
stored in the table `outbox` of `local_store` before anything is sent, with its own UUIDv7: the
`client_msg_id` of a message, the `client_interaction_id` of an interaction, the
`Idempotency-Key` of every other write (04 5). The ID never changes on retry.

Life cycle of an entry:

| State | Meaning | Next |
|---|---|---|
| `pending` | stored, waits for its turn in its lane or for an entry it depends on | `sending` |
| `sending` | the executor runs | confirmed (row deleted), `waiting`, `failed` |
| `waiting` | backing off until `next_attempt_at` | `sending` |
| `failed` | refused for good, with the problem code and reason; after `412` also the `current` revision | edited, sent again with a new ID, or discarded by the person |

A refused `putReadState`, `putThreadDraft` or `deleteThreadDraft` without dependents does not
become `failed`: no view shows it, so the row is deleted and the refusal logged.

- One worker per FIFO lane sends the oldest entry and the next only after the response (04 13.2
  item 2). The lane is the thread, or the lane the executor names (`setting:<key>`,
  `message:<id>`, the client's `upload:<channel id>`, and `read:<thread>` for `putReadState` and
  the app's `markThreadUnread`, so a read state write in backoff never holds back a message);
  lanes run in parallel, bounded only by the HTTP client's connection limit. The draft writes
  (`putThreadDraft`, `deleteThreadDraft`, the app's channel drafts; registered with
  `endedByClearDraft`) stay in the lane of their thread or forum: storing a send with
  `clear_draft` drops the ones ahead of it that wait (also one in backoff), one in flight is
  dropped instead of retried when its answer asks for a retry, and a draft write that waits for
  its next retry lets the other entries of its lane go first (#1632). An entry goes no later than the oldest entry that waits for
  it, also through other lanes, so a replacement at the end of a lane never waits behind its
  own dependent.
- An entry with `depends_on` (a message after its uploads) waits until each of them is confirmed;
  a failed dependency keeps it waiting and visible with that reason (`blockedByCode`). One
  resolver (`dependencies.dart`) decides this for every path, over every stored entry: a row
  that leaves the table re-points every entry that names it (confirmed: dropped; retried or
  edited: its replacement; a dropped follow-up: what it waited for; discarded: dropped after
  its chain failed), and a dependency that is gone without a recorded confirmation is never
  taken as confirmed: the entry fails with `dependency_discarded` instead of going without it.
  `enqueue` resolves the IDs it is given through the replacements and confirmations of the
  running outbox; an ID gone before the outbox was created is unknown and fails the entry the
  same way.
- A change over several rows (a replacement and the delete of the failed entry, a failed chain
  and the delete of the discarded entry, the slots of the dependents and the delete of a
  confirmed entry) is one database transaction, so a process that ends between its steps
  leaves the rows as they were before it. `enqueue(request, local: ...)` runs the optimistic
  change of a local row in the same locked transaction as the entry, so both are stored or
  neither (#1278); a caller never opens its own transaction around `enqueue`, because the
  sender holds the outbox lock while it reads the database.
- `start()` sends (M4-17 calls it after `catchup.complete`, 04 13.4), `pause()` lets running
  requests finish and starts none. The first `start()` resets `sending` entries of an earlier run
  to `pending`; they are sent again with their stored IDs.
- `confirmByEcho(clientMsgId)` confirms an entry when its echo `message.created` arrives, also
  before the response (04 16.2); the late response then changes nothing.
- `watchThread(threadId)` streams the entries of a thread for the display; an entry in
  `waiting` for longer than `client.outbox_stuck_after` since it was written reports `delayed`
  ("Sending delayed"). `depth` streams the number of entries that are not final.
- Editing and deleting follow 04 13.3: an entry with `attempts == 0` is changed or removed in
  place; an attempted entry stays as it is and gets a follow-up `updateMessage` or
  `deleteMessage` that waits for it and receives its `message_id` and `version`; a failed entry
  edited or sent again becomes a new entry with a new ID, and the entries that waited for it
  wait for the new one (never sent follow-up edits behind it are dropped, the edit is newer).
  An edit holds the changed members and is merged into the stored payload. Discarding an entry
  fails every entry that waits for it, directly or through others (`dependency_discarded`).
  An entry the outbox writes itself (a retry, the replacement of an edit, a follow-up) never
  waits for an entry that failed with its chain (`dependency_discarded`); it waits for what
  that entry waited for. An entry that failed for its own reason (an upload) stays a
  dependency until the person retries or discards it.

Error classes (`classify`, docs/DECISIONS.md D-M4-15-1):

| Response | Class |
|---|---|
| `2xx`, `200` with `Idempotent-Replay: true`, `204` | confirmed |
| network error (also a TLS error), timeout, `5xx` except `503 setup_required`, `429`, `409 request_in_progress`, `409 file_not_ready` (a voice message whose file is still being checked, FIX-voice-send) | retry with full jitter between `client.outbox_retry_base` and `client.outbox_retry_cap`; `429`, `503` and `409 file_not_ready` wait `Retry-After` plus that jitter (`retryWait`) |
| `412 version_conflict` | conflict: `failed` with the `current` revision |
| `400`, `401`, `403`, `404`, any other `409`, `410`, `413`, `415`, `422`, `428`, `503 setup_required` | final: `failed` with code and reason |
| an error that is no transport error and no response (a bug in an executor) | final: `executor_error` |
| a kind without an executor | final: `no_executor` |

How a feature registers a write: an executor sends one entry through the generated client and
returns an `OutboxResponse` on `2xx`; it passes `ctx.extra` so `api_client` writes the
`Idempotency-Key`. `ctx.checkpoint(values)` keeps members in the entry's payload for its next
attempt (the upload keeps its session, so a retry resumes it); a null value removes a member,
and an entry that left the outbox meanwhile is not touched.

```dart
executors.register(
  'upload',
  (entry, ctx) async {
    final body = decodePayload(entry.payload);
    // ... call the generated API with extra: ctx.extra ...
    return const OutboxResponse();
  },
  lane: (entry) => 'upload:${decodePayload(entry.payload)['channel_id']}', // null: the thread
);
```

Registered by this package: `MessageOps.register` (`createMessage`, `updateMessage`,
`deleteMessage`, `addReaction`, `removeReaction`) and `PersonalOps.register` (`putReadState`,
`putThreadDraft`, `deleteThreadDraft`, `putMySetting`, `deleteMySetting`); the engine passes a
`PersonalWriteStore`, so the answer of `putReadState` and of `putThreadDraft` (with
`overwrote_newer`) is stored at once, and the app registers no second executor for them. M4-21 adds the
interactions and commands, M4-22 the uploads. An app registers its own writes with the
`registerExecutors` argument of `SyncEngine.create` (M4-19: `putMySidebarSpace` and
`createThread` of `apps/client/lib/sync/`; M4-51: `putMySidebarChannel`).

The sidebar counters (M4-19, 04 14): `CatchUpListener.countsOfChannel` returns the counts of
every thread of a channel the engine counts (the snapshot's `unread_threads`, read states and
message events name the channel), and `loadThreadPage` stores one page of
`listChannelThreads` (`openOnly`: only open threads) and returns the next cursor (the paging of
the post list).

The wake-ups of a thread (AR-08, 09 5.8.2): `CatchUpListener.loadThreadWakes` reads every page of
`listThreadWakes` (`Fetcher.threadWakes`) and replaces the thread's rows of `run_wakes` when the
thread is stored here; the thread view calls it when it opens, and `run.wake_changed` reloads the
list after its commit. A server before stage AR answers `404`, which changes nothing.

## Run documents (M4-16)

`RunStore` keeps the document (`run_document.v1`, API schema `Run`) of every focused run in
memory; run documents never go into the local database (docs/spec/15 5).

Client rule (docs/spec/04 11.3 item 4) per `run.updated` frame of a focused run, with `local`
the version of the held document:

| Frame | Result |
|---|---|
| `version` not newer than `local` | ignored |
| `snapshot` | replaces the document (04 11.3 item 3) |
| `base_version` equal to `local`, with `ops` | `applyRunPatch` applies the ops |
| anything else: a gap, a truncated frame (only `run_id` and `version`), no document yet, an invalid patch | refetch of the whole document; it replaces the local one only when newer |

While a refetch of a run is in flight, frames with ops of that run wait in a queue and run
through the rule again when it returns; frames not newer than the fetched version drop out. A
failed fetch keeps the last good document and retries on the next frame or `focus`. A fetch
that returns after `unfocus` or `onRunEnded` is ignored. `applyRunPatch` supports exactly
RFC 6902 `add`, `replace` and `remove` with RFC 6901 pointers, copies only the touched branches,
and throws `RunPatchError` for anything else; the store never applies a patch in part.

`watch(runId)` publishes at most one state per frame, the newest one (15 7.4). `RunDocument`
reads the live box fields of 09 5.4 (state, metrics, cost, plan, steps in `ordinal` order with
children, open subagents, current tool, follow-ups, `stall_warned_at`, times), the trigger kind
and `triggering_wake_id`, and the end state of 09 18.19.11 (`metrics.end_state`,
`metrics.wake_pending_until`; AR-08), and keeps unknown fields in `raw`.

Ports (no transport dependency):

| Port | Production implementation (M4-17) | Tests |
|---|---|---|
| `RunDocumentFetcher.fetchRun(RunId)` | `GET /api/v1/runs/{id}` (`getRun`) through `api_client`, decoded body | a fake that counts calls |
| `FrameTicker.requestFrame(callback)` | `SchedulerBinding.instance.scheduleFrameCallback` | a manual ticker |

Wiring by M4-17: the dispatcher of M4-14 passes the decoded payload of every `run.updated` to
`RunStore.onRunUpdated`; the focus manager calls `focus` and `unfocus` for the runs of focused
threads; `run.state_changed` to an end state calls `onRunEnded`, after which the collapsed row
comes from the table `runs`. A `Notifier` per run listens to `watch`.

## Composition root (M4-17)

`SyncEngine.create(...)` is the one place that builds and wires the parts; the apps never wire
them themselves (docs/DECISIONS.md D-M4-17-1).

| Part | Built from |
|---|---|
| REST client | `AuthSession.api` (the client of the session with its DPoP, refresh and step-up interceptors) |
| `GatewayConnection` | the transport, network, lifecycle and clock ports; gateway `wss://<host>/api/v1/gateway` from `baseUrl` |
| `CatchUpListener` and `Dispatcher` | the local database, `ApiFetcher` over the REST client |
| `Outbox` | `MessageOps` and `PersonalOps` on the REST client |
| `RunStore` | a fetcher on `getRun` and the `FrameTicker` |

Hooks: the echo `message.created` calls `Outbox.confirmByEcho` with `message_id` and
`version`; the catch-up's live signal (`catchup.complete`, or `ready` without a cursor) calls
`Outbox.start`, every disconnect `Outbox.pause` (04 13.4); `run.updated` goes to
`RunStore.onRunUpdated`, a `run.state_changed` to `completed`, `failed` or `cancelled` to
`RunStore.onRunEnded`; after a resync the focused runs that the new snapshot no longer lists
as active end too. A confirmed `createMessage` or `updateMessage` stores the returned message
at once (`CatchUpListener.storeConfirmedMessage`), so the entry is replaced before its echo
(04 13.2 item 6). `EngineFocus` joins the visible threads and the threads of focused runs
into the gateway focus, so `focusRun(run, thread)` both fetches the document and lets
`run.updated` arrive. `focusRun(run, thread, background: true)` (a run graph) and
`setBackgroundRuns(cards)` (the control room cards on screen) put the thread into
`background_thread_ids` instead; `setBackgroundRuns` returns the cards that got a place, and
`unfocusRun` drops only the kind of focus it names, so the live box and a run graph of one run
can hand over in either order (M4-39). `baseUrl` must be `https`; only `allowPlainHttpForTests: true` (the
headless tests and the app's test entry point) accepts `http` with a `ws` gateway
(D-M4-17-6).

## Live statistics stream (M6-16)

`StatsSubscription` (`GatewayConnection.stats`, `SyncEngine.stats`) carries the `stats.live`
subscription of the visualizations (docs/spec/25-visualization.md 5.1; docs/DECISIONS.md
D-M6-16-1 to D-M6-16-3):

```dart
engine.stats.updates.listen((u) => switch (u) {
  StatsLiveReceived(:final frame) => show(frame),
  StatsLiveEnded(:final code) => showProblem(code),
});
engine.stats.subscribe(spaceId: space); // subscribe() for the instance
engine.stats.unsubscribe();
```

- `stats.subscribe` goes out once when the connection is identified; after `ready` (a new
  gateway session) the wanted subscription is sent again, after `resumed` only a change made
  while disconnected, because the server restores its own (04 6.3).
- An `error` with op `stats.subscribe` clears the subscription, sends `stats.unsubscribe` (the
  server keeps an earlier subscription when it refuses a replacing one) and emits
  `StatsLiveEnded` with the code (`forbidden`, `not_found`, `feature_disabled`, `rate_limited`).
  A refused `stats.unsubscribe` is sent again after the next `resumed`, and a `stats.live` that
  arrives while nothing is wanted sends `stats.unsubscribe` again.
- The connection takes every `dispatch` of `stats.live` out before the session listener, so a
  frame never reaches the dispatcher or the local database; frames of another scope are dropped.

The app implements `LiveFrameSource` of `bothy_viz` over it (`apps/client/lib/viz/`).

## Fake server for integration tests (M4-17)

The fake server of the integration tests is its own member since issue #1639:
[`packages/fake_server`](../fake_server/README.md), the library `package:fake_server/testing.dart`.
This package lists it only under `dev_dependencies`; the headless tests in `test/scenarios/` run
the flows of 04 16 over `SyncEngine` against it, and `test/catch_up/access_on_created_test.dart`
and `test/snapshot_active_threads_test.dart` use its world.

## Layout

| Path | Content |
|---|---|
| `lib/sync_engine.dart` | the public library; every public symbol has a doc comment (`make lint`, `public_member_api_docs`) |
| `lib/src/*.dart` | the gateway connection: ports, `dart:io` transport, frames, states, close table, backoff, heartbeat, session, connection, focus, typing, listener (M4-13) |
| `lib/src/catch_up.dart`, `dispatcher.dart`, `appliers/`, `snapshot_applier.dart`, `fetcher.dart`, `gap_filler.dart`, `ephemeral_store.dart`, `sync_events.dart`, `isolate_decode.dart`, `wire.dart` | catch-up, dispatcher, appliers per resource group, REST reads, gaps, ephemeral store, notices and ports, decoding, the wire mappers (M4-14) |
| `lib/src/runs/` | `RunStore`, `applyRunPatch`, `RunDocument` and the ports (M4-16) |
| `lib/src/outbox/` | `Outbox`, the sender, `classify`, the backoff, the executor registry and the operations (M4-15) |
| `lib/src/engine.dart` | `SyncEngine`, `EngineFocus` (M4-17) |
| `lib/src/stats/` | `StatsSubscription`, the `stats.live` subscription (M6-16) |
| `test/connection/` | tests of the gateway connection, one per close code, with the fakes of `test/support/` |
| `test/catch_up/` | tests of the catch-up on the connection fakes, an in-memory store and recorded REST responses |
| `test/outbox/` | tests of the outbox on an in-memory database with scripted executors, a fake clock and a seeded jitter |
| `test/runs/` | tests of the run documents, fixtures of a document at versions 1 to 4 under `fixtures/` |
| `test/stats/` | the `stats.live` subscription on the connection fakes (M6-16) |
| `test/scenarios/` | the scenarios of 04 16 and the wiring of `SyncEngine`, headless against the fake |
| `test/` | tests, run by `make test` with coverage (`quality.coverage.dart_min_percent`) |

Run from the repository root: `make lint test coverage arch COMPONENTS=apps`. The API pages
come from `make docs` ([Dart API reference](../../docs/reference/dart-api.md)).
