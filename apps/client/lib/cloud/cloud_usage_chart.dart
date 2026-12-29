// SPDX-License-Identifier: Apache-2.0

/// The usage of an account in the last 7 days (docs/spec/28-cloud-agents.md 18.4): the highest
/// used percent per hour of both windows on one scale from 0 to 100 percent.
library;

import 'dart:math' as math;

import 'package:api_client/api_client.dart' show CloudUsageHour;
import 'package:bothy_viz/bothy_viz.dart' show vizSeriesColor;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import 'cloud_widgets.dart';

/// The points of one line: the hour and its percent, only hours with a reading.
typedef CloudUsagePoints = List<({DateTime at, int percent})>;

/// The chart of [hours] between [from] and [to]. An hour without a reading leaves a gap in the
/// line; it is never drawn as 0.
class CloudUsageChart extends StatelessWidget {
  /// Creates the chart.
  const CloudUsageChart({
    super.key,
    required this.hours,
    required this.from,
    required this.to,
    required this.times,
  });

  /// The hours with a reading.
  final List<CloudUsageHour> hours;

  /// The start of the time axis.
  final DateTime from;

  /// The end of the time axis.
  final DateTime to;

  /// The times of the page.
  final CloudTimes times;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final format = dsFormat(context);
    final sorted = [...hours]..sort((a, b) => a.hour.compareTo(b.hour));
    final lines = [
      (
        name: l.cloudWindowFive,
        color: vizSeriesColor(colors, 0),
        points: <({DateTime at, int percent})>[
          for (final h in sorted)
            if (h.fiveHourPercent case final p?) (at: h.hour, percent: p),
        ],
      ),
      (
        name: l.cloudWindowSeven,
        color: vizSeriesColor(colors, 1),
        points: <({DateTime at, int percent})>[
          for (final h in sorted)
            if (h.sevenDayPercent case final p?) (at: h.hour, percent: p),
        ],
      ),
    ].where((line) => line.points.isNotEmpty).toList();
    if (lines.isEmpty) return CloudNote(l.cloudChartEmpty);
    String legend(String name, CloudUsagePoints points) => l.cloudChartLegend(
      name,
      format.percent(points.map((p) => p.percent).reduce(math.max)),
      format.percent(points.last.percent),
    );
    final axis = dsTextStyle(DsType.caption)
        .copyWith(color: colors.textSecondary);
    return Semantics(
      key: const ValueKey('cloud.chart'),
      container: true,
      label: [
        l.cloudChartTitle,
        for (final line in lines) legend(line.name, line.points),
      ].join(', '),
      child: ExcludeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l.cloudChartTitle,
              style: dsTextStyle(DsType.label)
                  .copyWith(color: colors.textPrimary),
            ),
            const SizedBox(height: DsSpace.s8),
            Text(format.percent(100), style: axis),
            SizedBox(
              height: DsSpace.s64 * 2,
              child: CustomPaint(
                painter: _UsagePainter(
                  lines: [
                    for (final line in lines)
                      (color: line.color, points: line.points),
                  ],
                  from: from,
                  to: to,
                  grid: colors.vizGrid,
                  axis: colors.vizAxis,
                ),
              ),
            ),
            Row(
              children: [
                Expanded(child: Text(times.when(from), style: axis)),
                Expanded(
                  child: Text(
                    times.when(to),
                    style: axis,
                    textAlign: TextAlign.end,
                  ),
                ),
              ],
            ),
            const SizedBox(height: DsSpace.s8),
            for (final line in lines)
              Row(
                children: [
                  SizedBox.square(
                    dimension: DsSize.statusDot,
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        color: line.color,
                        shape: BoxShape.circle,
                      ),
                    ),
                  ),
                  const SizedBox(width: DsSpace.s4),
                  Flexible(child: CloudNote(legend(line.name, line.points))),
                ],
              ),
          ],
        ),
      ),
    );
  }
}

/// Splits [points] into the runs of consecutive hours: the line breaks where a reading misses.
List<CloudUsagePoints> cloudUsageRuns(CloudUsagePoints points) {
  final runs = <CloudUsagePoints>[];
  for (final p in points) {
    if (runs.isEmpty ||
        p.at.difference(runs.last.last.at) > const Duration(hours: 1)) {
      runs.add([]);
    }
    runs.last.add(p);
  }
  return runs;
}

/// The 7-day share of an account as a small line without axes: [points] are the position from 0
/// to 1 and the percent; the line at the top is 100 percent. Hours without a reading leave a gap.
class CloudSparkline extends StatelessWidget {
  /// Creates the line.
  const CloudSparkline({super.key, required this.points});

  /// The points in the order of time.
  final List<(double, int)> points;

  @override
  Widget build(BuildContext context) {
    final colors = context.dsColors;
    final start = DateTime.utc(2000);
    return CustomPaint(
      painter: _UsagePainter(
        lines: [
          (
            color: vizSeriesColor(colors, 1),
            points: [
              for (final (x, percent) in points)
                (
                  at: start.add(Duration(minutes: (x * 7 * 24 * 60).round())),
                  percent: percent,
                ),
            ],
          ),
        ],
        from: start,
        to: start.add(const Duration(days: 7)),
        grid: colors.vizGrid,
        axis: colors.vizAxis,
        rows: 1,
      ),
      child: const SizedBox.expand(),
    );
  }
}

class _UsagePainter extends CustomPainter {
  const _UsagePainter({
    required this.lines,
    required this.from,
    required this.to,
    required this.grid,
    required this.axis,
    this.rows = 4,
  });

  final List<({Color color, CloudUsagePoints points})> lines;
  final DateTime from;
  final DateTime to;
  final Color grid;
  final Color axis;

  /// Into how many parts the grid divides the height.
  final int rows;

  @override
  void paint(Canvas canvas, Size size) {
    final thin = Paint()
      ..color = grid
      ..strokeWidth = DsBorderWidth.hairline;
    for (var i = 0; i < rows; i++) {
      final y = size.height * i / rows;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), thin);
    }
    canvas.drawLine(
      Offset(0, size.height),
      Offset(size.width, size.height),
      thin..color = axis,
    );
    final span = to.difference(from).inSeconds;
    Offset at(({DateTime at, int percent}) p) => Offset(
      (size.width * p.at.difference(from).inSeconds / span).clamp(
        0,
        size.width,
      ),
      size.height * (1 - p.percent / 100),
    );
    for (final line in lines) {
      final stroke = Paint()
        ..color = line.color
        ..style = PaintingStyle.stroke
        ..strokeWidth = DsBorderWidth.focus
        ..strokeJoin = StrokeJoin.round;
      for (final run in cloudUsageRuns(line.points)) {
        if (run.length == 1) {
          canvas.drawCircle(
            at(run.single),
            DsBorderWidth.focus,
            Paint()..color = line.color,
          );
          continue;
        }
        canvas.drawPath(
          Path()..addPolygon([for (final p in run) at(p)], false),
          stroke,
        );
      }
    }
  }

  @override
  bool shouldRepaint(_UsagePainter old) =>
      old.lines != lines ||
      old.from != from ||
      old.to != to ||
      old.grid != grid ||
      old.axis != axis ||
      old.rows != rows;
}
