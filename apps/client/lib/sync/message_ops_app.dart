// SPDX-License-Identifier: Apache-2.0

/// The app's outbox executors of the thread view that M4-15 does not have (brief M4-20 Scope;
/// 04 13.2; 15 7.5): read position back, pins, Done and reopen, title, move, personal
/// templates and the stop of a run, plus the draft write that reports `overwrote_newer`.
library;

import 'package:api_client/api_client.dart' as wire show ReadState, Thread;
import 'package:api_client/api_client.dart' hide ReadState, Thread;
import 'package:dio/dio.dart' show Response;
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import 'op_payload.dart';

/// Where the executors put what a confirmed write returned, so the view changes at once and
/// not only with the event that follows (04 13.2 item 6).
final class AppOpsStore {
  /// Creates the store callbacks.
  const AppOpsStore({
    required this.storeThread,
    required this.storeReadState,
    required this.applyPin,
    required this.storeDraftResult,
    this.readVersion,
  });

  /// Stores an API `Thread` as JSON by the version rule (`storeConfirmedThread`).
  final Future<void> Function(Map<String, Object?> thread) storeThread;

  /// Stores a read state the server returned; [reset] for `markThreadUnread` (04 14).
  final Future<void> Function(ReadState state, {required bool reset})
  storeReadState;

  /// Sets the pin state of a message (`pin.*` follows).
  final Future<void> Function(MessageId message, {required bool pinned})
  applyPin;

  /// Stores an API `DraftPutResult` as JSON and reports `overwrote_newer`
  /// (`CatchUpListener.applyDraftPutResult`).
  final Future<void> Function(Map<String, Object?> result) storeDraftResult;

  /// The version of the stored read state of a thread, or null; `markThreadUnread` takes it
  /// when it is sent, so an own `putReadState` ahead of it in the thread's lane does not make
  /// its `If-Match` stale (04 14).
  final Future<ResourceVersion?> Function(ThreadId thread)? readVersion;

  /// The store of [engine] on [db].
  factory AppOpsStore.of(SyncEngine Function() engine, LocalDatabase db) =>
      AppOpsStore(
        storeThread: (t) => engine().catchUp.storeConfirmedThread(t),
        storeReadState: (r, {required reset}) =>
            db.personalDao.applyReadState(r, reset: reset),
        applyPin: (m, {required pinned}) =>
            db.messagesDao.applyPin(m, pinned: pinned),
        storeDraftResult: (r) => engine().catchUp.applyDraftPutResult(r),
        readVersion: (t) async => (await db.personalDao.readState(t))?.version,
      );
}

/// The operations of the thread view and their payloads.
///
/// | Kind | Payload | Thread | Lane |
/// |---|---|---|---|
/// | `markThreadUnread` | `last_read_seq`; `If-Match` from the expected version | yes | thread |
/// | `pinMessage`, `unpinMessage` | `message_id` | yes | thread |
/// | `closeThread`, `reopenThread` | empty | yes | thread |
/// | `setThreadTitle` | `title`; `If-Match` from the expected version | yes | thread |
/// | `moveThread` | `target_channel_id`, `reason` | yes | thread |
/// | `createPersonalTemplate` | `name`, `content_md` | no | `templates` |
/// | `cancelRun` | `run_id`, optional `reason` | no | `run:<id>` |
/// | `retryRun` | `run_id` | no | `run:<id>` |
/// | `retriggerMessage` | `message_id` | no | `message:<id>` |
/// | `putThreadDraft` | `DraftPut` (replaces the executor of M4-15) | yes | thread |
/// | `putReadState` | `ReadStatePut` (replaces the executor of M4-15) | yes | thread |
///
/// Example: `AppMessageOps.register(executors, api, AppOpsStore.of(() => engine, db));`
abstract final class AppMessageOps {
  /// `POST /threads/{thread_id}/read-state/mark-unread`.
  static const String markThreadUnread = 'markThreadUnread';

  /// `PUT /messages/{message_id}/pin`.
  static const String pinMessage = 'pinMessage';

  /// `DELETE /messages/{message_id}/pin`.
  static const String unpinMessage = 'unpinMessage';

  /// `POST /threads/{thread_id}/close`.
  static const String closeThread = 'closeThread';

  /// `POST /threads/{thread_id}/reopen`.
  static const String reopenThread = 'reopenThread';

  /// `PUT /threads/{thread_id}/title`.
  static const String setThreadTitle = 'setThreadTitle';

  /// `POST /threads/{thread_id}/move`.
  static const String moveThread = 'moveThread';

  /// `POST /me/templates`.
  static const String createPersonalTemplate = 'createPersonalTemplate';

  /// `POST /runs/{run_id}/cancel` (Running now of M4-23 and the live box of M4-21).
  static const String cancelRun = 'cancelRun';

  /// `POST /runs/{run_id}/retry` (Retry on the line of a failed or cancelled run, 09 5.7).
  static const String retryRun = 'retryRun';

  /// `POST /messages/{message_id}/retrigger` (Trigger again beside a message that failed
  /// because the project or the thread's agent was not ready, 09 3.8, F-PROJEKT-BEREIT).
  static const String retriggerMessage = 'retriggerMessage';

  /// The failure code of a `retriggerMessage` the server accepted with the message failed
  /// again (the cause is still there); the entry's reason is the message's new reason.
  static const String retriggerStillFailed = 'retrigger_still_failed';

  /// Registers the executors on [registry]; they call [api] and hand what the server returned
  /// to [store].
  static void register(
    OutboxExecutors registry,
    ApiClient api,
    AppOpsStore store,
  ) {
    final threads = api.getThreadsApi();
    final messages = api.getMessagesApi();
    final prefs = api.getPreferencesApi();
    Future<OutboxResponse> thread(Future<Response<wire.Thread>> call) async {
      final response = await call;
      final data = response.data;
      if (data != null) {
        final json = api.serializers.serializeWith(
          wire.Thread.serializer,
          data,
        );
        if (json is Map) await store.storeThread(json.cast<String, Object?>());
      }
      return OutboxResponse(status: response.statusCode, body: data);
    }

    registry
      ..register(markThreadUnread, (e, ctx) async {
        final p = MarkThreadUnreadPayload.fromJson(decodePayload(e.payload));
        final stored = await store.readVersion?.call(e.threadId!);
        final version = stored ?? ResourceVersion(entryVersion(e));
        final response = await prefs.markThreadUnread(
          threadId: entryThread(e),
          ifMatch: '"${version.value}"',
          readStatePut: ReadStatePut((b) => b..lastReadSeq = p.lastReadSeq),
          extra: ctx.extra,
        );
        final data = response.data;
        if (data != null) {
          await store.storeReadState(_readState(data), reset: true);
        }
        return OutboxResponse(status: response.statusCode, body: data);
      })
      ..register(pinMessage, (e, ctx) => _pin(messages, store, e, ctx, true))
      ..register(unpinMessage, (e, ctx) => _pin(messages, store, e, ctx, false))
      ..register(
        closeThread,
        (e, ctx) => thread(
          threads.closeThread(threadId: entryThread(e), extra: ctx.extra),
        ),
      )
      ..register(
        reopenThread,
        (e, ctx) => thread(
          threads.reopenThread(threadId: entryThread(e), extra: ctx.extra),
        ),
      )
      ..register(setThreadTitle, (e, ctx) {
        final p = SetThreadTitlePayload.fromJson(decodePayload(e.payload));
        return thread(
          threads.setThreadTitle(
            threadId: entryThread(e),
            ifMatch: '"${entryVersion(e)}"',
            threadTitlePut: ThreadTitlePut((b) => b..title = p.title),
            extra: ctx.extra,
          ),
        );
      })
      ..register(moveThread, (e, ctx) {
        final p = MoveThreadPayload.fromJson(decodePayload(e.payload));
        return thread(
          threads.moveThread(
            threadId: entryThread(e),
            threadMove: ThreadMove(
              (b) => b
                ..targetChannelId = p.targetChannelId
                ..reason = p.reason,
            ),
            extra: ctx.extra,
          ),
        );
      })
      ..register(createPersonalTemplate, (e, ctx) async {
        final p = CreatePersonalTemplatePayload.fromJson(
          decodePayload(e.payload),
        );
        final response = await api.getMeApi().createPersonalTemplate(
          templateCreate: TemplateCreate(
            (b) => b
              ..name = p.name
              ..contentMd = p.contentMd,
          ),
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      }, lane: (_) => 'templates')
      ..register(cancelRun, (e, ctx) async {
        final p = CancelRunPayload.fromJson(decodePayload(e.payload));
        final response = await api.getRunsApi().cancelRun(
          runId: p.runId,
          runCancel: RunCancel((b) => b..reason = p.reason),
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      }, lane: _runLane)
      ..register(retryRun, (e, ctx) async {
        final response = await api.getRunsApi().retryRun(
          runId: RetryRunPayload.fromJson(decodePayload(e.payload)).runId,
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      }, lane: _runLane)
      ..register(
        retriggerMessage,
        (e, ctx) async {
          final response = await api.getRunsApi().retriggerMessage(
            messageId: RetriggerMessagePayload.fromJson(
              decodePayload(e.payload),
            ).messageId,
            extra: ctx.extra,
          );
          final data = response.data;
          // 09 3.8: a cause that is still there is no 403; the server answers 200 with the
          // message failed again. The entry fails with that reason, so "Trigger again" shows it
          // and offers the button again instead of waiting for a change that never comes.
          if (data != null && data.triggerState?.name == 'failed') {
            throw ApiProblem(
              status: response.statusCode ?? 200,
              code: retriggerStillFailed,
              reason: data.triggerStateReason,
            );
          }
          return OutboxResponse(status: response.statusCode, body: data);
        },
        lane: (e) =>
            'message:${lanePart(e, RetriggerMessagePayload._messageOf)}',
      )
      ..register(PersonalOps.putReadState, (e, ctx) async {
        final response = await prefs.putReadState(
          threadId: entryThread(e),
          readStatePut: api.serializers.deserializeWith(
            ReadStatePut.serializer,
            decodePayload(e.payload),
          )!,
          extra: ctx.extra,
        );
        final data = response.data;
        // The answer carries the new version at once; the echo may come later (04 14).
        if (data != null) {
          await store.storeReadState(_readState(data), reset: false);
        }
        return OutboxResponse(status: response.statusCode, body: data);
      })
      ..register(PersonalOps.putThreadDraft, (e, ctx) async {
        final response = await prefs.putThreadDraft(
          threadId: entryThread(e),
          draftPut: api.serializers.deserializeWith(
            DraftPut.serializer,
            decodePayload(e.payload),
          )!,
          extra: ctx.extra,
        );
        final data = response.data;
        if (data != null) {
          final json = api.serializers.serializeWith(
            DraftPutResult.serializer,
            data,
          );
          // 04 14: the answer reports `overwrote_newer`; the app shows a notice.
          if (json is Map) {
            await store.storeDraftResult(json.cast<String, Object?>());
          }
        }
        return OutboxResponse(status: response.statusCode, body: data);
      });
  }

  static Future<OutboxResponse> _pin(
    MessagesApi messages,
    AppOpsStore store,
    OutboxEntry e,
    ApiCallContext ctx,
    bool pinned,
  ) async {
    final id = PinMessagePayload.fromJson(
      decodePayload(e.payload),
      pinned: pinned,
    ).messageId;
    final response = pinned
        ? await messages.pinMessage(messageId: id, extra: ctx.extra)
        : await messages.unpinMessage(messageId: id, extra: ctx.extra);
    await store.applyPin(MessageId.parse(id), pinned: pinned);
    return OutboxResponse(status: response.statusCode);
  }

  static ReadState _readState(wire.ReadState r) => ReadState(
    threadId: ThreadId.parse(r.threadId),
    channelId: ChannelId.parse(r.channelId),
    lastReadSeq: ThreadSeq(r.lastReadSeq),
    mentionCount: r.mentionCount,
    version: ResourceVersion(r.version),
    updatedByDeviceId: r.updatedByDeviceId == null
        ? null
        : DeviceId.parse(r.updatedByDeviceId!),
    updatedAt: r.updatedAt,
  );

  /// Puts the write [payload] on [thread] into the outbox of [engine]; [expectedVersion] is
  /// the `If-Match` of `markThreadUnread` and `setThreadTitle`.
  static Future<OutboxEntry> enqueue(
    SyncEngine engine,
    OpPayload payload, {
    ThreadId? thread,
    ResourceVersion? expectedVersion,
  }) => engine.outbox.enqueue(
    payload.request(thread: thread, expectedVersion: expectedVersion),
  );

  static String _runLane(OutboxEntry e) =>
      'run:${lanePart(e, (json) => member<String>(json, RetryRunPayload.runIdKey))}';
}

/// The payload of `markThreadUnread`: the read position [lastReadSeq] to move back to.
final class MarkThreadUnreadPayload extends OpPayload {
  /// Creates the payload.
  const MarkThreadUnreadPayload(this.lastReadSeq);

  /// Reads the stored payload [json].
  factory MarkThreadUnreadPayload.fromJson(Map<String, Object?> json) =>
      MarkThreadUnreadPayload(member<int>(json, 'last_read_seq'));

  /// The new read position.
  final int lastReadSeq;

  @override
  String get kind => AppMessageOps.markThreadUnread;

  @override
  Map<String, Object?> toJson() => {'last_read_seq': lastReadSeq};
}

/// The payload of `pinMessage` ([pinned]) and `unpinMessage`: the [messageId].
final class PinMessagePayload extends OpPayload {
  /// Creates the payload.
  const PinMessagePayload(this.messageId, {required this.pinned});

  /// Reads the stored payload [json] of a pin ([pinned]) or an unpin.
  factory PinMessagePayload.fromJson(
    Map<String, Object?> json, {
    required bool pinned,
  }) => PinMessagePayload(member<String>(json, 'message_id'), pinned: pinned);

  /// The message.
  final String messageId;

  /// Whether it pins.
  final bool pinned;

  @override
  String get kind =>
      pinned ? AppMessageOps.pinMessage : AppMessageOps.unpinMessage;

  @override
  Map<String, Object?> toJson() => {'message_id': messageId};
}

/// The empty payload of `closeThread` and of `reopenThread` ([reopen]).
final class ThreadDonePayload extends OpPayload {
  /// Creates the payload.
  const ThreadDonePayload({required this.reopen});

  /// Whether it opens the thread again.
  final bool reopen;

  @override
  String get kind =>
      reopen ? AppMessageOps.reopenThread : AppMessageOps.closeThread;

  @override
  Map<String, Object?> toJson() => const {};
}

/// The payload of `setThreadTitle`: the new [title].
final class SetThreadTitlePayload extends OpPayload {
  /// Creates the payload.
  const SetThreadTitlePayload(this.title);

  /// Reads the stored payload [json].
  factory SetThreadTitlePayload.fromJson(Map<String, Object?> json) =>
      SetThreadTitlePayload(member<String>(json, 'title'));

  /// The title.
  final String title;

  @override
  String get kind => AppMessageOps.setThreadTitle;

  @override
  Map<String, Object?> toJson() => {'title': title};
}

/// The payload of `moveThread`: the [targetChannelId] and the [reason].
final class MoveThreadPayload extends OpPayload {
  /// Creates the payload.
  const MoveThreadPayload(this.targetChannelId, this.reason);

  /// Reads the stored payload [json].
  factory MoveThreadPayload.fromJson(Map<String, Object?> json) =>
      MoveThreadPayload(
        member<String>(json, 'target_channel_id'),
        member<String>(json, 'reason'),
      );

  /// The channel the thread moves into.
  final String targetChannelId;

  /// Why it moves.
  final String reason;

  @override
  String get kind => AppMessageOps.moveThread;

  @override
  Map<String, Object?> toJson() => {
    'target_channel_id': targetChannelId,
    'reason': reason,
  };
}

/// The payload of `createPersonalTemplate`: the template [name] and its [contentMd].
final class CreatePersonalTemplatePayload extends OpPayload {
  /// Creates the payload.
  const CreatePersonalTemplatePayload(this.name, this.contentMd);

  /// Reads the stored payload [json].
  factory CreatePersonalTemplatePayload.fromJson(Map<String, Object?> json) =>
      CreatePersonalTemplatePayload(
        member<String>(json, 'name'),
        member<String>(json, 'content_md'),
      );

  /// The name.
  final String name;

  /// The text.
  final String contentMd;

  @override
  String get kind => AppMessageOps.createPersonalTemplate;

  @override
  Map<String, Object?> toJson() => {'name': name, 'content_md': contentMd};
}

/// The payload of `retryRun`: the [runId].
final class RetryRunPayload extends OpPayload {
  /// Creates the payload.
  const RetryRunPayload(this.runId);

  /// Reads the stored payload [json].
  factory RetryRunPayload.fromJson(Map<String, Object?> json) =>
      RetryRunPayload(member<String>(json, runIdKey));

  /// The member of the run, also the key of the lane `run:<id>`.
  static const String runIdKey = 'run_id';

  /// The run.
  final String runId;

  @override
  String get kind => AppMessageOps.retryRun;

  @override
  Map<String, Object?> toJson() => {runIdKey: runId};
}

/// The payload of `cancelRun`: the [runId] and an optional [reason].
final class CancelRunPayload extends OpPayload {
  /// Creates the payload.
  const CancelRunPayload(this.runId, {this.reason});

  /// Reads the stored payload [json].
  factory CancelRunPayload.fromJson(Map<String, Object?> json) =>
      CancelRunPayload(
        member<String>(json, RetryRunPayload.runIdKey),
        reason: optionalMember<String>(json, 'reason'),
      );

  /// The run.
  final String runId;

  /// Why it is cancelled, or null.
  final String? reason;

  @override
  String get kind => AppMessageOps.cancelRun;

  @override
  Map<String, Object?> toJson() => {
    RetryRunPayload.runIdKey: runId,
    'reason': ?reason,
  };
}

/// The payload of `retriggerMessage`: the [messageId].
final class RetriggerMessagePayload extends OpPayload {
  /// Creates the payload.
  const RetriggerMessagePayload(this.messageId);

  /// Reads the stored payload [json].
  factory RetriggerMessagePayload.fromJson(Map<String, Object?> json) =>
      RetriggerMessagePayload(_messageOf(json));

  static String _messageOf(Map<String, Object?> json) =>
      member<String>(json, 'message_id');

  /// The message.
  final String messageId;

  @override
  String get kind => AppMessageOps.retriggerMessage;

  @override
  Map<String, Object?> toJson() => {'message_id': messageId};
}
