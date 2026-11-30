// SPDX-License-Identifier: Apache-2.0

// The read state and draft writes have one executor each, the one of `sync_engine` that the
// engine registers with its store (#1632): the app's registrations leave them in place, and
// `markThreadUnread` shares the read state lane, so it goes after an own `putReadState` queued
// before it and takes that write's version (04 14).

import 'package:api_client/api_client.dart' show ApiClient;
import 'package:client/sync/message_ops_app.dart';
import 'package:client/sync/thread_ops.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

void main() {
  final api = ApiClient(
    dio: Dio(BaseOptions(baseUrl: 'https://chat.example.com')),
  );
  final thread = ThreadId.parse('0192f4a0-7b1c-78f9-8074-000000000301');

  OutboxEntry entry(String kind) => OutboxEntry(
    id: '0192f4a0-7b1c-78f9-8074-000000000e01',
    kind: kind,
    payload: '{}',
    state: OutboxState.pending,
    attempts: 0,
    createdAt: DateTime.utc(2026, 11, 30),
    stateChangedAt: DateTime.utc(2026, 11, 30),
    threadId: thread,
  );

  test('the app registrations keep the executors of the personal writes', () {
    final executors = OutboxExecutors();
    PersonalOps.register(
      executors,
      api,
      store: PersonalWriteStore(
        readState: (_) async {},
        draftResult: (_) async {},
      ),
    );
    const kinds = [
      PersonalOps.putReadState,
      PersonalOps.putThreadDraft,
      PersonalOps.deleteThreadDraft,
    ];
    final before = {for (final k in kinds) k: executors.lookup(k)};

    // What bootstrap.dart registers for the thread view and the forum.
    ThreadOps.register(executors, api, (_) async {});
    AppMessageOps.register(
      executors,
      api,
      AppOpsStore(
        storeThread: (_) async {},
        storeReadState: (_, {required reset}) async {},
        applyPin: (_, {required pinned}) async {},
      ),
    );

    for (final k in kinds) {
      expect(identical(executors.lookup(k), before[k]), isTrue, reason: k);
    }
    expect(
      executors.laneOf(entry(AppMessageOps.markThreadUnread)),
      executors.laneOf(entry(PersonalOps.putReadState)),
    );
    expect(
      executors.laneOf(entry(AppMessageOps.markThreadUnread)),
      isNot(executors.laneOf(entry(MessageOps.createMessage))),
    );
  });
}
