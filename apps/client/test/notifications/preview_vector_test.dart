// SPDX-License-Identifier: Apache-2.0

// The title and body rules of the desktop toast equal those of the Notification Service
// Extension (ClientKit) and the Android push: all three render the shared vector
// `ios/ClientKit/Tests/ClientKitTests/Fixtures/preview_vector.json` (finding client-native-7;
// 01 10.2, D-M5-04-4).

import 'dart:convert';
import 'dart:io';

import 'package:client/notifications/toast_content.dart';
import 'package:domain/domain.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';
import 'package:sync_engine/sync_engine.dart';

/// The vector the Swift, Kotlin and Dart tests read.
const String vectorPath =
    'ios/ClientKit/Tests/ClientKitTests/Fixtures/preview_vector.json';

void main() {
  test('the toast renders every case of the shared preview vector', () {
    final vector =
        jsonDecode(File(vectorPath).readAsStringSync()) as Map<String, Object?>;
    final en = lookupAppLocalizations(const Locale('en'));
    // The vector's placeholder body is the English placeholder of the toast.
    expect(en.notificationPlaceholder, vector['placeholder_body']);
    final cases = (vector['cases']! as List<Object?>)
        .cast<Map<String, Object?>>();
    expect(cases, isNotEmpty);
    for (final c in cases) {
      final content = toastContentFor(
        NotificationCreated(
          nid: '01890a5d-ac96-774b-bcce-b302099a8059',
          kind: HintKind.message,
          threadId: ThreadId.parse('01890a5d-ac96-774b-bcce-b302099a8057'),
          messageId: MessageId.parse('01890a5d-ac96-774b-bcce-b302099a8058'),
          count: 1,
          channelName: c['channel'] as String?,
          threadTitle: c['thread'] as String?,
          senderDisplayName: c['sender'] as String?,
          excerpt: c['excerpt'] as String?,
        ),
        texts: en,
        appName: vector['placeholder_title']! as String,
      );
      expect(content.title, c['title'], reason: c['name'] as String?);
      expect(content.body, c['body'], reason: c['name'] as String?);
    }
  });
}
