// SPDX-License-Identifier: Apache-2.0

// CA-25: the panel under the item (28 18.9) in its own engine: it shows only what the main app
// sends, tells its height, and sends what the person pressed.

import 'package:client/cloud/cloud_bar.dart';
import 'package:client/cloud/cloud_bar_panel.dart';
import 'package:client/cloud/cloud_bar_view.dart';
import 'package:client/cloud/cloud_usage_chart.dart' show CloudSparkline;
import 'package:client/desktop/tray_panel.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/structure.dart' show uuid;
import '../support/widgets.dart' show en;
import 'support.dart';

void main() {
  const channel = MethodChannel('bothy/tray_panel');
  late List<MethodCall> calls;
  String? first;

  setUp(() {
    calls = [];
    first = cloudBarScene().encode();
  });

  Future<void> pump(WidgetTester tester) async {
    tester.view
      ..physicalSize = const Size(460, 1200)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final messenger = tester.binding.defaultBinaryMessenger
      ..setMockMethodCallHandler(channel, (call) async {
        calls.add(call);
        return call.method == 'ready' ? first : null;
      });
    addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
    await tester.pumpWidget(CloudBarPanelApp(host: TrayPanelHost()));
    await tester.pumpAndSettle();
  }

  Future<void> send(WidgetTester tester, CloudBarView view) async {
    await tester.binding.defaultBinaryMessenger.handlePlatformMessage(
      channel.name,
      channel.codec.encodeMethodCall(MethodCall('view', view.encode())),
      (_) {},
    );
    await tester.pumpAndSettle();
  }

  List<String> actions() => [
    for (final c in calls)
      if (c.method == 'action') c.arguments as String,
  ];

  testWidgets('all accounts with windows, trend, reading and alerts', (
    tester,
  ) async {
    await pump(tester);
    Finder inRow(String id, String text) => find.descendant(
      of: find.byKey(ValueKey('cloudBar.account.$id')),
      matching: find.text(text),
    );
    expect(inRow(accountA, dsIsolate('Account A')), findsOneWidget);
    expect(inRow(accountA, en.cloudBarActive), findsOneWidget);
    expect(inRow(accountA, '5 hours: 53%'), findsOneWidget);
    expect(inRow(accountA, '+6% in 24 h'), findsOneWidget);
    expect(inRow(accountB, '7 days: 91%'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('cloudBar.alerts')),
        matching: find.text(en.cloudAccountLoginExpires('Account B')),
      ),
      findsOneWidget,
    );
    final height = calls.lastWhere((c) => c.method == 'height').arguments;
    // The font of the tests is taller than the real one: the content is cut at 720 and scrolls.
    expect(height, 720);
    await send(tester, cloudBarScene(failure: 'No connection.'));
    expect(
      calls.lastWhere((c) => c.method == 'height').arguments,
      tester.getSize(find.byType(CloudBarPanel)).height,
    );
  });

  testWidgets('ten accounts: the active one first and in full, the others '
      'shorter, the buttons always in sight', (tester) async {
    first = cloudBarScene(more: 7).encode();
    await pump(tester);
    expect(calls.lastWhere((c) => c.method == 'height').arguments, 720);
    tester.view.physicalSize = const Size(460, 720);
    await tester.pumpAndSettle();
    final open = find.byKey(const ValueKey('cloudBar.open'));
    expect(open.hitTestable(), findsOneWidget);
    expect(find.byType(CloudSparkline), findsOneWidget);
    double top(String id) =>
        tester.getTopLeft(find.byKey(ValueKey('cloudBar.account.$id'))).dy;
    for (final n in [accountB, for (var i = 0; i < 7; i++) uuid(0xb0 + i)]) {
      expect(top(accountA), lessThan(top(n)));
    }
    await tester.scrollUntilVisible(
      find.byKey(ValueKey('cloudBar.account.${uuid(0xa3)}')),
      200,
    );
    expect(open.hitTestable(), findsOneWidget);
  });

  testWidgets('the buttons send their action', (tester) async {
    await pump(tester);
    await tester.tap(
      find.byKey(const ValueKey('cloudBar.account.pause')).first,
    );
    await tester.tap(find.byKey(const ValueKey('cloudBar.starts')));
    await tester.tap(find.byKey(const ValueKey('cloudBar.refresh')));
    await tester.tap(find.byKey(const ValueKey('cloudBar.open')));
    expect(actions(), [
      CloudBarPauseAccount(accountA, paused: true).encode(),
      const CloudBarPauseStarts(paused: true).encode(),
      const CloudBarRefresh().encode(),
      const CloudBarOpenCloud().encode(),
    ]);
    await tester.sendKeyEvent(LogicalKeyboardKey.escape);
    expect(calls.last.method, 'close');
  });

  testWidgets('make active and sign in again stand where they fit', (
    tester,
  ) async {
    await pump(tester);
    for (final (button, signIn) in [('activate', false), ('signIn', true)]) {
      final target = find.byKey(ValueKey('cloudBar.account.$button'));
      expect(target, findsOneWidget);
      await tester.ensureVisible(target);
      await tester.tap(target);
      expect(
        actions().last,
        CloudBarAccountTask(accountB, signIn: signIn).encode(),
      );
    }
  });

  testWidgets('a later view replaces the first, theme and language included', (
    tester,
  ) async {
    await pump(tester);
    await send(tester, cloudBarScene(dark: true, language: 'de'));
    expect(find.text('5 Stunden: 53\u00a0%'), findsOneWidget);
    expect(
      Theme.of(tester.element(find.byType(CloudBarPanel))).brightness,
      Brightness.dark,
    );
  });

  testWidgets('before the first answer, and after a failed one', (
    tester,
  ) async {
    first = null;
    await pump(tester);
    expect(find.byType(CloudBarPanel), findsNothing);
    await send(tester, cloudBarScene(failure: 'No connection.'));
    expect(find.text('No connection.'), findsOneWidget);
    expect(find.byKey(const ValueKey('cloudBar.open')), findsOneWidget);
    expect(find.byKey(const ValueKey('cloudBar.starts')), findsNothing);
  });
}
