// SPDX-License-Identifier: Apache-2.0

// "Cloud" under Me comes with an answer of the server (`getCloudSettings`) after the page shows,
// later than "Emergency" (`getMe`), and pushes the entries below it down. The device tests bring
// an entry into view and tap it, so [showPhoneMeEntry] has to wait for that row first: on
// Android API 26 "Log out" was out of the list again before the tap (docs/spec/28-cloud-agents.md
// 18).

import 'dart:io';

import 'package:client/cloud/providers.dart';
import 'package:client/phone/me/emergency_entry.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/phone_me.dart';
import '../support/phone_app.dart';

void main() {
  late Directory root;
  setUp(() => root = Directory.systemTemp.createTempSync('phone'));
  tearDown(() => root.deleteSync(recursive: true));

  for (final key in ['phone.me.emergency', 'shell.logout']) {
    testWidgets('$key stays where it was shown when Cloud comes late', (
      tester,
    ) async {
      await PhoneApp.start(
        tester,
        root: root,
        overrides: [
          emergencyRoleProvider.overrideWith(
            (ref) => Stream.value(EmergencyRole.owner),
          ),
          cloudAvailableProvider.overrideWith(
            (ref) => Future.delayed(const Duration(seconds: 2), () => true),
          ),
        ],
      );
      await tester.tap(find.byKey(const ValueKey('phone.tab.me')));
      await showPhoneMeEntry(tester, key);
      final entry = find.byKey(ValueKey(key));
      final shown = tester.getRect(entry);
      await tester.pump(const Duration(seconds: 3));
      await tester.pumpAndSettle();
      expect(entry.hitTestable(), findsOneWidget);
      expect(tester.getRect(entry), shown);
    });
  }
}
