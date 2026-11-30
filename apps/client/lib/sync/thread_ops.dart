// SPDX-License-Identifier: Apache-2.0

/// The creation of a forum post through the outbox (`createThread`; 01 6.1; components.md 6;
/// brief M4-19 Design note 3).
library;

import 'dart:async';

import 'package:api_client/api_client.dart' as wire show Thread;
import 'package:api_client/api_client.dart' hide Thread;
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../files/upload_executor.dart' show MessageAttachments;
import 'op_payload.dart';

/// The outbox operation `createThread` and its payload.
///
/// | Kind | Payload | Lane |
/// |---|---|---|
/// | `createThread` | `channel_id`, `title`, `content_md`, `tag_ids`, attachments of `MessageAttachments` | `forum:<channel_id>` |
/// | `createThread` from a message | `channel_id`, `parent_message_id` | `forum:<channel_id>` |
/// | `putChannelDraft` | `channel_id`, `content_md`, `base_version` | `forum:<channel_id>` |
/// | `deleteChannelDraft` | `channel_id` | `forum:<channel_id>` |
///
/// The draft of a new post (03 `drafts` with `thread_id` NULL, one per person and forum; brief
/// M4-41) shares the lane of the forum's new posts, so a draft write queued before a send goes
/// out before it. A new post sent with `clear_draft` (payload member `clear_draft`) has the
/// server delete the person's draft of the forum in the transaction of the first message (04 14;
/// docs/decisions.d/M4-41.md), so no `deleteChannelDraft` follows a send, and the draft writes
/// of the lane that wait leave the outbox when the send is stored (`endedByClearDraft`, #1632),
/// so one in backoff never holds it back. While such an entry
/// waits, `storeDraftPutResult` of `sync_engine` stores no draft of the forum: it reads the
/// members `clear_draft` and `channel_id` of this payload (FIX-COMPOSER-DRAFT-LOST, FIX-CDL/9).
///
/// A thread from a message of the main history (M4-20, 01 3.1) carries `parent_message_id`
/// and no first message; the server titles it from the message (`title_source = auto`).
///
/// A forum post needs its first message (the server refuses one without, `ThreadCreate`); the
/// first message carries the entry's ID as its `client_msg_id`, which never changes on retry,
/// so a repeated send creates neither a second post nor a second message (04 5.1), and the
/// echo of that message confirms the entry (04 13.2 item 6). The first message carries the
/// files of the post's upload entries (`attachment_file_ids`, filled by
/// `AttachmentMessageOps` from the slots); a share gives the entry its own `client_msg_id`
/// (brief M5-06).
///
/// Example: `ThreadOps.register(executors, api, engine.catchUp.storeConfirmedThread);`
abstract final class ThreadOps {
  /// `POST /channels/{channel_id}/threads`.
  static const String createThread = 'createThread';

  /// `PUT /channels/{channel_id}/draft`: the draft of a new post in a forum (04 14).
  static const String putChannelDraft = 'putChannelDraft';

  /// `DELETE /channels/{channel_id}/draft`.
  static const String deleteChannelDraft = 'deleteChannelDraft';

  /// The lane of the new posts and the new post draft of [forum].
  static String laneOf(String forum) => 'forum:$forum';

  /// Registers the executor on [registry]; it calls [api] and hands the created thread (API
  /// `Thread` as JSON) to [storeThread], which stores it by the version rule and indexes its
  /// title (`CatchUpListener.storeConfirmedThread`), so the post shows at once (its
  /// `thread.created` follows). [storeDraft] gets the answer of `putChannelDraft` (API
  /// `DraftPutResult` as JSON; `CatchUpListener.applyDraftPutResult`), and [onCreated] the
  /// entry ID of a new post with the ID of the thread the server created for it, so the new
  /// chat view can open it (brief M4-41).
  static void register(
    OutboxExecutors registry,
    ApiClient api,
    Future<void> Function(Map<String, Object?> thread) storeThread, {
    Future<void> Function(Map<String, Object?> result)? storeDraft,
    void Function(String entryId, ThreadId thread)? onCreated,
  }) {
    final threads = api.getThreadsApi();
    final prefs = api.getPreferencesApi();
    registry.register(createThread, (e, ctx) async {
      final p = CreateThreadPayload.fromJson(decodePayload(e.payload));
      final response = await threads.createThread(
        channelId: p.channelId,
        threadCreate: ThreadCreate((b) {
          if (p.parentMessageId case final parent?) {
            b.parentMessageId = parent;
            return;
          }
          b
            ..title = p.title
            ..firstMessage.clientMsgId = ctx.idempotencyKey
            ..firstMessage.contentMd = p.contentMd;
          if (p.clearDraft) b.firstMessage.clearDraft = true;
          if (p.tagIds.isNotEmpty) b.tagIds.addAll(p.tagIds);
          if (p.attachmentFileIds.isNotEmpty) {
            b.firstMessage.attachmentFileIds.addAll(p.attachmentFileIds);
          }
        }),
        extra: ctx.extra,
      );
      final created = response.data;
      if (created != null) {
        final json = api.serializers.serializeWith(
          wire.Thread.serializer,
          created.thread,
        );
        if (json is Map) await storeThread(json.cast<String, Object?>());
        onCreated?.call(e.id, ThreadId.parse(created.thread.id));
      }
      return OutboxResponse(status: response.statusCode, body: created);
    }, lane: _lane);
    registry
      ..register(
        putChannelDraft,
        (e, ctx) async {
          final p = ChannelDraftPayload.fromJson(decodePayload(e.payload));
          final response = await prefs.putChannelDraft(
            channelId: p.channelId,
            draftPut: DraftPut((b) {
              b.contentMd = p.contentMd;
              if (p.baseVersion case final base?) b.baseVersion = base;
            }),
            extra: ctx.extra,
          );
          final data = response.data;
          if (data != null && storeDraft != null) {
            final json = api.serializers.serializeWith(
              DraftPutResult.serializer,
              data,
            );
            // 04 14: the answer reports `overwrote_newer`; the app shows a notice.
            if (json is Map) await storeDraft(json.cast<String, Object?>());
          }
          return OutboxResponse(status: response.statusCode, body: data);
        },
        lane: _lane,
        endedByClearDraft: true,
      )
      ..register(
        deleteChannelDraft,
        (e, ctx) async {
          final response = await prefs.deleteChannelDraft(
            channelId: DeleteChannelDraftPayload.fromJson(
              decodePayload(e.payload),
            ).channelId,
            extra: ctx.extra,
          );
          return OutboxResponse(status: response.statusCode);
        },
        lane: _lane,
        endedByClearDraft: true,
      );
  }

  static String _lane(OutboxEntry e) => laneOf(
    lanePart(
      e,
      (json) => member<String>(json, CreateThreadPayload.channelIdKey),
    ),
  );

  /// The outbox request of a new post of [forum]: [title], the first message [contentMd]
  /// with [attachments] (which make it wait for their upload entries, 15 7.5) and the tags
  /// [tagIds]. [id] is the entry ID, and so the first message's `client_msg_id`, a share
  /// gives (brief M5-06); null lets the outbox make one. [clearDraft] asks the server to delete
  /// the person's draft of a new post in [forum] with the first message (04 14; the new chat
  /// view of M4-41 sends it). An empty [title] stays empty: the server keeps `title_source`
  /// `auto` and the agent names the post (09 12).
  static OutboxRequest postRequest({
    required ChannelId forum,
    required String title,
    required String contentMd,
    List<ForumTagId> tagIds = const [],
    MessageAttachments? attachments,
    String? id,
    bool clearDraft = false,
  }) => CreateThreadPayload.post(
    channelId: forum.value,
    title: title,
    contentMd: contentMd,
    tagIds: [for (final t in tagIds) t.value],
    clearDraft: clearDraft,
    attachments: attachments?.payload ?? const {},
  ).request(id: id, dependsOn: attachments?.uploads ?? const []);

  /// The outbox request that saves [contentMd] as the person's draft of a new post in
  /// [forum]; [baseVersion] is the version of the draft this device last saw (04 14). An empty
  /// text deletes the draft on the server.
  static OutboxRequest channelDraftRequest({
    required ChannelId forum,
    required String contentMd,
    ResourceVersion? baseVersion,
  }) => ChannelDraftPayload(
    forum.value,
    contentMd,
    baseVersion: baseVersion?.value,
  ).request();

  /// The outbox request that deletes the person's draft of a new post in [forum].
  static OutboxRequest deleteChannelDraftRequest(ChannelId forum) =>
      DeleteChannelDraftPayload(forum.value).request();

  /// Puts a new thread from [message] of the main history of the text channel [channel]
  /// into the outbox of [engine] (01 3.1, brief M4-20 Design note 4).
  static Future<OutboxEntry> enqueueFromMessage(
    SyncEngine engine, {
    required ChannelId channel,
    required MessageId message,
  }) => engine.outbox.enqueue(
    CreateThreadPayload.fromMessage(
      channelId: channel.value,
      parentMessageId: message.value,
    ).request(),
  );
}

/// The payload of `createThread`: a new post of the forum [channelId] ([CreateThreadPayload.post])
/// or a thread from a message of a text channel ([CreateThreadPayload.fromMessage]).
///
/// The members of the attachments ([attachments]: those of `MessageAttachments`, and
/// `attachment_file_ids` that `AttachmentMessageOps` fills from the slots) belong to the file
/// uploads and pass through unchanged.
final class CreateThreadPayload extends OpPayload {
  /// A new post of the forum [channelId]: [title], the first message [contentMd] with the
  /// attachment members [attachments], the [tagIds], and [clearDraft] that deletes the
  /// person's draft of a new post with the first message.
  const CreateThreadPayload.post({
    required this.channelId,
    required String this.title,
    required String this.contentMd,
    this.tagIds = const [],
    this.clearDraft = false,
    this.attachments = const {},
  }) : parentMessageId = null;

  /// A thread from the message [parentMessageId] of the text channel [channelId] (01 3.1).
  const CreateThreadPayload.fromMessage({
    required this.channelId,
    required String this.parentMessageId,
  }) : title = null,
       contentMd = null,
       tagIds = const [],
       clearDraft = false,
       attachments = const {};

  const CreateThreadPayload._(
    this.channelId,
    this.title,
    this.contentMd,
    this.tagIds,
    this.parentMessageId,
    this.attachments, {
    required this.clearDraft,
  });

  /// Reads the stored payload [json]; every member it does not name stays in [attachments].
  factory CreateThreadPayload.fromJson(Map<String, Object?> json) =>
      CreateThreadPayload._(
        member<String>(json, channelIdKey),
        optionalMember<String>(json, 'title'),
        optionalMember<String>(json, 'content_md'),
        stringList(json, 'tag_ids'),
        optionalMember<String>(json, 'parent_message_id'),
        {
          for (final MapEntry(:key, :value) in json.entries)
            if (!_named.contains(key)) key: value,
        },
        clearDraft: json['clear_draft'] == true,
      );

  /// The member of the channel, also read by `storeDraftPutResult` of `sync_engine` while a
  /// post with `clear_draft` waits (FIX-CDL/9).
  static const String channelIdKey = 'channel_id';

  static const Set<String> _named = {
    channelIdKey,
    'title',
    'content_md',
    'tag_ids',
    'parent_message_id',
    'clear_draft',
  };

  /// The forum or the text channel.
  final String channelId;

  /// The title of a post; empty lets the agent name it (09 12). Null for a thread from a
  /// message.
  final String? title;

  /// The first message of a post, null for a thread from a message.
  final String? contentMd;

  /// The tags of a post.
  final List<String> tagIds;

  /// The message a thread is started from, null for a post.
  final String? parentMessageId;

  /// Whether the server deletes the person's draft of a new post with the first message.
  final bool clearDraft;

  /// The attachment members of the first message.
  final Map<String, Object?> attachments;

  /// The files of the first message, filled when the uploads are done.
  List<String> get attachmentFileIds =>
      stringList(attachments, 'attachment_file_ids');

  @override
  String get kind => ThreadOps.createThread;

  @override
  Map<String, Object?> toJson() => parentMessageId != null
      ? {channelIdKey: channelId, 'parent_message_id': parentMessageId}
      : {
          channelIdKey: channelId,
          'title': title,
          'content_md': contentMd,
          'tag_ids': tagIds,
          if (clearDraft) 'clear_draft': true,
          ...attachments,
        };
}

/// The payload of `putChannelDraft`: the draft [contentMd] of a new post in [channelId] and
/// the version [baseVersion] of the draft this device last saw (04 14).
final class ChannelDraftPayload extends OpPayload {
  /// Creates the payload.
  const ChannelDraftPayload(this.channelId, this.contentMd, {this.baseVersion});

  /// Reads the stored payload [json]; an absent text is empty.
  factory ChannelDraftPayload.fromJson(Map<String, Object?> json) =>
      ChannelDraftPayload(
        member<String>(json, CreateThreadPayload.channelIdKey),
        optionalMember<String>(json, 'content_md') ?? '',
        baseVersion: optionalMember<int>(json, 'base_version'),
      );

  /// The forum.
  final String channelId;

  /// The text; empty deletes the draft on the server.
  final String contentMd;

  /// The version this device last saw, or null.
  final int? baseVersion;

  @override
  String get kind => ThreadOps.putChannelDraft;

  @override
  Map<String, Object?> toJson() => {
    CreateThreadPayload.channelIdKey: channelId,
    'content_md': contentMd,
    'base_version': ?baseVersion,
  };
}

/// The payload of `deleteChannelDraft`: the forum [channelId].
final class DeleteChannelDraftPayload extends OpPayload {
  /// Creates the payload.
  const DeleteChannelDraftPayload(this.channelId);

  /// Reads the stored payload [json].
  factory DeleteChannelDraftPayload.fromJson(Map<String, Object?> json) =>
      DeleteChannelDraftPayload(
        member<String>(json, CreateThreadPayload.channelIdKey),
      );

  /// The forum.
  final String channelId;

  @override
  String get kind => ThreadOps.deleteChannelDraft;

  @override
  Map<String, Object?> toJson() => {
    CreateThreadPayload.channelIdKey: channelId,
  };
}

/// The threads the server created for this run's new posts, by outbox entry ID (brief M4-41):
/// the executor of `createThread` records each ([record]), and the new chat view that sent the
/// entry opens the thread once it is known ([threadOf], [changes]). Kept in memory only: after
/// a restart the post simply appears in the sidebar.
///
/// Example: `ThreadOps.register(executors, api, store, onCreated: created.record);`
final class CreatedPosts {
  final Map<String, ThreadId> _threads = {};
  final StreamController<String> _changes = StreamController.broadcast();

  /// Records that the entry [entryId] created [thread].
  void record(String entryId, ThreadId thread) {
    _threads[entryId] = thread;
    _changes.add(entryId);
  }

  /// The thread the entry [entryId] created, or null while unknown.
  ThreadId? threadOf(String entryId) => _threads[entryId];

  /// The entry IDs as they are recorded.
  Stream<String> get changes => _changes.stream;
}
