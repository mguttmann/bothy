// SPDX-License-Identifier: Apache-2.0

// The app reports a hint it showed to the push runner only while the sync engine acknowledged
// it too (13 4.7, V3-NOTIFY-FALLBACK/5): a phone in the background must still get the push.

import 'package:client/notifications/providers.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sync_engine/sync_engine.dart' show AppActivity;

void main() {
  test('the desktop always reports, a phone only in the foreground', () {
    expect(
      reportsShownHints(phone: false, activity: AppActivity.background),
      isTrue,
    );
    expect(
      reportsShownHints(phone: false, activity: AppActivity.foreground),
      isTrue,
    );
    expect(
      reportsShownHints(phone: true, activity: AppActivity.foreground),
      isTrue,
    );
    expect(
      reportsShownHints(phone: true, activity: AppActivity.background),
      isFalse,
    );
  });
}
