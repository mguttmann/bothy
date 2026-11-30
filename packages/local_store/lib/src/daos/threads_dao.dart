// SPDX-License-Identifier: Apache-2.0

/// Access to threads and their tags (15 6.1 `threads`, `thread_tags`).
library;

import 'package:domain/domain.dart';
import 'package:drift/drift.dart';

import '../database.dart';
import '../mappers/codec.dart';
import '../mappers/threads_messages.dart';
import 'grouped_watch.dart';
import 'upsert.dart';

/// Data access object of threads; hands out domain types only.
final class ThreadsDao {
  /// Creates the DAO on a database; use `LocalDatabase.threadsDao`.
  ThreadsDao(this._db);

  final LocalDatabase _db;

  /// Stores [thread] and its tags if its version is newer, in one transaction; returns whether
  /// it applied. A new row starts with `last_accessed_at` = now, so the cleanup counts its age
  /// from the time it reached the device.
  Future<bool> upsertIfNewer(Thread thread) => _db.transaction(() async {
    final insert = threadToCompanion(thread, _db.clock());
    final applied = await upsertIfNewerVersion(
      _db,
      _db.threads,
      insert,
      update: insert.copyWith(lastAccessedAt: const Value.absent()),
      version: (t) => t.version,
    );
    if (applied) {
      await (_db.delete(
        _db.threadTags,
      )..where((t) => t.threadId.equals(thread.id.value))).go();
      await _db.batch(
        (b) => b.insertAll(_db.threadTags, [
          for (final tag in thread.tagIds)
            ThreadTagsCompanion.insert(
              threadId: thread.id.value,
              tagId: tag.value,
            ),
        ]),
      );
    }
    return applied;
  });

  /// The thread [id] with its tags, or null.
  Future<Thread?> byId(ThreadId id) async {
    final row = await (_db.select(
      _db.threads,
    )..where((t) => t.id.equals(id.value))).getSingleOrNull();
    return row == null ? null : threadFromRow(row, await _tags(row.id));
  }

  /// The thread [id], emitted on every change of the thread or its tags.
  ///
  /// Each trigger statement has its own text: drift shares streams of equal SQL, and the
  /// first stream's tables would decide for all of them.
  Stream<Thread?> watchThread(ThreadId id) => _db
      .customSelect(
        'SELECT 1 AS thread_watch',
        readsFrom: {_db.threads, _db.threadTags},
      )
      .watch()
      .asyncMap((_) => byId(id));

  /// The threads of [channelId], latest activity first (post list, 03 `threads`).
  Stream<List<Thread>> watchForChannel(ChannelId channelId) => _db
      .customSelect(
        'SELECT 1 AS channel_threads_watch',
        readsFrom: {_db.threads, _db.threadTags},
      )
      .watch()
      .asyncMap(
        // One read of the threads and one of their tags, in one transaction, instead of a tag
        // query per thread on every emission.
        (_) => _db.transaction(() async {
          final rows =
              await (_db.select(_db.threads)
                    ..where((t) => t.channelId.equals(channelId.value))
                    ..orderBy([
                      (t) => OrderingTerm(
                        expression: t.lastActivityAt,
                        mode: OrderingMode.desc,
                      ),
                    ]))
                  .get();
          final tags = await _tagsOfChannel(channelId);
          return [
            for (final row in rows)
              threadFromRow(row, tags[row.id] ?? const []),
          ];
        }),
      );

  /// Every stored thread by channel, latest activity first within a channel: the one stream
  /// behind the sidebar and the post lists of all channels (finding #1152). A change of
  /// `threads` or `thread_tags` costs one read of the threads and one of the tags, whatever the
  /// number of channels and threads; a result equal to the last one emits nothing, and the list
  /// of a channel whose threads did not change is the same object as before
  /// ([watchGrouped]). A channel without stored threads has no key.
  Stream<Map<ChannelId, List<Thread>>> watchByChannel() => watchGrouped(
    () => _db
        .customSelect(
          'SELECT 1 AS threads_by_channel_watch',
          readsFrom: {_db.threads, _db.threadTags},
        )
        .watch(),
    () => _db.transaction(() async {
      final rows =
          await (_db.select(_db.threads)..orderBy([
                (t) => OrderingTerm(
                  expression: t.lastActivityAt,
                  mode: OrderingMode.desc,
                ),
              ]))
              .get();
      final tags = await _tagsWhere('', const []);
      return [
        for (final row in rows) threadFromRow(row, tags[row.id] ?? const []),
      ];
    }),
    (t) => t.channelId,
  );

  /// The threads with an ID of [ids] that are stored, latest activity first, emitted on every
  /// change of the threads or their tags (the recent threads of the quick switcher).
  Stream<List<Thread>> watchByIds(Set<ThreadId> ids) {
    if (ids.isEmpty) return Stream.value(const []);
    final values = [for (final id in ids) id.value];
    return _db
        .customSelect(
          'SELECT 1 AS threads_by_ids_watch',
          readsFrom: {_db.threads, _db.threadTags},
        )
        .watch()
        .asyncMap(
          (_) => _db.transaction(() async {
            final rows =
                await (_db.select(_db.threads)
                      ..where((t) => t.id.isIn(values))
                      ..orderBy([
                        (t) => OrderingTerm(
                          expression: t.lastActivityAt,
                          mode: OrderingMode.desc,
                        ),
                      ]))
                    .get();
            final tags = await _tagsWhere(
              'WHERE tt.thread_id IN (${List.filled(values.length, '?').join(', ')}) ',
              [for (final v in values) Variable<String>(v)],
            );
            return [
              for (final row in rows)
                threadFromRow(row, tags[row.id] ?? const []),
            ];
          }),
        );
  }

  /// Up to [limit] threads (no main histories, no empty titles) whose title has a word
  /// starting with every word of [query], ignoring case and diacritics; the titles that start
  /// with [query] first, then the latest activity. Emitted again on every change of the threads
  /// or the index. The quick switcher's local thread source (14 4.9, finding #1298): one indexed
  /// read over the title rows of the offline search (`search_index`, kind `thread_title`, which
  /// `storeThread` writes with every thread) instead of every thread in memory. A query without
  /// a letter or digit finds nothing.
  Stream<List<Thread>> watchTitleMatches(String query, {required int limit}) {
    final words = query
        .toLowerCase()
        .split(RegExp(r'[^\p{L}\p{N}]+', unicode: true))
        .where((w) => w.isNotEmpty)
        .toList();
    if (words.isEmpty || limit <= 0) return Stream.value(const []);
    final match = [for (final w in words) '"$w"*'].join(' ');
    final prefix = query.trim().toLowerCase();
    return _db
        .customSelect(
          'SELECT t.* FROM search_index s JOIN threads t ON t.id = s.target_id '
          "WHERE search_index MATCH ? AND s.kind = 'thread_title' "
          "AND t.kind <> 'main' AND t.title <> '' "
          'ORDER BY substr(lower(t.title), 1, ?) = ? DESC, '
          't.last_activity_at DESC LIMIT ?',
          variables: [
            Variable<String>(match),
            Variable<int>(prefix.length),
            Variable<String>(prefix),
            Variable<int>(limit),
          ],
          readsFrom: {_db.threads, _db.threadTags, _db.searchIndex},
        )
        .watch()
        .asyncMap((rows) async {
          final threads = [for (final r in rows) _db.threads.map(r.data)];
          if (threads.isEmpty) return const <Thread>[];
          final values = [for (final t in threads) t.id];
          final tags = await _tagsWhere(
            'WHERE tt.thread_id IN (${List.filled(values.length, '?').join(', ')}) ',
            [for (final v in values) Variable<String>(v)],
          );
          return [
            for (final row in threads)
              threadFromRow(row, tags[row.id] ?? const []),
          ];
        });
  }

  /// Moves the `last_activity_at` of the stored thread [id] forward to [at] when [at] is later;
  /// returns whether it changed. A new message advances its thread's activity on the server
  /// (04 3.2) without a `thread.updated`, so the client applies the time of the message itself
  /// (04 6.3 item 4); the version stays, so the next thread change of the server still applies.
  /// A thread that is not stored, or whose activity is not older, is left alone.
  Future<bool> advanceActivity(ThreadId id, DateTime at) =>
      _db.transaction(() async {
        final row = await (_db.select(
          _db.threads,
        )..where((t) => t.id.equals(id.value))).getSingleOrNull();
        if (row == null || !at.isAfter(row.lastActivityAt)) return false;
        await (_db.update(_db.threads)..where((t) => t.id.equals(id.value)))
            .write(ThreadsCompanion(lastActivityAt: Value(at)));
        return true;
      });

  /// Moves the stored rows below the thread [id] into the channel [channelId] of [spaceId] (null
  /// for a direct message): messages, attachments, run summaries, the read state, drafts and
  /// search rows. The server moves the content with the thread (`thread.move`, brief M1-62
  /// note 1f) and the client learns only the thread's new channel, so a later removal of the
  /// source channel (04 8.3) must not take the moved thread with it. Runs in one transaction.
  Future<void> moveContent(
    ThreadId id,
    ChannelId channelId, {
    SpaceId? spaceId,
  }) => _db.transaction(() async {
    final args = [
      Variable<String>(channelId.value),
      Variable<String>(id.value),
    ];
    for (final (table, info) in <(String, TableInfo<Table, Object?>)>[
      ('messages', _db.messages),
      ('message_attachments', _db.messageAttachments),
      ('runs', _db.runs),
      ('read_states', _db.readStates),
      ('drafts', _db.drafts),
    ]) {
      await _db.customUpdate(
        'UPDATE $table SET channel_id = ? WHERE thread_id = ?',
        variables: args,
        updates: {info},
      );
    }
    // FTS5 columns are text; an absent space is stored as an empty text (`SearchDao`).
    final search = [
      Variable<String>(channelId.value),
      Variable<String>(spaceId?.value ?? ''),
      Variable<String>(id.value),
    ];
    await _db.customUpdate(
      'UPDATE search_index SET channel_id = ?, space_id = ? WHERE rowid IN '
      '(SELECT id FROM search_rows WHERE thread_id = ?)',
      variables: search,
      updates: {_db.searchIndex},
    );
    await _db.customUpdate(
      'UPDATE search_rows SET channel_id = ?, space_id = ? WHERE thread_id = ?',
      variables: search,
      updates: {_db.searchRows},
    );
  });

  /// Records that the person has thread [id] on screen now; the cleanup keeps the content of
  /// a thread accessed within `client.cache_max_age` (15 6.3). A thread that is not stored is
  /// left alone. The write wakes no watcher of the threads: no value this package hands out
  /// carries the access time, and the app records it whenever a thread comes on screen.
  Future<void> touch(ThreadId id) async {
    await _db.customUpdate(
      'UPDATE threads SET last_accessed_at = ? WHERE id = ?',
      variables: [
        Variable<int>(toMillis(_db.clock())),
        Variable<String>(id.value),
      ],
    );
  }

  /// The tags of every stored thread of [channelId], by thread ID, each list ordered by tag.
  Future<Map<String, List<ForumTagId>>> _tagsOfChannel(
    ChannelId channelId,
  ) async {
    final rows = await _db
        .customSelect(
          'SELECT tt.thread_id AS thread_id, tt.tag_id AS tag_id FROM thread_tags tt '
          'JOIN threads t ON t.id = tt.thread_id WHERE t.channel_id = ? '
          'ORDER BY tt.thread_id, tt.tag_id',
          variables: [Variable<String>(channelId.value)],
          readsFrom: {_db.threads, _db.threadTags},
        )
        .get();
    final byThread = <String, List<ForumTagId>>{};
    for (final row in rows) {
      (byThread[row.read<String>('thread_id')] ??= []).add(
        ForumTagId.parse(row.read<String>('tag_id')),
      );
    }
    return byThread;
  }

  /// The tags of the threads [where] selects from `thread_tags tt` (empty for every thread), by
  /// thread ID, each list ordered by tag.
  Future<Map<String, List<ForumTagId>>> _tagsWhere(
    String where,
    List<Variable<Object>> variables,
  ) async {
    final rows = await _db
        .customSelect(
          'SELECT tt.thread_id AS thread_id, tt.tag_id AS tag_id FROM thread_tags tt '
          '${where}ORDER BY tt.thread_id, tt.tag_id',
          variables: variables,
          readsFrom: {_db.threadTags},
        )
        .get();
    final byThread = <String, List<ForumTagId>>{};
    for (final row in rows) {
      (byThread[row.read<String>('thread_id')] ??= []).add(
        ForumTagId.parse(row.read<String>('tag_id')),
      );
    }
    return byThread;
  }

  Future<List<ForumTagId>> _tags(String threadId) async {
    final rows =
        await (_db.select(_db.threadTags)
              ..where((t) => t.threadId.equals(threadId))
              ..orderBy([(t) => OrderingTerm(expression: t.tagId)]))
            .get();
    return [for (final row in rows) ForumTagId.parse(row.tagId)];
  }
}
