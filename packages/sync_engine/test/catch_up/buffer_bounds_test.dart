// SPDX-License-Identifier: Apache-2.0

// The bounds of the frames the catch-up holds in memory (#1634, finding sync-engine-store-12):
// the events of one catch-up page (`client.sync.max_page_events`) and the frames that wait for
// a resync snapshot (`client.sync.max_held_frames`). Above a bound the listener applies nothing
// it held, closes the connection and the next session starts again from the stored cursor
// after the reconnect backoff.

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:sync_engine/sync_engine.dart';
import 'package:test/test.dart';

import 'support.dart';

/// The upper end of every jitter, so a wait equals the bound of its attempt.
final class _Longest implements RandomSource {
  const _Longest();

  @override
  double nextDouble() => 1;
}

void main() {
  ThreadId t(int n) => ThreadId.parse(threadId(n));

  /// Lets the wait of the reconnect pass and answers `hello` and `ready` of the next
  /// connection.
  Future<void> reconnect(World w, {int headSeq = 40}) async {
    final before = w.h.transport.channels.length;
    await w.h.clock.elapse(w.h.clock.waits.last);
    expect(w.h.transport.channels, hasLength(before + 1));
    w.ch.push('hello', helloData(nonce: 'nonce-$before'));
    await w.idle();
    final ready = readyData(headSeq: headSeq);
    ready['snapshot'] = snapshotJson(headSeq: headSeq);
    w.ch.push('ready', ready);
    await w.idle();
  }

  test(
    'a catch-up page above client.sync.max_page_events closes the '
    'connection and the next session starts from the stored cursor',
    () async {
      final w = World(
        overrides: {'client.sync.max_page_events': '3'},
        random: const _Longest(),
      );
      addTearDown(w.dispose);
      await w.connect(cursor: 30);
      final first = w.ch;

      await w.dispatch([
        threadCreated(31, 1),
        threadCreated(32, 2),
        threadCreated(33, 3),
        threadCreated(34, 4),
      ]);

      expect(first.clientCloseCode, 1000);
      expect(w.h.phase, ConnectionPhase.backoff);
      expect(await w.cursor(), 30);
      expect(
        await w.db.threadsDao.byId(t(1)),
        isNull,
        reason: 'nothing applied',
      );
      expect(w.log, contains(startsWith('catch-up: page above 3 frames')));

      await reconnect(w);
      final start = w.ch.lastData('resume') ?? w.ch.lastData('identify');
      expect(start!['cursor'], 30);
      await w.dispatch([
        threadCreated(31, 1),
        threadCreated(32, 2),
        threadCreated(33, 3),
      ]);
      await w.push('cursor', {'seq': 33});
      expect(await w.cursor(), 33);
      expect(await w.db.threadsDao.byId(t(3)), isNotNull);
    },
  );

  test('frames above client.sync.max_held_frames while the resync snapshot '
      'fails close the connection', () async {
    final w = World(
      overrides: {'client.sync.max_held_frames': '2'},
      random: const _Longest(),
    );
    addTearDown(w.dispose);
    await w.connect(cursor: 30);
    await w.push('catchup.complete', {'head_seq': 30});
    final first = w.ch;
    w.rest.routes['GET /sync/snapshot'] = (_) =>
        FakeReply.problem(503, 'unavailable');

    await w.push('resync_required', {
      'reason': 'retention',
      'head_seq': 90,
      'sync_epoch': 'epoch-1',
    });
    expect(w.h.phase, ConnectionPhase.resyncing);
    await w.dispatch([threadCreated(91, 1), threadCreated(92, 2)]);
    expect(first.clientCloseCode, isNull, reason: 'two frames fit');

    await w.dispatch([threadCreated(93, 3)]);
    expect(first.clientCloseCode, 1000);
    expect(w.h.phase, ConnectionPhase.backoff);
    expect(await w.cursor(), 30);
    expect(w.log, contains(startsWith('catch-up: held frames above 2 frames')));

    // The snapshot answers again; the next session starts from the stored cursor.
    w.rest.routes['GET /sync/snapshot'] = (_) =>
        FakeReply(200, snapshotJson(headSeq: 90));
    await reconnect(w, headSeq: 30);
    final start = w.ch.lastData('resume') ?? w.ch.lastData('identify');
    expect(start!['cursor'], 30);
    expect(w.h.phase, ConnectionPhase.live);
  });
}
