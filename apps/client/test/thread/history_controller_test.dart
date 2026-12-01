// SPDX-License-Identifier: Apache-2.0

// The controller of the history (issue 1154) runs without a widget: it loads a thread the
// device does not hold once, keeps the failure of that read with its reason (issue 1153), loads
// again on "Try again" and when the connection returns, and pages from the window of the thread.

import 'dart:async';

import 'package:client/app/providers/session.dart';
import 'package:client/sidebar/providers.dart';
import 'package:client/telemetry/client_metrics.dart';
import 'package:client/telemetry/measurements.dart';
import 'package:client/telemetry/telemetry_providers.dart';
import 'package:client/thread/history_controller.dart';
import 'package:client/thread/providers.dart';
import 'package:domain/domain.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart'
    show ConnectionPhase, ConnectionState, SyncNotice;

import '../support/structure.dart';
import '../support/thread_host.dart';

void main() {
  late LocalDatabase db;
  late FakeThreadReads reads;
  late StreamController<ConnectionState> connection;
  late StreamController<Thread?> stored;
  late StreamController<ContiguousWindow> window;
  late ProviderContainer container;
  final id = threadId(1).value;

  setUp(() {
    db = openInMemoryForTests(clock: () => t0);
    reads = FakeThreadReads(db);
    connection = StreamController.broadcast();
    stored = StreamController.broadcast();
    window = StreamController.broadcast();
    container = ProviderContainer(
      overrides: [
        threadReadsProvider.overrideWithValue(reads),
        localDatabaseProvider.overrideWithValue(null),
        syncEngineProvider.overrideWithValue(null),
        appMeasurementsProvider.overrideWithValue(
          AppMeasurements(ClientMetrics(), afterFrame: (f) => f()),
        ),
        storedThreadProvider(id).overrideWith((ref) => stored.stream),
        threadWindowProvider(id).overrideWith((ref) => window.stream),
        connectionStateProvider.overrideWith((ref) => connection.stream),
        syncNoticesProvider.overrideWith(
          (ref) => const Stream<SyncNotice>.empty(),
        ),
        windowFocusedProvider.overrideWith((ref) => Stream.value(false)),
      ],
    );
  });

  tearDown(() async {
    container.dispose();
    await connection.close();
    await stored.close();
    await window.close();
    await db.close();
  });

  /// Lets the streams and the deferred steps of the controller run.
  Future<void> settle() async {
    for (var i = 0; i < 5; i++) {
      await Future<void>.delayed(Duration.zero);
    }
  }

  test('a thread the device does not hold is loaded once; its failure stays '
      'until Try again', () async {
    reads.threadError = readProblem(502, 'bad_gateway');
    final sub = container.listen(historyControllerProvider(id), (_, _) {});
    stored.add(null);
    await settle();
    stored.add(null);
    await settle();

    expect(reads.calls.where((c) => c == 'thread'), hasLength(1));
    expect(sub.read().threadFailure, const HistoryLoadFailure('bad_gateway'));

    reads.threadError = null;
    reads.threads[threadId(1)] = thread(1, title: 'Printer jam', lastSeq: 1);
    container.read(historyControllerProvider(id).notifier).retry();
    await settle();
    expect(reads.calls.where((c) => c == 'thread'), hasLength(2));
    expect(sub.read().threadFailure, isNull);
    sub.close();
  });

  test('an offline read loads again when the connection returns', () async {
    reads.threadError = readOffline();
    final sub = container.listen(historyControllerProvider(id), (_, _) {});
    connection.add(const ConnectionState(ConnectionPhase.offline));
    stored.add(null);
    await settle();
    expect(sub.read().threadFailure, const HistoryLoadFailure('network'));

    reads.threadError = null;
    reads.threads[threadId(1)] = thread(1, title: 'Printer jam', lastSeq: 1);
    connection.add(const ConnectionState(ConnectionPhase.live));
    await settle();
    expect(reads.calls.where((c) => c == 'thread'), hasLength(2));
    expect(sub.read().threadFailure, isNull);
    sub.close();
  });

  test('a thread never opened here loads its newest page; a failed page waits '
      'for Try again', () async {
    reads.olderError = readOffline();
    final sub = container.listen(historyControllerProvider(id), (_, _) {});
    stored.add(thread(1, title: 'Printer jam', lastSeq: 3));
    window.add(const ContiguousWindow(messages: []));
    await settle();

    expect(reads.calls.where((c) => c.startsWith('older')), ['older 4']);
    expect(sub.read().olderFailure, const HistoryLoadFailure('network'));

    // The list near its top does not ask again while the page failed.
    await container.read(historyControllerProvider(id).notifier).loadOlder();
    expect(reads.calls.where((c) => c.startsWith('older')), hasLength(1));

    reads.olderError = null;
    container.read(historyControllerProvider(id).notifier).retry();
    await settle();
    expect(reads.calls.where((c) => c.startsWith('older')), hasLength(2));
    expect(sub.read().olderFailure, isNull);
    sub.close();
  });

  test('coming back to the newest message shrinks the window to one page '
      '(issue 1253)', () async {
    final sub = container.listen(historyControllerProvider(id), (_, _) {});
    final limit = container.listen(historyLimitProvider(id), (_, _) {});
    final controller = container.read(historyControllerProvider(id).notifier);
    container.read(historyLimitProvider(id).notifier).atLeast(400);

    controller.newestVisible(visible: false);
    controller.newestVisible(visible: true, selecting: true);
    expect(limit.read(), 400, reason: 'a selection may span the rows above');

    controller.newestVisible(visible: false);
    controller.newestVisible(visible: true);
    expect(limit.read(), historyPageSize);
    limit.close();
    sub.close();
  });

  test('the window limit lives only while the thread shows (issue 1253)', () {
    final limit = container.listen(historyLimitProvider(id), (_, _) {});
    container.read(historyLimitProvider(id).notifier).atLeast(400);
    limit.close();
    // `autoDispose`: the next column of the thread starts with one page.
    return Future<void>.delayed(Duration.zero, () {
      expect(container.read(historyLimitProvider(id)), historyPageSize);
    });
  });

  test(
    'a defect is no expected read failure; a server problem keeps its code',
    () {
      expect(HistoryLoadFailure.of(StateError('defect')), isNull);
      expect(
        HistoryLoadFailure.of(readProblem(500, 'internal_error')),
        const HistoryLoadFailure('internal_error'),
      );
    },
  );
}
