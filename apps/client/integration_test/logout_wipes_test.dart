// SPDX-License-Identifier: Apache-2.0

// Logout deletes database, file cache, keys and tokens (R-SY-14); 4012 from the fake does the
// same (brief M4-18 Tests).

import 'dart:io';

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

import 'support/test_app.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  Future<TestApp> signedIn(WidgetTester tester) async {
    final app = await TestApp.start(tester);
    await app.connect();
    await app.loginWithPassword();
    await app.waitFor(find.byKey(const ValueKey('column.sidebar')));
    await app.waitLive();
    await File('${app.fake.instanceFolder.path}/files/cached.bin')
        .create(recursive: true);
    return app;
  }

  testWidgets('logout deletes every local datum and shows E7', (tester) async {
    final app = await signedIn(tester);
    try {
      // Log out may still lie outside the window right after the sign-in: tap it once it
      // stands still on the screen.
      await app.tap('shell.logout', settle: false);
      // "Log out" asks once before it deletes the data of the device (AUD-PKG-P02/2).
      await app.waitFor(find.byKey(const ValueKey('logout.dialog')));
      await app.tap('logout.confirm', settle: false);
      await app.waitFor(find.byKey(const ValueKey('screen.e7')));
      expect(await app.fake.wiped(), isTrue);
      expect(app.fake.server.requestsOf('logout'), hasLength(1));
      // E7 slides in: tap once its button stands still on the screen.
      final loginAgain = find.byKey(const ValueKey('e7.loginAgain'));
      await untilStill(tester, loginAgain);
      await tester.tap(loginAgain);
      await app.waitFor(find.byKey(const ValueKey('screen.e2')));
    } finally {
      await app.stop();
    }
  });

  testWidgets('4012 deletes every local datum and shows E7', (tester) async {
    final app = await signedIn(tester);
    try {
      app.fake.server.faults.revoke(deviceId: app.deviceId);
      await app.waitFor(find.byKey(const ValueKey('screen.e7')));
      expect(await app.fake.wiped(), isTrue);
    } finally {
      await app.stop();
    }
  });
}
