// SPDX-License-Identifier: Apache-2.0

// The threads and runs of every channel come from one database stream each (finding #1152): a
// stored message in one channel wakes the readers of that channel only.

import 'package:client/app/providers/session.dart';
import 'package:client/forum/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';

import '../support/structure.dart';
import '../support/until.dart';

void main() {
  test(
    'a new message in one channel wakes only the readers of that channel',
    () async {
      final db = openInMemoryForTests(clock: () => t0);
      addTearDown(db.close);
      for (var n = 1; n <= 3; n++) {
        await db.structureDao.upsertChannelIfNewer(channel(n));
        await db.threadsDao.upsertIfNewer(thread(n, channelN: n));
      }
      final c = ProviderContainer(
        overrides: [localDatabaseProvider.overrideWithValue(db)],
      );
      addTearDown(c.dispose);
      final woken = <int, int>{1: 0, 2: 0, 3: 0};
      final subs = {
        for (final n in [1, 2, 3])
          n: c.listen(
            forumThreadsProvider(channelId(n).value),
            (_, _) => woken[n] = woken[n]! + 1,
          ),
      };
      final until = DateTime.now().add(testPatience);
      while (subs.values.any((s) => s.read().isEmpty) &&
          DateTime.now().isBefore(until)) {
        await Future<void>.delayed(const Duration(milliseconds: 5));
      }
      woken.updateAll((_, _) => 0);

      await db.threadsDao.advanceActivity(
        threadId(2),
        t0.add(const Duration(minutes: 30)),
      );
      while (woken[2] == 0 && DateTime.now().isBefore(until)) {
        await Future<void>.delayed(const Duration(milliseconds: 5));
      }
      await Future<void>.delayed(const Duration(milliseconds: 50));
      expect(woken, {1: 0, 2: 1, 3: 0});
      expect(
        subs[2]!.read().single.lastActivityAt,
        t0.add(const Duration(minutes: 30)),
      );
    },
  );
}
