// SPDX-License-Identifier: Apache-2.0

/// The save dialog of the audit export in the desktop app (docs/spec/01-product.md 5.2 A6;
/// brief M4-29; fn-permissions-audit-8): the same file panel as the channel export (M4-33),
/// writing straight into the file the person chose.
library;

import 'dart:async';
import 'dart:io';

import 'package:admin_ui/admin_ui.dart';

import '../files/file_ports.dart';

/// The [AuditSaveTarget] over the save dialog of [picker]: null when the person cancels,
/// else the chosen file.
///
/// Like the channel export (docs/decisions.d/AUD-PKG-P02-client-b.md, AUD-PKG-P02/14) the
/// bytes go into the chosen file itself, no `.part` file and no copy in the app's folder: the
/// macOS sandbox grants only the chosen file.
///
/// Example: `auditSaveTargetOf(ref.read(filePortsProvider).picker)`.
AuditSaveTarget auditSaveTargetOf(FilePicker picker) => (name) async {
  final path = await picker.saveLocation(name);
  return path == null ? null : FileAuditSaveFile(File(path));
};

/// An [AuditSaveFile] that writes into [file]; [discard] deletes it.
final class FileAuditSaveFile implements AuditSaveFile {
  /// Creates the file; it is opened for writing on the first bytes.
  FileAuditSaveFile(this.file);

  /// The chosen file.
  final File file;

  IOSink? _sink;

  IOSink get _open => _sink ??= file.openWrite();

  @override
  Future<void> addStream(Stream<List<int>> stream) => _open.addStream(stream);

  @override
  Future<void> close() async {
    final sink = _open;
    await sink.flush();
    await sink.close();
  }

  @override
  Future<void> discard() async {
    try {
      await _sink?.close();
    } on Object {
      // The file is deleted next; a failed close changes nothing.
    }
    if (file.existsSync()) await file.delete();
  }
}
