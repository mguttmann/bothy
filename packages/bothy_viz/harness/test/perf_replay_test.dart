// SPDX-License-Identifier: Apache-2.0

import 'dart:io';

import 'package:bothy_viz/testing.dart';
import 'package:bothy_viz_harness/perf_replay.dart';
import 'package:flutter_test/flutter_test.dart';

final VizFixtures _fixtures = VizFixtures(
  (name) => File('../fixtures/$name').readAsString(),
);

void main() {
  test('p95 is the nearest rank', () {
    final values = [for (var i = 1; i <= 100; i++) Duration(milliseconds: i)];
    expect(p95(values.reversed.toList()), const Duration(milliseconds: 95));
    expect(
      p95([const Duration(milliseconds: 3)]),
      const Duration(milliseconds: 3),
    );
    expect(() => p95([]), throwsStateError);
  });

  test('the measured frame carries agent trees at the server limit', () async {
    final frame = await _fixtures.liveFrame('load_tasks');
    expect(frame.runsTruncated, isFalse);
    expect(frame.runs.where((r) => r.tasks != null), isNotEmpty);
  });

  test('the replay advances at by the interval and changes every third run on odd steps', () async {
    final base = await _fixtures.liveFrame('load_tasks');
    final interval = Duration(milliseconds: base.intervalMs);
    final steps = liveReplay(base, 4);
    expect(steps, hasLength(5));
    expect(steps.first.after, Duration.zero);
    expect(identical(steps.first.frame, base), isTrue);
    for (var i = 1; i < steps.length; i++) {
      final frame = steps[i].frame;
      expect(steps[i].after, interval);
      expect(frame.at, base.at.add(interval * i));
      expect(frame.runs.length, base.runs.length);
      for (final (n, run) in frame.runs.indexed) {
        final before = base.runs[n];
        expect(run.tasks, before.tasks);
        final toggled = i.isOdd && n % 3 == 0;
        expect(run.state != before.state, toggled, reason: 'step $i run $n');
      }
    }
  });
}
