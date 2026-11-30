// SPDX-License-Identifier: Apache-2.0

// The local step of `Outbox.enqueue` (#1278): the optimistic change of a local row and the
// entry that sends it are stored in one transaction, so a step that throws leaves neither.

import 'package:domain/domain.dart';
import 'package:sync_engine/sync_engine.dart';
import 'package:test/test.dart';

import 'support.dart';

void main() {
  late Harness h;
  setUp(() => h = Harness.open());
  tearDown(() => h.close());

  final space = SpaceId.parse('0192f4a0-7b1c-7000-8a00-000000000101');
  const request = OutboxRequest(
    kind: 'putMySidebarSpace',
    payload: {'collapsed': false, 'sort_key': 'a1'},
  );

  Future<void> localRow() => h.db.structureDao.putUserSpaceStateLocally(
    space,
    collapsed: false,
    sortKey: 'a1',
  );

  test('the local step and the entry are stored together', () async {
    final entry = await h.outbox.enqueue(request, local: localRow);
    expect((await h.db.outboxDao.allEntries()).single.id, entry.id);
    expect(
      (await h.db.structureDao.watchUserSpaceStates().first).single.sortKey,
      'a1',
    );
  });

  test(
    'a local step that throws leaves neither the row nor the entry',
    () async {
      await expectLater(
        h.outbox.enqueue(
          request,
          local: () async {
            await localRow();
            throw StateError('local write failed');
          },
        ),
        throwsStateError,
      );
      expect(await h.db.outboxDao.allEntries(), isEmpty);
      expect(await h.db.structureDao.watchUserSpaceStates().first, isEmpty);
    },
  );

  test('an entry that cannot be stored rolls the local step back', () async {
    await h.outbox.enqueue(
      const OutboxRequest(
        kind: 'putMySidebarSpace',
        payload: {},
        id: '0192f4a0-7b1c-7000-8a00-0000000000e1',
      ),
    );
    await expectLater(
      h.outbox.enqueue(
        const OutboxRequest(
          kind: 'putMySidebarSpace',
          payload: {},
          id: '0192f4a0-7b1c-7000-8a00-0000000000e1',
        ),
        local: localRow,
      ),
      throwsA(anything),
    );
    expect(await h.db.structureDao.watchUserSpaceStates().first, isEmpty);
  });
}
