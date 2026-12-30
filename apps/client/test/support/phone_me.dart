// SPDX-License-Identifier: Apache-2.0

// The Me page of the phone in the tests, on a device and headless.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'until.dart';

/// Brings the entry [key] of the Me page of an owner into view: the list builds its rows lazily
/// and is longer than a phone window (M5-12, V1-14 added Sign-in), and entries such as
/// Emergency come only after `getMe`, so it scrolls down until the row is built, then makes
/// it visible; fails after [timeout].
///
/// "Cloud" comes only after `getMe` and `getCloudSettings` and pushes the entries below it down,
/// so it is brought into view first. "Built-in agents", between "Cloud" and "Emergency", comes
/// after requests of its own and can be later still; this does not wait for it. So an entry
/// below it is sure to stay where it was shown only if the server of the test has neither a
/// runner that hosts agents nor a built-in agent.
Future<void> showPhoneMeEntry(
  WidgetTester tester,
  String key, {
  Duration timeout = testPatience,
}) async {
  await _show(tester, 'phone.me.cloud', timeout);
  await _show(tester, key, timeout);
}

Future<void> _show(WidgetTester tester, String key, Duration timeout) async {
  final entry = find.byKey(ValueKey(key));
  final list = find.descendant(
    of: find.byKey(const ValueKey('phone.me')),
    matching: find.byType(Scrollable),
  );
  final end = DateTime.now().add(timeout);
  while (entry.evaluate().isEmpty) {
    if (DateTime.now().isAfter(end)) fail('timed out waiting for $entry');
    if (list.evaluate().isNotEmpty) {
      await tester.drag(list.first, const Offset(0, -200));
    }
    await tester.pump(const Duration(milliseconds: 50));
  }
  await tester.ensureVisible(entry.first);
  await tester.pumpAndSettle();
}
