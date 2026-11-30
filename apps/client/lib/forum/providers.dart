// SPDX-License-Identifier: Apache-2.0

/// Riverpod providers of the forum post list over the local database (15 4; brief M4-19
/// Design notes 1, 3 and 4): the threads, tags and runs of a forum, the filters, the list
/// with the Done section, the Done collapse state of this device and the paging through
/// `listChannelThreads`.
library;

import 'package:domain/domain.dart';
import 'package:flutter/foundation.dart' show listEquals;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:local_store/local_store.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';
import 'package:sync_engine/sync_engine.dart';

import '../app/providers/session.dart';
import '../files/upload_executor.dart' show UploadOps;
import '../sidebar/providers.dart';
import '../sync/thread_ops.dart';
import 'failed_post_notice.dart';
import 'forum_model.dart';
import 'project_readiness.dart';

part 'providers.g.dart';

/// The server side of the project banner over the signed-in session (F-PROJEKT-BEREIT), null
/// without a session; tests override it.
@riverpod
ProjectReadinessPort? projectReadinessPort(Ref ref) {
  final services = ref.watch(signedInServicesProvider);
  return services == null ? null : ApiProjectReadinessPort(services.auth.api);
}

/// The readiness of the project forum [forumId] for its banners (F-PROJEKT-BEREIT): read once
/// while a banner of the forum is shown, so the banner over the post list and the banner of each
/// chat share one read and a chat switch inside the forum asks nothing. "Check again" and an
/// owner action read again (`ref.invalidate`); leaving the forum ends the cache. A failed read is
/// the provider's error, shown by the banner, and is not repeated by Riverpod
/// ([_noRetry]). The banner asks only for a person with `manage`.
@Riverpod(retry: _noRetry)
Future<ProjectReadinessView?> projectReadiness(Ref ref, String forumId) async {
  final port = ref.watch(projectReadinessPortProvider);
  if (port == null) return null;
  return port.read(ChannelId.parse(forumId));
}

Duration? _noRetry(int retryCount, Object error) => null;

/// The channel [channelId] on every change, null while it is not stored; a channel that is
/// stored later (opened by a link before the sync brought it) shows when it arrives.
@riverpod
Stream<Channel?> storedChannel(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(null)
      : db.structureDao.watchChannel(ChannelId.parse(channelId));
}

/// Every stored thread by channel, latest activity first within a channel (finding #1152):
/// the one database stream behind [forumThreadsProvider] of every channel, so a stored message
/// costs the same reads whatever the number of channels (`ThreadsDao.watchByChannel`).
@riverpod
Stream<Map<ChannelId, List<Thread>>> storedThreadsByChannel(Ref ref) {
  final db = ref.watch(localDatabaseProvider);
  return db == null ? Stream.value(const {}) : db.threadsDao.watchByChannel();
}

/// The stored threads of [channelId], latest activity first; empty while they load. Selected
/// from [storedThreadsByChannelProvider]: it changes only when the threads of this channel do,
/// because the stream keeps the list of an unchanged channel.
@riverpod
List<Thread> forumThreads(Ref ref, String channelId) {
  final id = ChannelId.parse(channelId);
  return ref.watch(
    storedThreadsByChannelProvider.select(
      (AsyncValue<Map<ChannelId, List<Thread>>> v) =>
          v.value?[id] ?? const <Thread>[],
    ),
  );
}

/// The tags of the forum [channelId] in their order.
@riverpod
Stream<List<ForumTag>> forumTags(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(const [])
      : db.structureDao.watchForumTags(ChannelId.parse(channelId));
}

/// Every stored run by channel in queue order (finding #1152): the one database stream behind
/// [channelRunsProvider] of every channel (`RunsDao.watchByChannel`).
@riverpod
Stream<Map<ChannelId, List<RunSummary>>> storedRunsByChannel(Ref ref) {
  final db = ref.watch(localDatabaseProvider);
  return db == null ? Stream.value(const {}) : db.runsDao.watchByChannel();
}

/// The stored runs of [channelId] in queue order; empty while they load. Selected from
/// [storedRunsByChannelProvider], so it changes only when the runs of this channel do.
@riverpod
List<RunSummary> channelRuns(Ref ref, String channelId) {
  final id = ChannelId.parse(channelId);
  return ref.watch(
    storedRunsByChannelProvider.select(
      (AsyncValue<Map<ChannelId, List<RunSummary>>> v) =>
          v.value?[id] ?? const <RunSummary>[],
    ),
  );
}

/// Whether the Done section of [channelId] is collapsed on this device (01 6.1; collapsed by
/// default; docs/DECISIONS.md D-M4-19-4).
@riverpod
Stream<bool> doneCollapsed(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(true)
      : db.forumViewDao.watchDoneCollapsed(ChannelId.parse(channelId));
}

/// Whether the forum overview is pinned as its own column on this device (01 D15, 6.8 item 7;
/// kept in the local view state, never synchronized, D-SB-6). False until stored.
@riverpod
Stream<bool> overviewPinned(Ref ref) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(false)
      : db.forumViewDao.watchOverviewPinned();
}

/// Whether the channel column next to an open thread is hidden on this device (01 D1, D2;
/// M4-42): the main history of a text channel or the pinned overview of a forum. Kept in the
/// local view state, never synchronized, like the pin (D-SB-6). False until stored.
@riverpod
Stream<bool> channelColumnHidden(Ref ref) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(false)
      : db.forumViewDao.watchChannelColumnHidden();
}

/// Hides or shows the channel column next to an open thread on this device (M4-42); [db] is
/// the local database of `localDatabaseProvider`. Read and write run in one transaction, so two
/// quick presses cannot read the same value.
Future<void> toggleChannelColumn(LocalDatabase? db) async {
  if (db == null) return;
  await db.transaction(() async {
    final hidden = await db.forumViewDao.channelColumnHidden();
    await db.forumViewDao.setChannelColumnHidden(hidden: !hidden);
  });
}

/// Pins or unpins the forum overview as its own column on this device (01 D15, 6.8 item 7);
/// read and write run in one transaction, like [toggleChannelColumn].
Future<void> toggleOverviewPinned(LocalDatabase? db) async {
  if (db == null) return;
  await db.transaction(() async {
    final pinned = await db.forumViewDao.overviewPinned();
    await db.forumViewDao.setOverviewPinned(pinned: !pinned);
  });
}

/// The person's stored draft of a new post in [channelId] (03 `drafts` with `thread_id` NULL;
/// 01 6.8 item 8, brief M4-41), or null.
@riverpod
Stream<Draft?> channelDraft(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(null)
      : db.personalDao.watchDraft(channelId: ChannelId.parse(channelId));
}

/// A new post of a forum this device sent and the server has not created yet: a `createThread`
/// entry of the outbox that is not confirmed (01 6.6; brief M4-41).
final class PendingPost {
  /// Creates the post of entry [entryId].
  const PendingPost({
    required this.entryId,
    required this.title,
    required this.failed,
    required this.createdAt,
  });

  /// The outbox entry.
  final String entryId;

  /// The title, '' without one.
  final String title;

  /// Whether the server refused it (`failed`), or one of its uploads failed for good so it
  /// cannot go without the person (FEAT-NEW-CHAT-ATTACH, FNCA/4).
  final bool failed;

  /// When it was put into the outbox.
  final DateTime createdAt;

  @override
  bool operator ==(Object other) =>
      other is PendingPost &&
      other.entryId == entryId &&
      other.title == title &&
      other.failed == failed &&
      other.createdAt == createdAt;

  @override
  int get hashCode => Object.hash(entryId, title, failed, createdAt);
}

/// The new posts of the forum [channelId] that wait in the outbox or were refused, newest first.
/// Threads from a message (`parent_message_id`) are not posts of the forum's list.
@riverpod
Stream<List<PendingPost>> pendingPosts(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  if (db == null) return Stream.value(const []);
  return db.outboxDao
      .watchEntriesFor(null)
      .map((entries) {
        final byId = {for (final e in entries) e.id: e};
        final posts = <PendingPost>[];
        for (final e in entries) {
          if (e.kind != ThreadOps.createThread ||
              e.state == OutboxState.confirmed) {
            continue;
          }
          final post = CreateThreadPayload.fromJson(decodePayload(e.payload));
          if (post.channelId != channelId || post.parentMessageId != null) {
            continue;
          }
          posts.add(
            PendingPost(
              entryId: e.id,
              title: post.title ?? '',
              failed:
                  e.state == OutboxState.failed ||
                  _failedUploadsOf(e, byId).isNotEmpty,
              createdAt: e.createdAt,
            ),
          );
        }
        return posts..sort((a, b) => b.createdAt.compareTo(a.createdAt));
        // A draft write changes the entries without a thread on every key press; an equal list
        // is not given again, so the sidebar does not rebuild for it.
      })
      .distinct(listEquals);
}

/// The text of the newest draft write of the person's draft of a new post in [channelId] that
/// this device has not had confirmed yet, or null when none waits (04 13; brief M4-41): newer
/// than the stored draft, so the draft row and the new chat view use it, also after a restart
/// while offline. A new post queued after that write ends the draft (`clear_draft`), so it
/// gives null then.
@riverpod
Stream<String?> unsentChannelDraft(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  if (db == null) return Stream.value(null);
  return db.outboxDao.watchEntriesFor(null).map((entries) {
    String? text;
    for (final e in entries) {
      if (e.state.isFinal) continue;
      final json = decodePayload(e.payload);
      if (json[CreateThreadPayload.channelIdKey] != channelId) continue;
      if (e.kind == ThreadOps.putChannelDraft) {
        text = ChannelDraftPayload.fromJson(json).contentMd;
      } else if (e.kind == ThreadOps.deleteChannelDraft ||
          (e.kind == ThreadOps.createThread &&
              CreateThreadPayload.fromJson(json).parentMessageId == null)) {
        text = null;
      }
    }
    return text;
  }).distinct();
}

/// A title and tags the new chat view of a forum starts with (brief M4-41): "Edit" of a refused
/// post hands them over, because the server's draft has neither (D-M4-41-2). The view takes
/// them once ([take]).
@Riverpod(keepAlive: true)
class NewChatPreset extends _$NewChatPreset {
  @override
  Map<ChannelId, (String, List<ForumTagId>)> build() => const {};

  /// Sets [title] and [tags] for the next new chat view of [forum].
  void set(ChannelId forum, String title, List<ForumTagId> tags) =>
      state = {...state, forum: (title, tags)};

  /// Takes the preset of [forum], or null.
  (String, List<ForumTagId>)? take(ChannelId forum) {
    final preset = state[forum];
    if (preset == null) return null;
    state = {
      for (final MapEntry(:key, :value) in state.entries)
        if (key != forum) key: value,
    };
    return preset;
  }
}

/// The new posts of [channelId] that cannot go without the person, oldest first (04 13.2 item
/// 5): those the server refused (`createThread` entries of the outbox in `failed`) and those
/// that wait for an upload that failed for good (FEAT-NEW-CHAT-ATTACH, FNCA/4), which would
/// otherwise read "Sending" for ever.
@riverpod
Stream<List<FailedPost>> failedPosts(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  if (db == null) return Stream.value(const []);
  return db.outboxDao.watchEntriesFor(null).map((entries) {
    final byId = {for (final e in entries) e.id: e};
    return [
      for (final e in entries)
        if (e.kind == ThreadOps.createThread) ?_failedPost(e, channelId, byId),
    ];
  });
}

/// The upload entries of [post] (in [byId]) that failed for good.
List<OutboxEntry> _failedUploadsOf(
  OutboxEntry post,
  Map<String, OutboxEntry> byId,
) => [
  for (final id in post.dependsOn?.split(',') ?? const <String>[])
    if (byId[id] case final up?
        when up.kind == UploadOps.upload && up.state == OutboxState.failed)
      up,
];

/// The post of entry [e] that cannot go when it belongs to [channelId], else null: refused by
/// the server, or waiting for a failed upload (whose reason it shows).
FailedPost? _failedPost(
  OutboxEntry e,
  String channelId,
  Map<String, OutboxEntry> byId,
) {
  final body = decodePayload(e.payload);
  final title = body['title'];
  if (body['channel_id'] != channelId || title is! String) return null;
  final refused = e.state == OutboxState.failed;
  final uploads = refused ? const <OutboxEntry>[] : _failedUploadsOf(e, byId);
  if (!refused && uploads.isEmpty) return null;
  final cause = refused ? e : uploads.first;
  return FailedPost(
    entryId: e.id,
    title: title,
    contentMd: body['content_md'] as String? ?? '',
    tagIds: [
      for (final t in body['tag_ids'] as List? ?? const [])
        if (t is String) ForumTagId.parse(t),
    ],
    code: cause.lastErrorCode,
    reason: cause.lastErrorReason,
    uploadFailed: !refused,
    hasFiles: (body['attachment_keys'] as List?)?.isNotEmpty ?? false,
  );
}

/// The display names of the stored principals (the operator agent of a row).
@riverpod
Stream<Map<PrincipalId, String>> principalNames(Ref ref) {
  final db = ref.watch(localDatabaseProvider);
  if (db == null) return Stream.value(const {});
  return db.principalsDao.watchAll().map(
    (all) => {for (final p in all) p.id: p.displayName},
  );
}

/// The filters of the post list of [channelId]; they last while the app runs.
@Riverpod(keepAlive: true)
class PostListFilterOf extends _$PostListFilterOf {
  @override
  PostListFilter build(String channelId) => const PostListFilter();

  /// Sets the view chip.
  void setView(PostView view) => state = state.copyWith(view: view);

  /// Sets the selected tags.
  void setTags(Set<ForumTagId> tags) => state = state.copyWith(tags: tags);

  /// Sets the sort.
  void setSort(ForumSort sort) => state = state.copyWith(sort: sort);
}

/// The post list of [channelId] with [filter] (`buildPostList`); null while the channel is
/// not stored.
@riverpod
PostListModel? postList(Ref ref, String channelId, PostListFilter filter) {
  final channel = ref.watch(storedChannelProvider(channelId)).value;
  if (channel == null) return null;
  return buildPostList(
    threads: ref.watch(forumThreadsProvider(channelId)),
    channel: channel,
    filter: filter,
    counts: ref.watch(threadCountsOfProvider(channelId)),
    runs: ref.watch(channelRunsProvider(channelId)),
    me: ref.watch(ownPrincipalProvider).value?.id,
  );
}

/// The scroll offset of the post list of [channelId] where the person left it; it lasts while
/// the app runs, so opening a post (another route, a new column) keeps the place.
@Riverpod(keepAlive: true)
class PostListOffset extends _$PostListOffset {
  @override
  double build(String channelId) => 0;

  /// Keeps [offset].
  void keep(double offset) => state = offset;
}

/// Where the paging of a post list stands.
final class PagerState {
  /// Creates the state.
  const PagerState({
    this.cursor,
    this.hasMore = true,
    this.loading = false,
    this.pages = 0,
    this.failed = false,
  });

  /// The cursor of the next page; null before the first page and after the last.
  final String? cursor;

  /// Whether a further page may exist (`next_cursor` was present, or nothing loaded yet).
  final bool hasMore;

  /// Whether a page is being loaded.
  final bool loading;

  /// The pages loaded so far.
  final int pages;

  /// Whether the last page failed; the list then loads again only when the person scrolls.
  final bool failed;
}

/// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
/// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
/// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
/// because the new database holds none of the loaded pages (D-M4-19-16).
@Riverpod(keepAlive: true)
class ForumPager extends _$ForumPager {
  @override
  PagerState build(String channelId, String sort) {
    ref.watch(syncEngineProvider);
    return const PagerState();
  }

  /// Loads the next page; does nothing while one loads, after the last one and without an
  /// engine. A failed read (offline, an error answer) keeps the cursor and marks the state
  /// [PagerState.failed], so the next try waits for the person's scrolling instead of looping.
  Future<void> loadMore() async {
    final engine = ref.read(syncEngineProvider);
    final now = state;
    if (engine == null || now.loading || !now.hasMore) return;
    state = PagerState(cursor: now.cursor, pages: now.pages, loading: true);
    try {
      final next = await engine.catchUp.loadThreadPage(
        ChannelId.parse(channelId),
        cursor: now.cursor,
        sort: ForumSort.fromCode(sort),
      );
      if (!ref.mounted) return;
      state = PagerState(
        cursor: next,
        hasMore: next != null,
        pages: now.pages + 1,
      );
    } on Object {
      if (!ref.mounted) return;
      state = PagerState(cursor: now.cursor, pages: now.pages, failed: true);
    }
  }
}

/// The threads this run's new posts created (brief M4-41), or an empty registry without a
/// session.
@riverpod
CreatedPosts createdPosts(Ref ref) =>
    ref.watch(signedInServicesProvider)?.createdPosts ?? CreatedPosts();
