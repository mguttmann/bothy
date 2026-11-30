// SPDX-License-Identifier: Apache-2.0

/// The shared steps of an optimistic personal write (#1278): the levels and quiet hours of D9
/// (`NotifyWriter`) and the personal sidebar (`SidebarWriter`) change the local row at once and
/// send the write through the outbox; the server's answer or its refusal decides.
///
/// The rules, the same for every such write:
/// - The local row keeps its version (the DAO's `...Locally` writes). The server's answer and a
///   later change of another device win by version, and the server's row of the same version
///   puts a refused write back; a raised local version made `refresh()` drop the server's row.
/// - The writer stores the row, then queues the entry ([OptimisticWrite.write]).
/// - An executor runs its request through [OptimisticWrite.orServerState]: when the server refuses it for good
///   (the outbox keeps the entry as failed, 04 13.2 item 5), the local row goes back to the
///   server's state before the error reaches the outbox, unless a later write of the same target
///   waits ([OptimisticWrite.laterWriteWaits]), whose answer decides.
library;

import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

/// The steps of an optimistic personal write; see the library comment.
///
/// Example:
/// ```dart
/// await OptimisticWrite.write(
///   engine,
///   local: () => db.structureDao.putUserChannelPinnedLocally(channel, pinnedAt: now),
///   request: payload.request(),
/// );
/// ```
abstract final class OptimisticWrite {
  /// Changes the local row with [local], then queues [request] on the outbox of [engine].
  ///
  /// Not one database transaction: the outbox takes its own lock before its transaction, and
  /// its sender holds that lock while it reads the database, so a transaction around both could
  /// wait for each other for good. An end of the process between the two steps leaves the
  /// local value without its write until the next refresh or event of the target.
  static Future<OutboxEntry> write(
    SyncEngine engine, {
    required Future<void> Function() local,
    required OutboxRequest request,
  }) async {
    await local();
    return engine.outbox.enqueue(request);
  }

  /// Runs the request [call]; when the server refuses it for good (`failed` or `conflict`),
  /// [restore] first puts the local rows back to the server's state, so the sidebar, D9 and the
  /// menus never show a value the server does not know. A failed [restore] (offline, refused as
  /// well) leaves the rows to the next refresh or event; the request's error is rethrown.
  static Future<T> orServerState<T>(
    Future<T> Function() call,
    Future<void> Function() restore,
  ) async {
    try {
      return await call();
    } on Object catch (error) {
      final outcome = classify(error).outcome;
      if (outcome == OutcomeClass.failed || outcome == OutcomeClass.conflict) {
        try {
          await restore();
        } on Object {
          // Offline or refused as well: the next refresh or event brings the server's state.
        }
      }
      rethrow;
    }
  }

  /// Whether an entry of one of [kinds] with the same key ([keyOf]) as [e] and created after it
  /// waits in the outbox of [db]. A refused (final) entry sends nothing more, so it holds
  /// nothing back. [kinds] holds only kinds whose payload [keyOf] can read.
  static Future<bool> laterWriteWaits(
    LocalDatabase db,
    OutboxEntry e,
    Set<String> kinds,
    String? Function(OutboxEntry) keyOf,
  ) async {
    final key = keyOf(e);
    for (final other in await db.outboxDao.allEntries()) {
      if (other.id == e.id ||
          other.state.isFinal ||
          other.createdAt.isBefore(e.createdAt) ||
          !kinds.contains(other.kind)) {
        continue;
      }
      if (keyOf(other) == key) return true;
    }
    return false;
  }
}
