// SPDX-License-Identifier: Apache-2.0

import 'package:bothy_viz/bothy_viz.dart';
import 'package:bothy_viz/testing.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/views.dart';

/// The views that read their data once (25 7.4): each shows when it read it and reads again on
/// "Refresh".
const List<(VizViewKind, String)> _onceViews = [
  (VizViewKind.executive, 'slo'),
  (VizViewKind.timeline, 'timeline'),
  (VizViewKind.backend, 'backends'),
  (VizViewKind.runHistory, 'runHistory'),
];

void main() {
  for (final (kind, operation) in _onceViews) {
    testWidgets(
      '${kind.name} shows when it read its data and reads again on Refresh',
      (tester) async {
        final world = ViewWorld();
        await tester.runAsync(world.load);
        await pumpWorld(tester, world, world.view(kind));
        final texts = VizTexts.of(
          tester.element(find.byKey(const ValueKey('viz-loaded-at'))),
        );
        String asOf() => texts.l10n.vizFrameTime(
          texts.dayTime(world.clock.now(), world.clock.now(), 'UTC'),
        );
        expect(
          tester.widget<Text>(find.byKey(const ValueKey('viz-loaded-at'))).data,
          asOf(),
        );
        final before = world.queries.calls.where((c) => c == operation).length;
        world.clock.advance(const Duration(minutes: 5));
        await tester.tap(find.byKey(const ValueKey('viz-refresh')));
        await settleWorld(tester, world);
        expect(
          world.queries.calls.where((c) => c == operation).length,
          before + 1,
        );
        expect(
          tester.widget<Text>(find.byKey(const ValueKey('viz-loaded-at'))).data,
          asOf(),
        );
      },
    );
  }

  testWidgets('Refresh asks for the range of the host moved up to now', (
    tester,
  ) async {
    final world = ViewWorld();
    await pumpWorld(tester, world, world.view(VizViewKind.executive));
    world.queries.rangeQueries.clear();
    // The fixture range ends at midnight; ten and a half minutes later it moves by ten, and
    // the executive page asks for the whole hours that hold the moved range.
    world.clock.advance(
      fixtureRange.to.difference(world.clock.now()) +
          const Duration(minutes: 10, seconds: 30),
    );
    await tester.tap(find.byKey(const ValueKey('viz-refresh')));
    await settleWorld(tester, world);
    final usage = world.queries.rangeQueries.firstWhere(
      (q) => q.operation == 'usage',
    );
    expect(usage.from, fixtureRange.from.add(const Duration(hours: 1)));
    expect(usage.to, fixtureRange.to.add(const Duration(hours: 1)));
  });

  testWidgets(
    'a traffic light that changed between two reads of the executive page is announced',
    (tester) async {
      // The SLO report of the second read has the API availability missed.
      var red = false;
      final reader = VizFixtures((name) async {
        final text = fixtureFiles[name]!;
        if (!red || name != 'StatsSloReport.normal.json') return text;
        return text.replaceFirst('"state": "green"', '"state": "red"');
      });
      final world = ViewWorld();
      final queries = FixtureStatsQuerySource(
        reader,
        available: fixtureFiles.keys.toSet(),
      );
      await pumpWorld(
        tester,
        world,
        ExecutiveView(
          live: null,
          queries: queries,
          options: world.options,
          onOpenThread: (_) {},
        ),
      );
      tester.takeAnnouncements();
      await tester.tap(find.byKey(const ValueKey('viz-refresh')));
      await settleWorld(tester, world);
      expect(tester.takeAnnouncements(), isEmpty);
      red = true;
      await tester.tap(find.byKey(const ValueKey('viz-refresh')));
      await settleWorld(tester, world);
      final said = tester.takeAnnouncements();
      expect(said, hasLength(1));
      expect(said.single.message, 'API availability is now target missed');
    },
  );

  testWidgets('TV mode reads a single view again at every rotation interval', (
    tester,
  ) async {
    final world = ViewWorld();
    final rotation = AppConfig.defaults().tvRotationInterval;
    tester.view.physicalSize = const Size(1600, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await pumpWorld(
      tester,
      world,
      SizedBox(
        height: 1100,
        child: TvMode(
          views: const [VizViewKind.executive],
          options: world.options,
          live: world.live,
          queries: world.queries,
          onExit: () {},
        ),
      ),
    );
    int reads() => world.queries.calls.where((c) => c == 'slo').length;
    expect(reads(), 1);
    // No refresh button in TV mode: TV mode reads again itself.
    expect(find.byKey(const ValueKey('viz-refresh')), findsNothing);
    for (var i = 2; i <= 3; i++) {
      world.clock.advance(rotation);
      await settleWorld(tester, world);
      expect(reads(), i);
    }
  });

  testWidgets(
    'Refresh of the backend report starts a failed live stream again',
    (tester) async {
      final world = ViewWorld();
      await tester.runAsync(world.load);
      await pumpWorld(tester, world, world.view(VizViewKind.backend));
      final live = world.live!;
      live.simulateError('rate_limited');
      await tester.pump();
      expect(live.isRunning, isFalse);
      await tester.tap(find.byKey(const ValueKey('viz-refresh')));
      await settleWorld(tester, world);
      expect(live.isRunning, isTrue, reason: 'Refresh recovers the stream');
    },
  );

  testWidgets(
    'the timeline table leaves out the minutes while the playback runs',
    (tester) async {
      final world = ViewWorld();
      await tester.runAsync(world.load);
      await pumpWorld(tester, world, world.view(VizViewKind.timeline));
      await tester.tap(find.byKey(const ValueKey('viz-as-table')));
      await tester.pumpAndSettle();
      final texts = VizTexts.of(tester.element(find.byType(VizTables)));
      final perMinute = texts.l10n.vizChartPerMinute(texts.l10n.vizChartRates);
      bool minutesShown() => tester
          .widgetList<VizTable>(find.byType(VizTable))
          .any((t) => t.data.caption == perMinute);
      expect(minutesShown(), isTrue);
      await tester.tap(find.byKey(const ValueKey('viz-timeline-play')));
      await tester.pump();
      expect(minutesShown(), isFalse);
      await tester.tap(find.byKey(const ValueKey('viz-timeline-play')));
      await tester.pump();
      expect(minutesShown(), isTrue);
    },
  );
}
