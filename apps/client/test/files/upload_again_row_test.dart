// SPDX-License-Identifier: Apache-2.0

// A message the server refused because a file is no longer attachable (`409 conflict`,
// `file_not_attachable`, 12 10; V3-89): the row names the reason and offers "Upload again"
// instead of failing silently; any other refusal does not.

import 'dart:convert';

import 'package:client/thread/outbox_rows.dart';
import 'package:client/thread/thread_actions.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../support/widgets.dart';

void main() {
  final t0 = DateTime.utc(2026, 12, 2, 9, 40);

  OutboxEntryView refused(String code, {String? reason}) => OutboxEntryView(
    entry: OutboxEntry(
      id: 'm1',
      kind: MessageOps.createMessage,
      payload: jsonEncode({
        'content_md': 'the report',
        'attachment_keys': ['k1'],
        'attachment_preview': [
          {'key': 'k1', 'name': 'report.pdf', 'size_bytes': 100},
        ],
        'file:k1': '0192f4a0-7b1c-78f9-8074-000000007001',
      }),
      state: OutboxState.failed,
      attempts: 1,
      createdAt: t0,
      stateChangedAt: t0,
      lastErrorCode: code,
      lastErrorReason: reason,
    ),
    stateLabel: OutboxStateLabel.failed,
  );

  Widget row(OutboxEntryView view, VoidCallback onUploadAgain) => ProviderScope(
    child: hostScreen(
      PendingRow(
        view: view,
        authorName: 'Alex',
        timeLabel: '09:40',
        collapseLines: 6,
        onResend: () {},
        onEdit: () {},
        onDiscard: () {},
        onOpenLink: (_) {},
        onUploadAgain: ThreadActions.canUploadAgain(view)
            ? onUploadAgain
            : null,
      ),
    ),
  );

  testWidgets('file_not_attachable offers Upload again with the reason', (
    tester,
  ) async {
    var tapped = 0;
    await tester.pumpWidget(
      row(refused('conflict', reason: 'file_not_attachable'), () => tapped++),
    );
    expect(find.textContaining(en.fileFailNotAttachable), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('outbox.uploadAgain')));
    await tester.pump();
    expect(tapped, 1);
  });

  testWidgets('another refusal offers no Upload again', (tester) async {
    await tester.pumpWidget(row(refused('forbidden'), () {}));
    expect(find.byKey(const ValueKey('outbox.uploadAgain')), findsNothing);
  });
}
