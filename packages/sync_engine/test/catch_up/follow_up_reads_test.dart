// SPDX-License-Identifier: Apache-2.0

// Durable follow-up reads (#1502, finding sync-engine-store-3): the REST reads that belong to a
// committed page or snapshot are stored in `pending_reads` in the transaction of the page, so a
// read that fails or never ran (the process ended) is read again on the next `ready` of a later
// session or process; a read that stored its result or found its target gone leaves no row.

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';
import 'package:test/test.dart';

import 'support.dart';

/// `access.changed` adding channel [channelN] of space 1.
Map<String, Object?> accessAdded(int seq, int channelN) => envelope(
  'access.changed',
  seq: seq,
  payload: {
    'permission_version': 4,
    'added': [
      {'kind': 'channel', 'id': channelId(channelN)},
    ],
    'removed': <Object?>[],
    'changed': <Object?>[],
  },
  resourceKind: 'principal',
  resourceId: alexId,
  personal: true,
);

/// A truncated `draft.updated` of draft [n] in thread 1.
Map<String, Object?> truncatedDraft(int seq, int n) => envelope(
  'draft.updated',
  seq: seq,
  payload: {'draft': draftJson(n, text: '', version: 2, device: otherDevice)},
  resourceKind: 'draft',
  resourceId: draftId(n),
  version: 2,
  personal: true,
  truncated: true,
);

void main() {
  final third = ChannelId.parse(channelId(3));

  void answerChannel(World w, int n) {
    w.rest.routes['GET /channels/${channelId(n)}'] = (_) =>
        FakeReply(200, channelView(n));
    w.rest.routes['GET /channels/${channelId(n)}/threads'] = (_) =>
        const FakeReply(200, {'items': <Object?>[]});
  }

  test('a structure read that failed after the commit runs again in the next '
      'process', () async {
    final first = World();
    await first.connect(cursor: 30, headSeq: 30);
    first.rest.routes['GET /channels/${channelId(3)}'] = (_) =>
        FakeReply.problem(503, 'unavailable');
    await first.dispatch([accessAdded(31, 3)]);
    expect(await first.cursor(), 31);
    expect(await first.db.structureDao.channelById(third), isNull);
    expect(await first.db.pendingReadsDao.all(), hasLength(1));
    await first.catchUp.dispose();

    final next = World(database: first.db);
    answerChannel(next, 3);
    await next.connect(headSeq: 31);

    expect(next.h.phase, ConnectionPhase.live);
    expect(await next.db.structureDao.channelById(third), isNotNull);
    expect(
      (await next.db.structureDao.channelAccess(third))?.level,
      AccessLevel.write,
    );
    expect(await next.db.pendingReadsDao.all(), isEmpty);
    await next.dispose();
    await first.dispose();
    await first.db.close();
  });

  test('a read that never ran before the process ended runs in the next '
      'process', () async {
    final first = World();
    await first.connect(cursor: 30, headSeq: 30);
    // The read waits for ever: the process ends while it is queued.
    first.rest.gates['GET /channels/${channelId(3)}'] =
        Completer<void>().future;
    first.ch.push('dispatch', accessAdded(31, 3));
    await settle();
    await settle();
    expect(await first.cursor(), 31);
    await first.catchUp.dispose();

    final next = World(database: first.db);
    answerChannel(next, 3);
    await next.connect(headSeq: 31);

    expect(await next.db.structureDao.channelById(third), isNotNull);
    expect(await next.db.pendingReadsDao.all(), isEmpty);
    await next.dispose();
    await first.h.dispose();
    await first.db.close();
  });

  test('a read of the snapshot that failed runs again on the next ready of '
      'the same process', () async {
    final w = World();
    addTearDown(w.dispose);
    w.rest.routes['GET /instance'] = (_) => FakeReply.problem(503, 'down');
    await w.connect(headSeq: 40);
    expect(await w.db.instanceDao.get(), isNull);

    w.rest.routes['GET /instance'] = (_) => FakeReply(200, instanceJson());
    w.ch.serverClose(4000);
    await w.idle();
    await w.h.clock.elapse(const Duration(minutes: 2));
    await w.idle();
    w.ch.push('hello', helloData(nonce: 'nonce-9'));
    await w.idle();
    final ready = readyData(headSeq: 40);
    ready['snapshot'] = snapshotJson(headSeq: 40);
    w.ch.push('ready', ready);
    await w.idle();

    expect(w.h.phase, ConnectionPhase.live);
    final instance = await w.db.instanceDao.get();
    expect(instance, isNotNull);
    expect(instance!.features, {
      'dm.enabled': true,
    }, reason: 'the flags of the snapshot that asked for the read');
    expect(await w.db.pendingReadsDao.all(), isEmpty);
  });

  test(
    'a read whose target is gone (404) leaves no row and is not repeated',
    () async {
      final w = World();
      addTearDown(w.dispose);
      await w.connect(cursor: 30, headSeq: 30);
      // No route: the fake answers 404.
      await w.dispatch([accessAdded(31, 3)]);
      expect(w.rest.count('/channels/${channelId(3)}'), 1);
      expect(await w.db.pendingReadsDao.all(), isEmpty);
    },
  );

  test('a truncated draft.updated reloads the drafts', () async {
    final w = World();
    addTearDown(w.dispose);
    await w.connect(cursor: 30, headSeq: 30);
    w.rest.routes['GET /me/drafts'] = (_) => FakeReply(200, {
      'items': [
        draftJson(1, text: 'the whole draft', version: 2, device: otherDevice),
      ],
    });
    await w.dispatch([truncatedDraft(31, 1)]);
    final draft = await w.db.personalDao
        .watchDraft(
          channelId: ChannelId.parse(channelId(1)),
          threadId: ThreadId.parse(threadId(1)),
        )
        .first;
    expect(draft?.contentMd, 'the whole draft');
    expect(await w.db.pendingReadsDao.all(), isEmpty);
  });

  test('a page that rolls back leaves no follow-up read', () async {
    final w = World();
    addTearDown(w.dispose);
    await w.connect(cursor: 30);
    final bad = threadCreated(32, 2);
    ((bad['payload']! as Map)['thread']! as Map)['id'] = 'not-a-uuid';
    w.ch.push('dispatch', accessAdded(31, 3));
    w.ch.push('dispatch', bad);
    await w.push('cursor', {'seq': 32});
    expect(await w.cursor(), 30);
    expect(await w.db.pendingReadsDao.all(), isEmpty);
    expect(w.rest.count('/channels/${channelId(3)}'), 0);
  });

  // Review: a 2xx whose body the generated client cannot read is final, not replayed.
  test('a 200 whose body cannot be read leaves no row', () async {
    final w = World();
    addTearDown(w.dispose);
    await w.connect(cursor: 30, headSeq: 30);
    w.rest.routes['GET /channels/${channelId(3)}'] = (_) =>
        const FakeReply(200, {'unexpected': true});
    await w.dispatch([accessAdded(31, 3)]);
    expect(w.rest.count('/channels/${channelId(3)}'), 1);
    expect(await w.db.pendingReadsDao.all(), isEmpty);
    expect(
      w.log,
      contains(
        startsWith('catch-up: follow-up read channel.structure dropped'),
      ),
    );
  });
}
