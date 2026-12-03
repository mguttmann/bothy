// SPDX-License-Identifier: Apache-2.0

/// The writes of the thread view, every one through the outbox (15 1 principle 3; 04 13.2,
/// 13.3; brief M4-20 Design notes 2 to 5).
library;

import 'dart:io';

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../files/attach_controller.dart' show noteMimeType;
import '../files/upload_executor.dart';
import '../files/upload_planner.dart';
import '../sync/message_ops_app.dart';
import '../sync/thread_ops.dart';

/// The actions of messages, the header and the composer on the outbox of [engine].
///
/// Example: `await ThreadActions(engine).send(thread, 'Hello Sam');`
final class ThreadActions {
  /// Creates the actions on [engine]; [outboxDao] (the engine's database) lets an edit join
  /// the edit of the same message that is not confirmed yet.
  const ThreadActions(this.engine, {this.outboxDao});

  /// The engine whose outbox takes the writes.
  final SyncEngine engine;

  /// The outbox table of the engine's database, or null.
  final OutboxDao? outboxDao;

  Outbox get _outbox => engine.outbox;

  /// Sends [text] into [thread] (with [replyTo] and [attachments]); the server deletes the
  /// draft in the same transaction (`clear_draft`, 04 14) unless [clearDraft] is false.
  Future<OutboxEntry> send(
    ThreadId thread,
    String text, {
    MessageId? replyTo,
    MessageAttachments? attachments,
    bool? clearDraft,
  }) => _outbox.enqueue(
    messageRequest(
      thread,
      text,
      replyTo: replyTo,
      attachments: attachments,
      clearDraft: clearDraft,
    ),
  );

  /// The outbox request of a message with [text] in [thread]: [kind] `voice` for a voice
  /// message (12 8.1), [attachments] for files, which make it wait for their upload entries
  /// (15 7.5, 12 3.4; brief M4-22 Design note 2). [id] is the entry ID, and so the
  /// `client_msg_id`, that a share brings (brief M5-06); null lets the outbox make one.
  /// [clearDraft] deletes the person's draft of the thread with the send; by default a text
  /// message does, because it is the typed draft.
  static OutboxRequest messageRequest(
    ThreadId thread,
    String text, {
    MessageId? replyTo,
    MessageAttachments? attachments,
    MessageKind kind = MessageKind.text,
    String? id,
    bool? clearDraft,
  }) => OutboxRequest(
    kind: MessageOps.createMessage,
    id: id,
    threadId: thread,
    dependsOn: attachments?.uploads ?? const [],
    payload: {
      if (kind != MessageKind.text) 'kind': kind.code,
      'content_md': text,
      // A voice message or a share is not the typed draft: the draft stays (04 14).
      if (clearDraft ?? kind == MessageKind.text) 'clear_draft': true,
      'reply_to_message_id': ?replyTo?.value,
      ...?attachments?.payload,
    },
  );

  /// Edits the confirmed [message] to [text] with `If-Match` of its version (04 13.3). When an
  /// own edit of the message is not confirmed yet, the new text joins it (`Outbox.edit`: in
  /// place, or a follow-up that takes the version the first edit returns), so the person's
  /// second edit never meets a `412` against the first.
  Future<void> edit(Message message, String text) async {
    final pending = await _pendingEdit(message);
    if (pending != null) {
      await _outbox.edit(pending, {'content_md': text});
      return;
    }
    await _enqueueEdit(message, text);
  }

  Future<String?> _pendingEdit(Message message) async {
    final dao = outboxDao;
    if (dao == null) return null;
    String? found;
    for (final e in await dao.entriesFor(message.threadId)) {
      if (e.kind != MessageOps.updateMessage ||
          e.state.isFinal ||
          e.state == OutboxState.failed) {
        continue;
      }
      if (decodePayload(e.payload)['message_id'] == message.id.value) {
        found = e.id;
      }
    }
    return found;
  }

  Future<OutboxEntry> _enqueueEdit(Message message, String text) =>
      _outbox.enqueue(
        OutboxRequest(
          kind: MessageOps.updateMessage,
          threadId: message.threadId,
          payload: {
            'message_id': message.id.value,
            'version': message.version.value,
            'content_md': text,
          },
          expectedVersion: message.version,
        ),
      );

  /// Edits the waiting or failed outbox entry [id] to [text] (04 13.3).
  Future<String> editEntry(String id, String text) =>
      _outbox.edit(id, {'content_md': text});

  /// Deletes the confirmed [message] (`deleteMessage`, idempotent, 04 13.3).
  Future<OutboxEntry> delete(Message message) => _outbox.enqueue(
    OutboxRequest(
      kind: MessageOps.deleteMessage,
      threadId: message.threadId,
      payload: {'message_id': message.id.value},
    ),
  );

  /// Adds or, with [remove], removes the reaction [emoji] of the reader on [message].
  Future<OutboxEntry> react(
    Message message,
    String emoji, {
    required bool remove,
  }) => _outbox.enqueue(
    OutboxRequest(
      kind: remove ? MessageOps.removeReaction : MessageOps.addReaction,
      threadId: message.threadId,
      payload: {'message_id': message.id.value, 'emoji': emoji},
    ),
  );

  /// Pins or unpins [message].
  Future<OutboxEntry> pin(Message message, {required bool pinned}) =>
      AppMessageOps.enqueue(
        engine,
        PinMessagePayload(message.id.value, pinned: pinned),
        thread: message.threadId,
      );

  /// Moves the read position of [thread] before [message] (`markThreadUnread` with
  /// `If-Match` of [readState], 04 14). Without a stored read state there is nothing to move
  /// back and null is returned.
  Future<OutboxEntry?> markUnread(Message message, ReadState? readState) async {
    if (readState == null) return null;
    return AppMessageOps.enqueue(
      engine,
      MarkThreadUnreadPayload(message.threadSeq.value - 1),
      thread: message.threadId,
      expectedVersion: readState.version,
    );
  }

  /// Marks [thread] read up to [seq] (`putReadState`; the server keeps the maximum, 04 14).
  Future<OutboxEntry> markRead(ThreadId thread, ThreadSeq seq) =>
      _outbox.enqueue(
        OutboxRequest(
          kind: PersonalOps.putReadState,
          threadId: thread,
          payload: {'last_read_seq': seq.value},
        ),
      );

  /// Starts a thread from [message] of the main history of [channel] (01 3.1).
  Future<OutboxEntry> startThread(ChannelId channel, Message message) =>
      ThreadOps.enqueueFromMessage(
        engine,
        channel: channel,
        message: message.id,
      );

  /// Marks [thread] done, or open again with [reopen] (01 6.1).
  Future<OutboxEntry> setDone(Thread thread, {required bool reopen}) =>
      AppMessageOps.enqueue(
        engine,
        ThreadDonePayload(reopen: reopen),
        thread: thread.id,
      );

  /// Sets the title of [thread] with `If-Match` of its version (01 6.7: editing makes it
  /// manual).
  Future<OutboxEntry> setTitle(Thread thread, String title) =>
      AppMessageOps.enqueue(
        engine,
        SetThreadTitlePayload(title),
        thread: thread.id,
        expectedVersion: thread.version,
      );

  /// Moves [thread] into [target] with [reason]; the thread ID stays (01 6.7).
  Future<OutboxEntry> move(Thread thread, ChannelId target, String reason) =>
      AppMessageOps.enqueue(
        engine,
        MoveThreadPayload(target.value, reason),
        thread: thread.id,
      );

  /// Saves [text] as the personal template [name] (01 3.3).
  Future<OutboxEntry> saveTemplate(String name, String text) =>
      AppMessageOps.enqueue(engine, CreatePersonalTemplatePayload(name, text));

  /// Sends the failed entry [id] again with a new ID (04 13.2 item 5).
  Future<String> retry(String id) => _outbox.retry(id);

  /// Discards the failed entry [id] (04 13.2 item 5); the local copies of the files of a
  /// message go with it (V3-89).
  Future<void> discard(String id) async {
    final dao = outboxDao;
    final entry = await dao?.byId(id);
    await _outbox.discard(id);
    if (dao == null || entry == null) return;
    final payload = decodePayload(entry.payload);
    final copies = payload[MessageAttachments.copiesMember];
    if (copies is! Map || copies.isEmpty) return;
    // A copy an upload entry still reads stays; it goes with that upload's chip or message.
    final read = {
      for (final e in await dao.entriesFor(entry.threadId))
        if (e.kind == UploadOps.upload) decodePayload(e.payload)['path'],
    };
    await AttachmentMessageOps.deleteCopies({
      MessageAttachments.copiesMember: {
        for (final MapEntry(:key, :value) in copies.entries)
          if (!read.contains(value)) key: value,
      },
    });
  }

  /// "Upload again" on the message [id] that the server refused with `409 conflict` and
  /// `file_not_attachable` (12 10): a file of it is no longer attachable, typically because the
  /// server deleted it after `file.unattached_ttl` (V3-89). Each file with a local copy is
  /// uploaded again as a new entry of [channel]'s upload lane under a new key from [newKey], and
  /// a new message with the same text, reply and `clear_draft` waits for those uploads; a file
  /// without a copy (attached on another device) is left out. The failed entry goes. Returns how
  /// many files were left out; a message left with neither text nor files is not sent again.
  Future<int> uploadAgain(
    String id, {
    required ChannelId channel,
    required String Function() newKey,
  }) async {
    final dao = outboxDao;
    if (dao == null) return 0;
    return uploadAgainOn(_outbox, dao, id, channel: channel, newKey: newKey);
  }

  /// [uploadAgain] on [outbox] and its table [dao].
  static Future<int> uploadAgainOn(
    Outbox outbox,
    OutboxDao dao,
    String id, {
    required ChannelId channel,
    required String Function() newKey,
  }) async {
    final entry = await dao.byId(id);
    final thread = entry?.threadId;
    if (entry == null || thread == null) return 0;
    final p = decodePayload(entry.payload);
    final keys = (p['attachment_keys'] as List?)?.cast<String>() ?? const [];
    final preview = {
      for (final item
          in (p['attachment_preview'] as List?)
                  ?.whereType<Map<String, Object?>>() ??
              const <Map<String, Object?>>[])
        item['key']: item,
    };
    final copies =
        (p[MessageAttachments.copiesMember] as Map?)?.cast<String, Object?>() ??
        const <String, Object?>{};
    final uploads = <OutboxRequest>[];
    final kept = <String>[];
    final keptPreview = <Map<String, Object?>>[];
    final keptCopies = <String, String>{};
    var dropped = 0;
    for (final key in keys) {
      final path = copies[key];
      final name = preview[key]?['name'] as String?;
      if (path is! String || !File(path).existsSync()) {
        dropped++;
        continue;
      }
      final fresh = newKey();
      final source = await prepareUpload(
        path,
        name: name,
        mimeType: noteMimeType(path),
      );
      uploads.add(
        UploadOps.request(
          threadId: thread,
          channelId: channel,
          source: source,
          key: fresh,
          id: fresh,
          keepCopy: true,
        ),
      );
      kept.add(fresh);
      keptPreview.add({
        'key': fresh,
        'name': source.name,
        'size_bytes': source.sizeBytes,
      });
      keptCopies[fresh] = path;
    }
    final text = p['content_md'] as String? ?? '';
    final reply = p['reply_to_message_id'];
    if (kept.isEmpty && text.trim().isEmpty) {
      await outbox.discard(id);
      return dropped;
    }
    await outbox.enqueueAll([
      ...uploads,
      messageRequest(
        thread,
        text,
        replyTo: reply is String ? MessageId.parse(reply) : null,
        attachments: kept.isEmpty
            ? null
            : MessageAttachments(
                keys: kept,
                uploads: [for (final u in uploads) u.id!],
                preview: keptPreview,
                copies: keptCopies,
              ),
        clearDraft: p['clear_draft'] == true,
      ),
    ]);
    // The copies now belong to the new message; only the failed entry goes.
    await outbox.discard(id);
    return dropped;
  }

  /// Whether the refused message [view] can be uploaded again ([uploadAgain]): the server
  /// answered `409 conflict` with `file_not_attachable` (12 10).
  static bool canUploadAgain(OutboxEntryView view) =>
      view.failureCode == 'conflict' &&
      view.failureReason == 'file_not_attachable' &&
      view.entry.kind == MessageOps.createMessage;

  /// Keeps the person's text of the conflicting edit [id]: a new entry on the version of the
  /// current revision (04 13.3, docs/DECISIONS.md D-M4-20-3).
  Future<String> keepMine(String id, String text) =>
      _outbox.edit(id, {'content_md': text});
}
