// SPDX-License-Identifier: Apache-2.0

// Issue 1680: the place the console shows lives apart from the session, and the app sets the
// language of the document only when it changes, not on every rebuild.

import 'package:console/console.dart';
import 'package:console/session/console_location.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fakes.dart';

void main() {
  group('ConsoleLocation', () {
    test('an administration place needs the state to allow it', () {
      final at = ConsoleLocation()..start(ConsoleRoute.parse('/people'));
      expect(at.initial, ConsolePage.people);
      expect(at.route.page, ConsolePage.people);
      final audit = ConsoleRoute.ofPage(ConsolePage.audit);
      expect(at.open(audit, administration: false), isFalse);
      expect(at.route.page, ConsolePage.people);
      expect(at.open(audit, administration: true), isTrue);
      expect(at.open(audit, administration: true), isFalse);
      expect(at.route.page, ConsolePage.audit);
      at.reset();
      expect(at.route.page, ConsolePage.live);
    });

    test(
      'the public status page shows in any state and any place leaves it',
      () {
        final at = ConsoleLocation()
          ..start(ConsoleRoute.parse('/public-status'));
        expect(at.public, isTrue);
        expect(
          at.open(ConsoleRoute.ofPage(ConsolePage.live), administration: false),
          isTrue,
        );
        expect(at.public, isFalse);
        expect(
          at.open(
            ConsoleRoute.ofPage(ConsolePage.publicStatus),
            administration: false,
          ),
          isTrue,
        );
        expect(at.public, isTrue);
      },
    );
  });

  testWidgets('the document language is set once, not on every notification', (
    tester,
  ) async {
    final b = TestBrowser();
    b.server.routes['GET /api/v1/console/session'] = (_) =>
        Answer(200, consoleSession(stepUp: true));
    await tester.pumpWidget(
      ConsoleApp(
        environment: b.environment,
        initialLocation: Uri.parse('/live'),
        locale: const Locale('de'),
      ),
    );
    await tester.pumpAndSettle();
    final c = ConsoleApp.controllerOf(
      tester.element(find.byType(Navigator).first),
    );
    c.open(ConsolePage.people);
    await tester.pumpAndSettle();
    c.open(ConsolePage.audit);
    await tester.pumpAndSettle();
    expect(b.navigation.language, 'de');
    expect(b.navigation.languageSets, 1);
  });
}
