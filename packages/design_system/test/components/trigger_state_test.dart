// SPDX-License-Identifier: Apache-2.0

import 'dart:io';

import 'package:design_system/design_system.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import 'support.dart';

void main() {
  testWidgets('every trigger state has its icon, color token and label', (
    tester,
  ) async {
    final l = await en();
    final expected = {
      DsTriggerState.received: (
        DsIcons.triggerReceived,
        l.triggerStateReceived,
      ),
      DsTriggerState.queued: (DsIcons.triggerQueued, l.triggerStateQueued),
      DsTriggerState.working: (DsIcons.triggerWorking, l.triggerStateWorking),
      DsTriggerState.done: (DsIcons.triggerDone, l.triggerStateDone),
      DsTriggerState.failed: (DsIcons.triggerFailed, l.triggerStateFailed),
      DsTriggerState.cancelled: (DsIcons.runCancelled, l.triggerStateCancelled),
      DsTriggerState.followupDelivered: (
        DsIcons.triggerFollowup,
        l.triggerStateFollowupDelivered,
      ),
      DsTriggerState.followupWaiting: (
        DsIcons.triggerQueued,
        l.triggerStateFollowupWaiting,
      ),
      DsTriggerState.followupDiscarded: (
        DsIcons.runCancelled,
        l.triggerStateFollowupDiscarded,
      ),
    };
    final colors = DsColors.light;
    final tokens = {
      DsTriggerState.received: colors.triggerReceived,
      DsTriggerState.queued: colors.triggerQueued,
      DsTriggerState.working: colors.triggerWorking,
      DsTriggerState.done: colors.triggerDone,
      DsTriggerState.failed: colors.triggerFailed,
      DsTriggerState.cancelled: colors.runCancelled,
      DsTriggerState.followupDelivered: colors.triggerFollowup,
      DsTriggerState.followupWaiting: colors.triggerQueued,
      DsTriggerState.followupDiscarded: colors.runCancelled,
    };
    for (final MapEntry(key: state, value: (glyph, label))
        in expected.entries) {
      await pumpDs(tester, DsTriggerStateIcon(state: state));
      final icon = tester.widget<DsIcon>(find.byType(DsIcon));
      expect(icon.glyph, glyph, reason: state.name);
      expect(icon.color, tokens[state], reason: state.name);
      expect(find.bySemanticsLabel(label), findsOneWidget, reason: state.name);
    }
  });

  testWidgets('a failed state carries the reason in tooltip and label', (
    tester,
  ) async {
    final l = await en();
    await pumpDs(
      tester,
      const DsTriggerStateIcon(
        state: DsTriggerState.failed,
        reason: 'project_not_ready',
      ),
    );
    final text = l.triggerStateFailedWithReason(l.liveBoxReasonProjectNotReady);
    expect(find.bySemanticsLabel(text), findsOneWidget);
    final gesture = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await gesture.addPointer(location: Offset.zero);
    await gesture.moveTo(tester.getCenter(find.byType(DsIcon)));
    await tester.pumpAndSettle();
    expect(find.text(text), findsOneWidget);
    await gesture.removePointer();
  });

  testWidgets('an unknown reason shows its code; cancelled with reason', (
    tester,
  ) async {
    final l = await en();
    await pumpDs(
      tester,
      const DsTriggerStateIcon(
        state: DsTriggerState.failed,
        reason: 'run_active_other_agent',
      ),
    );
    expect(
      find.bySemanticsLabel(
        l.triggerStateFailedWithReason(l.triggerReasonRunActiveOtherAgent),
      ),
      findsOneWidget,
    );
    await pumpDs(
      tester,
      const DsTriggerStateIcon(
        state: DsTriggerState.failed,
        reason: 'a_reason_from_later',
      ),
    );
    expect(
      find.bySemanticsLabel(
        l.triggerStateFailedWithReason('a_reason_from_later'),
      ),
      findsOneWidget,
    );
    await pumpDs(
      tester,
      const DsTriggerStateIcon(
        state: DsTriggerState.cancelled,
        reason: 'user_cancelled',
      ),
    );
    expect(
      find.bySemanticsLabel(
        l.triggerStateCancelledWithReason(l.liveBoxReasonUserCancelledNoName),
      ),
      findsOneWidget,
    );
    await pumpDs(
      tester,
      const DsTriggerStateIcon(
        state: DsTriggerState.cancelled,
        reason: 'user_cancelled',
        reasonName: 'Sam',
      ),
    );
    expect(
      find.bySemanticsLabel(
        l.triggerStateCancelledWithReason(l.liveBoxReasonUserCancelled('Sam')),
      ),
      findsOneWidget,
    );
  });

  testWidgets('tapping jumps to the live box', (tester) async {
    var jumps = 0;
    await pumpDs(
      tester,
      DsTriggerStateIcon(state: DsTriggerState.working, onTap: () => jumps++),
    );
    await tester.tap(find.byType(DsTriggerStateIcon));
    expect(jumps, 1);
  });

  testWidgets('an unknown state shows the code', (tester) async {
    final l = await en();
    await pumpDs(
      tester,
      DsTriggerStateIcon(
        state: DsTriggerState.fromCode('future_state'),
        code: 'future_state',
      ),
    );
    expect(
      find.bySemanticsLabel(l.triggerStateUnknown('future_state')),
      findsOneWidget,
    );
  });

  test('codes map both ways and unknown codes never throw', () {
    for (final s in DsTriggerState.values.where(
      (s) => s != DsTriggerState.unknown,
    )) {
      expect(DsTriggerState.fromCode(s.code), s);
    }
    expect(DsTriggerState.fromCode('x'), DsTriggerState.unknown);
    expect(DsTriggerState.fromCode(null), DsTriggerState.unknown);
    expect(DsTriggerState.fromCode(''), DsTriggerState.unknown);
  });

  test('every acceptance reason of 09 3.5 has a text in every locale', () {
    // Read from the spec like 5.2, so a new reason there fails here until it has a text.
    final codes = _specCodes('### 3.5 Reasons', '### 3.6');
    expect(codes, contains('operator_cannot_serve_project'));
    for (final l in _locales()) {
      for (final code in codes) {
        expect(dsReasonText(l, code), isNotNull, reason: code);
      }
    }
  });

  test('every run reason of 09 5.2 has a text in every locale', () {
    // The table of docs/spec/09-agents.md 5.2, read from the spec so a new reason there
    // fails here until it has a text (fn-agents-runs-6).
    final codes = _specCodes('### 5.2 Reasons', '### 5.2.1');
    expect(codes, hasLength(greaterThan(15)));
    for (final l in _locales()) {
      for (final code in codes) {
        expect(dsReasonText(l, code), isNotNull, reason: code);
      }
    }
  });

  test('dsReasonText translates only reasons of 09 3.5 and 5.2', () {
    // The codes of the switch in lib/src/components/ds_common.dart; a code the spec dropped
    // or renamed fails here (design-system-18).
    final source = File('lib/src/components/ds_common.dart').readAsStringSync();
    final start = source.indexOf('String? dsReasonText(');
    final end = source.indexOf('\n}\n', start);
    final translated = RegExp(
      r"^    '([a-z_]+)' =>",
      multiLine: true,
    ).allMatches(source.substring(start, end)).map((m) => m.group(1)!).toSet();
    expect(translated, hasLength(greaterThan(20)));
    final spec = {
      ..._specCodes('### 3.5 Reasons', '### 3.6'),
      ..._specCodes('### 5.2 Reasons', '### 5.2.1'),
    };
    expect(translated.difference(spec), isEmpty);
  });
}

/// The backticked codes in the first column of the table between [from] and [to] of
/// docs/spec/09-agents.md.
List<String> _specCodes(String from, String to) {
  final spec = File('../../docs/spec/09-agents.md').readAsStringSync();
  final start = spec.indexOf(from);
  final end = spec.indexOf(to, start);
  expect(start, isNonNegative, reason: from);
  expect(end, greaterThan(start), reason: to);
  return RegExp(
    r'^\| `([a-z_]+)` \|',
    multiLine: true,
  ).allMatches(spec.substring(start, end)).map((m) => m.group(1)!).toList();
}

/// The texts of every locale the apps ship.
List<AppLocalizations> _locales() => [
  for (final locale in AppLocalizations.supportedLocales)
    lookupAppLocalizations(locale),
];
