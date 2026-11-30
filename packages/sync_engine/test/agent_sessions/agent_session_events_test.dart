// SPDX-License-Identifier: Apache-2.0

// `agent_session.changed` (09 9; issue 775) reaches `CatchUp.agentSessionChanges` with its
// thread after the commit of its page, so the session column reads the sessions again; a
// duplicate announces nothing, and nothing is stored.

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:test/test.dart';

import '../catch_up/support.dart';

Map<String, Object?> _changed(int seq, String thread) => envelope(
  'agent_session.changed',
  seq: seq,
  payload: {
    'thread_id': thread,
    'agent_session': {
      'id': id(0x901),
      'thread_id': thread,
      'agent_id': id(0x902),
      'is_current': false,
      'started': true,
      'cost': {'amount_micros': 0, 'currency': 'USD', 'is_estimate': false},
      'created_at': '2026-11-20T10:00:00Z',
      'ended_at': '2026-11-20T11:00:00Z',
      'end_reason': 'reset',
      'version': 2,
    },
  },
  resourceKind: 'thread',
  resourceId: thread,
);

void main() {
  late World w;
  late List<ThreadId> threads;
  late StreamSubscription<ThreadId> sub;
  setUp(() async {
    w = World();
    threads = [];
    sub = w.catchUp.agentSessionChanges.listen(threads.add);
    await w.connect(cursor: 30);
    await w.push('catchup.complete', {'head_seq': 30});
  });
  tearDown(() async {
    await sub.cancel();
    await w.dispose();
  });

  test('agent_session.changed announces its thread', () async {
    await w.dispatch([_changed(31, id(0x800))]);
    expect(threads, [ThreadId.parse(id(0x800))]);
  });

  test('a duplicate below the cursor announces nothing', () async {
    await w.dispatch([_changed(12, id(0x800))]);
    expect(threads, isEmpty);
  });
}
