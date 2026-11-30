// SPDX-License-Identifier: Apache-2.0

// The one stream of threads and runs for every channel (finding #1152): the sidebar and the
// post lists read all channels from it, so the reads after a stored message do not grow with the
// number of channels or threads; a result equal to the last one emits nothing, and the list of
// an unchanged channel stays the same object.

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:test/test.dart';

import 'support/fixtures.dart';
import 'support/statement_recorder.dart';

/// Listens to [stream] and hands out its emissions one by one.
final class _Emissions<T> {
  _Emissions(Stream<T> stream) {
    _sub = stream.listen((v) {
      seen.add(v);
      final w = _waiter;
      _waiter = null;
      w?.complete();
    });
  }

  late final StreamSubscription<T> _sub;
  final List<T> seen = [];
  Completer<void>? _waiter;

  /// Waits until there are [n] emissions.
  Future<void> count(int n) async {
    while (seen.length < n) {
      _waiter = Completer<void>();
      await _waiter!.future.timeout(const Duration(seconds: 5));
    }
  }

  Future<void> cancel() => _sub.cancel();
}

RunSummary _run(
  int n, {
  required int channelN,
  RunState? state,
  int version = 1,
}) => RunSummary(
  id: RunId.parse(uuid(0x7000 + n)),
  threadId: threadId(n),
  channelId: channel(channelN).id,
  agentId: robin,
  triggeredBy: alex,
  state: state ?? RunState.running,
  version: ResourceVersion(version),
  billingModeExpected: BillingMode.personal,
  cost: const Money(amountMicros: 0, currency: 'EUR', isEstimate: false),
  stepCount: 1,
  queuedAt: at(n),
);

void main() {
  /// The statements the thread stream runs after one stored message (the activity of one
  /// thread moves forward) in a database with [channels] channels of [perChannel] threads.
  Future<List<Statement>> readsAfterOneMessage({
    required int channels,
    required int perChannel,
  }) async {
    final recorder = StatementRecorder();
    final db = openRecorded(recorder);
    addTearDown(db.close);
    var n = 0;
    for (var c = 1; c <= channels; c++) {
      await db.structureDao.upsertChannelIfNewer(channel(c));
      for (var i = 0; i < perChannel; i++) {
        await db.threadsDao.upsertIfNewer(thread(++n, channelN: c));
      }
    }
    final emissions = _Emissions(db.threadsDao.watchByChannel());
    addTearDown(emissions.cancel);
    await emissions.count(1);
    expect(emissions.seen.single, hasLength(channels));
    final statements = await statementsOf(recorder, () async {
      expect(await db.threadsDao.advanceActivity(threadId(1), at(60)), isTrue);
      await emissions.count(2);
    });
    return statements;
  }

  test(
    'the reads after a stored message do not grow with channels and threads',
    () async {
      final small = await readsAfterOneMessage(channels: 1, perChannel: 1);
      final large = await readsAfterOneMessage(channels: 40, perChannel: 25);
      List<String> selects(List<Statement> s) => [
        for (final st in s)
          if (st.sql.trimLeft().toUpperCase().startsWith('SELECT')) st.sql,
      ];
      expect(selects(large), selects(small));
      // The advance reads its thread once; the stream runs its trigger, then reads the threads
      // and the tags once.
      expect(selects(large), hasLength(4));
    },
  );

  group('watchByChannel', () {
    late LocalDatabase db;
    setUp(() => db = openInMemoryForTests());
    tearDown(() => db.close());

    test(
      'groups the threads by channel, latest activity first, with their tags',
      () async {
        final tag = ForumTagId.parse(uuid(0x901));
        await db.threadsDao.upsertIfNewer(thread(1).copyWith(tagIds: [tag]));
        await db.threadsDao.upsertIfNewer(
          thread(2).copyWith(lastActivityAt: at(5)),
        );
        await db.threadsDao.upsertIfNewer(thread(3, channelN: 2));
        final byChannel = await db.threadsDao.watchByChannel().first;
        expect(byChannel.keys, unorderedEquals([channel(1).id, channel(2).id]));
        expect(
          [for (final t in byChannel[channel(1).id]!) t.id],
          [threadId(2), threadId(1)],
        );
        expect(byChannel[channel(1).id]![1].tagIds, [tag]);
        expect(
          [for (final t in byChannel[channel(2).id]!) t.id],
          [threadId(3)],
        );
      },
    );

    test('a change of one channel keeps the list of the other', () async {
      await db.threadsDao.upsertIfNewer(thread(1));
      await db.threadsDao.upsertIfNewer(thread(2, channelN: 2));
      final emissions = _Emissions(db.threadsDao.watchByChannel());
      addTearDown(emissions.cancel);
      await emissions.count(1);
      await db.threadsDao.advanceActivity(threadId(2), at(30));
      await emissions.count(2);
      final [before, after] = emissions.seen;
      expect(after[channel(2).id]!.single.lastActivityAt, at(30));
      expect(identical(after[channel(1).id], before[channel(1).id]), isTrue);
    });

    test('a write that leaves every value as it was emits nothing', () async {
      await db.threadsDao.upsertIfNewer(thread(1));
      final emissions = _Emissions(db.threadsDao.watchByChannel());
      addTearDown(emissions.cancel);
      await emissions.count(1);
      // `touch` writes without waking watchers; an update to the same values wakes them.
      await db.customUpdate(
        'UPDATE threads SET title = title',
        updates: {db.threads},
      );
      await pumpEventQueue(times: 50);
      expect(emissions.seen, hasLength(1));
    });
  });

  group('RunsDao.watchByChannel', () {
    late LocalDatabase db;
    setUp(() => db = openInMemoryForTests());
    tearDown(() => db.close());

    test('groups the runs by channel in queue order; an unchanged channel keeps its list', () async {
      await db.runsDao.upsertIfNewer(_run(2, channelN: 1));
      await db.runsDao.upsertIfNewer(_run(1, channelN: 1));
      await db.runsDao.upsertIfNewer(_run(3, channelN: 2));
      final emissions = _Emissions(db.runsDao.watchByChannel());
      addTearDown(emissions.cancel);
      await emissions.count(1);
      final first = emissions.seen.single;
      expect(
        [for (final r in first[channel(1).id]!) r.id.value],
        [uuid(0x7001), uuid(0x7002)],
      );
      await db.runsDao.upsertIfNewer(
        _run(3, channelN: 2, state: RunState.failed, version: 2),
      );
      await emissions.count(2);
      final second = emissions.seen[1];
      expect(second[channel(2).id]!.single.state, RunState.failed);
      expect(identical(second[channel(1).id], first[channel(1).id]), isTrue);
    });
  });

  group('watchTitleMatches', () {
    late LocalDatabase db;
    setUp(() => db = openInMemoryForTests());
    tearDown(() => db.close());

    Future<void> put(
      int n,
      String title, {
      int minutes = 1,
      ThreadKind? kind,
    }) async {
      final t = thread(
        n,
        title: title,
      ).copyWith(lastActivityAt: at(minutes), kind: kind);
      await db.threadsDao.upsertIfNewer(t);
      await db.searchDao.indexThreadTitle(t);
    }

    test('finds word prefixes, the titles that start with the query first, at most the limit', () async {
      await put(1, 'Rechnungslauf Oktober', minutes: 1);
      await put(2, 'Der Rechnungslauf im Oktober', minutes: 9);
      await put(3, 'Oktober Rechnungen', minutes: 5);
      await put(4, 'Release notes', minutes: 7);
      await put(5, 'rechnungs okt', minutes: 2, kind: ThreadKind.main);
      final hits = await db.threadsDao
          .watchTitleMatches('rechnungs okt', limit: 10)
          .first;
      // Thread 3 lacks a word starting with "rechnungs"; the main history is no target; neither
      // title starts with the query, so the latest activity comes first.
      expect([for (final t in hits) t.id], [threadId(2), threadId(1)]);
      final limited = await db.threadsDao
          .watchTitleMatches('okt', limit: 2)
          .first;
      // Thread 3 starts with the query; then the latest activity.
      expect([for (final t in limited) t.id], [threadId(3), threadId(2)]);
      expect(
        await db.threadsDao.watchTitleMatches('  ', limit: 5).first,
        isEmpty,
      );
    });

    test('follows a new title', () async {
      await put(1, 'Release notes');
      final emissions = _Emissions(
        db.threadsDao.watchTitleMatches('gate', limit: 5),
      );
      addTearDown(emissions.cancel);
      await emissions.count(1);
      expect(emissions.seen.single, isEmpty);
      await put(2, 'Gateway timeouts');
      // The thread and its index row are two writes; the match shows after the second.
      while (emissions.seen.last.isEmpty) {
        await emissions.count(emissions.seen.length + 1);
      }
      expect([for (final t in emissions.seen.last) t.id], [threadId(2)]);
    });
  });
}
