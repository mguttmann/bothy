// SPDX-License-Identifier: Apache-2.0

// CA-19: the area Cloud has no events, so it reads while it is visible and only then (28 21.8):
// at once, at the interval, slower while reads fail, not below another page and not while the
// app is hidden.

import 'package:client/cloud/cloud_api.dart';
import 'package:client/cloud/cloud_polled.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/widgets.dart';
import 'support.dart';

void main() {
  late MemoryCloud cloud;

  setUp(() => cloud = busyCloud());

  Widget page({bool enabled = true, bool quick = false}) => ProviderScope(
    overrides: cloudOverrides(cloud),
    child: hostScreen(
      Material(
        child: TickerMode(
          enabled: enabled,
          child: CloudPolled<List<CloudAccountInfo>>(
            load: cloud.accounts,
            quick: (_) => quick,
            builder: (context, data, refresh) => TextButton(
              onPressed: refresh,
              child: Text('${data.length} accounts'),
            ),
          ),
        ),
      ),
    ),
  );

  int reads() => cloud.reads['accounts'] ?? 0;

  testWidgets('it reads at once and then at the interval', (tester) async {
    await tester.pumpWidget(page());
    expect(find.byKey(const ValueKey('cloud.loading')), findsOneWidget);
    await tester.pump();
    expect(find.text('2 accounts'), findsOneWidget);
    expect(reads(), 1);
    await tester.pump(const Duration(seconds: 29));
    expect(reads(), 1);
    await tester.pump(const Duration(seconds: 1));
    expect(reads(), 2);
    await tester.tap(find.text('2 accounts'));
    await tester.pump();
    expect(reads(), 3);
  });

  testWidgets('while something is under way it reads more often', (
    tester,
  ) async {
    await tester.pumpWidget(page(quick: true));
    await tester.pump();
    await tester.pump(const Duration(seconds: 5));
    expect(reads(), 2);
    cloud.failure = offline();
    await tester.pump(const Duration(seconds: 5));
    await tester.pump(const Duration(seconds: 9));
    expect(reads(), 3, reason: 'failures still make it slower');
  });

  testWidgets('below another page it does not read, and at once after', (
    tester,
  ) async {
    await tester.pumpWidget(page());
    await tester.pump();
    await tester.pumpWidget(page(enabled: false));
    await tester.pump(const Duration(hours: 1));
    expect(reads(), 1);
    await tester.pumpWidget(page());
    await tester.pump();
    expect(reads(), 2);
  });

  // CA-T130
  testWidgets('while the app is hidden it does not read', (tester) async {
    await tester.pumpWidget(page());
    await tester.pump();
    for (final state in [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.paused,
    ]) {
      tester.binding.handleAppLifecycleStateChanged(state);
    }
    await tester.pump(const Duration(hours: 1));
    expect(reads(), 1);
    for (final state in [
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ]) {
      tester.binding.handleAppLifecycleStateChanged(state);
    }
    await tester.pump();
    expect(reads(), 2);
  });

  // CA-T130
  testWidgets('a failure keeps the data, says so and slows down', (
    tester,
  ) async {
    await tester.pumpWidget(page());
    await tester.pump();
    cloud.failure = offline();
    await tester.pump(const Duration(seconds: 30));
    await tester.pump();
    expect(reads(), 2);
    expect(find.text('2 accounts'), findsOneWidget);
    expect(find.text(en.cloudStale(en.newProjectErrOffline)), findsOneWidget);
    await tester.pump(const Duration(seconds: 59));
    expect(reads(), 2);
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();
    expect(reads(), 3);
    cloud.failure = null;
    await tester.tap(find.bySemanticsLabel(en.cloudRefresh));
    await tester.pump();
    expect(find.byType(DsBanner), findsNothing);
    await tester.pump(const Duration(seconds: 30));
    expect(reads(), 5);
  });

  testWidgets('a first failure shows its sentence instead of data', (
    tester,
  ) async {
    cloud.failure = offline();
    await tester.pumpWidget(page());
    await tester.pump();
    expect(find.text(en.newProjectErrOffline), findsOneWidget);
    expect(find.byKey(const ValueKey('cloud.loading')), findsNothing);
  });

  testWidgets('a closed page stops reading', (tester) async {
    await tester.pumpWidget(page());
    await tester.pump();
    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(hours: 1));
    expect(reads(), 1);
  });
}
