// SPDX-License-Identifier: Apache-2.0

// D9 says when the build receives no push (brief M5-05 Design note 4): an Android build without
// a Firebase configuration, or an Apple build without the shared groups; a build without a push
// platform (Windows) and one with push show nothing. A build with push shows the push state of
// the device: permission, registration and the last error code (15 16.1, client-phone-background-3).

import 'dart:io';

import 'package:client/app/providers/person.dart';
import 'package:client/app/providers/ports.dart';
import 'package:client/notifications/push_provider.dart';
import 'package:client/notifications_settings/notification_settings_page.dart';
import 'package:client/notifications_settings/providers.dart';
import 'package:client/platform/push_platform.dart';
import 'package:client/settings/settings_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart';
import '../support/widgets.dart';

Future<void> pumpPage(
  WidgetTester tester, {
  bool? available,
  PushStatus? status,
}) async {
  desktopWindow(tester);
  // A fresh scope, so the overrides of an earlier pump do not stay.
  await tester.pumpWidget(const SizedBox());
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appPortsProvider.overrideWithValue(
          testPorts(dataRoot: Directory.systemTemp),
        ),
        settingsRepositoryProvider.overrideWithValue(null),
        notifyWriterProvider.overrideWithValue(null),
        notifyRefreshProvider.overrideWith((ref) async {}),
        isOwnerProvider.overrideWith((ref) async => false),
        levelTreeProvider.overrideWith((ref) async => const []),
        quietHoursRulesProvider.overrideWith((ref) => Stream.value(const [])),
        pushAvailableProvider.overrideWith((ref) async => available),
        pushStatusProvider.overrideWith((ref) async => status),
      ],
      child: hostScreen(
        const Material(
          child: SingleChildScrollView(child: NotificationSettingsPage()),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('a build without push says so', (tester) async {
    await pumpPage(tester, available: false);
    expect(find.text(en.notifySettingsPushUnavailable), findsOneWidget);
  });

  testWidgets('a build with push or without a push platform says nothing', (
    tester,
  ) async {
    await pumpPage(tester, available: true);
    expect(find.text(en.notifySettingsPushUnavailable), findsNothing);
    await pumpPage(tester);
    expect(find.text(en.notifySettingsPushUnavailable), findsNothing);
  });

  testWidgets('a build with push shows permission, registration and the last '
      'error code', (tester) async {
    await pumpPage(
      tester,
      available: true,
      status: const PushStatus(
        permitted: false,
        registered: false,
        lastError: 'registration failed (PlatformException(unavailable))',
      ),
    );
    final text = tester
        .widget<Text>(find.byKey(const ValueKey('notify.pushState')))
        .data!;
    expect(text, contains(en.notifySettingsPushNotPermitted));
    expect(text, contains(en.notifySettingsPushNotRegistered));
    expect(
      text,
      contains(
        en.notifySettingsPushLastError(
          'registration failed (PlatformException(unavailable))',
        ),
      ),
    );

    await pumpPage(
      tester,
      available: true,
      status: const PushStatus(permitted: true, registered: true),
    );
    final ok = tester
        .widget<Text>(find.byKey(const ValueKey('notify.pushState')))
        .data!;
    expect(
      ok,
      '${en.notifySettingsPushPermitted}\n'
      '${en.notifySettingsPushRegistered}',
    );
  });

  testWidgets('a build without push or without a push platform shows no '
      'push state', (tester) async {
    await pumpPage(
      tester,
      available: false,
      status: const PushStatus(permitted: false, registered: false),
    );
    expect(find.byKey(const ValueKey('notify.pushState')), findsNothing);
    await pumpPage(tester);
    expect(find.byKey(const ValueKey('notify.pushState')), findsNothing);
  });
}
