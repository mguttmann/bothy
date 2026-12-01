# Module `chat`

Status: spaces and the sidebar (M1-52), channels and forum tags (M1-53), operators with I1 (M1-54), threads (M1-55), moving threads (M1-62), channel behaviour with agent configuration (M2-02) and the project binding with readiness (M2-03) built; `createThread` is built in `messaging` (M1-56); `Threads.InfoForShare` for the read states and drafts of sync (M1-61); `Threads.Counters` for the unread counters of the snapshot of sync (M1-63); `ActiveThreads` and `Channel.project_bound` for the snapshot and the sidebar (M2-52); `Threads.UnreadCandidates` for the badge of notify (M3-19); `SearchReads` for the search coordinator (M3-14).
The normative source is [docs/spec/02-architecture.md](../../../../docs/spec/02-architecture.md); if this file differs, the chapter applies.

## Purpose

Spaces, sidebar state, channels with behavior, skills, project binding, DM participants, forum tags, threads with thread sequence.

## Code

- `internal/chat` (`chat.go`): the port. `Structure` with its space and sidebar part (M1-52):
  `ListSpaces`, `GetSpace`, `CreateSpace`, `UpdateSpace`, `MoveSpace`, `ArchiveSpace`,
  `PutSidebarSpace` and `ListSidebarStates` (for `getMySidebar`, M1-61), `PutSidebarChannel` and
  `ListSidebarChannelStates` (M4-51); the DTOs `Space`,
  `SpaceView`, `SidebarState`, `Precondition` (the parsed If-Match) and one command per body; the
  in-transaction event `SpaceArchived{SpaceID}`; `Register` declares the durable events
  `space.created`, `space.updated`, `space.archived` and `sidebar.updated`.
- `domain/`: the space entity (every change bumps `Version` once), the checks of name
  (`SpaceName`: trimmed, not blank, at most `space.name_max_chars` Unicode characters, SEC-IN-4),
  colour and icon (keys of `kernel/designkeys` only), reason, and the sidebar key rule
  (`SidebarKey`). `domain/fracindex`: `KeyBetween(a, b)` and `Valid(key)` of the base-62
  fractional index with integer part (docs/DECISIONS.md M1-52/2).
- `app/`: `Service`, one use case per operation, and the outgoing port `Store`. `Config` binds
  `space.name_max_chars` (`wire.ChatConfig`).
- `adapters/postgres/`: `queries/spaces.sql` and `queries/sidebar.sql`, the sqlc output in
  `sqlcgen/` (entry in `services/server/sqlc.yaml`) and `Repository` (implements `app.Store`).
  Locks and writes run only inside a unit of work; a taken name is `409 conflict` on `/name`, no
  error carries SQL text, constraint names or values.
- `adapters/httpapi/`: `Spaces`, the handlers of `listSpaces`, `createSpace`, `getSpace`,
  `updateSpace`, `moveSpace`, `archiveSpace`, `putMySidebarSpace` and `putMySidebarChannel`
  (M4-51); `ETag` from `version` on
  `getSpace` and `updateSpace`.
- `adapters/authzsource/`: `Source`, the space and channel part of `authz.StructureSource`
  (`Space`, `SpaceArchived`, `Spaces`, `SpaceDetails`; since M1-53 `Channel`, `Channels`,
  `ChannelsOperatedBy`, `ChannelDetails`; the details read all ids in one statement
  (`SpacesByID`, `ChannelsByID`) and `ChannelsOperatedBy` filters in SQL, audit srv-chat-14; with
  `Archived` set for an archived channel and for every
  channel of an archived space; since M1-54 `ServedTargets`, since M1-55 `Thread`); `wire.NewStructureSource`
  joins it with the empty dm part until V3.
- Migrations `00023_chat_spaces.sql` (`spaces`, `user_space_states` exactly as 03 section 4.5,
  sort keys `COLLATE "C"`, and `grants.target_space_id -> spaces(id)` `NOT VALID`) and
  `00024_grants_space_fk_validate.sql` (validates it). `bothy_app` may read, insert and update
  `spaces` and also delete `user_space_states`.

## The use cases (M1-52)

| Operation | Action | Rights change | Event |
|---|---|---|---|
| `listSpaces` | `space.read` (Scope, then per item in filter mode) | no | |
| `getSpace` | `space.read` | no | |
| `createSpace` | `space.create` on the instance (owner) | no | `space.created` |
| `updateSpace` | `space.update` (`manage`), If-Match | no | `space.updated` |
| `moveSpace` | `space.reorder` on the instance (owner) | no | `space.updated` |
| `archiveSpace` | `space.archive` (owner, step-up) | yes (target: the space) | `space.archived` |
| `putMySidebarSpace` | `sidebar.update` (self and read, people only) | no | `sidebar.updated` (self) |
| `putMySidebarChannel` (M4-51) | `sidebar.update` on the channel (self and read, people only) | no | `sidebar_channel.updated` (self) |

- Visibility (07 section 4.3): `read` on the space or on one of its channels; a missing and an
  invisible space give the same `404`. `listSpaces` filters in SQL with
  `archived_at IS NULL AND ($all OR id = ANY($visible))` from `Scope` (all spaces for owners and
  instance-wide readers, built per request, so a new space needs no new rights version), then
  authorizes each row. `SpaceView` reports the effective level and capabilities from
  `authz.RightsQuery`; a space seen only through a channel reports `read` and none.
- Global order: create inserts after `after_space_id` or at the end, move after `after_id`,
  before `before_id` or at the start; both fields, the space itself and an unknown or archived
  target are `400` on the field. Create and move take the order lock (an advisory lock, then
  every space that is not archived in ascending id) and a move writes exactly its own row
  (docs/DECISIONS.md M1-52/3).
- Archive (07 section 4.5): final; only the restore of a deletion lifts the archive the deletion
  set (FEAT-delete-spaces-chats). A first unit authorizes and answers an archived space without
  a write (`no_change`); a second unit, a declared rights change with the space as target, sets
  `archived_at`, bumps the version, publishes `SpaceArchived` and appends `space.archived`. authz
  caps every level in the space at `read` (owners included) and writes `access.changed` with the
  space in `changed` at `read` for everyone whose level was above. `updateSpace` and `moveSpace`
  answer an archived space with `409 conflict`; `getSpace` still answers it.
- Sidebar (04 section 14): agents and apps get `403 forbidden` (reason `subject_kind_not_allowed`); `collapsed` is
  required, `sort_key` must be a fractional index key, `use_global_order` removes the personal key
  and excludes `sort_key`, neither keeps the stored key. The row is upserted with version + 1 and
  the caller's device; `sidebar.updated` goes to the caller without `resource.version` (04
  section 2.2 rule 3).
- Audit: one allow entry per mutation of a space (`changed_fields`, `reason`); the sidebar is not
  audited.

Rulings: docs/DECISIONS.md M1-52.

### Personal sidebar order (M4-51)

- `putMySidebarSpace` takes an optional `channel_order` (`SidebarPutCmd.ChannelOrder`): absent
  keeps the stored list, a list replaces it, an empty list stores NULL (the default order); the
  answer, `sidebar.updated`, the snapshot member `sidebar` and `getMySidebar` carry it, absent for
  NULL. Migration `00085_chat_sidebar_order.sql` adds `user_space_states.channel_order` and the
  table `user_channel_states` (grants as `user_space_states`).
- `putMySidebarChannel` (`Structure.PutSidebarChannel`, action `sidebar.update` on the channel,
  people only, a channel the caller cannot read is `404`) upserts the caller's `thread_order` with
  version + 1 and the device, last write wins, no If-Match, no audit, and appends
  `sidebar_channel.updated` (resource channel, audience self, no `resource.version`). A body
  without a known member is `400` on `/thread_order`.
- PROJ-ARCHIVE (01 6.22, 06 R-API-31): `hidden` archives the channel in the caller's own sidebar
  (`user_channel_states.hidden_at`, migration `00102_chat_sidebar_channel_hidden.sql`) or
  restores it; an absent member keeps the stored value. `hidden: true` keeps an earlier
  `hidden_at`, else takes the clock's time. A write that changes nothing (`domain.SidebarChannelState.Same`
  against the stored row from `Store.SidebarChannelState`) returns the stored row without a
  write, a new version or an event. The channel, its rights, runs and notifications do not change.
- FEAT-PIN-CHANNELS (01 6.24, 06 R-API-31): `pinned` pins the channel to the top of its space in
  the caller's own sidebar (`user_channel_states.pinned_at`, migration `00111_chat_sidebar_pins.sql`)
  like `hidden` does for `hidden_at`; `pinned_threads` replaces the pinned posts of the forum
  (`user_channel_states.pinned_threads`) under the list rule below. A body with none of
  `thread_order`, `hidden`, `pinned` and `pinned_threads` is `400` on `/thread_order`.
- Both lists: unique IDs and at most `sidebar.order_max_items` (`Config.SidebarOrderMaxItems`),
  else `400 validation_failed` with `duplicate` or `limit_reached` on the member
  (`domain.CheckSidebarOrder`). The IDs are not checked against existing or visible rows (no
  oracle, D-M4-51-8).
- `Structure.ListSidebarChannelStates` gives sync the caller's channel rows for the snapshot
  member `sidebar_channels` and the member `channels` of `getMySidebar`: channels that are not
  archived, in a space that is not archived, filtered in SQL by the Scope of `channel.read`
  (visible channels, fully visible spaces, instance-wide), then authorized per row in filter mode.

### Tests

`domain/domain_test.go`, `domain/fracindex/fracindex_test.go` (vectors and properties),
`register_test.go`, `adapters/httpapi/*_test.go` over PostgreSQL 18 with real authz, the chat
source and the full chain with response validation against openapi.yaml (order, concurrency,
If-Match, palette keys, SEC-T07, names, visibility through a channel, visibility without a rights
version, the archive as rights change, rights per operation, events, sidebar), and
`migrations/chat_spaces_test.go`.

## Channels and forum tags (M1-53)

- Port: `Structure` adds `ListSpaceChannels`, `CreateChannel`, `GetChannel`, `UpdateChannel`,
  `MoveChannel`, `ArchiveChannel`, `ListForumTags`, `CreateForumTag`, `UpdateForumTag`,
  `MoveForumTag` and `DeleteForumTag` with the DTOs `Channel`, `ChannelView`, `ChannelOperator`,
  `ForumTag`, `MovePosition` and one command per body; the in-transaction event
  `ChannelArchived{ChannelID, SpaceID, ArchivedAt}` (no subscriber in M1). `Register` adds the
  durable events `channel.created`, `channel.updated`, `channel.archived` and `thread.created`.
- Domain: `Channel` (kinds `text`, `forum`, `dm`; `OperatorMode` read side `inherit`, `none`,
  `agent`), `ChannelName`, `ChannelTopic`, `TagName` (SEC-IN-4 through `kernel/textcheck`, limits
  `channel.name_max_chars`, `channel.topic_max_chars`, `forum_tag.name_max_chars`),
  `CheckCreateKind`, `ChannelChange`, `ForumTag`, `TagChange`, `MovePosition` with `KeyAt` (the
  fractional index), `Thread` (the main thread).
- Store: `queries/channels.sql`, `queries/forum_tags.sql`, `queries/threads_main.sql` (the insert of
  the main thread only; the thread use cases come with M1-55).
- Handlers: `Channels` in `adapters/httpapi` for the eleven operations; `ETag` on `getChannel`
  and `updateChannel`.
- Migrations `00025_chat_channels.sql` (`channels`, `channel_skill_bindings`, `forum_tags`,
  `threads` as 03 section 4.5, without `threads.search_language`, `threads.title_search` and its
  index (M3-13) and without the foreign key `threads.parent_message_id -> messages` (M1-56); and
  `grants.target_channel_id -> channels(id)` `NOT VALID`) and `00026_grants_channel_fk_validate.sql`.
  `bothy_app` may read, insert and update `channels`, `forum_tags` and `threads` and also delete
  `channel_skill_bindings`.

| Operation | Action | Rights change | Event |
|---|---|---|---|
| `listSpaceChannels` | `space.read`, then `channel.read` (Scope, per item in filter mode) | no | |
| `createChannel` | `channel.create` on the space (`manage`) | no | `channel.created`, for text `thread.created` |
| `getChannel` | `channel.read` | no | |
| `updateChannel` | `channel.update` (`manage`), If-Match | no | `channel.updated` |
| `moveChannel` | `channel.read` (visibility), `channel.reorder` on the space (`manage`) | no | `channel.updated` |
| `archiveChannel` | `channel.archive` (`manage`, step-up) | yes (target: the channel) | `channel.archived` |
| `listForumTags` | `channel.read` | no | |
| `createForumTag`, `updateForumTag`, `moveForumTag`, `deleteForumTag` | `forum_tag.manage` (`manage`) | no | `channel.updated` |

- A text channel gets exactly one main thread in the same unit of work (R-DM-11); a forum none.
- `listSpaceChannels` filters with `space_id = $space AND archived_at IS NULL AND (id = ANY($visible)
  OR space_id = ANY($fully_visible) OR $instance_wide)` from `Scope`, so a new channel in a visible
  space is listed without a new rights version (04 section 7.2).
- An archived channel, and every channel of an archived space, is read-only for everyone (authz
  caps the level at `read`; writing actions get `403 channel_read_only` with `reason:
  channel_archived`); manage changes of it and its tags are `409 conflict`.
- Every tag change bumps `channels.version` and appends `channel.updated` (03 `forum_tags`).
- Audit details carry codes and IDs only: `{space_id, channel_id, kind}` on create,
  `changed_fields` on update, `reason` on archive, `{op, tag_id}` on tag changes.
- Create and move lock the space row (the order lock of the channels of a space); every other
  change locks the channel row.

Rulings: docs/DECISIONS.md M1-53. Tests: `domain/channel_test.go`,
`adapters/authzsource/source_test.go`, `adapters/httpapi/channels_test.go` and
`migrations/chat_channels_test.go`.

## Operators (M1-54)

- Port: `Structure` adds `SetSpaceOperator` and `SetChannelOperator` with `OperatorAssignment`,
  `SetSpaceOperatorCmd` and `SetChannelOperatorCmd` (target, assignment, reason, If-Match).
- Domain: `OperatorAssignment` with `CheckForSpace` (none or agent) and `CheckForChannel`
  (inherit, none or agent; `agent_id` exactly with mode agent, field codes `not_allowed_for_mode`,
  `inherit_only_for_channels`, `agent_not_active`), `EffectiveOperator` (the effective operator of
  a channel from its columns and the space default), `Channel.Assignment`, `Channel.SetOperator`,
  `Space.Assignment`, `Space.SetOperator`.
- Store: `queries/operators.sql` (the operator updates, the version of an inheriting channel, the
  lock of the inheriting channels, the served channels and spaces of an agent after 10 section
  5.3, the facts of a thread).
- Source: `adapters/authzsource.Source` answers `ServedTargets` (D5 of the brief, docs/DECISIONS.md
  M1-54/2) and `Thread` (channel, kind, fixed operator, creator), so `authorize` applies the
  operator rule to channels and threads and the rights hook checks I1 on real targets.
- Handlers: `setSpaceOperator` on `Spaces`, `setChannelOperator` on `Channels`; `ETag` from the
  version.

| Operation | Action | Rights change | Event |
|---|---|---|---|
| `setSpaceOperator` | `space.operator.set` (owner, step-up), If-Match | yes (old and new default) | `space.updated`, `channel.updated` per inheriting channel |
| `setChannelOperator` | `channel.operator.set` (owner, step-up), If-Match | yes (old and new effective operator) | `channel.updated` |

- Order of checks: authorize, If-Match, the body, the archive state (docs/DECISIONS.md M1-54/1).
  `agent_id` must name an active agent principal with an agents row (identity directory and the
  agent policy source).
- The same assignment answers `200` and records `no_change`, without version, event or rights
  version. Otherwise the second unit of work is the declared rights change: `permission_version`
  first, then the space and its inheriting channels (ascending id) or the channel; the old and new
  operator are named through `authz.RightsChanges.AddAffected`; I1 is verified before the commit
  (`409 i1_violation`, deny entry in an own transaction).
- Audit details `{target_kind, target_id, old_mode, old_agent_id, new_mode, new_agent_id, reason}`.
- No `thread.updated`: the operator of a thread is fixed (R-DM-12); I1 still counts its channel.

Rulings: docs/DECISIONS.md M1-54. Tests: `domain/operator_test.go` and the cross-module tests in
`services/server/test/integration` (AZ-M21 to AZ-M25, AZ-M29, BR-01 to BR-03, AZ-P7 for both
actions, explanation, preview and view-as with real sources).

### Guided flow of the operator actions (M2-21)

`SetSpaceOperatorCmd` and `SetChannelOperatorCmd` carry an optional `*chat.ResolveI1`. The first
unit validates it with the body (`checkOperatorBody`); an assignment without effect switches
nothing (docs/DECISIONS.md D-M2-21-3). The second unit calls `authz.I1Resolver.ResolveI1` after the
checks under the lock (archive state, If-Match, no-op) and before the operator columns change.
`internal/wire` passes the resolver of authz (`ChatWrites.Resolver`, `Deps.Resolver`).

## Threads (M1-55)

- Port `chat.Threads` (`threads.go`): `Create`, `AppendToThread`, `Info` and `View` for
  `messaging` (M1-56 sends messages and enables `createThread` through them; `View` is the
  thread of its `createThread` answer), and `List`, `Get`, `SetTitle`, `Close`,
  `Reopen` and `SetTags` for the six handlers; the DTOs `Thread`, `ThreadInfo`, `ParentMessage`,
  `CreateThreadCmd`, `AppendCmd`, `Appended`, `ListThreadsQuery`, `ThreadPage`, `SetTitleCmd` and
  `SetTagsCmd`. `Register` adds `thread.updated`, `thread.closed` and `thread.reopened`.
  `InfoForShare` (M1-61) is `Info` with `FOR SHARE` on the thread row until the end of the
  caller's unit of work (`Store.ShareThread`), so sync copies the channel of a thread that no
  concurrent move (M1-62) changes before its commit; `ThreadInfo` carries `LastMessageSeq` and
  `UnreadFloorSeq`. sync reads the sidebar through `Structure.ListSidebarStates` and the kind and
  space of a channel draft through `Structure.GetChannel`.
- `Counters` (M1-63, `ThreadCounter`) returns `thread_id`, `channel_id`, `last_message_seq` and
  `unread_floor_seq` of the threads of the given channels with `last_message_seq >
  unread_floor_seq` (query `ThreadCounters`, `channel_id = ANY($1)`), without authorization: sync
  passes only the visible channels of the caller and checks `thread.read` per thread it lists. The
  read positions live in sync, which combines both in Go (07 section 7.4 rule 6).
- `Locate` (M2-05) returns the `ThreadInfo` of `Info` for a batch of threads in one statement
  (query `LocateThreads`, `id = ANY($1)`, joined with channel and space), ascending by id; an
  unknown id is absent. It does not authorize and reads in the ambient transaction: runs keeps only
  threads whose channel is in its `Authorizer.Scope` and authorizes per item ("Running now").
- `UnreadCandidates` (M3-19 design note 16 a, `ThreadPosition`) returns `thread_id`,
  `channel_id`, the channel kind (`text`, `forum` or `dm`), `last_message_seq` and
  `unread_floor_seq` of the threads of the given channels with `last_message_seq >
  unread_floor_seq`, ascending by thread id (query `UnreadCandidates` in `queries/unread.sql`,
  `channel_id = ANY($1)`, joined with the channel); no channel returns an empty list without a
  query. It never authorizes and applies no visibility of its own: the badge of notify passes the
  channels of the recipient's `authz` Scope for `push.deliver` and confirms every thread that counts
  with `push.deliver` (13 section 8). The store is the port `app.UnreadStore` beside `Store`
  (`Deps.Unread`, which falls back to `Store` when it implements the port, like `Behaviors`);
  `app.New` fails without one (audit srv-chat-5), as for every side store of `Deps`.
- Port `chat.ActiveThreads` (`threads.go`, M2-52, 04 6.3 item 4, R-SY-28): `ActiveThreads(ctx, a,
  ActiveThreadsQuery{ChannelIDs, PinnedIDs, Window, PerChannel})` returns the active threads of
  the snapshot of sync in one statement (query `ActiveThreads`, `Store.ActiveThreads`): the open
  threads of kind `thread` among the pinned ids (sync passes the threads of the caller's active
  runs and unread threads) through the primary key, plus per channel a `LATERAL` read over an
  activity index (`threads_channel_state_activity_idx`, or `threads_channel_activity_idx` of
  00121) of the open threads with `last_activity_at` at or after the clock of the service minus
  `Window`, newest first, limited to `PerChannel` minus the pinned threads of the channel; both
  parts carry the whole row, the result follows the channel list, then descending activity. `TestActiveThreads_QueryPlan` holds the plan (index scans only) on a
  seeded database. Each thread is kept only after `thread.read` in filter mode and comes with its
  tags and billing mode as in `Get`. A port of its own, so the implementations of `Threads` stay
  unchanged.
- Port `chat.ThreadsByParent` (`threads.go`, M2-27): `ThreadByParentMessage(ctx, messageID)`
  returns the `ThreadInfo` of the thread whose `parent_message_id` is `messageID` and `found =
  false` when no thread started from it, without authorization (callers authorize first). It is a
  port of its own, so the implementations of `Threads` stay unchanged; `app.Service` implements it
  over `Store.ThreadByParentMessage` (query `GetThreadByParentMessage`). The module apps answers
  the replay of an incoming webhook post with a title in a text channel with it: the answer names
  the thread of the first answer (docs/DECISIONS.md D-M2-27-19).
- Domain (`domain/thread.go`): `Thread` with `ThreadKind`, `ThreadState`, `TitleSource`; `Close`
  (a main thread is `409 invalid_state_transition`, a closed thread unchanged), `Reopen`,
  `SetTitle`; `CheckThreadTitle` (`thread.title_max_chars` Unicode characters, SEC-IN-4 through
  `kernel/textcheck`, empty allowed, stored as given); `CheckTagSet` (duplicates,
  `thread.max_tags`) and `DiffTags` with the restricted flag. Placeholders and title sources live
  in `domain/title` (M2-18, below).
- Store: `queries/threads.sql` (read, lock, insert, save, the thread sequence and the two keyset
  lists) and `queries/thread_tags.sql`; `DeleteForumTag` deletes the `thread_tags` rows of its tag
  in the same transaction, without an event per thread (clients reload tags on `channel.updated`).
- Handlers: `Threads` in `adapters/httpapi`; `ETag` on `getThread`, `setThreadTitle` and
  `setThreadTags`. `Cursors` in the same package is the cursor codec of the list
  (`httpserver.EncodeCursor`, port `app.Cursors`).
- Migration `00027_chat_thread_tags.sql`: `thread_tags` as 03; `bothy_app` may read, insert and
  delete it.

| Operation or port call | Action | Event |
|---|---|---|
| `listChannelThreads` | `thread.read` on the channel, then per item in filter mode | |
| `getThread` | `thread.read` | |
| `setThreadTitle` | `thread.title.update`, If-Match required: any version since the last title change (`threads.title_version`, 06 section 8 point 2) | `thread.updated` |
| `closeThread` | `thread.close` | `thread.closed` |
| `reopenThread` | `thread.reopen` | `thread.reopened` |
| `setThreadTags` | `thread.tags.set`, If-Match optional; restricted tags with the restricted flag (`manage`) | `thread.updated` |
| `Threads.Create` | none (messaging authorized `thread.create`); restricted tags with `thread.tags.set` | `thread.created` |
| `Threads.AppendToThread` | none (messaging authorized `message.create`); `thread.reopen` on an implicit reopen | `thread.reopened` on a reopen |
| `Threads.LockForMessageChange` | none (messaging authorized `message.delete`) | |
| `Threads.DecrementMessageCount` | none (messaging authorized `message.delete`) | |

- Thread sequence (03 section 6.2): `AppendToThread` locks the row and runs one `UPDATE threads
  SET last_message_seq = last_message_seq + 1, ... RETURNING`; a rolled back unit returns the
  number, so the committed numbers are gapless. `Create` and `AppendToThread` fail with `internal`
  outside a unit of work. `Info` and `View` do not authorize.
- Operator (R-DM-12, R-DM-21): `Create` stores the effective operator of the channel at that
  moment, `NULL` for none; a later operator change of the channel leaves it. The representation
  adds `operator_agent_id` and the current `billing_mode` from `authz.AgentPolicySource` (bound in
  `internal/wire`); main threads carry neither.
- Title source (09 section 12, package `domain/title`, M2-18): a person with a title that is
  neither empty nor a placeholder creates `manual`, everything else `auto`; `setThreadTitle` by
  the thread's operator agent keeps `auto` and gets `409 title_manual` on a manual one, every
  other principal sets `manual`; a main thread is `400` (`main_thread_has_no_title`).
- Title precondition (FIX-TITLE-EDIT-412, 03 R-DM-61, 06 section 8 point 2): a message raises
  `version` without a thread event, so a client in an active chat holds an older version than the
  stored one. `threads.title_version` is the version of the last change of `title` or
  `title_source` (`domain.Thread.SetTitle` sets it; the purge and the mirror change of an import
  write it in their statements, `TestTitleWritesSetTitleVersion`), and `setThreadTitle` accepts an
  `If-Match` from it up to `version` (`Thread.TitleBasedOn`); anything else is `412
  version_conflict` with the current thread. `setThreadTags` keeps the exact match.
- Tags (D5): only a forum post (`not_a_forum_post`), no duplicates (`duplicate`), only live tags of
  the forum (`unknown_tag`), at most `thread.max_tags` (`limit_reached`); the same set answers
  without an event.
- List (D6): text channels list their threads of kind `thread`, forums their posts; filters
  `state` and `tag_id` (an unknown tag gives an empty page), sort `last_activity` or `created`
  (default the channel's `forum_default_sort`), keyset `(time DESC, id DESC)`, `limit` default
  `api.page_size_default`, capped at `api.page_size_max`, no totals. The cursor is bound to caller,
  channel, filters and sort; any other combination is `400 cursor_invalid`. Each sort reads an
  index in its keyset order over the live threads of the channel: `threads_channel_activity_idx`
  (00121) and `threads_channel_created_idx` (00120); `migrations/thread_list_indexes_test.go`
  holds the plans.
- Archived channels: authz caps the level at `read`, so close, reopen, title and tags are `403
  channel_read_only` with `reason: channel_archived`; reading stays.

- Message count (M1-58): a deletion in messaging locks the thread with `LockForMessageChange`
  (`SELECT ... FOR UPDATE`, before the message row: lock order of the messaging README) and calls
  `DecrementMessageCount`, one `UPDATE threads SET message_count = message_count - 1, version =
  version + 1 WHERE message_count > 0`; no row (an unknown thread or a count of zero) is
  `internal`, so the count never goes below zero. Both fail with `internal` outside a unit of
  work. `message_count` thus counts messages without deleted ones (03 `threads`).

Rulings: docs/DECISIONS.md M1-55. Tests: `domain/thread_test.go`,
`adapters/httpapi/threads_test.go` (PostgreSQL 18, real authz and chat source, response
validation) and `migrations/chat_thread_tags_test.go`.

## Search language of threads (M3-13)

`Threads.Create` and the main thread of `createChannel` set `threads.search_language` from the
creator through `identity.Directory` (`SearchLanguage` for a person, `InstanceSearchLanguage` for
an agent or app), in the unit of work of the insert ([14-search.md](../../../../docs/spec/14-search.md)
3.1, docs/DECISIONS.md D-M3-13-1 and D-M3-13-2). The value goes to SQL as text and is cast there;
`domain.Thread.SearchLanguage` is write-only, and the queries of `threads.sql` and
`threads_main.sql` list their columns, so no read carries `search_language` or `title_search`
(D-M3-13-10). A move (M1-62) keeps the language. `TestThreadInsertsSetSearchLanguage`
(`adapters/postgres`) fails when an `INSERT INTO threads` of `queries/*.sql` does not name
`search_language`. `wire.NewChat` takes the directory in `ChatWrites.Directory`.

## Read operations for the search coordinator (M3-14)

`search` owns no tables and reads thread titles, thread facts and names only through the port
`chat.SearchReads` ([14-search.md](../../../../docs/spec/14-search.md) section 10, R-SU-09).
`*app.Service` implements it; the reads come from the port `app.SearchReadStore` beside `Store`
(`Deps.Search`, which falls back to `Store` when it implements the port, like `Unread`), and
`app.New` fails without one, so a search never gets an empty page. None of the reads authorizes: each
statement carries the visible set the coordinator passes from `Authorizer.Scope`
(`t.channel_id = ANY(@channel_ids::uuid[])`, `c.space_id = ANY(...)`; 07 7.4 rule 1, the form the
AZ-P12 lint of `tools/lint/sql_visibility.py` checks), and the coordinator checks every delivered
item with `authorize` again (14 4.3). Empty input (no channel, no space, an empty thread id list, a
limit below one) answers an empty result without a statement.

- `SearchThreadTitles` runs one statement (`queries/search.sql`, shape of 14 4.8) over
  `threads.title_search`: candidates are the matches of the visible channels with the filters of
  the query (`Query.Thread`: state, any of the tags through `thread_tags`, the operator agent;
  `ThreadIDs`; `After` and `Before` on `created_at`) and `created_at` at or before the reference
  time, the newest `search.max_candidates` of them ranked, one more fetched to report
  `CandidatesCapped` (also on an empty page). `relevance` scores `ts_rank` with
  `search.rank_normalization` divided by `1 + age / search.recency_scale`, the age measured from the
  reference time, then the higher id; `newest` orders by `created_at`, then id. The keyset starts
  strictly after `Query.From`, one row beyond the page size tells whether `Next` is set. The
  headline runs only for the rows of the page, over the title cut at
  `search.headline_input_max_chars` in `threads.search_language`, with the options of
  `searchkit.Limits.HeadlineOptions` and the random markers; `searchkit.Split` makes the segments.
  Main threads have an empty title and never match; `AuthorID` and `HasFile` do not apply.
- `PrefixThreadTitles` (quick switcher, 14 4.9): the prefix tsquery against `title_search`,
  newest `last_activity_at` first, then id, at most `Limit`.
- `ThreadsMatching`: the thread ids of the visible channels that match a `searchkit.ThreadFilter`,
  ascending; the index adapter of `search` resolves thread filters for messages and files into
  `Query.ThreadIDs` with it (07 7.4 rule 6).
- `ChannelsInSpaces`: the channel ids of the given (visible) spaces, ascending.
- `Labels`: channel and space names of the channels whose space is visible (a dm channel has
  none) and the titles of the threads in the visible channels (main threads have none).
- `HitThreads`: the threads in the representation of `getThread` (the same `views` path: live
  tags, billing mode of the fixed operator), in input order; missing or invisible ids are absent.
- Errors: a statement PostgreSQL cancels at `search.statement_timeout` (the unit option
  `txn.StatementTimeout` of the coordinator) gives `searchkit.ErrTimeout` for `SearchThreadTitles`,
  `PrefixThreadTitles` and `ThreadsMatching` (`pg.IsStatementTimeout`), an ended context its own
  error, any other database error `internal`.
- Residual risk (RK-10): the duration of a search also depends on matches in channels the caller
  cannot read, because the GIN index filters by channel only afterwards; the candidate limit, the
  statement timeout and `rl.search` bound it (14 4.3).
- Code: `search.go` (port), `app/search.go`, `adapters/postgres/search.go`,
  `adapters/postgres/queries/search.sql`. Tests: `app/search_test.go` (empty input, delegation,
  input order and the `getThread` representation of `HitThreads`) and
  `adapters/postgres/search_test.go` (PostgreSQL 18: visibility, every filter, candidate limit for
  both sorts, relevance with recency and the id tie break, paging over three pages, reference time,
  headline segments with random markers, prefix search, labels, the statement timeout mapping).

## Notification paths (M3-18)

- Port: `Structure` adds `NotificationPath` and `LockNotificationPath` (the path of a notification preference target as `chat.NotificationPath`: kind, space, channel, thread, channel kind, `default_notification_level`, archived; the lock form takes `FOR SHARE` on space, then channel, then thread, 03 section 6.3), `ChannelIDsOfSpace` (archived channels included) and `ThreadIDsOfChannels`, all ascending. None of them authorizes: `notify` authorizes the target with the returned path, and the two id lists run inside an archive that `space.archive` or `channel.archive` allowed. An id of another kind than the requested one is `not_found`.
- Code: `chat/notification.go`, `app/notification.go`, `adapters/postgres/notification.go`; queries `ShareSpace`, `ShareChannel`, `ChannelIDsOfSpace`, `ThreadIDsOfChannels`.
- `Structure.PreviewNames(ctx, threadID)` (M3-22) returns `PreviewNames` (`SpaceName`, `ChannelName`, `ThreadTitle`) for the preview of a push hint (13 6.4): the title of the thread, and unless its channel is a DM channel the channel name and the name of its space; "" where the place has no such name. It never authorizes (the caller checked `push.deliver` or `message.read` on the thread first) and reads in the ambient transaction of ctx when there is one; an unknown thread is `not_found`. Code: `chat.go`, `app/notification.go`; test `app/notification_test.go`.

### Auto title and placeholders (M2-18)

- `domain/title` is the only code that knows placeholders and title sources; it imports only the
  standard library and `kernel-core`. `internal/chat/app` classifies the request principal
  (`titleBy`): kind `user` is `ByPerson`, the agent equal to `threads.operator_agent_id` is
  `ByOperatorAgent`, every other agent or app is `ByOther`.
- Word lists: `domain/title/wordlists/de.txt` and `en.txt`, UTF-8, the SPDX line first, `#`
  comments, one normalised entry per line, each once. They are embedded and parsed at start; the
  default of `thread.placeholder_titles` is rendered from them (`DefaultConfigText`, German first).
  A new language is a new file plus the new default cell in 09 section 21; no Go code changes.
- Configuration: the effective `thread.placeholder_titles` replaces the default completely and is
  read at start only; `app.New` builds one `title.Placeholders` from it.
- Matching (`IsPlaceholder`): white space normalised (`Normalize`), `strings.EqualFold` against an
  entry, or an entry plus one space and ASCII digits ("Neuer Chat 3"); the empty title always.
  Short real names ("AI", "C#", "PC 2") and punctuation are real titles (docs/REUSE.md L23).
- Sources: at creation (`SourceAtCreation`) a person's real title is `manual`, everything else
  `auto`; on a change (`SourceOnUpdate`) a person and every other non-operator principal set
  `manual`, the operator agent keeps `auto` and gets `title_manual` on `manual`
  (docs/DECISIONS.md D-M2-18-1 to D-M2-18-7).

## Moving threads (M1-62)

- Port: `Threads.Move(ctx, a, MoveThread{ThreadID, TargetChannelID, Reason})` returns the thread
  after the move; handler `MoveThread` in `adapters/httpapi` (`moveThread`, rate-limit class
  `rl.admin`, `Idempotency-Key` through the idempotency stage of the chain). In-transaction event
  `chat.ThreadMoved{ThreadID, FromChannelID, FromSpaceID, ToChannelID, ToSpaceID, ThreadVersion}`;
  internal/wire subscribes `messaging.OnThreadMoved` and then `sync.OnThreadMoved`, which change
  the copies `messages.channel_id`, `read_states.channel_id` and `drafts.channel_id` in the same
  transaction (no version, no event). `Register` adds `thread.moved` and `thread.moved_out`.
- Order in one unit of work: read the thread and authorize `thread.move` with the descriptor
  `{kind: thread, id, TargetChannelID}` (manage on source and target; an invisible or unknown
  target is the same `404` as an unknown thread); hold the space of the target channel and then
  the target channel `FOR SHARE` (`ShareSpace` and `ShareChannel`, shared with notify) and compute
  the effective operator after these locks, so `channel.operator.set` and `space.operator.set` are
  serialized with the check and I1 holds (03 "I1 check"); then lock the thread `FOR UPDATE` (a
  concurrent move committed in between makes it authorize again on the new place). Space, channel,
  thread is the lock order of 03 section 6.3 (audit srv-chat-7), which `createThread`
  (`Threads.Create`, also 409 for a channel archived under the lock) and `LockNotificationPath`
  take as well; `AppendToThread` locks only the thread, deliberately (audit srv-chat-18: the
  operator was fixed at creation, and a message committed beside an archive or a deletion is
  ordered before it and purged with the channel); `domain.CanMove` (`domain/move.go`): main thread
  `409 conflict`, same channel `400` on `/target_channel_id` (`same_channel`), archived target
  `409 conflict`, a dm channel `409 conflict`, another effective operator `409
  operator_mismatch` (a thread without operator moves only into a channel without one); the
  reason (`CheckReason`, SEC-IN-4); then `channel_id`, `moved_at`, `version + 1`, every
  `thread_tags` row deleted, `ThreadMoved`, `thread.moved_out` (source channel as resource without
  a version, it never names the target) and `thread.moved` (the thread with its new version, the
  full `Thread` and `from_channel_id`) in this order, and the audit entry `thread.move` with
  `from_channel_id`, `to_channel_id` and `reason`.
- No permission version and no `access.changed` (05: Permissions `no`). `parent_message_id` stays
  and then points into the source channel (03 `threads`).
- Out of scope here: delivery of the two events and the permission cache of the gateway (M1-65).
  `files` subscribes to `ThreadMoved` and changes `message_attachments.channel_id` in the same
  transaction (M3-07).

Rulings: docs/DECISIONS.md M1-62. Tests: `domain/move_test.go`, `register_test.go` and the
integration tests `test/integration/move_test.go` (PostgreSQL 18, real modules through
internal/wire, HTTP through the chain with response validation).

## Dependencies

May use the ports of these modules: `identity`, `authz`.

Reason: the operator is an active agent principal, DM participants are people; implements `StructureSource`.

## Channel behaviour and agent configuration (M2-02)

- Port `chat.AgentConfig` (`agentconfig.go`): `GetChannelBehavior`, `PutChannelBehavior`,
  `ListServedChannels`, `GetServedChannelConfig` with `BehaviorSettings`, `ChannelBehavior`,
  `PutChannelBehaviorCmd` and `ServedChannelConfig`. `Register` adds `channel.settings_changed` and
  `agent.config_changed`. No in-transaction event.
- `ThreadInfo.ParentMessageID` (M2-13): `Info` sets the parent message of a thread (zero for none;
  `Locate` leaves it zero); the run context builds `channel_context` from it.
- Port `chat.TriggerFacts` (`agentconfig.go`, M2-05; `HistoryBackfillLimit` since M2-13): `TriggerChannel` returns kind, space, the
  effective operator after inheritance from the space (`domain.Channel.Operator`) and the five
  trigger switches of a channel for the trigger decision of runs, through `Store.Channel` (query
  `GetChannel`), without authorization; `not_found` for an unknown channel. Since M2-27
  `TriggerChannel.MainThreadID` is the main thread of a text or DM channel, zero for a forum: the
  target of an incoming webhook post, whose webhook actor holds only `messages:write`, so
  `channel.read` and `getChannel` are closed to it (docs/DECISIONS.md D-M2-27-19).
- Domain (`domain/behavior.go`): `Behavior`, `BehaviorLimits` (`channel.prompt_max_bytes`,
  `channel.history_backfill_limit_max`, `channel.max_skills` and `channel.skill_ref_max_bytes` at
  request time, audit srv-chat-15), `ValidateBehavior` (all failures at once: `too_small`,
  `too_large`, `too_long` (prompt, a skill reference), `limit_reached` on `/skills`, `required`,
  `invalid_characters`, `duplicate`; no detail repeats the input), `ChangedFields` and
  `ConfigChanged`.
- Use cases (`app/behavior.go`) over the outgoing port `app.BehaviorStore`; `settingsChanged` is
  the one function that raises `settings_version` and appends the events (M2-03 calls it for the
  project binding).
- Store: `queries/behavior.sql` (one statement reads switches, prompt, `settings_version` and the
  ordered skills; the list query carries `id = ANY` and `space_id = ANY` from `Scope`); the locks
  are `ShareSpace` and `LockChannel`. `GetChannelBehavior` is an `after_authorize` exception of
  `tools/lint/sql_visibility.yaml`.
- Handlers: `Behavior` in `adapters/httpapi`; `ETag` from `settings_version`.

| Operation | Action | Event |
|---|---|---|
| `getChannelBehavior` | `channel.behavior.read` (`manage`) | |
| `putChannelBehavior` | `channel.behavior.update` (`manage`, step-up, If-Match on `settings_version`) | `channel.settings_changed`, for prompt or skills `agent.config_changed` (self, the effective operator) |
| `listServedChannels` | `agent.config.read` (Scope, then per item in filter mode) | |
| `getServedChannelConfig` | `agent.config.read` (the effective operator) | |

- Order of `putChannelBehavior` in one unit of work: authorize, space `FOR SHARE`, channel `FOR
  UPDATE`, If-Match (`412` with `current`), field rules, `409` for an archived channel, no-op
  (`200`, unchanged ETag, audit `no_change`), write, events, audit. `channels.version` stays, no
  `channel.updated`, no permission change, no `Idempotency-Key`.
- Prompt and skill references never appear in events, logs, traces, metrics, audit details or
  error bodies; the audit entry carries the changed codes, the switches, the backfill and
  `skills_count`.

Rulings: docs/DECISIONS.md D-M2-02-1 to D-M2-02-13. Tests: `domain/behavior_test.go` (with
`FuzzValidateBehavior`), `app/behavior_internal_test.go`, `test/integration/behavior` and the
canary class `manage_only` of `test/canary`.

`TriggerChannel.MainThreadID` (M2-16) names the main thread of a text channel: a command without
`thread_id` goes there.

## Project binding and readiness (M2-03)

- Port `chat.ProjectBindings` (`projectbinding.go`): `PutProjectBinding`, `DeleteProjectBinding`
  and `ApplyProjectReadiness` with `ProjectBinding`, `RunnerConfig`, `PutProjectBindingCmd` and
  `ProjectReadiness`; the caller comes from `kernel/actor` in the context. `ChannelBehavior` and
  `ServedChannelConfig` carry `ProjectBinding` for a bound forum.
- Table `project_bindings` (migration `00048`): PK `channel_id`, unique `lower(workspace_ref)`,
  `runner_config` of schema `project_runner_config.v1`, `ready`, `version`. Only forums get a row;
  the use case enforces it (`400 validation_failed` with `not_a_forum` on `#path/channel_id`).
- New project from the app (M4-43, migrations `00082` and `00083`): `provision` (`none`, `init`,
  `clone`; the serving runner creates the folder, 09 18.12) is part of the binding and of the
  equality of a PUT; with `init` or `clone` the `workspace_ref` must be one segment of
  `^[A-Za-z0-9][A-Za-z0-9._-]*$`, and `clone` needs an `https` `repository_url` without query or
  fragment. `ready_reason` holds the code the runner reported with `ready` false; a report that
  changes only the reason is written like a readiness change, and every effective binding change
  and every operator reset clears it (R-DM-55).
- Forums for existing folders (M4-44): `BoundProjectFolders` answers which of a list of folder
  names a binding's `workspace_ref` names, compared without case as the unique index compares;
  the agents module calls it through its readiness port for `listAgentProjectFolders` after
  `agent.project_folders.read` allowed the owner, and only the given names leave (R-DM-56).
- Domain (`domain/project_binding.go`): `ValidateProjectBinding` (limits
  `project.binding_text_max_chars` and `audit.reason_max_chars` at request time) and
  `PlanBindingPut` (`created`, `replaced` with `ready = false`, `unchanged` without a write).
- Use cases (`app/project_binding.go`) over `app.BindingStore`. Order of a PUT: the channel and
  `channel.project.bind` (owner, step-up), `not_a_forum`, the field rules, then in one unit of work
  the space `FOR SHARE`, the channel `FOR UPDATE` (`409` when archived), the binding `FOR UPDATE`,
  the optional `If-Match` (`412`, with `current` when a binding exists), the plan, the write
  (`409` for a taken `workspace_ref`), `settingsChanged` and the audit entry (`channel_id`, `op`,
  `version`, `ready_reset`, `reason`; a DELETE `channel_id` and `op`). DELETE without a binding is
  `404` without an audit entry. A created and a deleted binding change `project_bound` of the
  channel (M2-52, R-DM-54): the same unit raises `channels.version` by one and appends
  `channel.updated` with the new `project_bound`, `version` and `settings_version`; a replaced
  binding, an identical PUT and a readiness report change no channel member and write none.
- `Channel.project_bound` (M2-52, 03 `project_bindings`): derived from the `LEFT JOIN` on
  `project_bindings` of every channel read (`ChannelRow.ProjectBound`), never stored; it is in
  `getChannel`, `listSpaceChannels`, the snapshot, the view-as snapshot of authz and every channel
  event payload.
- Readiness: `ApplyProjectReadiness` is the only writer of `ready` besides the resets; it applies
  only reports of the effective operator for a bound forum that is not archived. It first reads the
  channels (`ChannelsByID`) and the bindings (`ReportedBindings`) without a lock and returns when
  no report changes anything, the normal heartbeat (audit srv-chat-8); otherwise it locks spaces,
  channels and bindings in this order and ascending id and compares again under the locks. It
  writes no event, no audit entry and no `settings_version`. `SetChannelOperator` and `SetSpaceOperator` reset `ready` of the bound forums
  whose effective operator changed.
- Who serves a project (F-PROJEKT-BEREIT, 09 18.16): `servesProjects` asks the agent policy source
  for `adapter_kind` `code_runner` (`authz.AdapterKindCodeRunner`). `PutProjectBinding` refuses a
  forum whose effective operator is no such agent, and `SetChannelOperator` refuses on a bound forum
  an assignment that leaves no such operator (both units check it), with `400 validation_failed`
  and the field code `operator_cannot_serve_project` (`#path/channel_id`, `/agent_id` or `/mode`).
  `SetSpaceOperator` stays free. `GetChannelBehavior` derives `ready_reason`
  `operator_cannot_serve_project` for a binding that is not ready under such an operator; it is
  never stored. `RepinThreadOperator` gives a thread the channel's effective operator in the
  caller's unit (thread lock, new version, `thread.updated`) for `retriggerMessage` of runs (09
  3.8); `SaveThread` writes `operator_agent_id` for it.
- Facts: every channel query `LEFT JOIN`s `project_bindings` for `ChannelFacts.ProjectBound` and
  `ProjectReady` of `authz.StructureSource`; `agent.invoke` gives `project_not_ready` while a bound
  forum is not ready.
- Query exceptions of `tools/lint/sql_visibility.yaml`: `chat.LockProjectBinding`
  (`after_authorize`); the channel and behaviour queries keep their existing entries;
  `LockReportedBindings` and `ReportedBindings` carry `channel_id = ANY`.

| Operation | Action | Event |
|---|---|---|
| `putProjectBinding` | `channel.project.bind` (owner, step-up, optional If-Match on the binding version) | `channel.settings_changed`, `agent.config_changed` to the effective operator; on create also `channel.updated` (M2-52) |
| `deleteProjectBinding` | `channel.project.bind` (owner, step-up) | the same, with `channel.updated` |

Rulings: docs/DECISIONS.md D-M2-03-1 to D-M2-03-13, docs/decisions.d/M2-52.md. Tests: `domain/project_binding_test.go`,
`test/integration/project_binding_test.go`, `migrations/chat_project_bindings_test.go` and the
canary scenario `test/canary/scenario_project.go`.

## Import structure and read-only switch (M8-03)

- `chat.ImportStructure` (`app/importstructure.go`) is how the importer creates structure inside
  the unit of work of its batch, without a permission check of its own (the batch was authorized
  with `import.apply`) and without an audit entry, with the normal events: `Space` creates a space
  with the name and the fractional sort key of the tool or adopts a live existing one; `Channel`
  creates a text channel with its main thread (search language of the instance, 14 3.1) or a
  forum, with `read_only` as given, operator mode `none` and no grant, or adopts a live existing
  channel and sets its flag; a new name that a live space or channel already holds is `409
  conflict` with `reason` `name_collision` (22 5.1 rule 1). `ForumTag` adopts a live tag with the
  same name without regard to case, otherwise inserts it at the end and raises the channel version
  with `channel.updated` (22 6.6). `SetReadOnly` writes `channels.read_only` with a new version,
  `channel.updated` and the in-transaction event `ChannelReadOnlySet`, whose subscriber in `runs`
  cancels the active runs of a channel that becomes read-only.
- `chat.ReadOnlySwitch` is `setChannelReadOnly` (`channel.read_only.set`, manage, step-up,
  If-Match, audit with `reason` and `read_only`); the same flag records `no_change`. While the
  source port `ReadOnlyGuard` (implemented by `importer`) reports the channel as controlled by the
  ownership list of an import that is neither completed nor failed, the switch answers `409
  conflict` with `reason` `import_lead_controls` (22 12.1).
- `chat.AutonomousRunsSwitch` is `setChannelAutonomousRuns` (`channel.autonomous_runs.set`,
  manage, If-Match, audit with `allow_autonomous_runs`; AR-04, 09 5.8.6): it writes
  `channels.allow_autonomous_runs` (migration 00101, default `false`) with a new version and
  `channel.updated`; an archived channel is `409 conflict` with reason `channel_archived`, a DM `409 conflict` with reason `dm_channel`; the
  same value records `no_change`. `TriggerChannel` carries the switch, `read_only` and the archive
  state to `runs`, which reads them at every wake-up create and fire.

## Imported threads (M8-11)

- `chat.ImportThreads` (`importthreads.go`, implemented by `app.ImportThreadsPort`, which
  `Service.ImportThreads()` returns; a type of its own because `Service.Create` belongs to
  `Threads`) runs only inside the unit of work of an import batch and authorizes nothing.
  `Create` inserts a thread of kind `thread` with the name cut to `thread.title_max_chars`,
  `title_source` by the placeholder rule of the auto-title, the planned operator as given, the
  times and the done state of the source, the parent only when it lies in the main thread and
  started no thread yet, the live tags of the forum and the instance search language, without
  `thread.created`. `MainThread` answers the main thread of a text channel (a forum is
  `validation_failed` with `no_main_thread`). `Lock` and `ApplyMirror` apply the mirror rules of 22
  12.2 step 3 without a version change; `Lock` also returns the channel the thread lies in and the
  time of its last move (`moved_at`), from which the importer decides the lead of a posted thread
  (22 7.2); `Reserve` hands out the numbers of imported messages under
  the row lock without reopening; `FinishBatch` sets `unread_floor_seq = last_message_seq`, raises
  the version once and appends one `thread.updated` (04 15.8). The writes are the queries of
  `queries/import_threads.sql` behind the store port `app.ImportThreadStore`
  (`Deps.ImportThreads`, nil means `Store` when it implements it).

## Deleting and restoring (FEAT-delete-spaces-chats)

Design: [delete.md](../../../../docs/design/delete.md); rulings D-DEL-1 to D-DEL-16 and the
server rulings D-DEL-SRV-* in `docs/decisions.d/FEAT-delete-spaces-chats.md`; normative 03
R-DM-57, 07 4.5a, 20 4.2a.

| Operation | Action | Rights change | Event |
|---|---|---|---|
| `deleteSpace`, `restoreSpace` | `space.delete`, `space.restore` (owner, step-up) | yes | `space.archived` with `deleted_at`; `space.updated` |
| `deleteChannel`, `restoreChannel` | `channel.delete`, `channel.restore` (manage, step-up) | yes | `channel.archived` with `deleted_at`; `channel.updated` |
| `deleteThread`, `restoreThread` | `thread.delete`, `thread.restore` (write and creator or manage) | no | `thread.updated` with and without `deleted_at` |
| `getSpaceDeletion`, `getChannelDeletion`, `getThreadDeletion` | `space.read`, `channel.read`, `thread.read` | no | none |

- `app/deletion.go`: a space or channel delete runs like an archive in two units, the second
  declared as the rights change; it archives the item unless it is archived (same time stamp),
  marks it deleted and publishes `ContentDeleted` (runs end); `FinishPurge` publishes
  `ContentPurged` in its unit (notify removes the notification preferences of the item,
  AUD-PKG-Q11-server-contract-api). A deleted item answers its deletion
  without effect; a restore of a live item answers without effect. A restore is allowed strictly
  before `deleted_at` plus `chat.delete_undo_window` and before the purge, and it clears the
  archive only when the delete set it. A restore takes the order lock first (the space order for a
  space, the space row for a channel); when a live sibling created during the undo window took the
  sort key, the restored item gets a free key right after it. `deleteChannel` with
  `trash_project_folder` needs a binding (`validation_failed` with code `not_allowed` on
  `/trash_project_folder`), `channel.project.bind` and an ok folder check
  (`409 conflict`, reason `project_folder_refused`); it asks the forum's effective operator (`trash_agent_id`).
- A deleted thread: `Get` and `AppendToThread` answer 404; `Info` and `Locate` report `Deleted`, so the
  purge and the run lifecycle still reach it; every thread list query filters `deleted_at IS
  NULL`; authz answers `not_found` for it except `thread.read`, `thread.delete`,
  `thread.restore` (`authzsource` reports `ThreadFacts.Deleted`).
- `DeletionInfo` counts in `DeletionScope` (channels and threads not deleted on their own, the
  sum of `message_count`, one aggregate in SQL, audit srv-chat-9), files through `FileCounter` and
  sessions through `SessionCounter` over the ids of these threads; the
  folder part only for an owner (identity's owner list, the source of `getMe` `is_owner`).
- `Purges` (`DuePurges`, `ClaimPurge`, `FinishPurge`, `ReleaseFinalBindings`) serves the job
  `messaging.purge_deleted`. `ClaimPurge` locks the row of a due item `FOR UPDATE` and checks it
  again (still deleted, not purged, deleted before now minus `chat.delete_undo_window`) before its
  first message goes; a restore takes the same row lock and reads its clock after it, so a restore
  at the end of the undo window either wins or answers `409 conflict` with `reason` `undo_window_passed`, never `200` over
  an emptied item (D-DEL-SRV-10 a). A clock skew between api and worker hosts larger than the
  time since the window ended stays uncovered. `ProjectTrash` serves the heartbeat: requests of a purged forum for
  its runner, outcomes stored once with the audit entry `channel.project.trash` (actor the
  runner). `ApplyProjectReadiness` stores a given `trash_check` that differs, without a binding
  version; a binding or operator change clears it.
- Release of a deleted forum's binding (FIX-delete-releases-binding, migrations `00090` and
  `00091`): `released_at` is set by the purge of a channel or space, by a stored folder move
  outcome and by every run of the purge job (the repair of earlier purges), never while a folder
  move is `requested`; the unique index on `lower(workspace_ref)` and `BoundProjectFolders` leave
  released rows out. `DeleteProjectBinding` is allowed on an archived or deleted forum
  (`lockForumAnyState`); `PutProjectBinding` there stays `409 conflict`.

## Port (root package `internal/chat`)

- Inbound: `Structure` (spaces, channels, read-only), `ImportStructure` and `ReadOnlySwitch` (M8-03), `ImportThreads` (M8-11), `Threads` (create for `messaging`, `AppendToThread`, message count on deletion, close, open, move, info, locate, `UnreadCandidates`), `ThreadsByParent` (M2-27), `AgentConfig`, `TriggerFacts`, `ProjectBindings`, `SearchReads` (M3-14), `Deletions`, `Purges` and `ProjectTrash` (FEAT-delete-spaces-chats).
- Emits in-tx events: `ThreadMoved`, `ChannelArchived`, `ChannelReadOnlySet`, `SpaceArchived`, `ContentDeleted` (FEAT-delete-spaces-chats), `ContentPurged` (the end of a purge, AUD-PKG-Q11-server-contract-api).
- Subscribes to in-tx events: none.
- Implements source ports and cross-cutting ports: `authz.StructureSource`, kernel `personaldata.Participant`; declares `ReadOnlyGuard` (implemented by `importer`, M8-03), `FileCounter` (implemented by `files`) and `SessionCounter` (implemented by `agents`), all bound by `internal/wire`.

In addition, for all modules: `internal/kernel`; `internal/platform` and `api/` only in `adapters/`.
Checked by go-arch-lint (ADR 0008).

## Tables

`spaces`, `user_space_states`, `user_channel_states`, `channels`, `channel_skill_bindings`, `project_bindings`, `dm_participants`, `forum_tags`, `threads`, `thread_tags`.

Only this module writes and reads these tables by SQL (03-data-model.md, principle 12).

## Actions (05-actions.md)

`space.read`, `space.create`, `space.update`, `space.reorder`, `space.archive`, `space.delete`, `space.restore`, `space.operator.set`, `sidebar.update`, `channel.read`, `channel.create`, `channel.update`, `channel.reorder`, `channel.behavior.read`, `channel.behavior.update`, `channel.operator.set`, `channel.project.bind`, `channel.read_only.set`, `channel.autonomous_runs.set`, `channel.archive`, `channel.delete`, `channel.restore`, `channel.project.trash`, `forum_tag.manage`, `dm.create`, `dm.leave`, `thread.read`, `thread.title.update`, `thread.close`, `thread.reopen`, `thread.delete`, `thread.restore`, `thread.move`, `thread.tags.set`, `agent.config.read`.

## Events and WebSocket ops

- Durable: `thread.created`, `thread.updated`, `thread.closed`, `thread.reopened`, `thread.moved`, `thread.moved_out`, `space.created`, `space.updated`, `space.archived`, `channel.created`, `channel.updated`, `channel.settings_changed`, `channel.archived`, `sidebar.updated`, `sidebar_channel.updated`, `agent.config_changed`.
- Ephemeral: none.
- WebSocket ops (client to server): none.

## Notes for the build

- `Threads.AppendToThread` locks the thread row and assigns the thread sequence (03, 6.2); `messaging` calls it in its transaction.
- The channel prompt, skills and project binding never appear in events; `channel.settings_changed` carries only `settings_version` (04, 2.2).
- A thread can be moved only when the effective operator stays the same (03, `threads`).

## Chapters

[02-architecture.md](../../../../docs/spec/02-architecture.md), [01-product.md](../../../../docs/spec/01-product.md), [07-permissions.md](../../../../docs/spec/07-permissions.md), [09-agents.md](../../../../docs/spec/09-agents.md)

## Statistics source (M6-05)

`chat.StatsSource` (`stats.go`, implemented by `app.Stats` over the queries of
`adapters/postgres/queries/stats.sql`) serves the statistics of `stats`: `StatsChannels` maps the
visible channels to their space (DM channels have none), `StatsThreads` names the threads of the
visible channels with their channel for the runs source, and `ThreadStats` counts `threads_created`
(threads of kind `thread`) and `threads_done` (threads closed in the bucket and still closed) per
bucket and space. It never authorizes; the stats use cases pass only the channels the caller may
read.

## Personal data (M7-06)

`postgres.PersonalData` (`postgres.NewPersonalData(pool)`) is the participant of chat in the
privacy requests (`kernel/personaldata`, 20 sections 4.4 and 5.2). Tables: `spaces`,
`user_space_states`, `user_channel_states`, `channels`, `dm_participants`, `threads`, `thread_tags`.

- Export: the section `sidebar` of `personal.json` with every `user_space_states` row of the
  person, archived spaces included: space ID, collapsed state, personal sort key, personal channel
  order (M4-51), device of the last change and its time; never the space name (schema
  `docs/api/gdpr-export/v1/sections/personal.sidebar.schema.json`). The section `sidebar_channels`
  (M4-51) holds every `user_channel_states` row, archived channels included: channel ID, personal
  post order, the person's own archive time `hidden_at` (PROJ-ARCHIVE), the person's own pins
  `pinned_at` and `pinned_threads` (FEAT-PIN-CHANNELS), device and time; never a
  name or title (schema
  `docs/api/gdpr-export/v1/sections/personal.sidebar_channels.schema.json`).
- Erase: step 3 (`personal`) deletes the person's `user_space_states` rows and then their
  `user_channel_states` rows, one statement each, without an event (`sidebar.updated` and
  `sidebar_channel.updated` are personal to the person, whose devices step 2 already removed).
  Spaces, channels, threads, tags and DM participants stay (03 principle 7): `created_by` and
  `set_by` are evidence and become pseudonymous with step 6 of identity. Every other step has
  nothing to do in chat.
- The names of channels and threads in `messages.jsonl` of messaging come from
  `chat.Structure.PreviewNames`, which messaging asks only for channels the person may still read.
