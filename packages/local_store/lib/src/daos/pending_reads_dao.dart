// SPDX-License-Identifier: Apache-2.0

/// Access to `pending_reads` (version 19, AUD-PKG-Q18-client-sync-engine): the REST reads that
/// follow a committed page or snapshot of the sync engine and have not stored their result yet.
library;

import 'dart:convert';

import 'package:drift/drift.dart';

import '../database.dart';
import '../models.dart';

/// Data access object of the pending follow-up reads.
///
/// Example:
/// ```dart
/// await db.syncStateDao.commitPage((txn) async {
///   await txn.db.pendingReadsDao.record(
///     PendingRead(kind: 'channel.structure', targetId: id, seq: 42),
///   );
/// }, cursor: const GlobalSeq(42));
/// for (final read in await db.pendingReadsDao.all()) { /* read, then remove */ }
/// ```
final class PendingReadsDao {
  /// Creates the DAO on a database; use `LocalDatabase.pendingReadsDao`.
  PendingReadsDao(this._db);

  final LocalDatabase _db;

  /// Stores [read]; a stored row of the same kind and target keeps the higher `seq` and takes
  /// the arguments of [read]. Call it inside the transaction of the page that asks for it.
  Future<void> record(PendingRead read) async {
    final args = read.args == null ? null : jsonEncode(read.args);
    await _db.customInsert(
      'INSERT INTO pending_reads (kind, target_id, seq, args) VALUES (?, ?, ?, ?) '
      'ON CONFLICT (kind, target_id) DO UPDATE SET '
      'seq = MAX(pending_reads.seq, excluded.seq), args = excluded.args',
      variables: [
        Variable<String>(read.kind),
        Variable<String>(read.targetId),
        Variable<int>(read.seq),
        Variable<String>(args),
      ],
      updates: {_db.pendingReads},
    );
  }

  /// Every stored read, by `seq`.
  Future<List<PendingRead>> all() async {
    final rows =
        await (_db.select(_db.pendingReads)..orderBy([
              (t) => OrderingTerm(expression: t.seq),
              (t) => OrderingTerm(expression: t.kind),
              (t) => OrderingTerm(expression: t.targetId),
            ]))
            .get();
    return [
      for (final r in rows)
        PendingRead(
          kind: r.kind,
          targetId: r.targetId,
          seq: r.seq,
          args: r.args == null
              ? null
              : (jsonDecode(r.args!) as Map).cast<String, Object?>(),
        ),
    ];
  }

  /// Deletes the read of [kind] and [targetId] when no event after [upTo] asked for it again
  /// (its stored `seq` is not above [upTo]); returns whether it deleted a row.
  Future<bool> remove(String kind, String targetId, {required int upTo}) async {
    final n =
        await (_db.delete(_db.pendingReads)..where(
              (t) =>
                  t.kind.equals(kind) &
                  t.targetId.equals(targetId) &
                  t.seq.isSmallerOrEqualValue(upTo),
            ))
            .go();
    return n > 0;
  }
}
