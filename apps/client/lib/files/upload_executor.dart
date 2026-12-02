// SPDX-License-Identifier: Apache-2.0

/// The outbox executor `upload` (12 3; 15 7.5, 15 14; brief M4-22 Design notes 1 and 2) and
/// the attaching of its file to the message that waits for it.
///
/// An upload entry carries the local path, name, size, SHA-256 and declared type. Its
/// executor creates the session with `Idempotency-Key` = entry ID and keeps its file ID in the
/// entry ([UploadOps.sessionMember]), so every later attempt resumes that session: it reads
/// the parts `getUpload` confirmed (once, without the read retry of the client; the outbox
/// retries the entry), sends the others, at most two at a time, each with `Content-Digest` and
/// read alone from disk, and completes the session. A session announced in the same attempt
/// needs no status read. The entry is confirmed when `completeUpload` answered `200` (12 3.4),
/// which releases the message; the file's states then follow `file.updated`. The uploads of a
/// channel share one lane ([UploadOps.laneOf]), so they go one at a time
/// (FIX-upload-retry-storm, 12 3.8).
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:api_client/api_client.dart' as wire show File;
import 'package:api_client/api_client.dart' hide File;
import 'package:crypto/crypto.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart';
import 'package:flutter/foundation.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../sync/thread_ops.dart';
import 'idle_send.dart';
import 'upload_planner.dart';

/// The progress of the uploads of this app run, by attachment key: the bytes the server
/// confirmed and the file ID once the session exists. A tile listens to it; nothing here is
/// stored, the outbox entry is the record.
final class UploadProgress extends ChangeNotifier {
  final Map<String, int> _confirmed = {};
  final Map<String, int> _total = {};
  final Map<String, String> _fileIds = {};
  final Map<String, String> _completed = {};

  /// The share of confirmed bytes of [key] from 0 to 1, or null before its first attempt.
  double? fractionOf(String key) {
    final total = _total[key];
    if (total == null || total == 0) return null;
    return (_confirmed[key] ?? 0) / total;
  }

  /// The file ID of the completed upload of [key], or null.
  String? completedFileOf(String key) => _completed[key];

  /// The file ID of the session of [key], or null before the session exists.
  String? sessionFileOf(String key) => _fileIds[key];

  /// Records [confirmed] of [total] bytes of [key] as the executor does, for tests of the
  /// views that show the progress.
  @visibleForTesting
  void debugReport(String key, {required int confirmed, required int total}) {
    _total[key] = total;
    _confirmed[key] = confirmed;
    notifyListeners();
  }

  /// Records the completed upload of [key] with [fileId] as the executor does, for tests of
  /// the views that follow the stored file after the upload.
  @visibleForTesting
  void debugComplete(String key, String fileId) => _complete(key, fileId);

  void _begin(String key, int total) {
    _total[key] = total;
    // A retry keeps the bytes the last attempt confirmed until the server's state is read.
    _confirmed.putIfAbsent(key, () => 0);
    notifyListeners();
  }

  void _session(String key, String fileId, int confirmed) {
    _fileIds[key] = fileId;
    _confirmed[key] = confirmed;
    notifyListeners();
  }

  void _add(String key, int bytes) {
    _confirmed[key] = (_confirmed[key] ?? 0) + bytes;
    notifyListeners();
  }

  void _complete(String key, String fileId) {
    _completed[key] = fileId;
    _confirmed[key] = _total[key] ?? 0;
    notifyListeners();
  }
}

/// The name of the note next to the local copy of an attachment whose upload was confirmed
/// (`outgoing/<key>/.attachment.json`): the thread, the file and what the chip shows, so a
/// composer restored from its draft finds the copy of a file again (V3-89).
const String attachmentNoteName = '.attachment.json';

/// The upload operation of the outbox and the payload members of a message with attachments.
///
/// | Kind | Payload | Lane |
/// |---|---|---|
/// | `upload` | `channel_id`, `path`, `name`, `size_bytes`, `sha256`, `declared_mime_type`, `attachment_key`; after the announcement `upload_session` | `upload:<channel id>` |
/// | `releaseUpload` | `channel_id`, `attachment_key`, `file_id` when known | `upload:<channel id>` |
///
/// `releaseUpload` deletes the file of an upload whose post was discarded before the server
/// created it (`deleteFile`, which aborts an open session too; 12 12): it runs in the lane of
/// the uploads, so after an attempt that was under way when the post was discarded, and takes
/// the file ID of that attempt from [UploadProgress] when its entry did not keep one
/// (FEAT-NEW-CHAT-ATTACH, ruling FNCA/4).
///
/// A message with attachments names its uploads in `depends_on` and holds
/// `attachment_keys` (the keys in their order), `attachment_preview` (name and size for the
/// row before it is sent) and one slot `file:<key>` per attachment: the file ID, or null until
/// the upload is confirmed and the outbox fills it (D-M4-15-6). [AttachmentMessageOps]
/// turns them into `attachment_file_ids`.
///
/// Example: `UploadOps.register(executors, api, progress, baseUrl: instance.address,
/// sendIdle: config.httpSendIdleTimeout);`
abstract final class UploadOps {
  /// The kind of an upload entry.
  static const String upload = 'upload';

  /// The kind of the entry that deletes the file of a discarded upload on the server.
  static const String releaseUpload = 'releaseUpload';

  /// The payload member of an upload entry that keeps its session for the next attempt:
  /// `{"entry": <entry id>, "file_id": ..., "mode": ...}` (FIX-upload-retry-storm).
  static const String sessionMember = 'upload_session';

  /// Parts in flight at the same time (12 3.2 item 4: the client chooses; D-M4-22-1).
  static const int parallelParts = 2;

  /// The payload member of a message that holds the file ID of attachment [key].
  static String slotOf(String key) => 'file:$key';

  /// The upload entry of [source] in [threadId] of [channelId] for the attachment [key]; the
  /// entry shows in the thread's outbox, but sends in its own lane so a long upload never
  /// holds the other writes of the thread. [owned] deletes the local file after the upload.
  /// [threadId] is null for the files of a new forum post, whose thread does not exist yet;
  /// [id] is the entry ID a share derives from its `client_msg_id` (brief M5-06), else the
  /// outbox makes one.
  ///
  /// [keepCopy] (a thread's composer, V3-89) keeps the local copy after the upload and writes the
  /// note [attachmentNoteName] next to it once the upload is confirmed, with [pastedText] of a
  /// long paste; the composer restored from the draft finds the copy by it.
  static OutboxRequest request({
    required ThreadId? threadId,
    required ChannelId channelId,
    required UploadSource source,
    required String key,
    bool owned = false,
    String? id,
    bool keepCopy = false,
    String? pastedText,
  }) => OutboxRequest(
    kind: upload,
    id: id,
    threadId: threadId,
    payload: {
      'channel_id': channelId.value,
      'path': source.path,
      'name': source.name,
      'size_bytes': source.sizeBytes,
      'sha256': source.sha256,
      'declared_mime_type': source.mimeType,
      'attachment_key': key,
      // A file the app wrote (a recording, a pasted image) goes after its upload.
      if (owned) 'delete_after': true,
      if (keepCopy && threadId != null) keepCopyMember: true,
      if (keepCopy && threadId != null) 'pasted_text': ?pastedText,
    },
  );

  /// The payload member of an upload whose local copy stays for the draft (V3-89).
  static const String keepCopyMember = 'keep_copy';

  /// Writes the note of the kept copy of the confirmed upload [e] (payload [p]) as [fileId]:
  /// the thread, the file and what the chip shows. A note that cannot be written leaves the
  /// chip to the server's description.
  static Future<void> _writeNote(
    OutboxEntry e,
    Map<String, Object?> p,
    String fileId,
  ) async {
    final thread = e.threadId;
    final path = p['path'];
    if (p[keepCopyMember] != true || thread == null || path is! String) return;
    try {
      await File(
        '${File(path).parent.path}${Platform.pathSeparator}$attachmentNoteName',
      ).writeAsString(
        jsonEncode({
          'thread_id': thread.value,
          'file_id': fileId,
          'name': p['name'],
          'size_bytes': p['size_bytes'],
          'mime_type': p['declared_mime_type'],
          'pasted_text': ?p['pasted_text'],
        }),
        flush: true,
      );
    } on FileSystemException {
      // Without the note the chip comes back from the server's description.
    }
  }

  /// The entry that deletes on the server the file of the upload of attachment [key] in
  /// [channelId]: [fileId] when the discarded entry kept its session, else the file the upload
  /// progress of this run knows for [key] when the entry runs (none: nothing to delete).
  static OutboxRequest releaseRequest({
    required String channelId,
    required String key,
    String? fileId,
  }) => OutboxRequest(
    kind: releaseUpload,
    payload: {
      'channel_id': channelId,
      'attachment_key': key,
      'file_id': ?fileId,
    },
  );

  /// The lane of the upload entry [e]: one per channel, so the files of a message (and of the
  /// other messages of that conversation) upload one after another, in the order they were
  /// attached, never in parallel against one bucket of `rl.upload` (FIX-upload-retry-storm).
  /// The lane is not a thread's lane, so a long upload never holds the other writes of the
  /// thread.
  static String laneOf(OutboxEntry e) =>
      'upload:${decodePayload(e.payload)['channel_id']}';

  /// Registers `upload` on [registry] with the REST client [api]; [progress] receives the
  /// confirmed bytes. Parts of a `presigned` session go to their URLs (resolved against
  /// [baseUrl]) through [objectStore], a client without the authentication of [api], because
  /// the object store must never see the token (12 3.3); the app passes one from
  /// [objectStoreClient]. The body of every part ends when it did not move for [sendIdle]
  /// (`client.http_send_idle_timeout`, [IdleBoundedSend]), so a dead connection frees the
  /// lane instead of holding it until the system gives up on the socket.
  static void register(
    OutboxExecutors registry,
    ApiClient api,
    UploadProgress progress, {
    required Uri baseUrl,
    required Duration sendIdle,
    Dio? objectStore,
  }) {
    final store = objectStore ?? Dio();
    registry
      ..register(
        upload,
        (e, ctx) => _send(api, store, baseUrl, progress, sendIdle, e, ctx),
        lane: laneOf,
      )
      ..register(
        releaseUpload,
        (e, ctx) => _release(api, progress, e),
        lane: laneOf,
      );
  }

  /// Deletes the file of a discarded upload (`deleteFile`): `204` once deleted (an open session
  /// is aborted with it). Any other final answer ends the entry as well, so nothing stays in the
  /// outbox that the person could neither see nor change: a file that is gone (`404`), one a
  /// message attached after all (`409 conflict` with `reason` `file_attached`: the post was
  /// created and its answer was lost), or a refusal (`403` after a lost right), whose open
  /// session the server's cleanup expires after `file.upload_session_ttl` (12 12). A network
  /// error, `5xx` and `429` are tried again like every entry.
  static Future<OutboxResponse> _release(
    ApiClient api,
    UploadProgress progress,
    OutboxEntry e,
  ) async {
    final p = decodePayload(e.payload);
    final key = p['attachment_key'] as String?;
    final fileId =
        p['file_id'] as String? ??
        (key == null
            ? null
            : progress.completedFileOf(key) ?? progress.sessionFileOf(key));
    // No session was announced for it: nothing is on the server.
    if (fileId == null) return const OutboxResponse(status: 204);
    try {
      final done = await api.getFilesApi().deleteFile(fileId: fileId);
      return OutboxResponse(status: done.statusCode);
    } on DioException catch (error) {
      if (classify(error).outcome == OutcomeClass.retry) rethrow;
      return OutboxResponse(status: error.response?.statusCode);
    }
  }

  /// The client of the object store for `presigned` sessions: no authentication, the connect
  /// timeout [connectTimeout] and the receive timeout [receiveTimeout] of the REST client
  /// (`client.http_connect_timeout`, `client.http_receive_timeout`) and no send timeout; the
  /// body of a part has the idle bound of [register] instead (AUD-PKG-Q15/A3).
  static Dio objectStoreClient({
    required Duration connectTimeout,
    required Duration receiveTimeout,
  }) => Dio(
    BaseOptions(connectTimeout: connectTimeout, receiveTimeout: receiveTimeout),
  );

  static Future<OutboxResponse> _send(
    ApiClient api,
    Dio store,
    Uri baseUrl,
    UploadProgress progress,
    Duration sendIdle,
    OutboxEntry e,
    ApiCallContext ctx,
  ) async {
    final p = decodePayload(e.payload);
    final key = p['attachment_key']! as String;
    final path = p['path']! as String;
    final size = p['size_bytes']! as int;
    final local = File(path);
    final files = api.getFilesApi();
    progress._begin(key, size);
    // The status reads of an attempt are retried by the outbox with the entry, never inside
    // the attempt as well (FIX-upload-retry-storm).
    const once = {noReadRetryExtra: true};

    Future<Response<UploadSession>> announce() => files.createUpload(
      channelId: p['channel_id']! as String,
      idempotencyKey: ctx.idempotencyKey,
      uploadCreate: UploadCreate(
        (b) => b
          ..name = p['name']! as String
          ..sizeBytes = size
          ..sha256 = p['sha256']! as String
          ..declaredMimeType = p['declared_mime_type'] as String?,
      ),
    );

    // The session an earlier attempt of this entry kept: the retry resumes it and never
    // announces the file again. It counts only for this entry, so "Upload again", which
    // copies the payload into a new entry, starts a new session.
    final kept = p[sessionMember];
    UploadSession? session;
    final String fileId;
    final bool presigned;
    final bool fresh;
    if (kept is Map && kept['entry'] == e.id && kept['file_id'] is String) {
      fileId = kept['file_id']! as String;
      presigned = kept['mode'] == UploadSessionModeEnum.presigned.name;
      fresh = false;
    } else {
      final created = await announce();
      session = created.data!;
      fileId = session.fileId;
      presigned = session.mode == UploadSessionModeEnum.presigned;
      // A replay of the key returns a session that may have parts already.
      fresh = created.headers.value('idempotent-replay') != 'true';
      await ctx.checkpoint({
        sessionMember: {
          'entry': e.id,
          'file_id': fileId,
          'mode': session.mode.name,
        },
      });
    }
    // 12 3.2 item 5: resume from what the server confirmed after an interruption. A session
    // announced in this attempt has no part yet, so it needs no status read.
    final int partSize;
    final etags = <int, String>{};
    final bool completed;
    if (fresh) {
      partSize = session!.partSizeBytes;
      completed = false;
    } else {
      final state = (await files.getUpload(fileId: fileId, extra: once)).data!;
      partSize = state.partSizeBytes;
      for (final c in state.completedParts) {
        etags[c.partNumber] = c.etag;
      }
      completed = state.uploadState == UploadStateUploadStateEnum.complete;
    }
    final plan = planParts(size, partSize);
    progress._session(
      key,
      fileId,
      [
        for (final part in plan)
          if (etags.containsKey(part.number)) part.length,
      ].fold(0, (a, b) => a + b),
    );
    if (!completed) {
      final todo = [
        for (final part in plan)
          if (!etags.containsKey(part.number)) part,
      ];
      // The local file matters only while parts are missing: a session the server completed
      // (the app quit after `completeUpload`, which deleted an owned copy) completes again.
      try {
        if (todo.isNotEmpty &&
            (!local.existsSync() || local.lengthSync() != size)) {
          throw const FileSystemException('changed since it was attached');
        }
      } on FileSystemException {
        // Nothing to resume from: a final failure, never a retry (a file error is an
        // IOException, which the outbox would retry).
        throw _unreadable;
      }
      // The part URLs of a presigned session come only with the announcement; a resumed one
      // reads them from the replay of the same key (12 3.3).
      if (presigned && todo.isNotEmpty) session ??= (await announce()).data!;
      final targets = {
        for (final t in session?.parts ?? const <UploadPart>[]) t.partNumber: t,
      };
      var next = 0;
      var stopped = false;
      Future<void> worker() async {
        while (!stopped && next < todo.length) {
          final part = todo[next++];
          final List<int> bytes;
          try {
            bytes = await readPart(path, part);
          } on FileSystemException {
            throw _unreadable;
          }
          final digest = contentDigestOf(bytes);
          final send = IdleBoundedSend(bytes, idle: sendIdle);
          etags[part.number] = presigned
              ? await _putPresigned(
                  store,
                  baseUrl,
                  targets[part.number]!,
                  bytes.length,
                  send,
                )
              : await send.run(
                  (body, cancel) async => (await files.uploadPart(
                    fileId: fileId,
                    partNumber: part.number,
                    contentDigest: digest,
                    body: MultipartFile.fromStream(() => body, bytes.length),
                    headers: {Headers.contentLengthHeader: bytes.length},
                    cancelToken: cancel,
                  )).data!.etag,
                );
          progress._add(key, part.length);
        }
      }

      Future<void> guarded() =>
          worker().catchError((Object error, StackTrace stack) {
            // The other worker stops after its part; the outbox retries the entry and
            // resumes from the parts the server confirmed.
            stopped = true;
            Error.throwWithStackTrace(error, stack);
          });

      await Future.wait([
        for (var i = 0; i < UploadOps.parallelParts && i < todo.length; i++)
          guarded(),
      ]);
    }
    final Response<wire.File> done;
    if (completed) {
      // Completed already (an earlier attempt's answer was lost): the file as it is now. A
      // second completion would send other parts under the same key (422).
      done = await files.getFile(fileId: fileId, extra: once);
    } else {
      final numbers = etags.keys.toList()..sort();
      done = await files.completeUpload(
        fileId: fileId,
        idempotencyKey: completionKey(ctx.idempotencyKey),
        uploadComplete: UploadComplete(
          (b) => b.parts.replace([
            for (final n in numbers)
              UploadPartResult(
                (r) => r
                  ..partNumber = n
                  ..etag = etags[n],
              ),
          ]),
        ),
      );
    }
    await _writeNote(e, p, fileId);
    progress._complete(key, fileId);
    if (p['delete_after'] == true) {
      try {
        await local.delete();
      } on FileSystemException {
        // The wipe of the instance folder takes it later.
      }
    }
    return OutboxResponse(
      status: done.statusCode,
      body: done.data,
      result: {slotOf(key): fileId},
    );
  }

  static const ApiProblem _unreadable = ApiProblem(
    status: 400,
    code: 'file_unreadable',
  );

  static Future<String> _putPresigned(
    Dio store,
    Uri baseUrl,
    UploadPart target,
    int length,
    IdleBoundedSend send,
  ) async {
    final response = await send.run(
      (body, cancel) => store.putUri<void>(
        baseUrl.resolve(target.url),
        data: body,
        cancelToken: cancel,
        options: Options(
          headers: {
            for (final h in target.headers) h.name: h.value,
            Headers.contentLengthHeader: length,
          },
        ),
      ),
    );
    final etag = response.headers.value('etag');
    if (etag == null) {
      throw DioException.badResponse(
        statusCode: response.statusCode ?? 0,
        requestOptions: response.requestOptions,
        response: response,
      );
    }
    return etag;
  }

  /// The `Idempotency-Key` of the completion of the upload entry [entryId]: a UUIDv7 with the
  /// entry's time and bits derived from it, so every attempt of the entry repeats the same
  /// completion while it differs from the key of `createUpload` (04 5: one key per request).
  static String completionKey(String entryId) {
    final hex = sha256
        .convert(utf8.encode('$entryId/complete'))
        .toString()
        .substring(0, 20);
    final time = entryId.replaceAll('-', '').substring(0, 12);
    final variant = '89ab'[int.parse(hex[3], radix: 16) % 4];
    return '${time.substring(0, 8)}-${time.substring(8, 12)}-7${hex.substring(0, 3)}-'
        '$variant${hex.substring(4, 7)}-${hex.substring(8, 20)}';
  }
}

/// The attachments a message takes along: its upload entries and the payload members of
/// [UploadOps].
final class MessageAttachments {
  /// Creates the attachments of the upload entries [uploads] for the keys [keys] with the
  /// file IDs known now ([fileIds], by key) and the preview [preview] (name and size by key).
  const MessageAttachments({
    required this.keys,
    required this.uploads,
    this.fileIds = const {},
    this.preview = const [],
    this.requests = const [],
    this.copies = const {},
  });

  /// The local payload member of a message that names the local copies of its files by key
  /// (V3-89): kept until the message is confirmed, for "Upload again" after `409
  /// file_not_attachable`; never sent.
  static const String copiesMember = 'attachment_copies';

  /// The local copies of the files by key (a thread's composer keeps them after the upload,
  /// V3-89); empty when the uploads delete them.
  final Map<String, String> copies;

  /// The attachment keys in their order.
  final List<String> keys;

  /// The upload entries the message waits for.
  final List<String> uploads;

  /// The upload entries still to be written, in their order, when the files were staged (the
  /// first message of a new post, FEAT-NEW-CHAT-ATTACH ruling FNCA/2): the caller writes them
  /// and the message in one batch (`Outbox.enqueueAll`); [uploads] are their IDs. Empty when
  /// the upload entries exist already.
  final List<OutboxRequest> requests;

  /// The file IDs of uploads confirmed already, by key.
  final Map<String, String> fileIds;

  /// Name and size of each attachment, for the row while the message waits.
  final List<Map<String, Object?>> preview;

  /// The payload members of a message with these attachments.
  Map<String, Object?> get payload => {
    'attachment_keys': keys,
    'attachment_preview': preview,
    for (final k in keys) UploadOps.slotOf(k): fileIds[k],
    if (copies.isNotEmpty) copiesMember: copies,
  };
}

/// Wraps the executor `createMessage`, and `createThread` when it is registered (the first
/// message of a forum post, brief M5-06), so a message with attachments sends
/// `attachment_file_ids` (12 10) built from its slots, and none of the local members.
///
/// A slot still null when the message is sent means its upload was confirmed before the
/// message was written; the file ID then comes from [UploadProgress], else the message fails
/// with `executor_error` and the person sends it again.
abstract final class AttachmentMessageOps {
  /// Replaces `createMessage` of [registry] (registered by `MessageOps`), and `createThread`
  /// when registered (`ThreadOps`), with the wrapped one.
  static void wrap(OutboxExecutors registry, UploadProgress progress) {
    final inner = registry.lookup(MessageOps.createMessage);
    if (inner == null) throw StateError('createMessage is not registered');
    for (final (kind, op) in [
      (MessageOps.createMessage, inner),
      if (registry.lookup(ThreadOps.createThread) case final post?)
        (ThreadOps.createThread, post),
    ]) {
      registry.register(
        kind,
        (e, ctx) async {
          final response = await op.send(withFileIds(e, progress), ctx);
          final status = response.status;
          // Confirmed: the files are attached, their local copies are no longer needed
          // (V3-89).
          if (status != null && status >= 200 && status < 300) {
            await deleteCopies(decodePayload(e.payload));
          }
          return response;
        },
        lane: op.lane,
        followUpEdit: op.followUpEdit,
        followUpRemove: op.followUpRemove,
      );
    }
  }

  /// Deletes the folders of the local copies that the message [payload] names
  /// ([MessageAttachments.copiesMember]): each copy lies alone in `outgoing/<key>/` with its
  /// note. A folder that cannot be deleted now goes with the instance folder (D-M4-22-5).
  static Future<void> deleteCopies(Map<String, Object?> payload) async {
    final copies = payload[MessageAttachments.copiesMember];
    if (copies is! Map) return;
    for (final path in copies.values.whereType<String>()) {
      if (path.isEmpty) continue;
      try {
        final dir = File(path).parent;
        if (dir.existsSync()) await dir.delete(recursive: true);
      } on FileSystemException {
        // Goes with the instance folder.
      }
    }
  }

  /// [entry] with `attachment_file_ids` from its slots and without the local members.
  ///
  /// Throws a [StateError] for a slot without a file ID.
  static OutboxEntry withFileIds(OutboxEntry entry, UploadProgress progress) {
    final p = decodePayload(entry.payload);
    final keys = (p.remove('attachment_keys') as List?)?.cast<String>();
    p.remove('attachment_preview');
    p.remove(MessageAttachments.copiesMember);
    if (keys == null) return entry;
    p['attachment_file_ids'] = [
      for (final k in keys)
        (p.remove(UploadOps.slotOf(k)) as String?) ??
            progress.completedFileOf(k) ??
            (throw StateError('the upload of attachment $k has no file')),
    ];
    return OutboxEntry(
      id: entry.id,
      kind: entry.kind,
      threadId: entry.threadId,
      dependsOn: entry.dependsOn,
      payload: jsonEncode(p),
      expectedVersion: entry.expectedVersion,
      state: entry.state,
      attempts: entry.attempts,
      nextAttemptAt: entry.nextAttemptAt,
      lastErrorCode: entry.lastErrorCode,
      lastErrorReason: entry.lastErrorReason,
      conflictCurrent: entry.conflictCurrent,
      createdAt: entry.createdAt,
      stateChangedAt: entry.stateChangedAt,
    );
  }
}
