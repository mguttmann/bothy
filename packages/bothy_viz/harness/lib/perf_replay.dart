// SPDX-License-Identifier: Apache-2.0

/// The replay and the statistic of the performance test of the live topology
/// (`integration_test/topology_perf_test.dart`; docs/spec/25-visualization.md 7.3), kept
/// apart so that unit tests hold them without a device.
library;

import 'package:api_client/api_client.dart' as api;
import 'package:bothy_viz/testing.dart';

/// The 95th percentile of [durations] (nearest rank); throws a [StateError] when empty.
Duration p95(List<Duration> durations) {
  if (durations.isEmpty) throw StateError('no durations');
  final sorted = [...durations]..sort();
  final rank = (sorted.length * 95 / 100).ceil();
  return sorted[rank - 1];
}

/// The replay of [base]: the first step at once, then [count] steps one `interval_ms` apart.
///
/// Step `i` is [base] at `base.at + i * interval`, as a server stamps each frame, so every card
/// with a running node or a running time changes on every frame; on odd steps every third run is
/// also in the next state, so some cards change more and the others keep their state.
List<ReplayStep> liveReplay(api.StatsLiveFrame base, int count) {
  final interval = Duration(milliseconds: base.intervalMs);
  api.StatsLiveFrame frameAt(int i) => base.rebuild((b) {
    b.at = base.at.add(interval * i);
    if (i.isOdd) {
      b.runs.replace([
        for (final (n, run) in base.runs.indexed)
          n % 3 == 0
              ? run.rebuild(
                  (r) => r.state = r.state == api.StatsLiveRunStateEnum.running
                      ? api.StatsLiveRunStateEnum.waitingInput
                      : api.StatsLiveRunStateEnum.running,
                )
              : run,
      ]);
    }
  });
  return [
    (after: Duration.zero, frame: base),
    for (var i = 1; i <= count; i++) (after: interval, frame: frameAt(i)),
  ];
}
