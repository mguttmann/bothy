// SPDX-License-Identifier: Apache-2.0

/// The local diagnostic log of the app (docs/spec/15-client-architecture.md 16.1): a bounded,
/// content-free record of failures that a release build keeps on the device, so a support case
/// ("push does not arrive", "the keychain is unavailable") can be explained without a crash
/// target. Nothing leaves the device unless the person copies the export (Settings, About).
library;

import 'dart:async';
import 'dart:collection';
import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart' show DioException;
import 'package:flutter/services.dart' show PlatformException;

/// One entry: when, the area, the code of what happened and where in the code.
///
/// [code] passed [scrubDiagnostic], so it carries no URL, path, address, quoted text or
/// identifier; [location] is a library and a line, never a value.
final class DiagnosticEntry {
  /// Creates the entry.
  const DiagnosticEntry({
    required this.time,
    required this.category,
    required this.code,
    this.location,
  });

  /// Reads an entry of [toJson]; null for a line that is not one.
  static DiagnosticEntry? fromJson(Object? json) {
    if (json is! Map<String, Object?>) return null;
    final t = json['t'];
    final c = json['c'];
    final e = json['e'];
    final at = json['at'];
    if (t is! String || c is! String || e is! String) return null;
    final time = DateTime.tryParse(t);
    if (time == null) return null;
    return DiagnosticEntry(
      time: time,
      category: c,
      code: e,
      location: at is String ? at : null,
    );
  }

  /// The time in UTC.
  final DateTime time;

  /// The area, one of [DiagnosticLog.categories].
  final String category;

  /// The scrubbed code: the step and the error type or code.
  final String code;

  /// `package:<library>.dart:<line>` of the first frame of the app's code, or null.
  final String? location;

  /// The entry as one JSON object of the log file.
  Map<String, Object?> toJson() => {
    't': time.toUtc().toIso8601String(),
    'c': category,
    'e': code,
    if (location != null) 'at': location,
  };

  /// One line of the export.
  @override
  String toString() =>
      '${time.toUtc().toIso8601String()} $category $code'
      '${location == null ? '' : ' @ $location'}';
}

/// The longest [DiagnosticEntry.code] after [scrubDiagnostic]; the rest is cut.
const int diagnosticCodeLimit = 160;

final RegExp _url = RegExp(r'[a-zA-Z][a-zA-Z0-9+.-]*://\S+');
final RegExp _email = RegExp(r'\S+@\S+\.\S+');
final RegExp _quoted = RegExp(r'"[^"]*"');
final RegExp _path = RegExp(
  r'(?:[A-Za-z]:\\|~/|/)(?:[^\s/\\]+[/\\])+[^\s/\\)]*',
);
final RegExp _opaque = RegExp(r'[A-Za-z0-9_+/=.\-]{20,}');
final RegExp _hex = RegExp(r'\b[0-9a-fA-F]{12,}\b');

/// Removes what could be content from a log line: URLs, e-mail addresses, file paths, quoted
/// texts in double quotes, identifiers and tokens (a run of 20 or more letters, digits and token
/// signs that holds a digit or is 40 long, and hex runs of 12 or more), then cuts it to
/// [diagnosticCodeLimit]. Plain words and codes such as `keychain_unavailable` stay.
///
/// The sources of the lines already promise no content (step names, error types and codes);
/// this is the second fence, so an error text that slipped into a line stays out of the file.
///
/// Example:
/// ```dart
/// scrubDiagnostic('refresh failed: https://alex.example.com/x?t=abc');
/// // 'refresh failed: <url>'
/// ```
String scrubDiagnostic(String line) {
  var s = line
      .replaceAll(_url, '<url>')
      .replaceAll(_email, '<email>')
      .replaceAll(_quoted, '<text>')
      .replaceAll(_path, '<path>')
      .replaceAllMapped(
        _opaque,
        (m) => m[0]!.contains(RegExp('[0-9]')) || m[0]!.length >= 40
            ? '<id>'
            : m[0]!,
      )
      .replaceAll(_hex, '<id>')
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();
  if (s.length > diagnosticCodeLimit) s = s.substring(0, diagnosticCodeLimit);
  return s;
}

/// The code of [error] without its text: the type, and for a platform or HTTP error its fixed
/// code or status (`PlatformException(keychain_unavailable)`, `DioException(badResponse 503)`).
String diagnosticErrorCode(Object error) => switch (error) {
  PlatformException(:final code) => 'PlatformException($code)',
  DioException(:final type, :final response) =>
    'DioException(${type.name}'
        '${response?.statusCode == null ? '' : ' ${response!.statusCode}'})',
  _ => '${error.runtimeType}',
};

final RegExp _frame = RegExp(r'(package:[\w./-]+\.dart)[: ](\d+)');

/// The first frame of [stack] in a package (`package:client/main.dart:12`), or null when the
/// trace has none (an obfuscated or empty trace).
String? diagnosticLocation(StackTrace? stack) {
  if (stack == null) return null;
  for (final line in stack.toString().split('\n')) {
    final m = _frame.firstMatch(line);
    if (m != null) return '${m.group(1)}:${m.group(2)}';
  }
  return null;
}

/// The local diagnostic log (15 16.1).
///
/// Example:
/// ```dart
/// final log = MemoryDiagnosticLog();
/// final push = log.sink('push');
/// push('push: settings failed (PlatformException)');
/// log.error('app', StateError('x'), StackTrace.current);
/// print(await log.export());
/// ```
abstract base class DiagnosticLog {
  /// Creates the log; [clock] gives the time of each entry.
  DiagnosticLog({DateTime Function()? clock}) : _clock = clock ?? DateTime.now;

  final DateTime Function() _clock;

  /// The areas the app records under.
  static const Set<String> categories = {
    'app',
    'flutter',
    'auth',
    'sync',
    'push',
    'share',
    'notifications',
    'telemetry',
    'secure_store',
    'database_key',
    'discovery',
    'onboarding',
    'bootstrap',
  };

  /// The entries a new export holds at most from memory; older ones come from the file.
  static const int memoryLimit = 200;

  /// Keeps [entry]; never throws.
  void add(DiagnosticEntry entry);

  /// The entries in order, oldest first.
  Future<List<DiagnosticEntry>> entries();

  /// Records [code] under [category] at [location]; [code] is scrubbed.
  void record(String category, String code, {String? location}) => add(
    DiagnosticEntry(
      time: _clock().toUtc(),
      category: category,
      code: scrubDiagnostic(code),
      location: location,
    ),
  );

  /// Records [error] of [category]: [step] (if given), its [diagnosticErrorCode] and the first
  /// frame of [stack], never the text of the error.
  void error(
    String category,
    Object error, [
    StackTrace? stack,
    String? step,
  ]) => record(
    category,
    step == null
        ? diagnosticErrorCode(error)
        : '$step: ${diagnosticErrorCode(error)}',
    location: diagnosticLocation(stack),
  );

  /// A line sink for a `log` or `logHook` parameter that records under [category].
  void Function(String line) sink(String category) =>
      (line) => record(category, line);

  /// The text of "Copy diagnostics": a header with [header] and one line per entry.
  Future<String> export({String header = ''}) async {
    final lines = [for (final e in await entries()) e.toString()];
    return [if (header.isNotEmpty) header, ...lines].join('\n');
  }
}

/// A [DiagnosticLog] in memory only, the last [DiagnosticLog.memoryLimit] entries: tests and
/// builds without a writable folder.
final class MemoryDiagnosticLog extends DiagnosticLog {
  /// Creates the log.
  MemoryDiagnosticLog({super.clock});

  final Queue<DiagnosticEntry> _ring = Queue<DiagnosticEntry>();

  @override
  void add(DiagnosticEntry entry) {
    _ring.addLast(entry);
    while (_ring.length > DiagnosticLog.memoryLimit) {
      _ring.removeFirst();
    }
  }

  @override
  Future<List<DiagnosticEntry>> entries() async => List.of(_ring);
}

/// A [DiagnosticLog] in the app support folder: `diagnostics.log` holds one JSON object per
/// line and is moved to `diagnostics.1.log` once it passes [fileLimit] bytes, so the two files
/// together never hold more than about twice [fileLimit]. Writes run one after the other; a
/// failed write is passed over (the log never breaks the app) and the entry stays in memory.
final class FileDiagnosticLog extends DiagnosticLog {
  /// Creates the log in [folder] (created at the first write).
  FileDiagnosticLog(this.folder, {this.fileLimit = 128 * 1024, super.clock});

  /// The folder of the two files.
  final Directory folder;

  /// The size at which the current file is rotated.
  final int fileLimit;

  final MemoryDiagnosticLog _recent = MemoryDiagnosticLog();
  Future<void> _writes = Future<void>.value();
  int? _size;

  /// The current file.
  File get current =>
      File('${folder.path}${Platform.pathSeparator}diagnostics.log');

  /// The rotated file.
  File get previous =>
      File('${folder.path}${Platform.pathSeparator}diagnostics.1.log');

  @override
  void add(DiagnosticEntry entry) {
    _recent.add(entry);
    _writes = _writes.then((_) => _append(entry)).catchError((Object _) {});
  }

  /// Waits for the writes started so far.
  Future<void> flush() => _writes;

  Future<void> _append(DiagnosticEntry entry) async {
    final line = '${jsonEncode(entry.toJson())}\n';
    var size = _size;
    if (size == null) {
      await folder.create(recursive: true);
      size = await current.exists() ? await current.length() : 0;
    }
    if (size + line.length > fileLimit && size > 0) {
      if (await previous.exists()) await previous.delete();
      await current.rename(previous.path);
      size = 0;
    }
    await current.writeAsString(line, mode: FileMode.append, flush: true);
    _size = size + utf8.encode(line).length;
  }

  @override
  Future<List<DiagnosticEntry>> entries() async {
    await flush();
    final found = <DiagnosticEntry>[];
    try {
      for (final file in [previous, current]) {
        if (!await file.exists()) continue;
        for (final line in await file.readAsLines()) {
          final Object? json;
          try {
            json = jsonDecode(line);
          } on FormatException {
            continue;
          }
          final entry = DiagnosticEntry.fromJson(json);
          if (entry != null) found.add(entry);
        }
      }
    } on FileSystemException {
      return _recent.entries();
    }
    return found.isEmpty ? _recent.entries() : found;
  }
}
