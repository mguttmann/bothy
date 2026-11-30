// SPDX-License-Identifier: Apache-2.0

// The local diagnostic log (15 16.1; client-shell-3, client-chat-11): bounded in memory and on
// disk with one rotation, content-free (no URL, path, address, quoted text, token or error
// text), error codes and the first frame of the app's code, and the export.

import 'dart:io';

import 'package:client/telemetry/diagnostic_log.dart';
import 'package:dio/dio.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter_test/flutter_test.dart';

void main() {
  final at = DateTime.utc(2026, 11, 30, 10);

  group('scrubDiagnostic', () {
    test('removes URLs, e-mail addresses, paths, quoted texts and tokens', () {
      const uuid = '01936a2e-7c4b-7f00-8a00-0123456789ab';
      final line = scrubDiagnostic(
        'refresh failed: https://chat.example.com/api?t=secret '
        'for alex@example.com in /home/alex/.local/x.db and '
        r'C:\Users\Sam\AppData\x.db, text "Hi Robin", '
        'instance $uuid token bothy_pvw_A1b2C3d4E5f6G7h8I9 '
        'hash deadbeefcafe0123',
      );
      for (final secret in [
        'example.com',
        'secret',
        'alex',
        'Sam',
        'Robin',
        uuid,
        'bothy_pvw',
        'deadbeefcafe0123',
      ]) {
        expect(line, isNot(contains(secret)), reason: secret);
      }
      expect(line, startsWith('refresh failed: <url>'));
    });

    test('keeps step names and codes and cuts long lines', () {
      expect(
        scrubDiagnostic(
          'push: registration failed (PlatformException(keychain_unavailable))',
        ),
        'push: registration failed (PlatformException(keychain_unavailable))',
      );
      expect(
        scrubDiagnostic('closed: 4012 client.push.fetch_timeout'),
        'closed: 4012 client.push.fetch_timeout',
      );
      expect(
        scrubDiagnostic('step ' * 100).length,
        lessThanOrEqualTo(diagnosticCodeLimit),
      );
    });
  });

  test('error codes name the type and a fixed code, never the message', () {
    expect(
      diagnosticErrorCode(
        PlatformException(code: 'unavailable', message: 'Alex said no'),
      ),
      'PlatformException(unavailable)',
    );
    final dio = DioException(
      requestOptions: RequestOptions(path: 'https://chat.example.com/x'),
      response: Response(
        requestOptions: RequestOptions(path: '/x'),
        statusCode: 503,
      ),
      type: DioExceptionType.badResponse,
      message: 'token abc',
    );
    expect(diagnosticErrorCode(dio), 'DioException(badResponse 503)');
    expect(diagnosticErrorCode(StateError('Hi Robin')), 'StateError');
  });

  test('the location is the first package frame, without values', () {
    final stack = StackTrace.fromString(
      '#0      _rootRun (dart:async/zone.dart:1525:13)\n'
      '#1      Foo.bar (package:client/app/bootstrap.dart:612:7)\n'
      '#2      main (package:client/main.dart:40:3)\n',
    );
    expect(diagnosticLocation(stack), 'package:client/app/bootstrap.dart:612');
    expect(diagnosticLocation(StackTrace.fromString('*** *** ***')), isNull);
    expect(diagnosticLocation(null), isNull);
  });

  test('the memory log keeps the newest entries up to its limit', () async {
    final log = MemoryDiagnosticLog(clock: () => at);
    for (var i = 0; i < DiagnosticLog.memoryLimit + 25; i++) {
      log.record('sync', 'step $i');
    }
    final entries = await log.entries();
    expect(entries, hasLength(DiagnosticLog.memoryLimit));
    expect(entries.first.code, 'step 25');
    expect(entries.last.code, 'step ${DiagnosticLog.memoryLimit + 24}');
  });

  test('error() records the step, the code and the location only', () async {
    final log = MemoryDiagnosticLog(clock: () => at);
    log.error(
      'onboarding',
      StateError('the keychain of alex@example.com'),
      StackTrace.fromString('#0 x (package:client/onboarding/a.dart:9:1)'),
      'open failed',
    );
    final entry = (await log.entries()).single;
    expect(entry.category, 'onboarding');
    expect(entry.code, 'open failed: StateError');
    expect(entry.location, 'package:client/onboarding/a.dart:9');
    expect(entry.time, at);
    expect(
      await log.export(header: 'Team Chat 1.0.0 macos'),
      'Team Chat 1.0.0 macos\n'
      '2026-11-30T10:00:00.000Z onboarding open failed: StateError '
      '@ package:client/onboarding/a.dart:9',
    );
  });

  group('FileDiagnosticLog', () {
    late Directory dir;
    setUp(() => dir = Directory.systemTemp.createTempSync('diag'));
    tearDown(() => dir.deleteSync(recursive: true));

    test('the bounds are those of 15 16.1', () {
      expect(FileDiagnosticLog(dir).fileLimit, 128 * 1024);
      expect(DiagnosticLog.memoryLimit, 200);
      expect(diagnosticCodeLimit, 160);
    });

    test('writes JSON lines, rotates once and stays bounded', () async {
      final log = FileDiagnosticLog(dir, fileLimit: 1024, clock: () => at);
      for (var i = 0; i < 100; i++) {
        log.record('sync', 'connect failed: SocketException $i');
      }
      await log.flush();
      expect(log.current.existsSync(), isTrue);
      expect(log.previous.existsSync(), isTrue);
      expect(log.current.lengthSync(), lessThanOrEqualTo(1024));
      expect(log.previous.lengthSync(), lessThanOrEqualTo(1024));
      final files = dir.listSync().whereType<File>().toList();
      expect(files, hasLength(2), reason: 'one current and one rotated file');
      final entries = await log.entries();
      expect(entries.last.code, 'connect failed: SocketException 99');
      expect(entries.length, lessThan(100), reason: 'the oldest are gone');

      // A new process reads what the last one wrote.
      final reopened = FileDiagnosticLog(dir, fileLimit: 1024);
      expect(
        (await reopened.entries()).last.code,
        'connect failed: SocketException 99',
      );
    });

    test('the file holds no content of the line', () async {
      final log = FileDiagnosticLog(dir, clock: () => at);
      log.sink('auth')(
        'auth: refresh failed https://chat.example.com/?token=abc for Alex',
      );
      await log.flush();
      final raw = log.current.readAsStringSync();
      expect(raw, isNot(contains('example.com')));
      expect(raw, isNot(contains('token=abc')));
      expect(raw, contains('"c":"auth"'));
    });

    test(
      'a folder that cannot be written keeps the entries in memory',
      () async {
        final blocker = File('${dir.path}/blocked')..writeAsStringSync('x');
        final log = FileDiagnosticLog(Directory(blocker.path), clock: () => at);
        log.record('app', 'StateError');
        await log.flush();
        expect([for (final e in await log.entries()) e.code], ['StateError']);
      },
    );
  });
}
