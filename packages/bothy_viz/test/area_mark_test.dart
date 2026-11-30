// SPDX-License-Identifier: Apache-2.0

import 'package:api_client/api_client.dart' as api;
import 'package:bothy_viz/bothy_viz.dart';
import 'package:bothy_viz/src/views/table/delivery_table.dart';
import 'package:design_system/testing.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fixtures.dart';

final DateTime _t0 = DateTime.utc(2026, 10, 15, 9);

SeriesModel _series(int colorIndex, api.StatsMetric metric, List<double?> v) =>
    SeriesModel(
      metric: metric,
      colorIndex: colorIndex,
      points: [
        for (final (i, value) in v.indexed)
          if (value != null) SeriesPoint(_t0.add(Duration(minutes: i)), value),
      ],
    );

final List<SeriesModel> _two = [
  _series(0, api.StatsMetric.messagesCreated, [3, 1200, 7]),
  _series(1, api.StatsMetric.toolCalls, [null, 2, 5]),
];

void main() {
  testWidgets(
    'the area labels the largest value and both ends of the time axis',
    (tester) async {
      await tester.pumpWidget(
        app(AreaMark(title: 'Rates', series: _two, timeZone: 'Europe/Berlin')),
      );
      await dsPumpIcons(tester);
      final texts = VizTexts.of(tester.element(find.byType(AreaMark)));
      expect(
        tester.widget<Text>(find.byKey(const ValueKey('area.max'))).data,
        texts.format.count(1200),
      );
      expect(
        tester.widget<Text>(find.byKey(const ValueKey('area.from'))).data,
        texts.format.time(_t0, timeZone: 'Europe/Berlin'),
      );
      expect(
        tester.widget<Text>(find.byKey(const ValueKey('area.to'))).data,
        texts.format.time(
          _t0.add(const Duration(minutes: 2)),
          timeZone: 'Europe/Berlin',
        ),
      );
    },
  );

  testWidgets('an area without points has no axis labels', (tester) async {
    await tester.pumpWidget(app(const AreaMark(title: 'Rates', series: [])));
    expect(find.byKey(const ValueKey('area.max')), findsNothing);
    expect(find.byKey(const ValueKey('area.from')), findsNothing);
  });

  test('the bar painter repaints when only the colors change', () {
    final segments = [
      BarSegment(
        start: _t0,
        end: _t0.add(const Duration(minutes: 5)),
        colorIndex: 0,
      ),
    ];
    BarPainter painter(Color color) => BarPainter(
      from: _t0,
      to: _t0.add(const Duration(hours: 1)),
      segments: segments,
      colors: [color],
      grid: const Color(0xFF808080),
    );
    expect(
      painter(const Color(0xFF0000FF))
          .shouldRepaint(painter(const Color(0xFFFF0000))),
      isTrue,
    );
    expect(
      painter(const Color(0xFF0000FF))
          .shouldRepaint(painter(const Color(0xFF0000FF))),
      isFalse,
    );
  });

  testWidgets('the table form lists the value of every series per minute', (
    tester,
  ) async {
    await tester.pumpWidget(app(const SizedBox()));
    final texts = VizTexts.of(tester.element(find.byType(SizedBox)));
    final table = seriesBucketTable(texts, 'Rates', _two, 'UTC');
    expect(table.caption, texts.l10n.vizChartPerMinute('Rates'));
    expect(table.columns, [
      texts.l10n.vizColStart,
      AreaMark.seriesLabel(texts, _two[0]),
      AreaMark.seriesLabel(texts, _two[1]),
    ]);
    String time(int minute) =>
        texts.format.time(_t0.add(Duration(minutes: minute)), timeZone: 'UTC');
    expect(
      [
        for (final row in table.rows) [for (final c in row) c.text],
      ],
      [
        [time(0), texts.format.count(3), texts.l10n.vizNotShown],
        [time(1), texts.format.count(1200), texts.format.count(2)],
        [time(2), texts.format.count(7), texts.format.count(5)],
      ],
    );
  });
}
