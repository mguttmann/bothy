// SPDX-License-Identifier: Apache-2.0

import 'dart:io';

import 'package:api_client/api_client.dart' as api;
import 'package:built_value/serializer.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fixtures.dart';

/// The serializer of the schema that a fixture names before its first dot (fixtures/README.md).
final Map<String, Serializer<Object>> serializers = {
  'StatsLiveFrame': api.StatsLiveFrame.serializer,
  'StatsTimeline': api.StatsTimeline.serializer,
  'StatsSloReport': api.StatsSloReport.serializer,
  'StatsBackendReport': api.StatsBackendReport.serializer,
  'StatsSeries': api.StatsSeries.serializer,
  'CostSeries': api.CostSeries.serializer,
  'Run': api.Run.serializer,
  'RunHistoryPage': api.RunHistoryPage.serializer,
};

void main() {
  test('there are fixtures', () => expect(fixtureNames(), isNotEmpty));

  for (final name in fixtureNames()) {
    test('$name decodes with the generated serializers', () async {
      final schema = name.split('.').first;
      final serializer = serializers[schema];
      expect(serializer, isNotNull, reason: 'no serializer for $schema');
      final value = await fixtures.decode(name, serializer!);
      expect(value, isNotNull);
    });
  }

  test('a fixture that breaks its schema fails to decode', () async {
    expect(
      () => fixtures.decode(
        'StatsSloReport.normal.json',
        api.StatsLiveFrame.serializer,
      ),
      throwsA(anything),
    );
  });

  test('the load_tasks frame is the load frame with agent trees at the server limits', () async {
    // The defaults of the server limits, read from the configuration table of 25 15.
    final spec = File('../../docs/spec/25-visualization.md').readAsStringSync();
    int limit(String key) => int.parse(
      RegExp(
        '^\\| `$key` \\| Server \\| `(\\d+)`',
        multiLine: true,
      ).firstMatch(spec)!.group(1)!,
    );
    final maxTasks = limit('stats.live_max_tasks');
    final maxDepth = limit('stats.live_task_max_depth');
    final load = await fixtures.liveFrame('load');
    final tasks = await fixtures.liveFrame('load_tasks');
    expect(tasks.at, load.at);
    expect(tasks.runs.map((r) => r.runId), load.runs.map((r) => r.runId));
    final trees = tasks.runs.where((r) => r.tasks != null).toList();
    expect(trees, isNotEmpty);
    // The size rule drops the trees of the oldest runs (the list is newest first) first.
    final runs = tasks.runs.toList();
    final lastTree = runs.lastIndexWhere((r) => r.tasks != null);
    final firstDropped = runs.indexWhere((r) => r.tasksTruncated ?? false);
    expect(firstDropped, greaterThan(lastTree));
    for (final run in trees) {
      final nodes = run.tasks!;
      expect(nodes, hasLength(maxTasks), reason: run.runId);
      final depth = <String, int>{};
      for (final node in nodes) {
        final level = node.parentId == null ? 1 : depth[node.parentId]! + 1;
        expect(level, lessThanOrEqualTo(maxDepth), reason: node.id);
        depth[node.id] = level;
        expect(
          node.startedAt.isBefore(run.startedAt!),
          isFalse,
          reason: node.id,
        );
        expect(node.startedAt.isAfter(tasks.at), isFalse, reason: node.id);
      }
      expect(depth.values, contains(maxDepth));
      expect(
        nodes.map((n) => n.state).toSet(),
        containsAll([
          api.StatsLiveTaskStateEnum.running,
          api.StatsLiveTaskStateEnum.completed,
        ]),
      );
    }
  });
}
