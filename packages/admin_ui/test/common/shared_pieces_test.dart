// SPDX-License-Identifier: Apache-2.0

// The shared building blocks of audit finding admin-ui-agents-apps-hosts-17: the required
// reason of ConfirmChange (used instead of seven hand-built reason fields) and the canonical
// JSON text (used instead of two copies).

import 'dart:convert';
import 'dart:typed_data';

import 'package:admin_ui/admin_ui.dart';
import 'package:admin_ui/src/apps/manifest_step.dart';
import 'package:admin_ui/src/common/canonical_json.dart';
import 'package:api_client/api_client.dart' show ProblemFieldError;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../admin/support.dart';

void main() {
  group('canonicalJson', () {
    test('ignores key order and the difference of 1 and 1.0', () {
      expect(
        canonicalJson({
          'b': 1,
          'a': [2, 'x'],
        }),
        canonicalJson({
          'a': [2.0, 'x'],
          'b': 1.0,
        }),
      );
      expect(canonicalJson({'b': 1, 'a': null}), '{"a":null,"b":1.0}');
    });

    test('keeps list order and values apart', () {
      expect(canonicalJson([1, 2]), isNot(canonicalJson([2, 1])));
      expect(canonicalJson({'a': '1'}), isNot(canonicalJson({'a': 1})));
    });
  });

  group('ConfirmChange with a required reason', () {
    testWidgets('fields come first, Confirm waits for the reason and pops it '
        'through onConfirm', (tester) async {
      String? popped;
      var ready = false;
      await pumpInApp(
        tester,
        StatefulBuilder(
          builder: (context, setState) => ConfirmChange(
            title: 'Change?',
            body: 'It changes.',
            confirmLabel: 'Change',
            withReason: true,
            reasonRequired: true,
            canConfirm: ready,
            fields: CheckboxListTile(
              key: const ValueKey('ready'),
              value: ready,
              onChanged: (v) => setState(() => ready = v ?? false),
            ),
            onConfirm: (reason) => popped = reason,
          ),
        ),
      );
      final submit = find.byKey(const ValueKey('confirm.submit'));
      bool enabled() => tester.widget<FilledButton>(submit).onPressed != null;

      expect(enabled(), isFalse);
      await tester.enterText(
        find.byKey(const ValueKey('confirm.reason')),
        '  Maintenance  ',
      );
      await tester.pump();
      expect(enabled(), isFalse, reason: 'the form is not ready');
      await tester.tap(find.byKey(const ValueKey('ready')));
      await tester.pump();
      expect(enabled(), isTrue);
      await tester.tap(submit);
      expect(popped, 'Maintenance');
    });

    testWidgets('show with reasonRequired returns the trimmed reason', (
      tester,
    ) async {
      final navigator = GlobalKey<NavigatorState>();
      await pumpInApp(tester, const SizedBox(), navigatorKey: navigator);
      final answer = askHostReason(
        navigator.currentContext!,
        title: 'Retire?',
        body: 'For good.',
        confirmLabel: 'Retire',
      );
      await tester.pumpAndSettle();
      final submit = find.byKey(const ValueKey('confirm.submit'));
      expect(tester.widget<FilledButton>(submit).onPressed, isNull);
      await tester.enterText(
        find.byKey(const ValueKey('confirm.reason')),
        ' Sold ',
      );
      await tester.pump();
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(await answer, 'Sold');
    });
  });

  group('the manifest step', () {
    late FakeAdminRepository repository;
    setUp(() {
      repository = FakeAdminRepository(prompt: StepUpDialogPrompt(() => null));
    });

    PickedFile file(String text) =>
        PickedFile('m.json', Uint8List.fromList(utf8.encode(text)));

    test('an unreadable file is a file problem and sends nothing', () async {
      final r = await checkPickedManifest(repository, file('[1, 2]'));
      expect(r.fileProblem, ManifestFileProblem.notObject);
      expect(r.upload, isNull);
      expect(repository.validated, isEmpty);
    });

    test('the refused rules come back as errors', () async {
      repository.manifestCheck = (_) => const ManifestCheck(
        valid: false,
        errors: [ProblemFieldError(pointer: '/slug', code: 'pattern')],
      );
      final r = await checkPickedManifest(
        repository,
        file(jsonEncode(repoBridgeManifest())),
      );
      expect(r.errors!.single.pointer, '/slug');
      expect(r.upload, isNull);
    });

    test('a valid manifest comes back as the upload', () async {
      final r = await checkPickedManifest(
        repository,
        file(jsonEncode(repoBridgeManifest())),
      );
      expect(r.upload!.info.slug, 'repo-bridge');
      expect(r.fileProblem, isNull);
      expect(r.errors, isNull);
    });
  });
}
