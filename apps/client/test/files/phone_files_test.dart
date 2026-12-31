// SPDX-License-Identifier: Apache-2.0

// Files that leave the app on a phone (docs/decisions.d/FIX-PHONE-SAVE-AS.md): the packages
// behind the desktop's save dialog have none on iOS and Android; "Save as" and the share sheet
// work over a temporary copy that keeps the original name, never leaves its folder and is
// deleted in every outcome; "Open" on an image shows the app's viewer.

import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:client/app/providers/ports.dart';
import 'package:client/files/download_service.dart';
import 'package:client/files/file_ports.dart';
import 'package:client/files/phone_files.dart';
import 'package:client/thread/history_column.dart';
import 'package:design_system/design_system.dart';
// ignore: depend_on_referenced_packages - the phone implementations file_selector registers
import 'package:file_selector_android/file_selector_android.dart';
// ignore: depend_on_referenced_packages - the phone implementations file_selector registers
import 'package:file_selector_ios/file_selector_ios.dart';
// ignore: depend_on_referenced_packages - the phone implementations file_selector registers
import 'package:file_selector_platform_interface/file_selector_platform_interface.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';

import '../support/column_host.dart';
import '../support/file_fakes.dart';
import '../support/file_widgets.dart';
import '../support/structure.dart';
import '../support/thread_fixtures.dart';
import '../support/thread_host.dart';
import '../support/widgets.dart';

Finder _key(String key) => find.byKey(ValueKey(key));

/// [names] below [root] with the separator of the host, as the app builds its paths.
String _path(Directory root, List<String> names) =>
    [root.path, ...names].join(Platform.pathSeparator);

/// A save target that cannot remove its copy.
final class _StuckTarget extends SaveTarget {
  _StuckTarget(super.path, this.gate);

  /// Holds the end of the save until it completes.
  final Completer<void> gate;

  @override
  Future<void> dispose() async {
    await gate.future;
    throw StateError('stuck');
  }
}

/// A picker that hands out [target].
final class _TargetPicker implements FilePicker {
  _TargetPicker(this.target);

  final SaveTarget target;

  @override
  Future<List<PickedFile>> pickFiles() async => const [];

  @override
  Future<SaveTarget?> saveTarget(String suggestedName) async => target;
}

void main() {
  late Directory temporary;
  late FakePhoneDialogs dialogs;

  setUp(() {
    temporary = Directory.systemTemp.createTempSync('phone-files');
    dialogs = FakePhoneDialogs(temporary);
  });
  tearDown(() => temporary.deleteSync(recursive: true));

  group('Save as with the implementations of file_selector on a phone', () {
    late LocalDatabase db;
    late FileTestServices services;
    late List<String> log;
    late DownloadService downloads;
    final photo = fileOf(1, name: 'photo.png', mime: 'image/png');

    setUp(() {
      db = openInMemoryForTests();
      services = FileTestServices(db, temporary, FilePorts());
      services.adapter.on(
        '/files/${photo.id.value}/content',
        ScriptedAnswer.file(onePixelPng),
      );
      log = [];
      downloads = DownloadService(
        api: scriptedApi(services.adapter),
        cache: services.cache,
        log: log.add,
      );
    });
    tearDown(() => db.close());

    for (final (name, platform) in <(String, FileSelectorPlatform)>[
      ('iOS', FileSelectorIOS()),
      ('Android', FileSelectorAndroid()),
    ]) {
      test('$name: they have no save dialog, the app has its own', () async {
        final before = FileSelectorPlatform.instance;
        FileSelectorPlatform.instance = platform;
        addTearDown(() => FileSelectorPlatform.instance = before);

        expect(
          await downloads.saveAs(photo, const SelectorFilePicker()),
          isA<DownloadFailed>().having((r) => r.code, 'code', 'save_failed'),
        );
        // The type of an unexpected error is in the log, nothing of the file is.
        expect(log, ['save failed: UnimplementedError']);

        final result = await downloads.saveAs(photo, dialogs.files);
        expect(result, isA<Downloaded>());
        // The copy is gone, the file of the result is not.
        expect((result as Downloaded).file.readAsBytesSync(), onePixelPng);
        final (saved, bytes) = dialogs.saved.single;
        expect(saved, 'photo.png');
        expect(bytes, onePixelPng);
      });
    }

    test('cancel is no error, a failure is; the copy goes each time', () async {
      List<File> copies() => [
        for (final f in dialogs.leftovers)
          if (f.path.contains('phone-files${Platform.pathSeparator}')) f,
      ];
      dialogs.error = FakePhoneDialogs.cancelled;
      expect(
        await downloads.saveAs(photo, dialogs.files),
        isA<DownloadCancelled>(),
      );
      expect(copies(), isEmpty);
      expect([...log, ...dialogs.log], isEmpty);

      dialogs.error = PlatformException(code: 'failed');
      expect(
        await downloads.saveAs(photo, dialogs.files),
        isA<DownloadFailed>().having((r) => r.code, 'code', 'save_failed'),
      );
      expect(copies(), isEmpty);
      expect(dialogs.log, ['save dialog failed: PlatformException(failed)']);

      // The download itself fails: no dialog.
      final other = fileOf(2);
      expect(
        await downloads.saveAs(other, dialogs.files),
        isA<DownloadFailed>().having((r) => r.code, 'code', 'not_found'),
      );
      expect(copies(), isEmpty);
      expect(dialogs.paths, hasLength(2));
    });

    test(
      'an unexpected error of Open is a failure, never an exception',
      () async {
        await db.customStatement('DROP TABLE file_cache');
        expect(
          await downloads.open(photo, dialogs.files),
          isA<DownloadFailed>().having((r) => r.code, 'code', 'open_failed'),
        );
        expect(log, [startsWith('open failed: ')]);
        expect(dialogs.paths, isEmpty);
      },
    );
  });

  group('the temporary copy', () {
    test('no name leaves its folder', () async {
      final root = _path(temporary, ['phone-files', 'save', '']);
      for (final (name, stored) in [
        ('a/b.txt', 'a_b.txt'),
        ('../../../evil.txt', '_.._.._evil.txt'),
        ('..', 'file'),
        ('', 'file'),
        ('...hidden', 'hidden'),
        (r'c:\x.txt', 'c__x.txt'),
      ]) {
        final target = (await dialogs.files.saveTarget(name))!;
        expect(target.path, startsWith(root), reason: name);
        final parts = target.path
            .substring(root.length)
            .split(Platform.pathSeparator);
        expect(parts, hasLength(2), reason: name);
        expect(parts.last, stored);
        await target.dispose();
      }
    });

    test('a long name is cut to 255 bytes before its extension', () async {
      final target = (await dialogs.files.saveTarget('${'ü' * 300}.pdf'))!;
      final name = File(target.path).uri.pathSegments.last;
      expect(utf8.encode(name).length, lessThanOrEqualTo(255));
      expect(name, endsWith('ü.pdf'));
      await File(target.path).writeAsString('x');
      expect(await target.finish(), isTrue);
      await target.dispose();
      expect(dialogs.leftovers, isEmpty);
    });

    test('two saves of one name do not share a file', () async {
      final a = (await dialogs.files.saveTarget('a.txt'))!;
      final b = (await dialogs.files.saveTarget('a.txt'))!;
      expect(a.path, isNot(b.path));
    });

    test('leftovers of an ended run go at the start', () async {
      final target = (await dialogs.files.saveTarget('a.txt'))!;
      await File(target.path).writeAsString('x');
      await dialogs.phoneFiles().deleteLeftovers();
      expect(dialogs.leftovers, isEmpty);
    });

    for (final kind in ['save', 'share']) {
      test(
        'the cleanup of the start never deletes a new copy: $kind',
        () async {
          final original = File(_path(temporary, ['a.txt']))
            ..writeAsStringSync('new');
          final old = File(
            _path(temporary, ['phone-files', kind, 'old', 'a.txt']),
          )..createSync(recursive: true);
          // The cleanup hangs at its first step while the person already acts.
          final gate = Completer<void>();
          var first = true;
          final files = PhoneFiles(
            save: (_) async {},
            share: (_) async {},
            temporary: () async {
              if (first) {
                first = false;
                await gate.future;
              }
              return temporary;
            },
            keepShared: true,
          );
          final cleanup = files.deleteLeftovers();
          final action = kind == 'share'
              ? files.open(original.path)
              : files.saveTarget('a.txt').then((t) => original.copy(t!.path));
          await Future.any([
            action,
            Future<void>.delayed(const Duration(milliseconds: 200)),
          ]);
          gate.complete();
          await cleanup;
          await action;
          expect(old.existsSync(), isFalse);
          expect(
            dialogs.leftovers.where((f) => f.path != original.path),
            hasLength(1),
          );
        },
      );
    }

    test('without a temporary folder a save fails like any other', () async {
      final blocked = File(_path(temporary, ['blocked']))..createSync();
      final broken = FakePhoneDialogs(Directory(blocked.path));
      await expectLater(
        broken.files.saveTarget('a.txt'),
        throwsA(isA<SaveFailed>()),
      );
      expect(broken.log, [startsWith('save copy failed: ')]);
    });
  });

  group('the share sheet', () {
    late File original;

    setUp(() {
      original = File(_path(temporary, ['report.pdf']))
        ..writeAsStringSync('report');
    });

    List<File> copies() => [
      for (final f in dialogs.leftovers)
        if (f.path != original.path) f,
    ];

    test('gets a copy under the original name, which goes after it', () async {
      expect(await dialogs.files.open(original.path), isTrue);
      final (name, bytes) = dialogs.shared.single;
      expect((name, utf8.decode(bytes)), ('report.pdf', 'report'));
      expect(dialogs.paths.single, isNot(original.path));
      expect(copies(), isEmpty);
      expect(original.existsSync(), isTrue);
    });

    test(
      'a closed sheet is no error, a failure throws; no copy stays',
      () async {
        dialogs.error = FakePhoneDialogs.cancelled;
        expect(await dialogs.files.open(original.path), isTrue);
        expect(copies(), isEmpty);
        dialogs.error = PlatformException(code: 'unavailable');
        await expectLater(
          dialogs.files.open(original.path),
          throwsA(isA<SaveFailed>()),
        );
        expect(copies(), isEmpty);
      },
    );

    test(
      'on Android the copy stays for the other app until the next share',
      () async {
        final files = dialogs.phoneFiles(keepShared: true);
        await files.open(original.path);
        final first = copies().single;
        expect(
          first.path,
          startsWith(_path(temporary, ['phone-files', 'share', ''])),
        );
        await files.open(original.path);
        expect(copies(), hasLength(1));
        expect(first.existsSync(), isFalse);
        await files.deleteLeftovers();
        expect(copies(), isEmpty);
      },
    );

    test('a second tap while a dialog is open shows no second one', () async {
      dialogs.gate = Completer();
      final first = dialogs.files.open(original.path);
      final target = (await dialogs.files.saveTarget('a.txt'))!;
      await File(target.path).writeAsString('x');
      expect(await target.finish(), isFalse);
      expect(await dialogs.files.open(original.path), isTrue);
      await target.dispose();
      dialogs.gate!.complete();
      expect(await first, isTrue);
      expect(dialogs.paths, hasLength(1));
      // The next one works again.
      expect(await dialogs.files.open(original.path), isTrue);
      expect(dialogs.paths, hasLength(2));
    });
  });

  group('in the history', () {
    final photo = fileOf(1, name: 'photo.png', mime: 'image/png');
    final report = fileOf(2, name: 'report.pdf');

    Future<ColumnHost> open(
      WidgetTester tester, {
      required String platform,
      required FileOpener opener,
      required FilePicker picker,
    }) async {
      final host = await ColumnHost.open(tester);
      final services = FileTestServices(
        host.db,
        host.root,
        fakeFilePorts(opener: opener, picker: picker),
      );
      await host.run(tester, () async {
        await seedThread(host.db, messages: [msg(1, text: 'The files')]);
        await attachFiles(host.db, 1, [photo, report]);
      });
      for (final path in [
        '/files/${photo.id.value}/thumbnails/medium',
        '/files/${photo.id.value}/content',
        '/files/${report.id.value}/content',
      ]) {
        services.adapter.on(path, ScriptedAnswer.file(onePixelPng));
      }
      await host.pump(
        tester,
        HistoryColumn(threadId: threadId(1)),
        location: '/t/${threadId(1).value}',
        platform: platform,
        overrides: [
          ...threadOverrides(FakeThreadReads(host.db)),
          ...services.overrides,
        ],
      );
      return host;
    }

    Future<void> tap(WidgetTester tester, ColumnHost host, String key) async {
      await tester.ensureVisible(_key(key));
      await tester.pump();
      await tester.tap(_key(key));
      for (var i = 0; i < 8; i++) {
        await tester.pump(const Duration(milliseconds: 100));
        await host.settle(tester);
      }
    }

    for (final platform in ['ios', 'android', 'macos', 'windows']) {
      testWidgets('$platform: Open on an image shows the viewer, never '
          'another app', (tester) async {
        final opener = FakeOpener();
        final host = await open(
          tester,
          platform: platform,
          opener: opener,
          picker: FakePicker(),
        );
        await tap(tester, host, 'file.${photo.id.value}.open');
        expect(_key('file.viewer'), findsOneWidget);
        expect(_key('file.viewer.image'), findsOneWidget);
        expect(opener.opened, isEmpty);

        final phone = platform == 'ios' || platform == 'android';
        expect(
          find.descendant(
            of: _key('file.viewer.share'),
            matching: find.text(
              phone ? en.fileShare : en.documentOpenExternally,
            ),
          ),
          findsOneWidget,
        );
        await tap(tester, host, 'file.viewer.share');
        expect(opener.opened.single, endsWith('photo.png'));
        await host.dispose(tester);
      });
    }

    testWidgets('a phone shares and saves the image from the viewer and '
        'shares any other file from its tile', (tester) async {
      final host = await open(
        tester,
        platform: 'ios',
        opener: dialogs.files,
        picker: dialogs.files,
      );
      await tap(tester, host, 'file.${report.id.value}.open');
      expect(dialogs.shared.single.$1, 'report.pdf');
      await tap(tester, host, 'file.${report.id.value}.save');
      expect(dialogs.saved.single.$1, 'report.pdf');
      expect(_key('file.${report.id.value}.notice'), findsOneWidget);

      await tap(tester, host, 'file.${photo.id.value}.open');
      await tap(tester, host, 'file.viewer.share');
      expect(dialogs.shared.last.$1, 'photo.png');
      expect(dialogs.shared.last.$2, onePixelPng);
      expect(_key('file.viewer.notice'), findsNothing);

      await tap(tester, host, 'file.viewer.save');
      expect(dialogs.saved.last.$1, 'photo.png');
      expect(
        find.descendant(
          of: _key('file.viewer'),
          matching: find.textContaining('Saved'),
        ),
        findsOneWidget,
      );

      dialogs.error = FakePhoneDialogs.cancelled;
      for (final action in ['share', 'save']) {
        await tap(tester, host, 'file.viewer.$action');
        expect(_key('file.viewer.notice'), findsNothing, reason: action);
      }
      dialogs.error = PlatformException(code: 'failed');
      for (final action in ['share', 'save']) {
        await tap(tester, host, 'file.viewer.$action');
        expect(_key('file.viewer.notice'), findsOneWidget, reason: action);
      }
      expect(dialogs.leftovers, isEmpty);

      // An unexpected error is a notice too, and the buttons are on again.
      await tester.runAsync(
        () => host.db.customStatement('DROP TABLE file_cache'),
      );
      await tap(tester, host, 'file.viewer.share');
      expect(_key('file.viewer.notice'), findsOneWidget);
      for (final action in ['share', 'save']) {
        final button = tester.widget<DsButton>(_key('file.viewer.$action'));
        expect(button.onPressed, isNotNull, reason: action);
      }
      await host.dispose(tester);
    });

    testWidgets('an error after the tile is gone is still in the log', (
      tester,
    ) async {
      final gate = Completer<void>();
      final host = await open(
        tester,
        platform: 'ios',
        opener: FakeOpener(),
        picker: _TargetPicker(
          _StuckTarget(_path(temporary, ['report.pdf']), gate),
        ),
      );
      final diagnostics = ProviderScope.containerOf(
        tester.element(find.byType(HistoryColumn)),
      ).read(appPortsProvider).diagnostics;
      await tap(tester, host, 'file.${report.id.value}.save');
      await tester.pumpWidget(const SizedBox());
      gate.complete();
      await host.settle(tester);
      expect([
        for (final e in await diagnostics.entries()) '$e',
      ], contains(contains('attachment action failed: StateError')));
      await host.dispose(tester);
    });
  });
}
