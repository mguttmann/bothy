# fake_server

The fake server of the client tests (brief M4-17): gateway and REST of the server in memory,
with a world, fault injection, DPoP and contract checks, a scripted agent and the scenarios of
04 16. Test support only.

Status: built in M4-17 inside `sync_engine` and split into this member by issue #1639, so its
packages (`crypto`, `pointycastle`, `yaml`) are no runtime dependency of any app or package.
Kind: pure Dart package, a member of the Dart workspace at the repository root
(`resolution: workspace`, `publish_to: none`).

## Dependencies

Allowed members (docs/spec/15-client-architecture.md, 3.1; `tools/arch-check/rules.yaml`):
`auth`, `api_client`, `domain` (arrows of the diagram); the library imports only `domain`, the
fake's own tests drive it with `auth` and `api_client`. Further rules checked by `make arch`:

- no import of `package:flutter/`, `dart:ui` (rule 1).
- test support (rule 10): `package:fake_server/testing.dart` and `lib/src/testing/` are reached
  only from `test/` and `integration_test/` folders, and every other member lists `fake_server`
  only under `dev_dependencies` (`sync_engine`, `apps/client`).

## Usage

`package:fake_server/testing.dart` is the library: the headless tests of `sync_engine` and the
app tests from M4-18 on share one fake of the server (D-W-114). Start one per test:

```dart
final server = await FakeServer.start(
  options: const FakeServerOptions(
    timings: GatewayTimings(runPatchCoalesce: Duration(milliseconds: 40)),
  ),
);
final world = WorldSeed.standard(server.world); // Alex, Sam and the agent Robin
// point the client at server.baseUri (http://127.0.0.1:<port>, test builds only)
server.faults.dropResponseAfterCommit('createMessage');
// ... drive the client ...
expect(server.violations, isEmpty);
await server.stop();
```

It binds `127.0.0.1` with port 0, serves REST under `/api/v1/` and the gateway at
`/api/v1/gateway`, and holds no global state.

## World

`FakeWorld` keeps the instance and its sync epoch, people and agents, devices, sessions and
pairings, spaces, channels with the level of each principal, threads, messages with
`thread_seq`, the event log with a global `seq`, read states, drafts, settings and run
documents. Every write appends the events of 05 section 6 with a new `seq` and pushes them to
the connections that may see them. A message raises the `version` of its thread as the server
does (03 6.2) and writes no thread event, so a client's stored thread is behind after it;
`setThreadTitle` accepts an `If-Match` from the last title change on (`titleVersions`, 06 8
item 2, FIX-TITLE-EDIT-412). Test controls: `addPerson`, `addSpace`, `addChannel`,
`addThread`, `createMessage` (as any author), `setAccess` (writes `access.changed` as 04 8.2),
`approveDevice`, `expirePendingDevice`, `rejectPendingDevice`, `expirePairing`,
`revokeSession`, `revokeDevice`, `dropEventsUpTo` (retention), `changeEpoch`, `createRun`,
`setRunState`, `patchRun`, and the values `catchupPageSize`, `cursorAdvanceEvery` and
`catchupMaxEvents`. `WorldSeed.standard` builds the space "Team" with the channels `general`,
`support` and `private` (only Sam) and one thread each.

## Operations

`getDiscovery`, `loginWithPassword` (password and TOTP), `beginPairing`, `completePairing`,
`approvePairing`, `getDevice`, `approveDevice`, `refreshToken`, `logout`, `getMe`,
`getInstance`, `getSnapshot`, `listEvents`, `listSpaces`, `getSpace`, `listSpaceChannels`,
`getChannel`, `listChannelThreads`, `getThread`, `listThreadMessages`, `getMessage`,
`createMessage` (04 5.1 replay and `422 idempotency_key_reuse`), `updateMessage` (`If-Match`,
`412 version_conflict` with `current`, `410 message_deleted`), `deleteMessage` (idempotent
`204`), `addReaction`, `removeReaction`, `putReadState` (forward only, `400 validation_failed`
outside the messages of the thread, no event without a change; 04 14), `putThreadDraft` (an
empty draft deletes the stored one with `draft.deleted`),
`deleteThreadDraft`, `listMyReadStates`, `listMyDrafts`, `listMySettings`, `putMySetting`,
`deleteMySetting`, `getRun`, `cancelRun`, `retryRun` (09 5.7), `listThreadWakes`,
`cancelRunWake`, `setChannelAutonomousRuns` (AR-08); since M4-19 also `getMySidebar`,
`putMySidebarSpace` (the `fracindex` check of the server: a `sort_key` outside the fractional
index is `400 validation_failed` at `/sort_key`; since M4-51 with `channel_order`, a repeated
ID is `400 validation_failed` with `duplicate`), `putMySidebarChannel` (M4-51: the own thread
order of a visible channel, `sidebar_channel.updated`, a repeated ID `duplicate` at
`/thread_order`; PROJ-ARCHIVE: `hidden` sets or clears `hidden_at`; FEAT-PIN-CHANNELS: `pinned`
sets or clears `pinned_at` and `pinned_threads` replaces the pinned posts (a repeated ID
`duplicate` at `/pinned_threads`); an absent member keeps the stored value, a write that changes nothing gives no new version and no event; `getMySidebar` lists
the rows under `channels`), `listForumTags`, `createThread` (forum posts
only; without `first_message` `400 validation_failed` at `/first_message` with the reason
`required_for_forum_post`), `getBrandingLogo` (bytes of
`world.logo`, else `404`) and `listChannelThreads` with `state`, `tag_id`, `sort`, `limit` and
an offset cursor; and from M4-25 in `rest/self_handlers.dart` `listMyDevices`, `revokeDevice`,
`listMySessions` (with `current`), `revokeSession`, `updateMyProfile`, `createStepUpChallenge`
and `completeStepUpWithDeviceKey`; from M4-26 in `rest/admin_handlers.dart` the administration
of people (`listUsers` with `q` and `status`, `createUser`, `getUser`, `updateUser`,
`disableUser`, `enableUser`, `createEnrollmentCode`), their credentials (`getUserCredentials`,
`unlinkIdentity`, `revokePasskey`), devices and sessions (`listUserDevices`,
`listUserSessions`; `revokeSession` also for an owner), owners (`listOwners`, `addOwner`,
`revokeOwner` with `409 last_owner`) and groups (`listGroups` with `member_id`, `createGroup`,
`getGroup`, `updateGroup`, `deleteGroup`, `listGroupMembers`, `addGroupMember` with
`expires_at`, `removeGroupMember`). These ask for the step-up through `ActionCatalog`: the
`step_up` value of the operation's `x-authz-action` in `docs/spec/actions.yaml`
(`server.stepUpOf(operationId)`, `server.actionOf(operationId)`); `createUser` and
`createEnrollmentCode` answer a replay with `409 conflict` and `reason: one_time_secret`
(06 7). The world has `disablePerson`, `addPasskey`, `addIdentity`, `groups`, `groupMembers`
and `i1OnEnable` (people whose `enableUser` answers `409 i1_violation`). From M4-29
`rest/audit_handlers.dart` serves `listAuditEvents` (the filters of the operation, newest first,
an offset cursor), `exportAuditEvents` (NDJSON of the contiguous `seq` span of the range) and
`verifyAuditChain` over `server.audit`, a `FakeAuditLog` whose rows a test adds with `add` and
breaks with `tamper(seq)`; all three are owner actions with the catalogue's step-up. The world has `addForum`, `addForumTag`, `closeThread` and
`putSidebar`; a new message in a closed thread reopens it (`thread.reopened`, 01 6.1). From
M4-22 `rest/file_handlers.dart` serves the files of 12 over `FilesWorld` (`world_files.dart`):
`createUpload` with the part plan of `world.fileSettings.partBytes` (`mode` `direct` or
`presigned`; presigned parts go to `PUT /objectstore/<file_id>/<n>` without `Authorization`,
recorded in `server.objectStorePuts`), `uploadPart` with the length and `Content-Digest` checks
and `part_conflict`, `getUpload` with the confirmed parts, `completeUpload` with the SHA-256
check and the scan (the type is detected in the scan, as on the server), `abortUpload`, `getFile`, `downloadFile` and `downloadThumbnail` with the
headers of 12 9.3 (`Repr-Digest`, one byte range), `createFileTicket` (a ticket download needs
no DPoP and answers `404` for another file, variant or a revoked session),
`getTranscript`, `requestTranscription` and `deleteFile`. `world.fileSettings` holds the
faults: `abortAfterParts` (the next part answers `503 unavailable` once), `holdScan` (the file
stays "being checked" and answers `409 file_not_ready` until `world.finishScan(id)`; as on
the server, a clean image first gets a `file.updated` with `upload_state` `pending` and then one
with `complete` and its thumbnails, and an attached file's event names the thread of its
message, FIX-scan-state-stale), `scanResult` (`infected`: "blocked", `error`: "Check failed",
both `409 file_blocked`), `wrongDigest` (a damaged
`Repr-Digest`) and `transcriptionMode`. `world.addReadyFile` seeds a checked file,
`world.setTranscript` reports a transcript, `world.cleanupUnattached` runs the cleanup row
"Never attached" of 12 12 (a completed, unattached file that no draft of its uploader names in
`file_ids` goes once the clock is `file.unattached_ttl` past its completion; tests move the clock
first), `world.limits` is what `getInstance` reports, and
`createMessage` attaches `attachment_file_ids` by the rules of 12 10 (`409 conflict` with
`file_not_attachable`); a voice message answers `409 file_not_ready` with `Retry-After` or `409
file_blocked` until its file is ready, as the server does (12 8.1). Other
writes of an operation that declares `Idempotency-Key` repeat their
stored answer with `Idempotent-Replay: true` (04 5.2, 06 7): a key that is not a UUIDv7 is
`400 validation_failed` (`#header/Idempotency-Key`), and only a `2xx` or a final error (`400`,
`403`, `404`, `409`, `410`, `412`, `413`, `415`, `422`) is stored, as the server's stage does. Later tickets add operations with `server.handle(operationId,
handler)` in their own `rest/` file (D-M4-17-2). Gateway: `hello`, `identify`, `resume`,
`ready` with the snapshot, catch-up in pages with `cursor` frames, `catchup.complete`,
`resync_required` for `epoch_changed`, `retention`, `too_far_behind` and `cursor_ahead`, live
delivery by visibility at delivery time, `heartbeat_ack`, `reauth`, `focus` (with `error`
`validation_failed` above `sync.max_focused_threads`; `background_thread_ids` get run documents
and `run.updated` but no typing, both lists share the limit), `typing.started` to other focusing
connections, coalesced `run.updated` with the whole document on focus, one connection per
device (`4017`) and the close codes of 04 6.4 for the session checks.

From M4-28 `rest/agent_handlers.dart` serves the agent administration of screen A5:
`listAgents`, `getAgent` (the card of `FakeWorld.agentJson` with the warnings of 10 8; the fake
counts `billing.mismatch_alert_after` as one heartbeat), `setAgentBillingMode` and `setCredentialHolder`
(`If-Match`), `setAllAgentsBillingMode` (all or nothing, BR-08) and the agent tokens
`listTokens`, `createToken` (secret of ADR 0061, shown once) and `revokeToken`. Tests build
agents with `world.addAgent`, operators with `setSpaceOperator` and `setChannelOperator`, and
reported values with `agentHeartbeat`; an agent added with `addPerson` alone gets the defaults.
`FakeI1Guard` checks I1 (10 5.4) after every change of these handlers and of `createGrant`,
`addGroupMember` and `addOwner`: a violation restores everything and answers `409 i1_violation`
with `conflicts`; `resolve_i1` switches the listed agents to `organization` first, and all audit
rows of the request share one `correlation_id` (10 11, BR-07). `previewGrant` reports a
violation as `invariant_violations`. The trigger set is simplified: no thread operators, and a
space's default operator serves all its channels.

From M6-07 `rest/hint_handlers.dart` serves the read-only lists "Permission hints"
(`listPermissionHints`) and "Expiring soon" (`listExpiringAccess`) of `access.hints.read`, a
small model of the server's `internal/authz/app/hints.go` and `expiring.go` with the same order,
scope (instance for owners, a space with `manage`) and labels; the world's
`expiryReminderLead` is `authz.expiry_reminder_lead`. Simplified: no project bindings or dev
environments (so `trigger_blocked` names only `sr2`), no apps (only agent tokens) and an offset
as cursor.

From M4-30 the world decides hints as 13 says, in `world_notify.dart`. Preferences are set
directly with `setNotificationPref(userId, targetKind, targetId, level, mutedUntil:)` and
`deleteNotificationPref` (setup steps without events). Since M4-33 `rest/notify_handlers.dart`
serves `listMyNotificationPreferences` (pages of `api.page_size_default`, `searchSettings.listPageSizeDefault`, with an offset as cursor), `putNotificationPreference` and
`deleteNotificationPreference` (`notification_pref.updated` per row, an equal write keeps the
version, `409 conflict` with reason `target_archived`), the quiet hours operations (`world.quietHoursRules`, the
complete list in `quiet_hours.updated`; stored, not evaluated) and `exportChannel` (NDJSON of the
channel's messages in the range, read access, the capability `export` and the step-up of
`export.channel`); a person's message in a thread with `kind = thread` follows it at `all`
(13 3.2). `effectiveLevel(userId, threadId)` follows 13 3.1: the own
preference for thread, channel and space, the channel's `default_notification_level`, `all` in a
DM channel, the setting `notify.default_level`, then `world.userDefaultLevel`; a selected
preference with `muted_until` in the future is `mute`. `notify(messageId)` picks the recipients of
13 2 (active people who see the channel, never the author, nothing for `silent`, `import` or
`system`) with the kinds `message`, `mention` and `dm`, and sends each hint as the ephemeral
`notification.created` with the preview of the recipient's `notify.preview_mode` (or
`world.defaultPreviewMode`; `excerpt` cut to `world.previewMaxChars`) only to the live gateway
connections of the recipient's active devices (13 4.6). `world.notifications` records the hints,
`world.notificationSkips` the refusals (`level`, `no_route`); `world.quietHours` lists the people
inside quiet hours (no quiet hour rules), and `world.notifyOnMessages` makes `createMessage`
decide for every new message (off by default). `world.requestHintAcks` marks the hints of
`mention` and `dm` with `ack_requested` (13 4.7), and the gateway records every
`notification.ack` in `world.hintAcks` (no reply). Simplified: no runs, no bundling, no pushes,
so no fallback push either.

The live statistics (M6-16): `stats.subscribe` and `stats.unsubscribe` on the gateway with the
denials of 25 5.1 (`forbidden`, `not_found`, `feature_disabled` when
`world.statsLiveEnabled` is off); the subscription lives in the gateway session, so `resume`
restores it and `identify` starts without one (`FakeGatewayConnection.statsSubscription`). The
fake builds no frames: `gateway.sendStatsLive(frame)` sends one `stats.live` (for example a
fixture of `bothy_viz`) with the scope of each subscription and returns how many connections it
reached; `gateway.endStatsSubscriptions(person)` ends them with one `error` as a lost
`stats.read` does. `getStatsLive`, `getStatsTimeline`, `getStatsSlo` and `getStatsBackends`
answer the body stored in `world.stats` under their operation ID, else an empty one. `getStatsTimeline` refuses a range whose ends are not full minutes or that is longer than
`world.statsTimelineMaxRange` with `400 validation_failed`, as the server does.

## Faults

`server.faults` is a `FaultPlan`, a queue of rules matched in order and fully deterministic
(D-M4-17-3): its only clock is the world's (`FakeWorld.now`), and only `delay` waits real
time:

| Fault | Effect |
|---|---|
| `onRequest(op, status:, code:, retryAfter:, times:)` | answers `409`, `410`, `412`, `429` (with `Retry-After`), `5xx` or any problem instead of the handler |
| `rateLimit(ops, burst:, refill:, now:)` | one token bucket over the operations `ops`, as one rate-limit class of one principal: without a token `429 rate_limited` with `Retry-After` in whole seconds, at least 1; `limited` counts the refusals; the tokens refill by `FakeWorld.now` unless `now` is given |
| `dropResponseAfterCommit(op)` | stores the write and appends its events, then closes the connection before the response (04 16.2) |
| `holdResponse(op, times:)`, `releaseResponses()` | stores the write, then holds the response until the release (`heldResponses` counts them), the REST side of `holdDispatches` |
| `delay(duration, operationId:)` | holds the response after the handler ran, for real time: only for a client that measures real time (a receive deadline, a UI timer); anything else uses `holdResponse` |
| `closeGateway(code, reason:)` | closes every gateway connection with any code |
| `duplicateNextDispatch()` | sends the next `dispatch` twice |
| `resyncRequired(reason)` | answers the next catch-up with `resync_required` |
| `revoke(deviceId:)` | closes the device's connections with `4012` and revokes its sessions |
| `holdDispatches()`, `releaseDispatches()` | holds live delivery, as a slow gateway does |

`server.disconnect(deviceId:)` ends connections without a close code (a lost network).

## Checks

DPoP (08 7.3): ES256 signature with the header `jwk`, `typ`, `htm`, `htu` (the fake's origin
plus the path; the gateway's `http` form), `ath`, `iat`, `jti` reuse and the bound key; a
missing or stale nonce answers `401 use_dpop_nonce` with `DPoP-Nonce`, any other failure
`401 invalid_dpop_proof`; the gateway closes with `4004`. Contract (D-M4-17-4): every request
body and the path, query and header parameters of every request are validated against
`docs/api/openapi.yaml` (a violation answers `400 validation_failed` with the pointer, `#path/`,
`#query/` and `#header/` for parameters as the server; a missing required `DPoP` header is
`401 invalid_dpop_proof`), every response and every frame the fake sends against `openapi.yaml`
and `asyncapi.yaml`, every client frame too (a violation closes with `4002`), and the JSON
frames of the terminal stream (`hello` before it is sent; an `identify` that breaks
`terminal.identify` closes with `4002`, as the server does). A problem answer must use a code of
`x-problem-codes` with exactly its status, repeat status and code in `status` and `type`, and a
`4xx` must be listed by the operation (only a `5xx` falls to `default`); the statuses the server
answers although the contract misses them are listed in `undocumentedServerStatuses`
(`rest_fake.dart`; today `addOwner` `404`, `cancelRun` `409` and `createGrant` `404`), and a test fails once the contract lists one. A
handler that plays a server without the operation throws `FakeUnknownRoute` (an unknown path,
outside the operation's contract). The validator checks the keywords and formats of
`ContractSchemas.checkedKeywords` and `checkedFormats` and ignores only the annotations;
`contract_test.dart` fails as soon as `docs/api/` uses any other keyword or format. All
violations land in `server.violations`. The validator (`ContractSchemas`) reads the
documents once per isolate, walking up from the working directory. Where no `docs/api/` is
above it (the app under test in the macOS app sandbox, M4-18), it uses the copy compiled into
`lib/src/testing/contract_documents.g.dart`; `make contract-documents` writes it and
`make codegen-check` fails when it differs from `docs/api/` (D-M4-18-17).

## Scenarios

`scenarios.dart` holds the flows of 04 16 as functions over a `ScenarioClient`:
`scenarioSendOnline` (16.1), `scenarioSendOffline` (16.2), `scenarioCatchUp` and
`scenarioResync` (16.3), `scenarioAccessRemoval` (16.4), `scenarioAgentRun` (16.5, with a
`ScriptedAgent` whose steps come from an `AgentScript`). `packages/sync_engine/test/scenarios/` runs
them over `SyncEngine`; M4-18 implements `ScenarioClient` over the app (D-M4-17-5).

## Conformance with the real server

The fake copies rules of the server by hand. A rule with a scenario file in
`test/fixtures/conformance/` is held equal to the real server
(docs/decisions.d/AUD-pkg-sync-engine-01.md):

- A file names the requests of one rule (`as`: `alex` or `sam`, method, path below `/api/v1`,
  body), for each observed step the JSON Pointers into the answer to record (`observe.body`),
  the event types of the rule (`events`) and the pointers into their envelopes
  (`event_fields`). A step without `observe` prepares the world and must answer `2xx`.
  Placeholders: `{alex}`, `{sam}`, `{space}`, `{channel}`, `{thread}` for the IDs of the world
  (both people with `write` on one text channel and a thread of it; on the server also the
  capability `upload`, which the fake does not check) and `{uuid:<name>}` for a UUID that is new
  in every run and the same for every use of the name. `capture` of a step names members of its
  answer (placeholder name to JSON Pointer) that later steps use as `{name}`, such as the file of
  an upload or the ETag of a part; inside a JSON body a filled value is escaped as a string member.
  `raw_body` sends a text as `application/octet-stream` with its `Content-Digest` (the part of an
  upload). The world of both sides holds the scan of a completed upload: the server's has no
  clamd, so the type stays `application/octet-stream` and the state `pending` until the scan.
- `expect` of a step is what the real server showed: the status, the problem code with its
  reason and its field errors, the picked members and the events of the rule's types the step appended, in
  order. `TestFakeConformance` of `services/server/test/fakeconformance` records it from the
  server of the tree and fails when the server answers differently
  ([README](../../services/server/test/fakeconformance/README.md)).
- `test/conformance_test.dart` sends the same requests to the fake and fails with
  the steps in which the fake differs.

A new rule, or a rule of the fake that is changed: write the scenario file without `expect`,
record it with `go test -tags contract_validate ./test/fakeconformance/ -update-conformance` in
`services/server`, then
make the fake pass. Held today: `read_state_advance` (`putReadState`, R-SY-13),
`thread_draft_put` (`putThreadDraft`) and `file_upload_attach` (V3-90: `createUpload`,
`uploadPart`, `completeUpload`, a draft with `file_ids`, `createMessage` with
`attachment_file_ids` and its refusals `file_not_attachable`, `deleteFile` with `file_attached`,
`getFile` of a deleted file). Every other rule below is a copy no test compares with
the server; the form covers REST requests and durable events, not gateway frames.

## What the fake simplifies

- Permissions: visibility, the level per channel, the `manage` capability
  (`grantCapability`) and the grants and groups of the administration handlers; no scopes;
  no rate limits unless injected. Administration: an owner may do everything, anybody
  else gets `403 forbidden` with `owner_only` outside the own person; lists have no paging;
  members do not expire by time. Step-up (M4-25): `approveDevice`, `approvePairing`
  and `revokeDevice` answer `401 step_up_required` until the session confirmed with its
  `step_up` key (`createStepUpChallenge`, `completeStepUpWithDeviceKey`, ES256 signature over
  `challenge` and `sid`) within five minutes; a pairing code without an open pairing ends that
  confirmation; no failure counting (`auth.step_up_fail_limit`). A `401` is never stored as the
  answer of an `Idempotency-Key`, so the repeat after a step-up runs the operation.
- Identity: a fixed TOTP code per person; a password login gives an active device unless the
  person has `newDevicesPending`; access tokens are unsigned JWS-shaped strings the fake
  recognizes by value; nonces are counters (current and previous accepted) instead of HMAC
  windows; only `ES256` proofs; no refresh token reuse detection beyond rejecting unknown
  tokens with `401 session_revoked`.
- Gateway: no heartbeat timeout (`4009`), no `reauth_required`, no `identify` timeout, no
  outbound queue limit (`4014`); catch-up runs synchronously, so no live event interleaves.
- Deletion (`world_deletion.dart`, `rest/deletion_handlers.dart`, 01 6.18): `deleteSpace`
  (an owner), `deleteChannel` (`manage`; `trash_project_folder` needs a project binding, an
  owner and an ok `world.projectFolders[channel]['trash_check']`, and sets `trash_state`
  `requested`) and `deleteThread` (`write` and creator or `manage`; not a main thread, not in an
  archived or read only channel) with their restores and `get*Deletion`; the step-up follows the
  action catalogue. Deleted items leave the lists and the snapshot, a deleted thread answers
  `404`, and the restore after `world.deleteUndoWindow` answers `409 conflict` with reason `undo_window_passed`.
  Simplified: no purge after the window, no `access.changed` for the rights change, no run
  cancellation, no runner hand-off of the folder.
- Events: `agent.invocation` and the agent consumer side are not modelled; `typing.stop` has no
  effect. The catalogue types the fake never emits are the list `neverEmitted` of
  `test/event_coverage_test.dart`, each with its reason; the test fails on a new
  type and on a listed type that is emitted now. `user.updated` follows every change of a
  person (`createUser`, `updateUser`, `disableUser` and `disablePerson`, `enableUser`,
  `addOwner`, `revokeOwner`, `updateMyProfile`), `agent.updated` every change of an agent row
  (the I1 guard's kept changes, `createAgent`, `setAgentToolClass`, `setAgentHost`,
  `disableAgent`, `putAgentDefinition`; `world.agentUpdated` for a test), the ephemeral
  `agent.presence_changed` a heartbeat (`agentHeartbeat`) that changes state or reported mode,
  `device.pending` a login that registers a pending device, and `world.instanceUpdated(keys)`
  stands in for the instance settings writes the fake does not have.
- Contract check: response headers (`ETag`, `Retry-After`, `Correlation-Id` and the like), the
  binary frames of the terminal stream and the `application/octet-stream` and NDJSON bodies are
  not validated. A handler that throws anything but a `FakeProblem` answers
  `500 internal_error` and adds a line to `violations`.
- `cancelRun` ends the run at once with `cancelled`.
- Wake-ups (AR-08, `world_wakes.dart`, `rest/wake_handlers.dart`; 09 5.8): `listThreadWakes`
  (every wake-up of a thread the caller sees, newest first, one page), `cancelRunWake` (the
  wake-up's person or `manage`; an ended one answers itself) and `setChannelAutonomousRuns`
  (`manage`, `If-Match`, `409 conflict` `dm_channel`). A test makes wake-ups with
  `world.addWake`, ends them with `endWake` (the note of 09 5.8.4 with origin `system` and the
  text of `domain.WakeNoteText`), fires them with `fireWake` (a wake run with
  `triggering_wake_id`), posts a cap note with `autonomyNote` and removes the switch of every
  channel with `withoutAutonomousRunsSwitch` (a server before stage AR); each change appends
  `run.wake_changed`. Not modelled: the job `runs.wake_due`, the checks of 5.8.3, the caps and
  agent callers.
- `retryRun` knows no thread operator rule (09 3.4 step 4a); `operator_not_in_channel` is scripted
  with `faults.onRequest`.
- Computer use (CU-07, `rest/computer_handlers.dart`, `world_terminal.dart`):
  `listComputerSessions`, `stopComputerSession` and `disableComputerDevice` for owners only
  (`403 forbidden` with `reason` `owner_only` otherwise); `getHost` and `listHosts` add `computer`, `computer_listed` and
  `computer_disabled_generation` for owners, `host.updated` never; tests open a session with
  `FakeWorld.openComputerSession` and report the helper with `reportComputer`. The engine turns
  `computer_session.changed` into `ComputerSessionChanged` on the host event hub, without a
  table.
- Cloud agents (CA-19, CA-20, `rest/cloud_handlers.dart`, `world_cloud.dart`; 28 16, 17): every
  operation an owner's app calls, for owners only; a test puts accounts, sessions, log entries
  and reporting apps into `world.cloud`, and `world.cloud.offered = false` plays a server before
  stage CA. `listApps` answers the reporting apps alone. Not served: `submitCloudReport` and
  `getRunCloudPlace`.
- Terminal (M4-36, `rest/terminal_handlers.dart`, `terminal_stream_fake.dart`,
  `world_terminal.dart`): `listTerminalSessions`, `getTerminalSession`, `openTerminalSession`
  (a grant `terminal`, the assignee, an own session user the host reports, a known profile and
  for `claude` an index into the own working directories, a connected host, a fresh step-up that
  the opening consumes), `attachTerminalSession` (a fresh step-up except from the same device
  and login session within `world.terminal.quickReattachWindow`; an attach from another device
  closes the open stream with `4103`) and `closeTerminalSession`. The stream endpoint
  `/api/v1/terminal/sessions/<id>/stream` sends `terminal.hello` with the DPoP nonce, checks
  `identify` (token, proof with the HTTPS form of the stream URL, the device of the session) and
  relays the binary messages to `world.terminal.hostLink` (`FakeTerminalHostLink`, the app's
  tests connect the `FakeHost` of `terminal_ui/testing.dart`); without a link it closes with
  `4102`. A revoked grant appends `access.changed` with the host in `removed` and ends the
  person's sessions there with `4100` and `access_revoked`; `addTerminalHost`, `hostUpdated`,
  `setHostConnected` and `world.terminal.closeStream` build the hosts and give the events and
  close codes on demand. Simplified: no limits per host, no idle or maximum duration, tokens are
  plain strings that only the in-process host checks.
- Search (M4-23, `rest/search_handlers.dart`): `search` matches every word of `q` as a word
  prefix, case-insensitive, in message texts, thread titles, file names and transcripts (a
  transcript match is a file hit; a file hit carries the attached form of the file without
  `scope_channel_id` and names `thread_id` and `message_id` of the message it is attached to,
  as the server does); the score is the number of matched words, ties newest first;
  the agent filter uses the thread's operator, else the channel's; the cursor is base64url JSON
  with a hash of person, query, type, sort and filters. `searchThreadTitles`, `listMyMentions`,
  `listActiveRuns` and `listRunHistory` (finished runs, newest end first, with the filters
  `space_id`, `agent_id` and `state`) follow the API with visibility only. The limits (`queryMaxChars`,
  `maxCandidates`, `prefixMinChars`, page sizes) lie in `world.searchSettings`, so a test can
  lower them.
- Agent interface (M4-21, `rest/agent_ui_handlers.dart`, `world_agents.dart`):
  `createInteraction` checks visibility, the level `trigger`, the state and expiry,
  `required_capability` and `restricted_to` (owners pass) and applies the single-use rule, but
  delivers nothing to the agent; `listChannelCommands` lists the commands of agents that see the
  channel (no guest rule, no app commands), the operator's first; `autocompleteCommand` answers
  from the suggestion function a test registers; `invokeCommand` records the invocation;
  `listThreadRuns`, `getThreadCosts` (no tokens), `listAgentSessions`, `resetAgentSession` and
  `bindAgentSession` follow the API with visibility and the level `trigger`. `ScriptedAgent`
  posts cards, waits for an interaction, a follow-up or a gate of the test as an event (the
  `AgentScript.pause` before each step only paces the run), and writes the live box anchor
  with `anchors: true`; `world.resolveMentions` resolves `@handle` tokens like the server.
- Snapshot: `unread_threads` and the read state's `mention_count` are computed (messages of
  others after the read position, not deleted); `sidebar` and `sidebar_channels` (M4-51) hold the
  person's rows of the visible spaces and channels; `agents` holds the presence of every agent
  that `listAgents` lists. `active_threads` holds per visible channel the open threads of kind `thread` with
  an active run or unread, then the newest others up to 20 (`snapshotThreadsPerChannel`; no
  activity window). Every channel carries `project_bound`; `setProjectBound` creates or deletes a
  binding as the server does: the flag, a higher `version` and `channel.updated` (R-DM-54).
  `createSpace` and `createChannel` (`world_structure.dart`) create a space or channel with
  `space.created` and `channel.created` as the server does: the payload carries only the object,
  no level and no capabilities, and the creator gets no `access.changed` (FIX-access-on-created).
  `requestsOf(operationId)` counts the REST requests, for example `listChannelThreads` and
  `getThread`.

## Layout

| Path | Content |
|---|---|
| `lib/testing.dart`, `lib/src/testing/` | the fake server: world, gateway, REST with one handler file per group under `rest/`, DPoP check, faults, scripted agent, contract validator, seed, scenarios (M4-17) |
| `test/` | the fake's own tests: contract, DPoP, idempotency, faults, and `conformance_test.dart` over the scenario files of `test/fixtures/conformance/`, which the real server records; run by `make test` with coverage |

Run from the repository root: `make lint test coverage arch COMPONENTS=apps`.
