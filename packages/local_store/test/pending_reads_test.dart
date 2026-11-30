// SPDX-License-Identifier: Apache-2.0

// The pending follow-up reads of the sync engine (`pending_reads`, version 19,
// AUD-PKG-Q18-client-sync-engine, #1502): one row per read with the highest `seq` that asked
// for it; a remove up to an older `seq` keeps a row asked for again; a page that rolls back
// leaves no row; the snapshot that replaces the mirror drops the reads of the old one.

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:test/test.dart';

void main() {
  late LocalDatabase db;
  setUp(() => db = openInMemoryForTests());
  tearDown(() => db.close());

  test(
    'a read asked for twice keeps the higher seq and the newer arguments',
    () async {
      final dao = db.pendingReadsDao;
      await dao.record(
        const PendingRead(kind: 'instance', seq: 40, args: {'a': 1}),
      );
      await dao.record(const PendingRead(kind: 'instance', seq: 35));
      await dao.record(
        const PendingRead(kind: 'channel', targetId: 'c1', seq: 38),
      );
      final all = await dao.all();
      expect(all, [
        const PendingRead(kind: 'channel', targetId: 'c1', seq: 38),
        const PendingRead(kind: 'instance', seq: 40),
      ]);
      expect(all.last.args, isNull);
    },
  );

  test('a remove up to an older seq keeps a read asked for again', () async {
    final dao = db.pendingReadsDao;
    await dao.record(const PendingRead(kind: 'thread', targetId: 't', seq: 50));
    expect(await dao.remove('thread', 't', upTo: 49), isFalse);
    expect(await dao.all(), hasLength(1));
    expect(await dao.remove('thread', 't', upTo: 50), isTrue);
    expect(await dao.all(), isEmpty);
  });

  test('a page that rolls back leaves no read', () async {
    await expectLater(
      db.syncStateDao.commitPage((txn) async {
        await txn.db.pendingReadsDao.record(
          const PendingRead(kind: 'drafts', seq: 7),
        );
        throw StateError('the page fails');
      }, cursor: const GlobalSeq(7)),
      throwsStateError,
    );
    expect(await db.pendingReadsDao.all(), isEmpty);
    expect((await db.syncStateDao.read()).cursor, isNull);
  });

  test(
    'the snapshot that replaces the mirror drops the reads of the old one',
    () async {
      await db.pendingReadsDao.record(
        const PendingRead(kind: 'drafts', seq: 7),
      );
      await db.syncStateDao.commitPage(
        (txn) => db.syncStateDao.clearMirror(
          txn,
          visibleChannels: const <ChannelId>{},
        ),
        cursor: const GlobalSeq(9),
        replace: true,
      );
      expect(await db.pendingReadsDao.all(), isEmpty);
    },
  );
}
