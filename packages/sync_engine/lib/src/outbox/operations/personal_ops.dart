// SPDX-License-Identifier: Apache-2.0

/// Executors of the personal writes: read state, thread drafts and own settings (06 7: each
/// with the entry's ID as `Idempotency-Key`).
library;

import 'package:api_client/api_client.dart';
import 'package:local_store/local_store.dart';

import '../executors.dart';

/// Where the personal executors put what a confirmed write returned, so the view changes at
/// once and not only with the event that follows (04 13.2 item 6, 04 14).
final class PersonalWriteStore {
  /// Creates the store callbacks.
  const PersonalWriteStore({
    required this.readState,
    required this.draftResult,
  });

  /// Stores the API `ReadState` (as JSON) that `putReadState` returned.
  final Future<void> Function(Map<String, Object?> readState) readState;

  /// Stores the API `DraftPutResult` (as JSON) that `putThreadDraft` returned and reports
  /// `overwrote_newer` (`CatchUpListener.applyDraftPutResult`).
  final Future<void> Function(Map<String, Object?> result) draftResult;
}

/// The personal operations of the outbox and their payloads.
///
/// | Kind | Payload | Lane |
/// |---|---|---|
/// | `putReadState` | `ReadStatePut` | `read:<thread>` |
/// | `putThreadDraft` | `DraftPut` | thread |
/// | `deleteThreadDraft` | empty | thread |
/// | `putMySetting` | `key`, `value` | `setting:<key>` |
/// | `deleteMySetting` | `key` | `setting:<key>` |
///
/// The read state of a thread has a lane of its own ([readStateLane], shared with the app's
/// `markThreadUnread`), so a read state write in backoff never holds back a message. The
/// draft writes stay in the thread's lane: a send with `clear_draft` must reach the server
/// after the draft writes queued before it and before the ones queued after it (04 14); the
/// outbox drops the draft writes ahead of such a send instead (`endedByClearDraft`), so they
/// do not hold it back either (AUD-PKG-Q18, #1632).
///
/// Example: `PersonalOps.register(executors, api, store: store);`
abstract final class PersonalOps {
  /// `PUT /threads/{thread_id}/read-state`.
  static const String putReadState = 'putReadState';

  /// `PUT /threads/{thread_id}/draft`.
  static const String putThreadDraft = 'putThreadDraft';

  /// `DELETE /threads/{thread_id}/draft`.
  static const String deleteThreadDraft = 'deleteThreadDraft';

  /// `PUT /me/settings/{key}`.
  static const String putMySetting = 'putMySetting';

  /// `DELETE /me/settings/{key}`.
  static const String deleteMySetting = 'deleteMySetting';

  /// The lane of the read state writes of the entry's thread: `read:<thread>`. The app's
  /// `markThreadUnread` uses it too, so it is sent after the `putReadState` queued before it
  /// and takes that write's version as its `If-Match` (04 14).
  static String readStateLane(OutboxEntry e) => 'read:${_thread(e)}';

  /// Registers the five executors on [registry]; they call [api] and hand what the server
  /// returned to [store] (the engine passes its own; without one nothing is stored).
  static void register(
    OutboxExecutors registry,
    ApiClient api, {
    PersonalWriteStore? store,
  }) {
    final prefs = api.getPreferencesApi();
    registry
      ..register(putReadState, (e, ctx) async {
        final response = await prefs.putReadState(
          threadId: _thread(e),
          readStatePut: api.serializers.deserializeWith(
            ReadStatePut.serializer,
            decodePayload(e.payload),
          )!,
          extra: ctx.extra,
        );
        final data = response.data;
        // The answer carries the new version at once; the echo may come later (04 14).
        if (data != null && store != null) {
          final json = api.serializers.serializeWith(
            ReadState.serializer,
            data,
          );
          if (json is Map) await store.readState(json.cast<String, Object?>());
        }
        return OutboxResponse(status: response.statusCode, body: data);
      }, lane: readStateLane)
      ..register(putThreadDraft, (e, ctx) async {
        final response = await prefs.putThreadDraft(
          threadId: _thread(e),
          draftPut: api.serializers.deserializeWith(
            DraftPut.serializer,
            decodePayload(e.payload),
          )!,
          extra: ctx.extra,
        );
        final data = response.data;
        // 04 14: the answer reports `overwrote_newer`; the app shows a notice.
        if (data != null && store != null) {
          final json = api.serializers.serializeWith(
            DraftPutResult.serializer,
            data,
          );
          if (json is Map) {
            await store.draftResult(json.cast<String, Object?>());
          }
        }
        return OutboxResponse(status: response.statusCode, body: data);
      }, endedByClearDraft: true)
      ..register(deleteThreadDraft, (e, ctx) async {
        final response = await prefs.deleteThreadDraft(
          threadId: _thread(e),
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode);
      }, endedByClearDraft: true)
      ..register(putMySetting, (e, ctx) async {
        final body = decodePayload(e.payload);
        final response = await prefs.putMySetting(
          key: _key(body),
          userSettingPut: api.serializers.deserializeWith(
            UserSettingPut.serializer,
            {'value': body['value']},
          )!,
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      }, lane: _settingLane)
      ..register(deleteMySetting, (e, ctx) async {
        final response = await prefs.deleteMySetting(
          key: _key(decodePayload(e.payload)),
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode);
      }, lane: _settingLane);
  }

  /// Writes of one setting run in order; different settings in parallel (Design note 3).
  static String _settingLane(OutboxEntry e) =>
      'setting:${decodePayload(e.payload)['key']}';
}

String _thread(OutboxEntry e) =>
    e.threadId?.value ?? (throw StateError('${e.kind} needs a thread'));

String _key(Map<String, Object?> body) {
  final key = body['key'];
  if (key is! String) throw StateError('member key is missing');
  return key;
}
