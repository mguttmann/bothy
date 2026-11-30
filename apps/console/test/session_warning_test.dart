// SPDX-License-Identifier: Apache-2.0

// The warning before the console session ends (WCAG 2.2.1, #694): before the idle end of
// `idle_timeout_seconds` after the last answered request the banner offers "Stay signed in",
// which reads the session and keeps the page with its open form; a read without an answer keeps
// the warning and says so; before `expires_at` the banner says that the session cannot be
// extended.
@Timeout(Duration(minutes: 2))
library;

import 'dart:async';

import 'package:console/console.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import 'support/fakes.dart';

const _warning = ValueKey('console.sessionWarning');
const _stay = ValueKey('console.sessionWarning.stay');

/// A signed-in console at [start] by the fake clock [now], with the banner over a form.
Future<(ConsoleController, TestBrowser)> _signedIn(
  WidgetTester tester,
  DateTime Function() now,
) async {
  final b = TestBrowser();
  b.server.routes['GET /api/v1/console/session'] = (_) =>
      Answer(200, consoleSession(stepUp: true));
  final c = ConsoleController(b.environment, clock: now);
  addTearDown(c.dispose);
  const ds = DsContext(
    theme: DsThemeMode.light,
    density: DsDensityMode.comfortable,
    motion: DsMotionMode.reduced,
    accent: dsDefaultAccent,
  );
  await tester.pumpWidget(
    MaterialApp(
      theme: buildDsTheme(ds),
      builder: (context, app) => DsThemeScope(dsContext: ds, child: app!),
      locale: const Locale('en'),
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      supportedLocales: AppLocalizations.supportedLocales,
      home: Scaffold(
        body: Column(
          children: [
            ConsoleSessionWarningBanner(controller: c),
            const TextField(key: ValueKey('form')),
          ],
        ),
      ),
    ),
  );
  unawaited(c.start(Uri.parse('/')));
  await tester.pumpAndSettle();
  expect(c.state, isA<ConsoleSignedIn>());
  return (c, b);
}

void main() {
  testWidgets(
    'warns before the idle end; Stay signed in keeps the session and the form',
    (tester) async {
      // The fixture's session: idle 30 minutes, expires_at 17:30.
      var now = DateTime.utc(2026, 10, 10, 9, 30);
      final (c, b) = await _signedIn(tester, () => now);
      await tester.enterText(find.byKey(const ValueKey('form')), 'half done');
      now = now.add(const Duration(minutes: 27));
      await tester.pump(const Duration(minutes: 27));
      expect(find.byKey(_warning), findsNothing);
      now = now.add(const Duration(minutes: 1));
      await tester.pump(const Duration(minutes: 1));
      expect(find.byKey(_warning), findsOneWidget);
      expect(c.sessionWarning.value?.kind, SessionEndKind.idle);
      expect(c.sessionWarning.value?.at, DateTime.utc(2026, 10, 10, 10));
      final reads = b.server.to('GET', '/api/v1/console/session').length;
      await tester.tap(find.byKey(_stay));
      await tester.pumpAndSettle();
      expect(
        b.server.to('GET', '/api/v1/console/session'),
        hasLength(reads + 1),
      );
      expect(find.byKey(_warning), findsNothing);
      expect(c.state, isA<ConsoleSignedIn>());
      expect(find.text('half done'), findsOneWidget);
      // The idle end moved: the next warning comes 28 minutes after that read.
      now = now.add(const Duration(minutes: 27));
      await tester.pump(const Duration(minutes: 27));
      expect(find.byKey(_warning), findsNothing);
      now = now.add(const Duration(minutes: 1));
      await tester.pump(const Duration(minutes: 1));
      expect(find.byKey(_warning), findsOneWidget);
    },
  );

  testWidgets(
    'Stay signed in without an answer keeps the warning and says so',
    (tester) async {
      var now = DateTime.utc(2026, 10, 10, 9, 30);
      final (c, b) = await _signedIn(tester, () => now);
      now = now.add(const Duration(minutes: 28));
      await tester.pump(const Duration(minutes: 28));
      b.server.routes['GET /api/v1/console/session'] = (_) =>
          const Answer(503, {'code': 'unavailable', 'status': 503});
      await tester.tap(find.byKey(_stay));
      await tester.pumpAndSettle();
      expect(find.byKey(_warning), findsOneWidget);
      expect(
        find.byKey(const ValueKey('console.sessionWarning.failed')),
        findsOneWidget,
      );
      expect(c.state, isA<ConsoleSignedIn>());
    },
  );

  testWidgets('before expires_at the warning says it cannot be extended', (
    tester,
  ) async {
    // 17:10: the idle end (17:40) comes after expires_at (17:30).
    var now = DateTime.utc(2026, 10, 10, 17, 10);
    final (c, _) = await _signedIn(tester, () => now);
    now = now.add(const Duration(minutes: 17));
    await tester.pump(const Duration(minutes: 17));
    expect(find.byKey(_warning), findsNothing);
    now = now.add(const Duration(minutes: 1));
    await tester.pump(const Duration(minutes: 1));
    expect(c.sessionWarning.value?.kind, SessionEndKind.maxAge);
    expect(find.byKey(_warning), findsOneWidget);
    expect(find.byKey(_stay), findsNothing);
    expect(find.textContaining('cannot be extended'), findsOneWidget);
  });

  testWidgets('no warning without a session, and none after the logout', (
    tester,
  ) async {
    var now = DateTime.utc(2026, 10, 10, 9, 30);
    final (c, b) = await _signedIn(tester, () => now);
    b.server.routes['POST /api/v1/auth/logout'] = (_) => const Answer(204);
    unawaited(c.logout());
    await tester.pumpAndSettle();
    now = now.add(const Duration(minutes: 29));
    await tester.pump(const Duration(minutes: 29));
    expect(c.sessionWarning.value, isNull);
    expect(find.byKey(_warning), findsNothing);
  });
}
