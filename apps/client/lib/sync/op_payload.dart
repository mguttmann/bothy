// SPDX-License-Identifier: Apache-2.0

/// The typed payloads of the app's outbox operations (#1289): each operation has one class
/// with `toJson` and `fromJson` that its writer and its executor share, so no key name is
/// written twice. The JSON of every class is the map the operation stored before the classes
/// existed, so an entry an older version of the app queued still decodes.
library;

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

/// The payload of one outbox operation.
///
/// Example:
/// ```dart
/// await engine.outbox.enqueue(const RetryRunPayload(runId).request());
/// ```
abstract base class OpPayload {
  /// Creates the payload.
  const OpPayload();

  /// The kind of the operation.
  String get kind;

  /// The stored JSON of the payload.
  Map<String, Object?> toJson();

  /// The outbox request of this payload, of [thread] when it has one, with [expectedVersion]
  /// as `If-Match`, the entry ID [id] and the entries [dependsOn] it waits for.
  OutboxRequest request({
    ThreadId? thread,
    ResourceVersion? expectedVersion,
    String? id,
    List<String> dependsOn = const [],
  }) => OutboxRequest(
    kind: kind,
    payload: toJson(),
    threadId: thread,
    expectedVersion: expectedVersion,
    id: id,
    dependsOn: dependsOn,
  );
}

/// The member [key] of the payload [json]; throws a [StateError] when it is missing or not a
/// [T] (the outbox records the entry as failed with `executor_error`).
T member<T extends Object>(Map<String, Object?> json, String key) {
  final value = json[key];
  if (value is! T) throw StateError('member $key is missing');
  return value;
}

/// The member [key] of [json] when it is a [T], else null.
T? optionalMember<T extends Object>(Map<String, Object?> json, String key) {
  final value = json[key];
  return value is T ? value : null;
}

/// The list member [key] of [json] as strings; empty when it is missing.
List<String> stringList(Map<String, Object?> json, String key) {
  final value = json[key];
  return value is List ? value.cast<String>() : const [];
}

/// The thread of the entry [e]; throws a [StateError] for an entry without one.
String entryThread(OutboxEntry e) =>
    e.threadId?.value ?? (throw StateError('${e.kind} needs a thread'));

/// The expected version of the entry [e] (its `If-Match`); throws a [StateError] without one.
int entryVersion(OutboxEntry e) =>
    e.expectedVersion?.value ??
    (throw StateError('${e.kind} needs an expected version'));

/// The part of a lane that [read] takes from the payload of [e], or `?` when the payload lacks
/// it: the lane of a broken entry must not stop the scheduler, its executor fails it.
String lanePart(
  OutboxEntry e,
  String Function(Map<String, Object?> json) read,
) {
  try {
    return read(decodePayload(e.payload));
  } on StateError {
    return '?';
  }
}
