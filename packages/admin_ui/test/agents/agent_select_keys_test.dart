// SPDX-License-Identifier: Apache-2.0

// The one mapping of the agent enums to their ICU select keys (audit finding
// admin-ui-agents-apps-hosts-14): every value whose key is not `other` must hit its own branch of
// the message in both languages, so a renamed value or key fails here instead of falling to
// `other` silently.

import 'package:admin_ui/admin_ui.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

void main() {
  for (final locale in const [Locale('en'), Locale('de')]) {
    final l = lookupAppLocalizations(locale);
    void check<T>(
      List<T> values,
      String Function(T) key,
      String Function(String) message,
    ) {
      final other = message('other');
      for (final v in values) {
        final k = key(v);
        if (k == 'other') continue;
        expect(message(k), isNot(other), reason: '$v -> $k ($locale)');
      }
    }

    test(
      'an unknown billing mode reads Unknown, or its raw code ($locale)',
      () {
        expect(
          agentModeLabel(l, AgentBillingMode.unknown),
          l.adminBillingModeUnknown,
        );
        expect(
          agentModeLabel(l, AgentBillingMode.unknown, code: 'future_mode'),
          contains('future_mode'),
        );
      },
    );

    test('every key has its branch ($locale)', () {
      check(AgentBillingMode.values, billingStepKey, l.newAgentStepBilling);
      check(PersonalOffer.values, personalOfferKey, l.newAgentPersonalNot);
      check(
        NewAgentStepState.values,
        stepStateKey,
        (k) => l.newAgentStepState('Step', k),
      );
      check(
        DefinitionChangeKind.values,
        definitionChangeKey,
        (k) => l.agentEditChange(k, 'n', 'f'),
      );
      check(
        DraftOrigin.values,
        draftOriginKey,
        (k) => l.agentVersionLine(1, 'today', 'Sam', k),
      );
      check(
        AdminTerminalSessionState.values,
        terminalSessionStateKey,
        l.hostTerminalSessionState,
      );
    });
  }
}
