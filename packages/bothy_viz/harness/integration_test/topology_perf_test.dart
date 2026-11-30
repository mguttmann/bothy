// SPDX-License-Identifier: Apache-2.0

/// The performance test of the live topology (docs/spec/25-visualization.md 7.3; brief
/// M6-12, design note 6): the `load_tasks` frame (the default of `stats.live_max_runs` runs,
/// the newest with agent trees at `stats.live_max_tasks`), replayed every `stats.live_interval`
/// of the fixture clock with an advancing `at`, derives its model and builds a frame within
/// `viz.perf.frame_build_p95` at p95. Measured per frame: from emitting the frame (the view
/// derives its model) to the end of the frame that shows it (build, layout and paint), without
/// the idle wait for the next vsync. On a shared hosted CI runner `tool/perf_macos.sh` selects
/// the CI budget `viz.perf.frame_build_p95_ci` instead (docs/DECISIONS.md D-M6-12-10); the p95 is
/// reported either way.
///
/// Runs in profile mode on macOS through `platform-tests.json` (`make apps-platform`) and
/// `make perf`: `flutter drive --profile -d macos --driver=test_driver/integration_test.dart
/// --target=integration_test/topology_perf_test.dart`.
library;

import 'package:bothy_viz/bothy_viz.dart';
import 'package:bothy_viz/testing.dart';
import 'package:bothy_viz_harness/main.dart' show harnessNames;
import 'package:bothy_viz_harness/perf_budget.dart';
import 'package:bothy_viz_harness/perf_replay.dart';
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:l10n/l10n.dart';

/// The budget `tool/perf_macos.sh` selected: `reference` or `ci`.
const String perfBudget = String.fromEnvironment('BOTHY_PERF_BUDGET');

/// Frames of the replay: at least 200 (brief M6-12, design note 6).
const int replayFrames = 200;

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  binding.framePolicy = LiveTestWidgetsFlutterBindingFramePolicy.fullyLive;

  testWidgets('the live topology of the load frame builds within '
      'viz.perf.frame_build_p95', (tester) async {
    final config = AppConfig.defaults();
    final budget = frameBuildBudget(config, perfBudget);
    final fixtures = VizFixtures(
      (name) => rootBundle.loadString('fixtures/$name'),
    );
    final load = await fixtures.liveFrame('load_tasks');
    expect(load.runsTruncated, isFalse);
    expect(load.runs.where((r) => r.tasks != null), isNotEmpty);
    final interval = Duration(milliseconds: load.intervalMs);
    final clock = FakeVizClock(load.at);
    final live = FixtureLiveFrameSource(
      clock: clock,
      staleAfter: config.staleAfter,
      names: harnessNames,
      steps: liveReplay(load, replayFrames),
    );
    final options = VizHostOptions(
      formFactor: VizFormFactor.desktop,
      scope: const VizScope.instance(),
      range: VizRange(
        from: load.at.subtract(const Duration(days: 1)),
        to: load.at,
      ),
      names: harnessNames,
      clock: clock,
    );
    await tester.pumpWidget(
      MaterialApp(
        localizationsDelegates: AppLocalizations.localizationsDelegates,
        supportedLocales: AppLocalizations.supportedLocales,
        theme: buildDsTheme(
          const DsContext(
            theme: DsThemeMode.light,
            density: DsDensityMode.comfortable,
            motion: DsMotionMode.full,
            accent: dsDefaultAccent,
          ),
        ),
        home: Scaffold(
          body: SingleChildScrollView(
            child: LiveTopologyView(
              live: live,
              queries: FixtureStatsQuerySource(fixtures),
              options: options,
              onOpenThread: (_) {},
            ),
          ),
        ),
      ),
    );
    clock.advance(Duration.zero);
    await tester.pump();
    expect(find.byType(RunCardMark), findsWidgets);

    final frames = <Duration>[];
    final emit = Stopwatch();
    for (var i = 0; i < replayFrames; i++) {
      // Emitting the frame: the source delivers it synchronously and the view derives its
      // model before it marks itself dirty.
      emit
        ..reset()
        ..start();
      clock.advance(interval);
      emit.stop();
      // The frame that shows it: from its begin (transient callbacks) to its end (post-frame
      // callbacks, after build, layout and paint).
      final frame = Stopwatch();
      SchedulerBinding.instance
        ..scheduleFrameCallback((_) => frame.start())
        ..addPostFrameCallback((_) => frame.stop());
      await tester.pump();
      frames.add(emit.elapsed + frame.elapsed);
    }

    final measured = p95(frames);
    binding.reportData = {
      'frames': frames.length,
      'frame_build_p95_us': measured.inMicroseconds,
      'budget': budget.key,
      'target_us': budget.limit.inMicroseconds,
    };
    // Printed before the checks, so the log carries the measured value also when they fail.
    debugPrint(
      'perf: viz frame derive and build p95 ${measured.inMicroseconds} us over '
      '${frames.length} frames; '
      '${budget.key} ${budget.limit.inMicroseconds} us',
    );
    expect(frames.length, replayFrames);
    expect(measured, lessThanOrEqualTo(budget.limit), reason: budget.key);
  });
}
