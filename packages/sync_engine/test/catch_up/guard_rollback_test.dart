// SPDX-License-Identifier: Apache-2.0

// The in-memory guards of a page (#1633, finding sync-engine-store-11): `removedTargets` and
// `deletedVersions` change inside the page transaction, so a page that rolls back reverts them
// with its rows; a snapshot that replaces the mirror empties them (and resets the counted
// threads), so they do not grow for the life of the process.

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:sync_engine/sync_engine.dart';
import 'package:test/test.dart';

import 'follow_up_reads_test.dart' show accessAdded;
import 'support.dart';

/// `thread.created` of thread [n] whose payload fails the mapping of its applier.
Map<String, Object?> poisoned(int seq, int n) {
  final bad = threadCreated(seq, n);
  ((bad['payload']! as Map)['thread']! as Map)['id'] = 'not-a-uuid';
  return bad;
}

/// `thread.moved_out` of thread [n] from channel 1.
Map<String, Object?> movedOut(int seq, int n) => envelope(
  'thread.moved_out',
  seq: seq,
  payload: {'thread_id': threadId(n), 'channel_id': channelId(1)},
  resourceKind: 'channel',
  resourceId: channelId(1),
  scope: {'channel_id': channelId(1)},
);

/// `thread.updated` of thread [n] with [thread].
Map<String, Object?> threadUpdated(
  int seq,
  int n,
  Map<String, Object?> thread,
) => envelope(
  'thread.updated',
  seq: seq,
  payload: {'thread': thread},
  resourceKind: 'thread',
  resourceId: threadId(n),
  version: thread['version']! as int,
  scope: {'channel_id': channelId(1), 'thread_id': threadId(n)},
);

/// Thread [n] at [version], deleted.
Map<String, Object?> deletedThread(int n, int version) => {
  ...threadJson(n, version: version),
  'deleted_at': '2026-10-15T10:05:00.000Z',
};

void main() {
  late World w;
  setUp(() => w = World());
  tearDown(() => w.dispose());

  ThreadId t(int n) => ThreadId.parse(threadId(n));

  /// Lets the wait of the reconnect pass and brings the next session live from the cursor.
  Future<void> reconnect() async {
    await w.h.clock.elapse(w.h.clock.waits.last);
    w.ch.push('hello', helloData(nonce: 'nonce-r'));
    await w.idle();
    final ready = readyData(headSeq: 31);
    ready['snapshot'] = snapshotJson(headSeq: 31);
    w.ch.push('ready', ready);
    await w.idle();
  }

  test(
    'a removal in a page that rolls back does not keep the thread from being '
    'stored',
    () async {
      await w.connect(cursor: 30);
      await w.dispatch([threadCreated(31, 1)]);
      await w.push('cursor', {'seq': 31});

      await w.dispatch([movedOut(32, 1), poisoned(33, 2)]);
      await w.push('cursor', {'seq': 33});
      expect(await w.cursor(), 31, reason: 'the page rolled back');
      expect(await w.db.threadsDao.byId(t(1)), isNotNull);

      await w.catchUp.storeConfirmedThread(
        threadJson(1, version: 2, title: 'Renamed'),
      );
      expect((await w.db.threadsDao.byId(t(1)))!.title, 'Renamed');
    },
  );

  test('a deletion in a page that rolls back does not make the next version '
      'stale', () async {
    await w.connect(cursor: 30);
    await w.dispatch([threadCreated(31, 1)]);
    await w.push('cursor', {'seq': 31});

    await w.dispatch([
      threadUpdated(32, 1, deletedThread(1, 5)),
      poisoned(33, 2),
    ]);
    await w.push('cursor', {'seq': 33});
    expect(await w.cursor(), 31, reason: 'the page rolled back');
    expect(await w.db.threadsDao.byId(t(1)), isNotNull);

    await reconnect();
    await w.dispatch([
      threadUpdated(32, 1, threadJson(1, version: 3, title: 'Renamed')),
    ]);
    await w.push('catchup.complete', {'head_seq': 32});
    expect(await w.cursor(), 32);
    expect(
      (await w.db.threadsDao.byId(t(1)))!.title,
      'Renamed',
      reason:
          'version 3 is newer than the stored 1; the deletion never committed',
    );
  });

  test(
    'a resync empties the guards of earlier removals, deletions and counts',
    () async {
      await w.connect(cursor: 30);
      await w.push('catchup.complete', {'head_seq': 30});
      await w.dispatch([
        threadCreated(31, 1),
        threadCreated(32, 2),
        messageCreated(33, 1),
      ]);
      expect(
        w.catchUp.countsOfChannel(ChannelId.parse(channelId(1))),
        contains(t(1)),
      );
      await w.dispatch([
        movedOut(34, 1),
        threadUpdated(35, 2, deletedThread(2, 5)),
      ]);
      expect(await w.db.threadsDao.byId(t(1)), isNull);
      expect(await w.db.threadsDao.byId(t(2)), isNull);

      w.rest.routes['GET /sync/snapshot'] = (_) =>
          FakeReply(200, snapshotJson(headSeq: 90));
      await w.push('resync_required', {
        'reason': 'retention',
        'head_seq': 90,
        'sync_epoch': 'epoch-1',
      });
      expect(w.h.phase, ConnectionPhase.live);
      expect(w.catchUp.countsOfChannel(ChannelId.parse(channelId(1))), isEmpty);

      // Thread 1 was a removed target and thread 2 deleted at version 5 before the resync; the
      // mirror of the snapshot no longer carries either guard.
      await w.catchUp.storeConfirmedThread(threadJson(1, version: 2));
      expect(await w.db.threadsDao.byId(t(1)), isNotNull);
      await w.dispatch([threadUpdated(91, 2, threadJson(2, version: 3))]);
      expect(await w.db.threadsDao.byId(t(2)), isNotNull);
    },
  );

  // Review of #1633: a structure read in flight across a removal and a resync must not store
  // the removed target again when its answer arrives after the snapshot.
  test('a structure read in flight across a removal and a resync stores '
      'nothing', () async {
    await w.connect(cursor: 30);
    await w.push('catchup.complete', {'head_seq': 30});
    final held = Completer<void>();
    w.rest.gates['GET /channels/${channelId(3)}'] = held.future;
    w.rest.routes['GET /channels/${channelId(3)}'] = (_) =>
        FakeReply(200, channelView(3));
    w.rest.routes['GET /channels/${channelId(3)}/threads'] = (_) =>
        const FakeReply(200, {'items': <Object?>[]});
    w.rest.routes['GET /sync/snapshot'] = (_) =>
        FakeReply(200, snapshotJson(headSeq: 90));
    w.ch
      ..push('dispatch', accessAdded(31, 3))
      ..push('dispatch', accessRemoved(32, 3))
      ..push('resync_required', {
        'reason': 'retention',
        'head_seq': 90,
        'sync_epoch': 'epoch-1',
      });
    for (var i = 0; i < 5; i++) {
      await settle();
    }
    expect(w.rest.count('/channels/${channelId(3)}'), 1, reason: 'in flight');
    expect(w.rest.count('/sync/snapshot'), 1);

    held.complete();
    await w.idle();
    expect(w.h.phase, ConnectionPhase.live);
    expect(
      await w.db.structureDao.channelById(ChannelId.parse(channelId(3))),
      isNull,
      reason: 'the removal before the snapshot wins over the late answer',
    );
  });
}
