// SPDX-License-Identifier: Apache-2.0

// A thread this device never stored is loaded through REST when its history opens (15 11: a
// target is loaded locally or through REST). A device that signs in after a channel was created
// never receives the `thread.created` of its main thread, so without the load the text channel
// stayed empty (found by the desktop E2E suite of M4-34 against the real server). A failed read
// names its reason with "Try again" and loads again when the connection returns (issue 1153).

import 'dart:async';

import 'package:client/app/providers/session.dart';
import 'package:flutter/material.dart' hide ConnectionState;
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';
import 'package:sync_engine/sync_engine.dart'
    show ConnectionPhase, ConnectionState;

import '../support/column_host.dart';
import '../support/structure.dart';
import '../support/thread_fixtures.dart';
import '../support/thread_host.dart';
import '../support/widgets.dart';

void main() {
  testWidgets('a thread missing locally is loaded once and then shown', (
    tester,
  ) async {
    final host = await ColumnHost.open(tester);
    final th = thread(1, title: 'Printer jam', lastSeq: 2);
    await host.run(
      tester,
      () => seedThread(
        host.db,
        th: th,
        messages: [msg(1), msg(2)],
        storeThread: false,
      ),
    );
    final reads = FakeThreadReads(host.db)..threads[th.id] = th;
    await pumpThread(tester, host, reads);
    await host.settle(tester);

    expect(reads.calls.where((c) => c == 'thread'), hasLength(1));
    expect(find.byKey(ValueKey('history.${th.id.value}')), findsOneWidget);
    expect(
      find.byKey(ValueKey('message.${messageId(2).value}')),
      findsOneWidget,
    );
    await host.dispose(tester);
  });

  testWidgets(
    'a refused load shows its reason, asks once and loads again on Try again',
    (tester) async {
      final host = await ColumnHost.open(tester);
      await host.run(
        tester,
        () => seedThread(host.db, messages: [msg(1)], storeThread: false),
      );
      final reads = FakeThreadReads(host.db)
        ..threadError = readProblem(502, 'bad_gateway');
      await pumpThread(tester, host, reads);
      await host.settle(tester);

      // Issue 1153: the column names the failure instead of staying empty, and no automatic
      // trigger asks again.
      expect(reads.calls.where((c) => c == 'thread'), hasLength(1));
      expect(find.byKey(const ValueKey('history.loadFailed')), findsOneWidget);
      expect(
        find.text(en.threadLoadFailed(problemText(en, 'bad_gateway'))),
        findsOneWidget,
      );
      expect(
        find.byKey(ValueKey('history.${threadId(1).value}')),
        findsNothing,
      );

      reads
        ..threadError = null
        ..threads[threadId(1)] = thread(1, title: 'Printer jam', lastSeq: 1);
      await tester.tap(find.byKey(const ValueKey('history.loadFailed.retry')));
      await host.settle(tester);
      expect(reads.calls.where((c) => c == 'thread'), hasLength(2));
      expect(find.byKey(const ValueKey('history.loadFailed')), findsNothing);
      expect(
        find.byKey(ValueKey('message.${messageId(1).value}')),
        findsOneWidget,
      );
      await host.dispose(tester);
    },
  );

  testWidgets('an offline load loads again when the connection returns', (
    tester,
  ) async {
    final host = await ColumnHost.open(tester);
    await host.run(
      tester,
      () => seedThread(host.db, messages: [msg(1)], storeThread: false),
    );
    final connection = StreamController<ConnectionState>.broadcast();
    final reads = FakeThreadReads(host.db)..threadError = readOffline();
    await pumpThread(
      tester,
      host,
      reads,
      overrides: [
        connectionStateProvider.overrideWith((ref) => connection.stream),
      ],
    );
    connection.add(const ConnectionState(ConnectionPhase.offline));
    await host.settle(tester);
    expect(
      find.text(en.threadLoadFailed(en.threadLoadNoConnection)),
      findsOneWidget,
    );

    reads
      ..threadError = null
      ..threads[threadId(1)] = thread(1, title: 'Printer jam', lastSeq: 1);
    connection.add(const ConnectionState(ConnectionPhase.live));
    await host.settle(tester);
    expect(reads.calls.where((c) => c == 'thread'), hasLength(2));
    expect(
      find.byKey(ValueKey('message.${messageId(1).value}')),
      findsOneWidget,
    );
    await host.dispose(tester);
    await connection.close();
  });

  testWidgets('a defect while loading is reported, not swallowed', (
    tester,
  ) async {
    final host = await ColumnHost.open(tester);
    await host.run(
      tester,
      () => seedThread(host.db, messages: [msg(1)], storeThread: false),
    );
    final reads = FakeThreadReads(host.db)..threadError = StateError('defect');
    await pumpThread(tester, host, reads);
    await host.settle(tester);

    expect(tester.takeException(), isA<StateError>());
    expect(
      find.text(en.threadLoadFailed(problemText(en, 'internal_error'))),
      findsOneWidget,
    );
    await host.dispose(tester);
  });

  testWidgets(
    'a failed older page shows its reason instead of loading without end',
    (tester) async {
      final host = await ColumnHost.open(tester);
      final all = [for (var s = 1; s <= 3; s++) msg(s)];
      // A thread never opened here: its newest page loads when the column opens.
      await host.run(
        tester,
        () => seedThread(
          host.db,
          th: thread(1, title: 'Printer jam', lastSeq: 3),
          loaded: false,
        ),
      );
      final reads = FakeThreadReads(host.db, archive: all)
        ..olderError = readOffline();
      await pumpThread(tester, host, reads);
      await host.settle(tester);
      await host.settle(tester);

      expect(reads.calls.where((c) => c.startsWith('older')), hasLength(1));
      expect(
        find.byKey(const ValueKey('history.gapBefore.failed')),
        findsOneWidget,
      );
      expect(
        find.text(en.threadOlderFailed(en.threadLoadNoConnection)),
        findsOneWidget,
      );
      expect(find.text(en.threadEmpty), findsNothing);

      reads.olderError = null;
      await tester.tap(find.byKey(const ValueKey('history.loadFailed.retry')));
      await host.settle(tester);
      expect(
        find.byKey(const ValueKey('history.gapBefore.failed')),
        findsNothing,
      );
      expect(
        find.byKey(ValueKey('message.${messageId(3).value}')),
        findsOneWidget,
      );
      await host.dispose(tester);
    },
  );
}
