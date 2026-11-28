// SPDX-License-Identifier: Apache-2.0

// The texts of AgentRuntimeStatus.degraded_reasons (09 4.8, finding fn-agents-runs-8): every
// known code has its own text in both languages, an unknown code shows as the code, and no
// reason gives no line.

import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

void main() {
  const known = [
    'runtime_unreachable',
    'runtime_version_untested',
    'runtime_version_unsupported',
    'background_unavailable',
    'busy_mode_invalid',
    'billing_evidence_unknown',
  ];

  test('every known code has its own text in German and English', () {
    for (final locale in const [Locale('de'), Locale('en')]) {
      final l = lookupAppLocalizations(locale);
      final texts = {for (final c in known) degradedReasonText(l, c)};
      expect(texts, hasLength(known.length), reason: '$locale');
      for (final c in known) {
        expect(degradedReasonText(l, c), isNot(c), reason: '$locale $c');
      }
    }
  });

  test('an unknown code shows as the code, and no code gives no line', () {
    final en = lookupAppLocalizations(const Locale('en'));
    expect(
      degradedReasonsLine(en, ['runtime_unreachable', 'quota_low']),
      'Reason: The runtime cannot be reached; quota_low',
    );
    expect(degradedReasonsLine(en, const []), isNull);
    final de = lookupAppLocalizations(const Locale('de'));
    expect(
      degradedReasonsLine(de, ['runtime_version_untested']),
      'Grund: Die Version der Laufzeit ist nicht getestet',
    );
  });
}
