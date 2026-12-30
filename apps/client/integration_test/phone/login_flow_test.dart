// SPDX-License-Identifier: Apache-2.0

// Login on the phone (brief M5-02 Tests; 01 5.6; 08 5.2; R-SY-14): E1 with the fake's discovery,
// E2 with password and TOTP, E4 waiting until the other device confirms, the phone shell; logout
// from the Me tab, confirmed once, leads to E7 and deletes the local data.

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

import 'support/phone_flow.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('E1, E2, E4, the phone shell, then logout to E7', (tester) async {
    final app = await startPhone(tester);
    final other = await app.otherDevice();
    try {
      app.fake.seed.alex.newDevicesPending = true;
      await app.connect();
      // The phone form: the screen is filled, no card.
      expect(find.byKey(const ValueKey('onboarding.phone')), findsOneWidget);
      await app.loginWithPassword();
      await app.waitFor(find.byKey(const ValueKey('screen.e4')));
      await other.confirm(app.deviceId, app.state.code!);
      await app.waitFor(find.byKey(const ValueKey('phone.shell')));
      await app.waitLive();
      expect(find.byKey(const ValueKey('phone.tabBar')), findsOneWidget);
      expect(find.byKey(const ValueKey('column.sidebar')), findsNothing);

      await tester.tap(find.byKey(const ValueKey('phone.tab.me')));
      // The Me list is longer than the phone window (M5-12), and the entries Cloud and Emergency
      // of the owner Alex come with answers of the server after the page shows, each pushing
      // "Log out" down by one row: scroll to the button only once the list has both, else it can
      // end below the window (two iOS failures and one on Android API 26: never found, or gone
      // right after it was found). [TestApp.showMeEntry] waits for Cloud.
      await app.showMeEntry('phone.me.emergency');
      await app.showMeEntry('shell.logout');
      await tester.tap(find.byKey(const ValueKey('shell.logout')));
      // The button asks once before it deletes the data of the device (AUD-client-phone-01).
      await app.waitFor(find.byKey(const ValueKey('logout.dialog')));
      await tester.tap(find.byKey(const ValueKey('logout.confirm')));
      await app.waitFor(find.byKey(const ValueKey('screen.e7')));
      await eventually('local data deleted', app.fake.wiped);
      expect(app.fake.server.violations, isEmpty);
    } finally {
      await other.dispose();
      await app.stop();
    }
  });
}
