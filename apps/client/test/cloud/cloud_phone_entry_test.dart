// SPDX-License-Identifier: Apache-2.0

// CA-19: "Cloud" under Me on the phone (28 18): an owner whose server has the cloud agents
// reaches the area from there, each section lies above it on the stack, and a person without
// the area has no entry and gets "Not found or no access" for its link.

import 'dart:io';

import 'package:client/phone/phone_navigation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';

import '../phone/support/phone_app.dart';
import '../support/structure.dart' show uuid;
import 'support.dart';

/// A phone window tall enough for every entry of the Me tab at once.
const Size _tallPhone = Size(390, 1200);

void main() {
  late Directory root;

  setUp(() => root = Directory.systemTemp.createTempSync('cloud-entry'));
  tearDown(() => root.deleteSync(recursive: true));

  /// Without the ports, which [PhoneApp.start] sets itself.
  List<Override> overrides(MemoryCloud cloud, {required bool available}) =>
      cloudOverrides(cloud, available: available).skip(1).toList();

  for (final platform in ['ios', 'android']) {
    testWidgets('$platform: the entry leads to a session in three steps', (
      tester,
    ) async {
      // The mark of a running session turns without end in full motion.
      tester.platformDispatcher.accessibilityFeaturesTestValue =
          const FakeAccessibilityFeatures(disableAnimations: true);
      addTearDown(
        tester.platformDispatcher.clearAccessibilityFeaturesTestValue,
      );
      final app = await PhoneApp.start(
        tester,
        root: root,
        overrides: overrides(busyCloud(), available: true),
        platform: platform,
      );
      phoneWindow(tester, size: _tallPhone);
      await app.go('/settings');
      await tester.tap(find.byKey(const ValueKey('phone.me.cloud')));
      await tester.pumpAndSettle();
      expect(app.location, '/cloud');
      await tester.tap(
        find.byKey(ValueKey('cloud.overview.session.${uuid(0xc02)}')),
      );
      await tester.pumpAndSettle();
      expect(app.location, '/cloud/sessions/${uuid(0xc02)}');
      expect(app.shell.pages.map((p) => p.kind), [
        PhonePageKind.me,
        PhonePageKind.cloud,
        PhonePageKind.cloudSection,
        PhonePageKind.cloudSession,
      ]);
      expect(find.byKey(const ValueKey('cloud.session.page')), findsOneWidget);
    });
  }

  testWidgets('no entry and no page for a person without the area', (
    tester,
  ) async {
    final cloud = busyCloud();
    final app = await PhoneApp.start(
      tester,
      root: root,
      overrides: overrides(cloud, available: false),
    );
    phoneWindow(tester, size: _tallPhone);
    await app.go('/settings');
    expect(find.byKey(const ValueKey('phone.me.cloud')), findsNothing);
    await app.go('/cloud');
    expect(find.byKey(const ValueKey('target.notFound')), findsOneWidget);
    expect(cloud.reads, isEmpty);
  });
}
