// SPDX-License-Identifier: Apache-2.0

/// Removal of targets on `access.changed` with `removed`, on `thread.moved_out` and on a
/// deletion (04 8.3, 15 6.3, 01 6.18), and the wipe on `4012` (R-SY-14).
library;

import 'dart:io';

import 'package:drift/drift.dart';

import 'cascade.dart';
import 'daos/upsert.dart';
import 'database.dart';
import 'models.dart';
import 'search_rows.dart';

/// Removal and wipe on the [LocalDatabase].
extension LocalStoreRemoval on LocalDatabase {
  /// Deletes in one transaction everything of [removed] (04 8.3 item 3): a space with its
  /// channels, a channel with its threads, a thread with its messages, attachments, reaction
  /// summaries, mentions, components, runs, drafts, read states, loaded ranges, search rows and
  /// file cache rows, plus the sidebar state, operator setting, forum tags, commands,
  /// notification preferences, recently visited rows (`recent_targets`, M4-23) and the
  /// collapsed thread groups (`channel_view_states`, M4-40) and spaces (`space_view_states`,
  /// FIX-device-mirroring-2) of the targets. Outbox entries
  /// stay: they fail with `404` and keep their text (04 8.3 item 4). Host targets are ignored,
  /// and the pinned host keys (`host_key_pins`, M4-36) stay: a pin is a trust anchor that only
  /// the [wipe] deletes (15 6.1).
  ///
  /// [keepOrder] keeps the person's synced order rows (`user_space_states` and
  /// `user_channel_states`, M4-51) of the targets: a deleted item leaves the lists, and an
  /// undo puts it back in its place (D-DEL-8). Access loss leaves no order behind.
  ///
  /// Returns the paths of the deleted file cache rows; the caller deletes the bytes (M4-22).
  Future<List<String>> removeTargets(
    List<TargetRef> removed, {
    bool keepOrder = false,
  }) => transaction(() async {
    List<String> idsOf(RemovedTargetKind kind) => [
      for (final t in removed)
        if (t.kind == kind) t.id,
    ];
    final spaceIds = idsOf(RemovedTargetKind.space);
    final channelIds = {...idsOf(RemovedTargetKind.channel)};
    if (spaceIds.isNotEmpty) {
      final rows = await customSelect(
        'SELECT id FROM channels WHERE space_id IN ${placeholders(spaceIds.length)}',
        variables: textVariables(spaceIds),
      ).get();
      channelIds.addAll(rows.map((r) => r.read<String>('id')));
    }
    final threadIds = {...idsOf(RemovedTargetKind.thread)};
    if (channelIds.isNotEmpty) {
      // Rows below a thread may outlive its thread row (the cleanup dropped the thread, a
      // later event stored a message again), so the threads come from every table that
      // carries the channel.
      final ids = placeholders(channelIds.length);
      final rows = await customSelect(
        'SELECT id FROM threads WHERE channel_id IN $ids '
        'UNION SELECT thread_id FROM messages WHERE channel_id IN $ids '
        'UNION SELECT thread_id FROM message_attachments WHERE channel_id IN $ids '
        'UNION SELECT thread_id FROM runs WHERE channel_id IN $ids '
        'UNION SELECT thread_id FROM read_states WHERE channel_id IN $ids',
        variables: [for (var i = 0; i < 5; i++) ...textVariables(channelIds)],
      ).get();
      threadIds.addAll(rows.map((r) => r.read<String>('id')));
    }
    final paths = [
      ...await deleteThreads(this, threadIds.toList(), withDrafts: true),
    ];
    final channels = channelIds.toList();
    if (channels.isNotEmpty) {
      // Files of the channels that no message attaches any more (an edit dropped the
      // attachment) still hold cached content of the target (04 8.3 item 3, T-DV-01).
      final scoped = await customSelect(
        'SELECT id FROM files WHERE scope_channel_id IN ${placeholders(channels.length)}',
        variables: textVariables(channels),
      ).get();
      paths.addAll(
        await deleteOrphanFiles(this, [
          for (final r in scoped) r.read<String>('id'),
        ]),
      );
    }
    await _deleteWhereIn(channels, 'drafts', 'channel_id', {drafts});
    await _deleteWhereIn(channels, 'forum_tags', 'channel_id', {forumTags});
    await _deleteWhereIn(channels, 'channel_operators', 'channel_id', {
      channelOperators,
    });
    await _deleteSearchRows(channels, 'channel_id');
    await _deleteWhereIn(channels, 'channels', 'id', {this.channels});
    // A removed channel leaves no view state behind (04 8.3; 01 6.8 item 7).
    await _deleteWhereIn(channels, 'channel_view_states', 'channel_id', {
      channelViewStates,
    });
    if (!keepOrder) {
      // A removed channel leaves no personal thread order behind (04 8.3; M4-51).
      await _deleteWhereIn(channels, 'user_channel_states', 'channel_id', {
        userChannelStates,
      });
      await _deleteWhereIn(spaceIds, 'user_space_states', 'space_id', {
        userSpaceStates,
      });
    }
    // A removed space leaves no collapse state of this device behind (04 8.3; 01 6.7).
    await _deleteWhereIn(spaceIds, 'space_view_states', 'space_id', {
      spaceViewStates,
    });
    await _deleteSearchRows(spaceIds, 'space_id');
    await _deleteWhereIn(spaceIds, 'spaces', 'id', {spaces});
    // A removed target must not stay in the quick switcher's recent list (01 D6, 04 8.3).
    await _deleteRecent(RecentTargetKind.space, spaceIds);
    await _deleteRecent(RecentTargetKind.channel, channels);
    await _deleteRecent(RecentTargetKind.thread, threadIds.toList());
    final scopes = [...spaceIds, ...channels];
    await _deleteWhereIn(scopes, 'commands', 'scope_id', {commands});
    await _deleteWhereIn(scopes, 'notification_preferences', 'target_id', {
      notificationPreferences,
    });
    return paths;
  });

  /// Closes the database and deletes its file with the `-wal` and `-shm` files (R-SY-14, on
  /// `4012`); an in-memory database is only closed. The app deletes keys, tokens and the file
  /// cache bytes (M4-18).
  Future<void> wipe() async {
    await close();
    final path = file?.path;
    if (path == null) return;
    for (final name in [path, '$path-wal', '$path-shm', '$path-journal']) {
      try {
        await File(name).delete();
      } on PathNotFoundException {
        // Not there, or another end of the same account deleted it first: nothing is left.
      }
    }
  }

  Future<void> _deleteRecent(RecentTargetKind kind, List<String> ids) async {
    if (ids.isEmpty) return;
    await customUpdate(
      'DELETE FROM recent_targets WHERE kind = ? AND target_id IN ${placeholders(ids.length)}',
      variables: [Variable<String>(kind.code), ...textVariables(ids)],
      updates: {recentTargets},
      updateKind: UpdateKind.delete,
    );
  }

  Future<void> _deleteSearchRows(List<String> ids, String column) async {
    if (ids.isEmpty) return;
    await deleteSearchRows(
      this,
      '$column IN ${placeholders(ids.length)}',
      textVariables(ids),
    );
  }

  Future<void> _deleteWhereIn(
    List<String> ids,
    String table,
    String column,
    Set<TableInfo<Table, Object?>> updates,
  ) async {
    if (ids.isEmpty) return;
    await customUpdate(
      'DELETE FROM $table WHERE $column IN ${placeholders(ids.length)}',
      variables: textVariables(ids),
      updates: updates,
      updateKind: UpdateKind.delete,
    );
  }
}
