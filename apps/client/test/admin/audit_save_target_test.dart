// SPDX-License-Identifier: Apache-2.0

// The audit export of the desktop app (fn-permissions-audit-8; 01 5.2 A6, brief M4-29): the
// administration passes the save dialog of the channel export (M4-33) to the audit log, so it
// shows "Export" and "Export as CSV", and the file the person chose receives the bytes; a
// discarded export leaves no file.

import 'dart:io';

import 'package:admin_ui/admin_ui.dart';
import 'package:client/admin/admin_route.dart';
import 'package:client/admin/audit_save_target.dart';
import 'package:client/app/providers/ports.dart';
import 'package:client/app/providers/session.dart';
import 'package:client/files/file_ports.dart';
import 'package:client/status/status_route.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart';
import '../support/file_fakes.dart';
import '../support/widgets.dart';

/// An administration that answers the audit log with no entries; everything else fails.
class _AuditOnly implements AdminRepository {
  @override
  Future<AuditPage> auditEvents(
    AuditFilter filter, {
    String? cursor,
    required String purpose,
  }) async => const AuditPage([]);

  @override
  dynamic noSuchMethod(Invocation invocation) =>
      throw UnsupportedError('${invocation.memberName}');
}

void main() {
  late Directory root;

  setUp(() => root = Directory.systemTemp.createTempSync('audit_save'));
  tearDown(() => root.deleteSync(recursive: true));

  testWidgets('the desktop administration offers the audit export and writes '
      'through the save dialog', (tester) async {
    desktopWindow(tester);
    final picker = FakePicker();
    final ports = testPorts(
      dataRoot: root,
      files: FilePorts(picker: picker),
    );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appPortsProvider.overrideWithValue(ports),
          adminRepositoryProvider.overrideWithValue(_AuditOnly()),
          syncEngineProvider.overrideWithValue(null),
          localDatabaseProvider.overrideWithValue(null),
          appStatusSourceProvider.overrideWithValue(null),
        ],
        child: hostScreen(AdminRoute(uri: Uri.parse('/admin/audit'))),
      ),
    );
    await tester.pump();
    await tester.pump();
    expect(find.byKey(const ValueKey('audit.export')), findsOneWidget);
    expect(find.byKey(const ValueKey('audit.exportCsv')), findsOneWidget);
    expect(find.text('Export'), findsOneWidget);
    expect(find.text('Export as CSV'), findsOneWidget);

    final target = tester
        .widget<AdminShell>(find.byType(AdminShell))
        .saveTarget!;
    // Cancelled: no file.
    expect(await tester.runAsync(() => target('audit.ndjson')), isNull);
    // Chosen: the bytes go into that file.
    final path = '${root.path}${Platform.pathSeparator}audit.ndjson';
    picker.saveTo = path;
    await tester.runAsync(() async {
      final file = (await target('audit.ndjson'))!;
      await file.addStream(Stream.value('{"seq":1}\n'.codeUnits));
      await file.close();
    });
    expect(picker.asked, ['audit.ndjson', 'audit.ndjson']);
    expect(File(path).readAsStringSync(), '{"seq":1}\n');
  });

  test('a discarded export leaves no file', () async {
    final picker = FakePicker()
      ..saveTo = '${root.path}${Platform.pathSeparator}audit.csv';
    final file = (await auditSaveTargetOf(picker)('audit.csv'))!;
    await file.addStream(Stream.value('occurred_at\n'.codeUnits));
    await file.discard();
    expect(File(picker.saveTo!).existsSync(), isFalse);
    // Discarded before any byte: nothing was created.
    final untouched = (await auditSaveTargetOf(picker)('audit.csv'))!;
    await untouched.discard();
    expect(File(picker.saveTo!).existsSync(), isFalse);
  });

  group('on a phone', () {
    Future<(FakePhoneDialogs, Object?)> export(Object? error) async {
      final dialogs = FakePhoneDialogs(root)..error = error;
      final file = (await auditSaveTargetOf(dialogs.files)('audit.csv'))!;
      await file.addStream(Stream.value([1, 2]));
      final failure = await file.close().then<Object?>(
        (_) => null,
        onError: (Object e) => e,
      );
      expect(dialogs.leftovers, isEmpty);
      return (dialogs, failure);
    }

    test('the export is stored when it is complete', () async {
      final (dialogs, failure) = await export(null);
      expect(failure, isNull);
      final (name, bytes) = dialogs.saved.single;
      expect(name, 'audit.csv');
      expect(bytes, [1, 2]);
    });

    test(
      'a cancelled and a failed dialog say that nothing was saved',
      () async {
        final (_, cancelled) = await export(FakePhoneDialogs.cancelled);
        expect((cancelled! as AuditNotSaved).cancelled, isTrue);
        final (_, failed) = await export(PlatformException(code: 'failed'));
        expect((failed! as AuditNotSaved).cancelled, isFalse);
      },
    );

    test('without a temporary folder nothing was saved', () async {
      final blocked = File('${root.path}${Platform.pathSeparator}blocked')
        ..createSync();
      final dialogs = FakePhoneDialogs(Directory(blocked.path));
      await expectLater(
        auditSaveTargetOf(dialogs.files)('audit.csv'),
        throwsA(
          isA<AuditNotSaved>().having((e) => e.cancelled, 'cancelled', isFalse),
        ),
      );
    });

    test('a discarded export asks nothing and leaves nothing', () async {
      final dialogs = FakePhoneDialogs(root);
      final file = (await auditSaveTargetOf(dialogs.files)('audit.csv'))!;
      await file.addStream(Stream.value([1]));
      await file.discard();
      expect(dialogs.paths, isEmpty);
      expect(dialogs.leftovers, isEmpty);
    });
  });
}
