// SPDX-License-Identifier: Apache-2.0

/// The save dialog of the audit export in the desktop app (docs/spec/01-product.md 5.2 A6;
/// brief M4-29; fn-permissions-audit-8): the same file panel as the channel export (M4-33),
/// writing straight into the file the person chose (on a phone into the temporary copy that the
/// system's dialog stores).
library;

import 'dart:async';
import 'dart:io';

import 'package:admin_ui/admin_ui.dart';

import '../files/file_ports.dart';

/// The [AuditSaveTarget] over the save dialog of [picker]: null when the person cancels,
/// else the chosen file. Throws [AuditNotSaved] when there is no place to write it.
///
/// Like the channel export (docs/decisions.d/AUD-PKG-P02-client-b.md, AUD-PKG-P02/14) the
/// bytes go into the chosen file itself, no `.part` file and no copy in the app's folder: the
/// macOS sandbox grants only the chosen file.
///
/// Example: `auditSaveTargetOf(ref.read(filePortsProvider).picker)`.
AuditSaveTarget auditSaveTargetOf(FilePicker picker) => (name) async {
  try {
    final target = await picker.saveTarget(name);
    return target == null ? null : FileAuditSaveFile(target);
  } on SaveFailed {
    throw const AuditNotSaved(cancelled: false);
  }
};

/// An [AuditSaveFile] that writes into [file]; [discard] deletes it.
final class FileAuditSaveFile implements AuditSaveFile {
  /// Creates the file; it is opened for writing on the first bytes.
  FileAuditSaveFile(this._target);

  final SaveTarget _target;

  /// The file to write.
  late final File file = File(_target.path);

  IOSink? _sink;

  IOSink get _open => _sink ??= file.openWrite();

  @override
  Future<void> addStream(Stream<List<int>> stream) => _open.addStream(stream);

  @override
  Future<void> close() async {
    final sink = _open;
    try {
      await sink.flush();
      await sink.close();
      if (!await _target.finish()) throw const AuditNotSaved(cancelled: true);
    } on SaveFailed {
      throw const AuditNotSaved(cancelled: false);
    } finally {
      await _target.dispose();
    }
  }

  @override
  Future<void> discard() async {
    try {
      await _sink?.close();
    } on Object {
      // The file is deleted next; a failed close changes nothing.
    }
    if (file.existsSync()) await file.delete();
    await _target.dispose();
  }
}
