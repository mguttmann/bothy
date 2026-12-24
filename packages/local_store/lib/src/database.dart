// SPDX-License-Identifier: Apache-2.0

/// The drift database of the apps, schema version 19 (docs/spec/15-client-architecture.md 6, ADR
/// 0029): the mirror tables of 15 6.1 and the local-only tables, `host_key_pins` (M4-36) and
/// the sidebar view state `channel_view_states`, `shell_view_state` (M4-40, M4-42) and
/// `space_view_states` (FIX-device-mirroring-2) included; version 11 adds the code block wrap
/// choice of `shell_view_state` (M4-49), version 12 the personal channel and thread orders of
/// the sidebar (`user_space_states.channel_order`, `user_channel_states`, M4-51), version 13 the
/// seen marks of the sidebar status dots (`thread_seen_states`, M4-52), version 14 the wake-ups
/// of threads (`run_wakes`) and the channel switch `channels.allow_autonomous_runs` (AR-08),
/// version 15 the personal archive of a channel (PROJ-ARCHIVE), version 16 the companion table
/// of the search index (`search_rows`) and the indexes of the lookups by `client_msg_id`,
/// channel and thread (AUD-pkg-local-store-01), version 17 the column `messages.team_handle`
/// (FIX-TEAM-MEMBER-ATTRIBUTION), version 18 the personal pins of a channel and its posts
/// (FEAT-PIN-CHANNELS).
library;

import 'dart:async';
import 'dart:io';

import 'package:drift/drift.dart';

import 'daos/commands_dao.dart';
import 'daos/file_cache_dao.dart';
import 'daos/forum_view_dao.dart';
import 'daos/host_key_pins_dao.dart';
import 'daos/instance_dao.dart';
import 'daos/messages_dao.dart';
import 'daos/outbox_dao.dart';
import 'daos/pending_reads_dao.dart';
import 'daos/personal_dao.dart';
import 'daos/principals_dao.dart';
import 'daos/recent_targets_dao.dart';
import 'daos/runs_dao.dart';
import 'daos/search_dao.dart';
import 'daos/share_inbox_dao.dart';
import 'daos/share_targets_dao.dart';
import 'daos/structure_dao.dart';
import 'daos/sync_state_dao.dart';
import 'daos/threads_dao.dart';
import 'database.steps.dart';
import 'migration_rules.dart';
import 'tables/files.dart';
import 'tables/instance.dart';
import 'tables/local_only.dart';
import 'tables/personal.dart';
import 'tables/runs_agents.dart';
import 'tables/structure.dart';
import 'tables/threads_messages.dart';

part 'database.g.dart';

/// The local database; open it with `openLocalStore` or `openInMemoryForTests`.
@DriftDatabase(
  tables: [
    Spaces,
    UserSpaceStates,
    UserChannelStates,
    Channels,
    ChannelOperators,
    ForumTags,
    Threads,
    ThreadTags,
    Messages,
    ReactionsSummary,
    MyMentions,
    MessageComponents,
    Files,
    MessageAttachments,
    Runs,
    RunWakes,
    Agents,
    Principals,
    Commands,
    ReadStates,
    Drafts,
    UserSettings,
    NotificationPreferences,
    QuietHoursRules,
    InstanceTable,
    Outbox,
    SyncStateTable,
    LoadedRangesTable,
    FileCache,
    ShareInbox,
    ForumViewStates,
    RecentTargets,
    HostKeyPins,
    ChannelViewStates,
    ShellViewStates,
    SpaceViewStates,
    ThreadSeenStates,
    SearchRows,
    PendingReads,
  ],
  include: {'search.drift'},
)
class LocalDatabase extends _$LocalDatabase {
  /// Wraps [executor]; [file] is the database file (null in memory) and [clock] the time
  /// source of the local timestamps.
  LocalDatabase(super.executor, {this.file, DateTime Function()? clock})
    : clock = clock ?? DateTime.now;

  /// The database file, or null for an in-memory database.
  final File? file;

  /// Time source of `last_accessed_at`, `created_at` and `state_changed_at`.
  final DateTime Function() clock;

  @override
  int get schemaVersion => 19;

  /// Closes the database and releases its file, also while watched queries come and go.
  ///
  /// drift closes its stream store first: it awaits the close of each active stream while it
  /// iterates them. Two things must not keep the file open, because the wipe of a logout or a
  /// 4012 deletes it next (R-SY-14):
  ///
  /// - A paused listener (riverpod pauses providers nobody watches) holds the close of its
  ///   stream until it resumes, which may be never. Streams whose listeners all run end within
  ///   the current turn of the event loop, so after that turn the executor closes without the
  ///   rest: the paused stream and every stream behind it in the loop, which gets no done event.
  /// - A stream that a cancelled listener removes meanwhile ends the loop with a
  ///   [ConcurrentModificationError]. The executor closes then as well.
  ///
  /// The streams are dead with the executor in both cases.
  @override
  Future<void> close() async {
    final turn = Completer<bool>();
    final timer = Timer(Duration.zero, () => turn.complete(false));
    final bool ended;
    try {
      ended = await Future.any([_endStreams(), turn.future]);
    } finally {
      timer.cancel();
    }
    await (ended ? super.close() : executor.close());
  }

  /// Ends the watched queries; false when a stream left the store meanwhile.
  Future<bool> _endStreams() async {
    try {
      await streamQueries.close();
      return true;
    } on ConcurrentModificationError {
      return false;
    }
  }

  @override
  MigrationStrategy get migration => MigrationStrategy(
    onCreate: (m) => m.createAll(),
    // `dart run drift_dev make-migrations` writes `database.steps.dart`; each step is built
    // from MigrationRules (docs/DECISIONS.md D-M4-12-6). A stored version above this one (a
    // database of a newer app) cannot be opened; the app wipes it and resyncs.
    onUpgrade: stepByStep(
      // Version 2 (M4-19): the local-only table `forum_view_states`; no row moves.
      from1To2: (m, schema) => m.createTable(schema.forumViewStates),
      // Version 3 (M4-23): the local-only table `recent_targets`; no row moves.
      from2To3: (m, schema) => m.createTable(schema.recentTargets),
      // Version 4 (M4-36): the local-only table `host_key_pins`; no row moves. From here on
      // it is a preserved table (MigrationRules), so later steps keep its rows.
      from3To4: (m, schema) => m.createTable(schema.hostKeyPins),
      // Version 5 (M5-08): the nullable column `instance.app_lock`; the row stays and the next
      // `getInstance` of the engine fills the policy.
      from4To5: (m, schema) =>
          m.addColumn(schema.instance, schema.instance.appLock),
      // Version 6 (M4-40): the local-only tables `channel_view_states` and `shell_view_state`
      // (01 6.8 item 7, D-SB-6) and the column `channels.project_bound` (R-DM-54), false in
      // every kept row; no row moves. The cursor goes, so the next connection loads a whole
      // snapshot that fills the flag of every channel (04 7.3).
      from5To6: (m, schema) async {
        await m.createTable(schema.channelViewStates);
        await m.createTable(schema.shellViewState);
        await m.addColumn(schema.channels, schema.channels.projectBound);
        await MigrationRules.resetCursor(m);
      },
      // Version 7 (M4-42): the column `shell_view_state.channel_column_hidden`, false in the
      // kept row (01 D1, D2: the channel column shows until the person hides it); no row moves.
      from6To7: (m, schema) => m.addColumn(
        schema.shellViewState,
        schema.shellViewState.channelColumnHidden,
      ),
      // Version 8 (M4-45): the columns `shell_view_state.session_column_hidden` and
      // `text_thread_session_shown`, false in the kept row (01 D1, D2: the session column shows
      // beside a forum post and is collapsed beside a thread of a text channel until the person
      // changes it); no row moves.
      from7To8: (m, schema) async {
        await m.addColumn(
          schema.shellViewState,
          schema.shellViewState.sessionColumnHidden,
        );
        await m.addColumn(
          schema.shellViewState,
          schema.shellViewState.textThreadSessionShown,
        );
      },
      // Version 9 (M4-46): the column `channel_view_states.posts_shown_in_full`, false in every
      // kept row (01 6.8 item 3: a forum group shows the limit until the person picks "Show
      // more"); no row moves.
      from8To9: (m, schema) => m.addColumn(
        schema.channelViewStates,
        schema.channelViewStates.postsShownInFull,
      ),
      // Version 10 (FIX-device-mirroring-2): the local-only table `space_view_states`, filled
      // from the stored `user_space_states.collapsed`, so every space keeps the state it showed
      // (01 6.7, R-PR-24: the collapse of a space stays on its device); no row moves.
      from9To10: (m, schema) async {
        await m.createTable(schema.spaceViewStates);
        await m.database.customStatement(
          'INSERT INTO space_view_states (space_id, collapsed) '
          'SELECT space_id, collapsed FROM user_space_states',
        );
      },
      // Version 11 (M4-49): the column `shell_view_state.code_blocks_unwrapped`, false in the
      // kept row (01 6.14 item 1: code blocks wrap until the person switches them); no row
      // moves.
      from10To11: (m, schema) async {
        await m.addColumn(
          schema.shellViewState,
          schema.shellViewState.codeBlocksUnwrapped,
        );
      },
      // Version 12 (M4-51): the column `user_space_states.channel_order`, null (the default
      // order) in every kept row, and the mirror table `user_channel_states`; no row moves. The
      // cursor goes, so the next connection loads a whole snapshot with the orders other
      // devices wrote before this upgrade (04 7.3, D-M4-51-2).
      from11To12: (m, schema) async {
        await m.addColumn(
          schema.userSpaceStates,
          schema.userSpaceStates.channelOrder,
        );
        await m.createTable(schema.userChannelStates);
        await MigrationRules.resetCursor(m);
      },
      // Version 13 (M4-52): the local-only table `thread_seen_states` (01 6.17); no row moves
      // and the cursor stays, because nothing of the mirror changes.
      from12To13: (m, schema) => m.createTable(schema.threadSeenStates),
      // Version 14 (AR-08): the mirror table `run_wakes` and the column
      // `channels.allow_autonomous_runs`, null (unknown) in every kept row; no row moves. The
      // cursor goes, so the next connection loads a whole snapshot (04 7.3); the switch itself
      // is filled by `getChannel` when the channel menu asks, and wake-ups load per thread when
      // it opens.
      from13To14: (m, schema) async {
        await m.createTable(schema.runWakes);
        await m.createIndex(schema.runWakesThread);
        await m.addColumn(schema.channels, schema.channels.allowAutonomousRuns);
        await MigrationRules.resetCursor(m);
      },
      // Version 15 (PROJ-ARCHIVE): the column `user_channel_states.hidden_at` of the mirror, null
      // (shown) in every kept row, and the local-only `space_view_states.archived_expanded`,
      // false (the section "Archived (n)" collapsed); no row moves. The cursor goes, so the next
      // connection loads a whole snapshot with the archives other devices wrote before this
      // upgrade (04 7.3).
      from14To15: (m, schema) async {
        await m.addColumn(
          schema.userChannelStates,
          schema.userChannelStates.hiddenAt,
        );
        await m.addColumn(
          schema.spaceViewStates,
          schema.spaceViewStates.archivedExpanded,
        );
        await MigrationRules.resetCursor(m);
      },
      // Version 16 (AUD-pkg-local-store-01): the local-only table `search_rows` with its
      // indexes, filled from the rows `search_index` holds (one read of the index, once), and
      // the indexes of `messages`, `message_attachments`, `runs` and `files` for lookups that
      // read the whole table before; no row moves and the cursor stays, because nothing of the
      // mirror changes.
      from15To16: (m, schema) async {
        await m.createTable(schema.searchRows);
        // The package always wrote text into the locating columns; COALESCE only keeps a
        // row it did not write from failing the step.
        await m.database.customStatement(
          'INSERT INTO search_rows '
          '(id, kind, target_id, thread_id, channel_id, space_id) '
          "SELECT rowid, COALESCE(kind, ''), COALESCE(target_id, ''), "
          "COALESCE(thread_id, ''), COALESCE(channel_id, ''), "
          "COALESCE(space_id, '') FROM search_index",
        );
        await m.createIndex(schema.searchRowsTarget);
        await m.createIndex(schema.searchRowsThread);
        await m.createIndex(schema.searchRowsChannel);
        await m.createIndex(schema.searchRowsSpace);
        await m.createIndex(schema.messagesClientMsg);
        await m.createIndex(schema.messagesChannel);
        await m.createIndex(schema.messageAttachmentsThread);
        await m.createIndex(schema.messageAttachmentsChannel);
        await m.createIndex(schema.runsChannel);
        await m.createIndex(schema.filesScopeChannel);
      },
      // Version 17 (FIX-TEAM-MEMBER-ATTRIBUTION): the nullable column `messages.team_handle`,
      // null in every kept row; no row moves and the cursor stays. A stored team copy keeps no
      // handle until the server sends it again; the label falls back to the member list.
      from16To17: (m, schema) =>
          m.addColumn(schema.messages, schema.messages.teamHandle),
      // Version 18 (FEAT-PIN-CHANNELS): the columns `user_channel_states.pinned_at` and
      // `pinned_threads` of the mirror, null and empty (not pinned) in every kept row; no row
      // moves. The cursor goes and every row drops to version 0, so the next connection loads a
      // whole snapshot whose rows replace the kept ones with the pins other devices wrote before
      // this upgrade, also at the version this device already holds (04 7.3).
      from17To18: (m, schema) async {
        await m.addColumn(
          schema.userChannelStates,
          schema.userChannelStates.pinnedAt,
        );
        await m.addColumn(
          schema.userChannelStates,
          schema.userChannelStates.pinnedThreads,
        );
        await MigrationRules.reloadRows(m, 'user_channel_states');
      },
      // Version 19 (AUD-PKG-Q18-client-sync-engine): the local-only table `pending_reads`, empty;
      // no row moves and the cursor stays. Reads lost before this version are not recovered.
      from18To19: (m, schema) => m.createTable(schema.pendingReads),
    ),
  );

  /// The mirror tables of 15 6.1 that a resync and a migration may discard: all of them except
  /// `drafts`, which hold unsent work (15 6.2, 04 7.3).
  List<TableInfo<Table, Object?>> get mirrorTables => [
    spaces,
    userSpaceStates,
    userChannelStates,
    channels,
    channelOperators,
    forumTags,
    threads,
    threadTags,
    messages,
    reactionsSummary,
    myMentions,
    messageComponents,
    files,
    messageAttachments,
    runs,
    runWakes,
    agents,
    principals,
    commands,
    readStates,
    userSettings,
    notificationPreferences,
    quietHoursRules,
    instanceTable,
  ];

  /// The tables of `MigrationRules.preservedTables`.
  List<TableInfo<Table, Object?>> get preservedTables => [
    outbox,
    drafts,
    shareInbox,
    hostKeyPins,
  ];

  /// Spaces, sidebar states, channels, operators, forum tags and access views.
  late final StructureDao structureDao = StructureDao(this);

  /// Threads and their tags.
  late final ThreadsDao threadsDao = ThreadsDao(this);

  /// Messages, reactions, pins, mentions, components, files, attachments, loaded ranges.
  late final MessagesDao messagesDao = MessagesDao(this);

  /// Run summaries and the wake-ups of threads.
  late final RunsDao runsDao = RunsDao(this);

  /// Principals and agent cards.
  late final PrincipalsDao principalsDao = PrincipalsDao(this);

  /// Slash commands.
  late final CommandsDao commandsDao = CommandsDao(this);

  /// Read states, drafts, settings, notification preferences, quiet hours.
  late final PersonalDao personalDao = PersonalDao(this);

  /// Instance information.
  late final InstanceDao instanceDao = InstanceDao(this);

  /// Outbox entries.
  late final OutboxDao outboxDao = OutboxDao(this);

  /// Cursor, epoch and session fields.
  late final SyncStateDao syncStateDao = SyncStateDao(this);

  /// The follow-up reads of the sync engine that have not stored their result yet.
  late final PendingReadsDao pendingReadsDao = PendingReadsDao(this);

  /// File cache rows.
  late final FileCacheDao fileCacheDao = FileCacheDao(this);

  /// Offline search.
  late final SearchDao searchDao = SearchDao(this);

  /// Share inbox.
  late final ShareInboxDao shareInboxDao = ShareInboxDao(this);

  /// The reads of the share sheet's targets.
  late final ShareTargetsDao shareTargetsDao = ShareTargetsDao(this);

  /// How forums and channel groups look on this device: the Done section, the collapsed
  /// thread groups and the pinned forum overview.
  late final ForumViewDao forumViewDao = ForumViewDao(this);

  /// The recently visited targets of the quick switcher on this device.
  late final RecentTargetsDao recentTargetsDao = RecentTargetsDao(this);

  /// The pinned host keys of this device (15 23.3).
  late final HostKeyPinsDao hostKeyPinsDao = HostKeyPinsDao(this);
}
