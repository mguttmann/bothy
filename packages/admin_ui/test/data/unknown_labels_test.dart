// SPDX-License-Identifier: Apache-2.0

// The values of a newer server this build does not know (issue #1206) are named unknown at
// their label places, in both languages, never as another value.

import 'package:admin_ui/admin_ui.dart';
import 'package:admin_ui/src/grants/grant_labels.dart'
    show capabilityLabel, levelLabel;
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

void main() {
  for (final locale in const [Locale('en'), Locale('de')]) {
    test('unknown values read unknown in ${locale.languageCode}', () async {
      final l = await AppLocalizations.delegate.load(locale);
      final unknown = l.adminUnknownValue;
      expect(personStatusText(l, AdminPersonStatus.unknown), unknown);
      expect(llmLoginLabel(l, HostLlmLogin.unknown), unknown);
      expect(capabilityLabel(l, AccessCapability.unknown), unknown);
      expect(appScopeLabel(l, appScopeUnknown), unknown);
      expect(levelLabel(l, AccessLevel.unknown), unknown);
      expect(levelLabel(l, AccessLevel.none), isNot(unknown));
      final grant = AdminGrant(
        id: 'g',
        subjectKind: AdminSubjectKind.unknown,
        subjectId: 's-1',
        targetKind: AdminTargetKind.instance,
        targetId: null,
        level: AccessLevel.read,
        capabilities: const [],
        reason: 'r',
        grantedAt: DateTime.utc(2026),
      );
      expect(
        grantSubjectName(l, grant, const AccessPageLabels()),
        l.adminUnknownSubject('s-1'),
      );
      expect(l.adminUnknownSubject('s-1'), contains('s-1'));
      expect(personStatusText(l, AdminPersonStatus.active), isNot(unknown));
      expect(llmLoginLabel(l, HostLlmLogin.none), isNot(unknown));
    });
  }
}
