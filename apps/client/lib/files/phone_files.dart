// SPDX-License-Identifier: Apache-2.0

/// Files that leave the app on a phone (docs/decisions.d/FIX-PHONE-SAVE-AS.md): a phone app
/// cannot write to a place the person names, so the bytes go into a private temporary copy
/// first and the system's own dialog stores or shares that copy.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart' show PlatformException;

import '../telemetry/diagnostic_log.dart' show diagnosticErrorCode;
import 'file_cache.dart';
import 'file_ports.dart';

/// The save and share dialogs of iOS and Android over the Pigeon channel of the runner.
///
/// One dialog at a time: a second request while one is open counts as cancelled. Every copy
/// lies in a folder of its own below `<temporary folder>/phone-files`, private to the app.
///
/// Example:
/// ```dart
/// final files = PhoneFiles(save: ios.saveFile, share: ios.shareFile, temporary: getTemporaryDirectory);
/// final ports = FilePorts(picker: files, opener: files);
/// ```
final class PhoneFiles implements FilePicker, FileOpener {
  /// Creates the dialogs: `save` stores and `share` shares the file at a path under its name;
  /// both throw a [PlatformException] `cancelled` when the person closed the dialog.
  ///
  /// With [keepShared] (Android, where the sheet ends before the other app has read the file)
  /// a shared copy stays until the next share or the next start; else it goes when the sheet
  /// closed. [log] receives the error code of a failed dialog, never a name or a path.
  PhoneFiles({
    required Future<void> Function(String path) save,
    required this._share,
    required this._temporary,
    this.keepShared = false,
    void Function(String line)? log,
  }) : _store = save,
       _log = log ?? ((_) {});

  final Future<void> Function(String path) _store;
  final Future<void> Function(String path) _share;
  final Future<Directory> Function() _temporary;
  final void Function(String line) _log;

  /// Whether a shared copy outlives the share sheet.
  final bool keepShared;

  bool _open = false;

  /// The cleanup of the start; a new copy waits for it, else it could go with the old ones.
  Future<void>? _cleanup;

  @override
  Future<List<PickedFile>> pickFiles() =>
      const SelectorFilePicker().pickFiles();

  @override
  Future<SaveTarget?> saveTarget(String suggestedName) async {
    try {
      return _PhoneSaveTarget(this, await _newFile('save', suggestedName));
    } on Object catch (e) {
      // No temporary folder, a full disk: a failed save like any other.
      _log('save copy failed: ${diagnosticErrorCode(e)}');
      throw const SaveFailed();
    }
  }

  /// Shares a copy of the file at [path], so the person chooses what happens with it; true
  /// also when they closed the sheet.
  @override
  Future<bool> open(String path) async {
    await _dialog('share', () async {
      if (keepShared) await _delete(await _folder('share'));
      final name = path.split(Platform.pathSeparator).last;
      final copy = await _newFile('share', name);
      try {
        await File(path).copy(copy.path);
        await _share(copy.path);
      } on Object {
        await _delete(copy.parent);
        rethrow;
      }
      if (!keepShared) await _delete(copy.parent);
    });
    return true;
  }

  /// Deletes the copies an earlier run left when the system ended it; called at the start.
  Future<void> deleteLeftovers() => _cleanup = _deleteLeftovers();

  Future<void> _deleteLeftovers() async {
    try {
      await _delete(await _folder('save'));
      await _delete(await _folder('share'));
    } on Object catch (e) {
      _log('leftovers not deleted: ${diagnosticErrorCode(e)}');
    }
  }

  /// Runs [show]; false when the person cancelled or another dialog is open.
  Future<bool> _dialog(String kind, Future<void> Function() show) async {
    if (_open) return false;
    _open = true;
    try {
      await show();
      return true;
    } on Object catch (e) {
      if (e is PlatformException && e.code == 'cancelled') return false;
      _log('$kind dialog failed: ${diagnosticErrorCode(e)}');
      throw const SaveFailed();
    } finally {
      _open = false;
    }
  }

  Future<Directory> _folder(String kind) async => Directory(
    [
      (await _temporary()).path,
      'phone-files',
      kind,
    ].join(Platform.pathSeparator),
  );

  /// A path for [name] in a new folder; always one segment of at most 255 bytes.
  Future<File> _newFile(String kind, String name) async {
    await _cleanup;
    final parent = await (await _folder(kind)).create(recursive: true);
    final folder = await parent.createTemp();
    return File(
      '${folder.path}${Platform.pathSeparator}'
      '${_shortened(FileCache.safeFileName(name))}',
    );
  }

  /// [name] with at most 255 UTF-8 bytes, the limit of both file systems; the cut is before
  /// the extension.
  static String _shortened(String name) {
    const limit = 255;
    if (utf8.encode(name).length <= limit) return name;
    final dot = name.lastIndexOf('.');
    final tail = dot > 0 ? name.substring(dot) : '';
    final extension = utf8.encode(tail).length <= 32 ? tail : '';
    var size = utf8.encode(extension).length;
    final stem = StringBuffer();
    for (final rune in name.runes) {
      final char = String.fromCharCode(rune);
      size += utf8.encode(char).length;
      if (size > limit) break;
      stem.write(char);
    }
    return '$stem$extension';
  }

  Future<void> _delete(Directory folder) async {
    try {
      if (folder.existsSync()) await folder.delete(recursive: true);
    } on FileSystemException catch (e) {
      _log('temporary copy not deleted: ${diagnosticErrorCode(e)}');
    }
  }
}

final class _PhoneSaveTarget extends SaveTarget {
  _PhoneSaveTarget(this._files, this._file) : super(_file.path);

  final PhoneFiles _files;
  final File _file;

  @override
  Future<bool> finish() =>
      _files._dialog('save', () => _files._store(_file.path));

  @override
  Future<void> dispose() => _files._delete(_file.parent);
}
