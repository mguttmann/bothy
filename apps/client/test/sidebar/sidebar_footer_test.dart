// SPDX-License-Identifier: Apache-2.0

// "Log out" in the foot of the desktop sidebar while a logout runs (AUD-PKG-R2-01/A2): the
// logout may wait up to AppPorts.serverLogoutLimit for the instance, so the entry says that it
// runs and takes no second tap.

import 'package:client/sidebar/sidebar_footer.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/widgets.dart';

void main() {
  testWidgets('the entry says "Logging out" and takes no tap while a logout '
      'runs', (tester) async {
    desktopWindow(tester);
    var logouts = 0;
    Widget foot({required bool running}) => hostScreen(
      SidebarFooter(
        name: 'Alex',
        onSettings: () {},
        onLogout: running ? null : () => logouts++,
      ),
    );
    await tester.pumpWidget(foot(running: false));
    expect(find.text(en.onboardingLogOut), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('shell.logout')));
    expect(logouts, 1);

    await tester.pumpWidget(foot(running: true));
    expect(find.text(en.onboardingLoggingOut), findsOneWidget);
    expect(find.text(en.onboardingLogOut), findsNothing);
    await tester.tap(find.byKey(const ValueKey('shell.logout')));
    expect(logouts, 1);
  });
}
