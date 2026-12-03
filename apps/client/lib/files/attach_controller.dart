// SPDX-License-Identifier: Apache-2.0

/// Attaching files in the composer (brief M4-22 Scope and Design note 2; 15 14, 04 13.2): the
/// attachment button, drag and drop and paste hand files to [AttachController], which checks
/// the size against `file_max_upload_bytes` and the count against `message_max_attachments`
/// before anything is written, and puts one upload entry per file into the outbox, before the
/// message that will attach it. The composer of a new chat stages its files instead and writes
/// their upload entries with the post on the send (FEAT-NEW-CHAT-ATTACH, ruling FNCA/2).
/// [AttachDropTarget] and [AttachPasteShortcut] are the drop area and the paste key of the
/// composer.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:desktop_drop/desktop_drop.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../voice/recorder.dart';
import 'file_cache.dart';
import 'file_ports.dart';
import 'pasted_image.dart';
import 'upload_executor.dart';
import 'upload_planner.dart';

/// Why files were refused before any entry was written.
sealed class AttachRefusal {
  const AttachRefusal();
}

/// [name] is larger than `file_max_upload_bytes` ([limitBytes]).
final class FileTooLarge extends AttachRefusal {
  /// Creates the refusal.
  const FileTooLarge(this.name, this.limitBytes);

  /// The file name (a foreign name).
  final String name;

  /// The limit in bytes.
  final int limitBytes;
}

/// More than `message_max_attachments` ([limit]) files for one message.
final class TooManyFiles extends AttachRefusal {
  /// Creates the refusal.
  const TooManyFiles(this.limit);

  /// The limit.
  final int limit;
}

/// [name] cannot be read, or is empty (12 3.1: `size_bytes` from 1).
final class FileUnreadable extends AttachRefusal {
  /// Creates the refusal.
  const FileUnreadable(this.name);

  /// The file name.
  final String name;
}

/// [count] files of the stored draft are no longer on the server (deleted after
/// `file.unattached_ttl`, or by another device), so their chips were dropped (V3-89).
final class FilesGone extends AttachRefusal {
  /// Creates the notice.
  const FilesGone(this.count);

  /// How many chips were dropped, at least 1.
  final int count;
}

/// What the server says about a file of a stored draft that this device has no copy of
/// (`getFile`, 12 2): its name, size and type for the chip.
final class DraftFile {
  /// Creates the description.
  const DraftFile({
    required this.name,
    required this.sizeBytes,
    required this.mimeType,
  });

  /// The file name (a foreign name).
  final String name;

  /// The size in bytes.
  final int sizeBytes;

  /// The type the server detected.
  final String mimeType;
}

/// Reads the description of the file [fileId] of a stored draft from the server; null when the
/// server no longer has it for the person (`404`), so the chip goes. Any other failure throws,
/// and the chip is shown with what the device knows.
typedef DescribeDraftFile = Future<DraftFile?> Function(String fileId);

/// A file attached in the composer: its upload entry is in the outbox, or it is staged until the
/// send ([entryId] null; the first message of a new post, FNCA/2), or its upload was confirmed
/// before the composer was restored from the draft ([entryId] null, [fileId] set; V3-89).
final class PendingAttachment {
  /// Creates the attachment.
  const PendingAttachment({
    required this.key,
    required this.entryId,
    required this.name,
    required this.sizeBytes,
    required this.path,
    required this.mimeType,
    this.pastedText,
    this.fileId,
    this.fromDraft = false,
  });

  /// The attachment key: the message's slot `file:<key>` and the upload's `attachment_key`.
  final String key;

  /// The upload entry (a new one after "Upload again"), or null while the file is staged.
  final String? entryId;

  /// The file name.
  final String name;

  /// The size.
  final int sizeBytes;

  /// The local file; the preview before sending shows it (15 14). Empty for a file of a stored
  /// draft that another device attached: this device has no copy of it.
  final String path;

  /// Whether this device has the local copy [path]; "Upload again" after `409
  /// file_not_attachable` reads it (V3-89).
  bool get hasCopy => path.isNotEmpty;

  /// The file of the confirmed upload when the chip was restored from a stored draft, or null;
  /// a chip of this run takes it from the upload progress.
  final String? fileId;

  /// Whether the chip came back because the stored draft named its file; such a chip goes
  /// again when the stored draft no longer names it (`AttachController.forgetRestored`).
  final bool fromDraft;

  /// A copy marked as restored from the stored draft.
  PendingAttachment asFromDraft() => PendingAttachment(
    key: key,
    entryId: entryId,
    name: name,
    sizeBytes: sizeBytes,
    path: path,
    mimeType: mimeType,
    pastedText: pastedText,
    fileId: fileId,
    fromDraft: true,
  );

  /// The declared type.
  final String mimeType;

  /// The text the person pasted when a long paste became this file (M4-47), kept so "Insert
  /// as text" can put it back after the upload deleted the file; null for any other file.
  final String? pastedText;

  /// A copy with [entryId].
  PendingAttachment withEntry(String entryId) => PendingAttachment(
    key: key,
    entryId: entryId,
    name: name,
    sizeBytes: sizeBytes,
    path: path,
    mimeType: mimeType,
    pastedText: pastedText,
    fileId: fileId,
    fromDraft: fromDraft,
  );
}

/// The type the note next to the local copy [path] names, or null without a note (the type is
/// then guessed from the name again).
String? noteMimeType(String path) {
  try {
    final note = File(
      '${File(path).parent.path}${Platform.pathSeparator}$attachmentNoteName',
    );
    if (!note.existsSync()) return null;
    final json = jsonDecode(note.readAsStringSync());
    final type = json is Map ? json['mime_type'] : null;
    return type is String && type.isNotEmpty ? type : null;
  } on FileSystemException {
    return null;
  } on FormatException {
    return null;
  }
}

/// The attachments of the composer of [thread] in [channel]; without a thread, of the first
/// message of a new post in the forum [channel] (M4-47).
///
/// With a staging folder ([stages], the new chat view, FEAT-NEW-CHAT-ATTACH ruling FNCA/2) the
/// files pass the same checks and are copied into that folder, but no upload entry is written:
/// nothing reaches the outbox or the server before the send, [remove] only deletes the copy, and
/// [takeStaged] moves the copies into the outgoing folder and hands the upload entries to the
/// caller, who writes them with the post in one batch.
///
/// Example:
/// ```dart
/// final attach = AttachController(thread: t, channel: c, outbox: engine.outbox,
///     progress: uploads, newKey: () => ids.next());
/// if (await attach.add(picked)) composer.focus();
/// await actions.send(t, text, attachments: attach.take());
/// ```
final class AttachController extends ChangeNotifier {
  /// Creates the controller; [newKey] makes the attachment keys, [limits] are the instance's
  /// (null while unknown: the server checks then), and `staging` is the folder the files of a
  /// new post wait in until the send (null: every file goes to the outbox at once).
  ///
  /// A composer of a thread keeps the local copies of its files after their upload until the
  /// message that carries them is confirmed (V3-89): [restore] puts the chips of the stored
  /// draft and of the upload entries of [_dao] back, and "Upload again" after `409
  /// file_not_attachable` reads the copy. [_describe] names a file of the draft that this device
  /// has no copy of.
  AttachController({
    required this.thread,
    required this.channel,
    required this._outbox,
    required this._progress,
    required this._newKey,
    required this._outgoing,
    this.limits,
    this._staging,
    this._dao,
    this._describe,
  }) {
    _progress.addListener(_onProgress);
  }

  final OutboxDao? _dao;
  final DescribeDraftFile? _describe;

  /// Whether the composer keeps the copies of its files after the upload and restores from
  /// the draft: a thread's composer, not the staging one of a new post (FNCA/2).
  bool get _keepsCopies => thread != null && !stages;

  /// The thread, or null for the first message of a new post.
  final ThreadId? thread;

  /// Its channel.
  final ChannelId channel;

  final Outbox _outbox;
  final UploadProgress _progress;
  final String Function() _newKey;

  /// The folder the attached files are copied into: the upload reads the copy, so it can
  /// resume after a restart without the original (a sandboxed macOS app loses access to a
  /// picked file when it quits) and a later change of the original never mixes two versions.
  final Future<Directory> Function() _outgoing;

  /// The folder the files of a new post wait in until the send, or null (FNCA/2).
  final Future<Directory> Function()? _staging;

  /// Whether the files are staged until the send instead of written to the outbox at once.
  bool get stages => _staging != null;

  /// The prepared upload of each staged file, by attachment key.
  final Map<String, UploadSource> _staged = {};

  /// The folder the copy of a file goes to: the staging folder or the outgoing folder.
  Future<Directory> _copies() => (_staging ?? _outgoing)();

  /// The limits of the instance (D-W-115), or null.
  InstanceLimits? limits;

  final List<PendingAttachment> _items = [];

  /// The refusal of the last [add], or null.
  AttachRefusal? refusal;

  /// Whether files are dragged over the composer.
  bool get dragging => _dragging;
  bool _dragging = false;

  /// Shows or hides the drop hint while files are dragged over the composer.
  void setDragging(bool value) {
    if (value == _dragging) return;
    _dragging = value;
    notifyListeners();
  }

  /// The attachments in their order.
  List<PendingAttachment> get attachments => List.unmodifiable(_items);

  /// The file of the confirmed upload of [a], or null while it uploads.
  String? fileIdOf(PendingAttachment a) =>
      a.fileId ?? _progress.completedFileOf(a.key);

  /// The files of the attachments whose upload is confirmed, in their order: what the draft
  /// names (`file_ids`, V3-89).
  List<String> get fileIds => [for (final a in _items) ?fileIdOf(a)];

  /// The keys whose confirmed upload this controller has seen.
  final Set<String> _confirmed = {};

  /// Follows the upload progress: an upload of an attachment that is confirmed changes
  /// [fileIds], so the listeners hear of it (the composer writes the draft again). The note of
  /// its local copy is written by the upload itself ([UploadOps], `keep_copy`), also while no
  /// composer of the thread is open.
  void _onProgress() {
    var changed = false;
    for (final a in _items) {
      if (a.fileId != null || _confirmed.contains(a.key)) continue;
      if (_progress.completedFileOf(a.key) == null) continue;
      _confirmed.add(a.key);
      changed = true;
    }
    if (changed) notifyListeners();
  }

  @override
  void dispose() {
    _progress.removeListener(_onProgress);
    super.dispose();
  }

  /// How many more files this message takes under `message_max_attachments`, or null while the
  /// limits are unknown (the server checks then).
  int? get freeSlots {
    final maxCount = limits?.messageMaxAttachments;
    if (maxCount == null) return null;
    final free = maxCount - _items.length;
    return free < 0 ? 0 : free;
  }

  /// Whether one more file fits; when none does, [refusal] becomes [TooManyFiles] as an [add]
  /// over the limit would set it, so a picker need not open for files that would be refused.
  bool hasRoom() {
    final maxCount = limits?.messageMaxAttachments;
    if (maxCount == null || _items.length < maxCount) return true;
    return _refuse(TooManyFiles(maxCount));
  }

  /// The end of the last [add] or [addText]; the next one waits for it, so two at once (a drop
  /// and a paste) never both pass the count check before either appended its files.
  Future<void> _adding = Future.value();

  Future<bool> _serial(Future<bool> Function() step) {
    final next = _adding.then((_) => step());
    _adding = next.then<void>((_) {}, onError: (Object _) {});
    return next;
  }

  /// Attaches [files]: refuses all of them with [refusal] when one is over a limit or cannot
  /// be read, before any entry is written (15 14, 04 13.2); otherwise writes one upload entry
  /// per file and returns true. All or none: when a copy fails after earlier files of the same
  /// call were attached, those are removed again. Calls run one after another.
  Future<bool> add(List<PickedFile> files) => _serial(() => _add(files));

  Future<bool> _add(List<PickedFile> files) async {
    refusal = null;
    if (files.isEmpty) return false;
    final maxCount = limits?.messageMaxAttachments;
    if (maxCount != null && _items.length + files.length > maxCount) {
      return _refuse(TooManyFiles(maxCount), files);
    }
    final maxBytes = limits?.fileMaxUploadBytes;
    for (final f in files) {
      int size;
      try {
        size = await File(f.path).length();
      } on FileSystemException {
        return _refuse(FileUnreadable(f.name), files);
      }
      if (size < 1) return _refuse(FileUnreadable(f.name), files);
      if (maxBytes != null && size > maxBytes) {
        return _refuse(FileTooLarge(f.name, maxBytes), files);
      }
    }
    final added = <String>[];
    for (final f in files) {
      final key = _newKey();
      final UploadSource source;
      Directory? folder;
      try {
        final dir = folder = Directory(
          '${(await _copies()).path}${Platform.pathSeparator}$key',
        );
        await dir.create(recursive: true);
        final copy = await File(f.path).copy(
          '${dir.path}${Platform.pathSeparator}${FileCache.safeFileName(f.name)}',
        );
        if (f.owned) await File(f.path).delete();
        source = await prepareUpload(copy.path, name: f.name);
      } on FileSystemException {
        // All or none: the files of this call attached so far go again, with their copies.
        if (folder != null) await _deleteFolder(folder);
        for (final done in added) {
          await remove(done);
        }
        return _refuse(FileUnreadable(f.name), files);
      }
      final PendingAttachment held;
      try {
        held = await _hold(source, key: key);
      } on Object {
        // The outbox refused the entry: the files of this call go again before the error.
        await _deleteFolder(folder);
        for (final done in added) {
          await remove(done);
        }
        rethrow;
      }
      _items.add(held);
      added.add(key);
      notifyListeners();
    }
    return true;
  }

  static Future<void> _deleteFolder(Directory dir) async {
    try {
      if (dir.existsSync()) await dir.delete(recursive: true);
    } on FileSystemException {
      // A copy that cannot be deleted now goes with the instance folder (D-M4-22-5).
    }
  }

  /// Attaches [content] as a text file [name] the app writes itself (M4-47: a long paste, or
  /// the rest of a draft over `message_max_content_bytes`), declared as [mimeType];
  /// [pastedText] is kept on the attachment for "Insert as text". Refuses like [add] (count,
  /// size) before anything is written and returns false then. Runs after an [add] or
  /// [addText] that is under way.
  Future<bool> addText(
    String name,
    String content, {
    required String mimeType,
    String? pastedText,
  }) => _serial(
    () => _addText(name, content, mimeType: mimeType, pastedText: pastedText),
  );

  Future<bool> _addText(
    String name,
    String content, {
    required String mimeType,
    String? pastedText,
  }) async {
    refusal = null;
    final maxCount = limits?.messageMaxAttachments;
    if (maxCount != null && _items.length + 1 > maxCount) {
      return _refuse(TooManyFiles(maxCount));
    }
    final bytes = utf8.encode(content);
    if (bytes.isEmpty) return _refuse(FileUnreadable(name));
    final maxBytes = limits?.fileMaxUploadBytes;
    if (maxBytes != null && bytes.length > maxBytes) {
      return _refuse(FileTooLarge(name, maxBytes));
    }
    final key = _newKey();
    final UploadSource source;
    try {
      final dir = Directory(
        '${(await _copies()).path}${Platform.pathSeparator}$key',
      );
      await dir.create(recursive: true);
      final file = File(
        '${dir.path}${Platform.pathSeparator}${FileCache.safeFileName(name)}',
      );
      await file.writeAsBytes(bytes, flush: true);
      source = await prepareUpload(file.path, name: name, mimeType: mimeType);
    } on FileSystemException {
      return _refuse(FileUnreadable(name));
    }
    final item = await _hold(source, key: key, pastedText: pastedText);
    _items.add(
      pastedText == null
          ? item
          : PendingAttachment(
              key: item.key,
              entryId: item.entryId,
              name: item.name,
              sizeBytes: item.sizeBytes,
              path: item.path,
              mimeType: item.mimeType,
              pastedText: pastedText,
            ),
    );
    notifyListeners();
    return true;
  }

  /// Keeps the copy [source] of attachment [key]: staged until the send, or as an upload entry
  /// in the outbox at once.
  Future<PendingAttachment> _hold(
    UploadSource source, {
    required String key,
    String? pastedText,
  }) async {
    // A thread's composer keeps the copy until its message is confirmed (V3-89).
    if (!stages) {
      return _enqueue(
        source,
        key: key,
        owned: !_keepsCopies,
        keepCopy: _keepsCopies,
        pastedText: pastedText,
      );
    }
    _staged[key] = source;
    return PendingAttachment(
      key: key,
      entryId: null,
      name: source.name,
      sizeBytes: source.sizeBytes,
      path: source.path,
      mimeType: source.mimeType,
    );
  }

  Future<PendingAttachment> _enqueue(
    UploadSource source, {
    String? key,
    bool owned = false,
    bool keepCopy = false,
    String? pastedText,
  }) async {
    final attachmentKey = key ?? _newKey();
    final entry = await _outbox.enqueue(
      UploadOps.request(
        threadId: thread,
        channelId: channel,
        source: source,
        key: attachmentKey,
        owned: owned,
        keepCopy: keepCopy,
        pastedText: pastedText,
      ),
    );
    return PendingAttachment(
      key: attachmentKey,
      entryId: entry.id,
      name: source.name,
      sizeBytes: source.sizeBytes,
      path: source.path,
      mimeType: source.mimeType,
    );
  }

  bool _refuse(AttachRefusal why, [List<PickedFile> files = const []]) {
    refusal = why;
    notifyListeners();
    // A refused file the app wrote itself (a pasted image, a photo) is not kept anywhere
    // (D-M5-07-5).
    for (final f in files) {
      if (!f.owned) continue;
      try {
        final file = File(f.path);
        if (file.existsSync()) file.deleteSync();
      } on FileSystemException {
        // Lies in a temporary folder, which the system empties.
      }
    }
    return false;
  }

  /// Removes the attachment [key], discards its upload entry and deletes its copy in the
  /// outgoing folder. When an attempt of this run started the upload, a `releaseUpload` entry
  /// deletes on the server what it created (an open session or the completed file, 12 12), so
  /// it does not count against `file.upload_max_open_sessions` until it expires; the entry runs
  /// in the uploads' lane after an attempt under way and goes when the device is back online.
  Future<void> remove(String key) async {
    final i = _items.indexWhere((a) => a.key == key);
    if (i < 0) return;
    final item = _items.removeAt(i);
    _staged.remove(key);
    refusal = null;
    notifyListeners();
    final entry = item.entryId;
    if (entry != null) {
      await _outbox.discard(entry);
      final fileId =
          _progress.completedFileOf(key) ?? _progress.sessionFileOf(key);
      if (fileId != null || _progress.fractionOf(key) != null) {
        await _outbox.enqueue(
          UploadOps.releaseRequest(
            channelId: channel.value,
            key: key,
            fileId: fileId,
          ),
        );
      }
    } else if (item.fileId case final restored?) {
      // A chip restored from the draft: its file is on the server and no message takes it.
      await _outbox.enqueue(
        UploadOps.releaseRequest(
          channelId: channel.value,
          key: key,
          fileId: restored,
        ),
      );
    }
    try {
      final copy = Directory(
        '${(await (entry == null ? _copies() : _outgoing())).path}'
        '${Platform.pathSeparator}$key',
      );
      if (copy.existsSync()) await copy.delete(recursive: true);
    } on FileSystemException {
      // A copy that cannot be deleted now goes with the instance folder (D-M4-22-5).
    }
  }

  /// "Upload again": a failed upload of [key] becomes a new entry with a new session
  /// (brief M4-22 Design note 1); the session the failed one ended with is released on the
  /// server first (12 3.8 item 1), as "Upload again" of a new post does.
  Future<void> retry(String key) async {
    final i = _items.indexWhere((a) => a.key == key);
    final entry = i < 0 ? null : _items[i].entryId;
    // A staged file has no upload yet.
    if (entry == null) return;
    final session = _progress.sessionFileOf(key);
    if (session != null && _progress.completedFileOf(key) == null) {
      await _outbox.enqueue(
        UploadOps.releaseRequest(
          channelId: channel.value,
          key: key,
          fileId: session,
        ),
      );
    }
    final fresh = await _outbox.retry(entry);
    _items[i] = _items[i].withEntry(fresh);
    notifyListeners();
  }

  /// Hands the attachments to a message and clears the composer; null without attachments.
  /// Staged files go through [takeStaged] instead. The send ends the draft, so a copy of this
  /// thread that the message does not take (its chip went on another device) is deleted.
  MessageAttachments? take() {
    assert(!stages, 'staged files are taken with takeStaged');
    final taken = List.of(_items);
    if (_keepsCopies) {
      unawaited(_sweepNotes(keep: {for (final a in taken) a.key}));
    }
    if (_items.isEmpty) return null;
    _items.clear();
    refusal = null;
    notifyListeners();
    return _attachmentsOf(taken);
  }

  /// Whether [restore] put the upload entries of the outbox back already; they are read once
  /// per controller, which lives while the app runs.
  bool _entriesRestored = false;

  /// Puts back what a restart (or another device) took from the chips (V3-89): once, the upload
  /// entries of the thread in the outbox that no message waits for; then every file of
  /// [draftFileIds] (the stored draft, or the draft write that waits) that no chip shows, from
  /// its local copy when this device has one (the note of the copy) or from the server's
  /// description ([DescribeDraftFile]). A file the server no longer has is dropped and
  /// [refusal] becomes [FilesGone]. A chip is never removed here ([forgetRestored] does that).
  /// Runs after an [add] that is under way.
  Future<void> restore(List<String> draftFileIds) async {
    if (!_keepsCopies) return;
    await _serial(() async {
      var changed = false;
      if (!_entriesRestored) {
        _entriesRestored = true;
        changed = await _restoreEntries();
      }
      final shown = {for (final a in _items) ?fileIdOf(a)};
      final missing = [
        for (final id in draftFileIds)
          if (!shown.contains(id)) id,
      ];
      if (missing.isEmpty) {
        if (changed) notifyListeners();
        return changed;
      }
      final notes = await _notes();
      var gone = 0;
      for (final id in missing) {
        final note = notes[id];
        if (note != null) {
          _items.add(note.asFromDraft());
          changed = true;
          continue;
        }
        final DraftFile? described;
        try {
          described = await _describe?.call(id);
        } on Object {
          // Unknown for now: the chip shows the stored file's state and the name the file's
          // metadata gives, so the draft keeps the file.
          _items.add(
            PendingAttachment(
              key: _newKey(),
              entryId: null,
              name: '',
              sizeBytes: 0,
              path: '',
              mimeType: '',
              fileId: id,
              fromDraft: true,
            ),
          );
          changed = true;
          continue;
        }
        if (described == null) {
          gone++;
          continue;
        }
        _items.add(
          PendingAttachment(
            key: _newKey(),
            entryId: null,
            name: described.name,
            sizeBytes: described.sizeBytes,
            path: '',
            mimeType: described.mimeType,
            fileId: id,
            fromDraft: true,
          ),
        );
        changed = true;
      }
      if (gone > 0) {
        refusal = FilesGone(gone);
        changed = true;
      }
      if (changed) notifyListeners();
      return changed;
    });
  }

  /// Drops the chips restored from a draft (no upload entry of this device, a known file) whose
  /// file the stored draft [draftFileIds] no longer names: another device sent it or removed its
  /// chip (V3-89). Nothing is released on the server and no copy is deleted: the file is that
  /// device's now, and a copy without a chip goes with the next send of the thread. Returns
  /// whether a chip went.
  bool forgetRestored(List<String> draftFileIds) {
    if (!_keepsCopies) return false;
    final named = draftFileIds.toSet();
    final before = _items.length;
    _items.removeWhere((a) {
      final file = fileIdOf(a);
      if (file == null || named.contains(file)) return false;
      // A chip of this device's own upload goes only once a stored draft named its file: an
      // upload confirmed a moment ago, whose draft write is not out yet, stays.
      return a.fromDraft || _inDraft.contains(file);
    });
    if (_items.length == before) return false;
    notifyListeners();
    return true;
  }

  /// The files a stored draft of this thread named while this controller lived.
  final Set<String> _inDraft = {};

  /// Records that a stored draft named [draftFileIds], so [forgetRestored] drops their chips once
  /// a later stored draft no longer names them; the note of a kept copy gets `in_draft`, so a
  /// restart brings that copy back only through the draft.
  void noteDraftFiles(List<String> draftFileIds) {
    if (!_keepsCopies) return;
    for (final a in _items) {
      final file = fileIdOf(a);
      if (file == null || !draftFileIds.contains(file) || !_inDraft.add(file)) {
        continue;
      }
      if (a.hasCopy) unawaited(_markInDraft(a.path));
    }
    _inDraft.addAll(draftFileIds);
  }

  static Future<void> _markInDraft(String copy) async {
    final note = File(
      '${File(copy).parent.path}${Platform.pathSeparator}$attachmentNoteName',
    );
    try {
      if (!note.existsSync()) return;
      final json = jsonDecode(await note.readAsString());
      if (json is! Map<String, Object?> || json['in_draft'] == true) return;
      await note.writeAsString(
        jsonEncode({...json, 'in_draft': true}),
        flush: true,
      );
    } on FileSystemException {
      // The copy went meanwhile.
    } on FormatException {
      // A cut note finds nobody.
    }
  }

  /// Adds a chip for every upload entry of the thread that no message names, and for every
  /// local copy with a note that no outbox entry names (an upload confirmed while no composer of
  /// the thread was open, so no draft named its file yet); returns whether one was added.
  Future<bool> _restoreEntries() async {
    final dao = _dao;
    if (dao == null) return false;
    final entries = await dao.entriesFor(thread);
    final named = <String>{
      for (final e in entries)
        if (e.kind != UploadOps.upload)
          ...?e.dependsOn?.split(',').where((String d) => d.isNotEmpty),
    };
    final known = {for (final a in _items) a.entryId};
    var added = false;
    for (final e in entries) {
      if (e.kind != UploadOps.upload ||
          e.state == OutboxState.confirmed ||
          named.contains(e.id) ||
          known.contains(e.id)) {
        continue;
      }
      final p = decodePayload(e.payload);
      if (p['channel_id'] != channel.value) continue;
      final key = p['attachment_key'];
      final path = p['path'];
      if (key is! String || path is! String) continue;
      _items.add(
        PendingAttachment(
          key: key,
          entryId: e.id,
          name: p['name'] as String? ?? '',
          sizeBytes: p['size_bytes'] as int? ?? 0,
          path: path,
          mimeType: p['declared_mime_type'] as String? ?? '',
        ),
      );
      added = true;
    }
    final read = <String>{
      for (final e in entries) ..._copyFolders(decodePayload(e.payload)),
    };
    final shown = {for (final a in _items) ?fileIdOf(a)};
    for (final MapEntry(key: file, value: note) in (await _notes()).entries) {
      if (shown.contains(file) ||
          read.contains(File(note.path).parent.path) ||
          _notedInDraft.contains(file)) {
        continue;
      }
      _items.add(note);
      added = true;
    }
    return added;
  }

  /// The folders of the local copies an outbox entry's payload [p] reads: an upload's file and
  /// the copies of a waiting message.
  static Set<String> _copyFolders(Map<String, Object?> p) {
    final out = <String>{};
    if (p['path'] case final String path) out.add(File(path).parent.path);
    if (p[MessageAttachments.copiesMember] case final Map<String, Object?> c) {
      for (final path in c.values.whereType<String>()) {
        out.add(File(path).parent.path);
      }
    }
    return out;
  }

  /// The files whose notes say a stored draft named them, as of the last [_notes]; such a copy
  /// comes back only through the draft.
  final Set<String> _notedInDraft = {};

  /// The local copies of this thread whose upload was confirmed, by file, from their notes.
  Future<Map<String, PendingAttachment>> _notes() async {
    final out = <String, PendingAttachment>{};
    for (final (dir, note) in await _readNotes()) {
      final file = note['file_id'];
      final name = note['name'];
      if (file is! String || name is! String) continue;
      if (note['in_draft'] == true) _notedInDraft.add(file);
      final copy = File(
        '${dir.path}${Platform.pathSeparator}${FileCache.safeFileName(name)}',
      );
      if (!copy.existsSync()) continue;
      out[file] = PendingAttachment(
        key: dir.uri.pathSegments.where((s) => s.isNotEmpty).last,
        entryId: null,
        name: name,
        sizeBytes: note['size_bytes'] as int? ?? copy.lengthSync(),
        path: copy.path,
        mimeType: note['mime_type'] as String? ?? '',
        pastedText: note['pasted_text'] as String?,
        fileId: file,
      );
    }
    return out;
  }

  /// The folders of the outgoing folder with a note of this thread, and the note.
  Future<List<(Directory, Map<String, Object?>)>> _readNotes() async {
    final out = <(Directory, Map<String, Object?>)>[];
    final root = await _outgoing();
    if (!root.existsSync()) return out;
    try {
      await for (final e in root.list()) {
        if (e is! Directory) continue;
        final note = File(
          '${e.path}${Platform.pathSeparator}$attachmentNoteName',
        );
        if (!note.existsSync()) continue;
        try {
          final json = jsonDecode(await note.readAsString());
          if (json is Map<String, Object?> &&
              json['thread_id'] == thread!.value) {
            out.add((e, json));
          }
        } on FormatException {
          // A note cut off by a crash: the copy is found by nobody and goes with the folder.
        }
      }
    } on FileSystemException {
      // The folder went meanwhile.
    }
    return out;
  }

  /// Deletes the copies of this thread with a note whose key is not in [keep] and that no entry
  /// of the outbox names (an upload, or a message that waits with its copies).
  Future<void> _sweepNotes({required Set<String> keep}) async {
    final notes = await _readNotes();
    if (notes.isEmpty) return;
    final named = <String>{
      for (final e in await _dao?.entriesFor(thread) ?? const <OutboxEntry>[])
        ..._copyFolders(decodePayload(e.payload)),
    };
    for (final (dir, _) in notes) {
      final key = dir.uri.pathSegments.where((s) => s.isNotEmpty).last;
      if (keep.contains(key) || named.contains(dir.path)) continue;
      await _deleteFolder(dir);
    }
  }

  /// Puts [items] that [take] handed to a send back in front of the attachments, because the
  /// send could not be written to the outbox; their upload entries stay as they are.
  void putBack(List<PendingAttachment> items) {
    final kept = {for (final a in _items) a.key};
    _items.insertAll(0, [
      for (final a in items)
        if (!kept.contains(a.key)) a,
    ]);
    notifyListeners();
  }

  /// Hands the staged files to the send of a new post and clears the composer; null without
  /// files (FNCA/2). Each copy moves from the staging folder into the outgoing folder, which
  /// the upload reads and deletes after it (D-M4-22-5), and the result names the upload
  /// entries to write ([MessageAttachments.requests], their ID the attachment key) before the
  /// post. When a copy cannot be moved the files stay staged and the error goes on.
  Future<MessageAttachments?> takeStaged() async {
    final staging = _staging;
    if (staging == null) throw StateError('the files are not staged');
    if (_items.isEmpty) return null;
    final taken = List.of(_items);
    final from = await staging();
    final to = await _outgoing();
    await to.create(recursive: true);
    final moved = <String>[];
    final requests = <OutboxRequest>[];
    try {
      for (final a in taken) {
        final source = _staged[a.key]!;
        final sep = Platform.pathSeparator;
        await _moveDirectory(
          '${from.path}$sep${a.key}',
          '${to.path}$sep${a.key}',
        );
        moved.add(a.key);
        final file = source.path.split(sep).last;
        requests.add(
          UploadOps.request(
            threadId: thread,
            channelId: channel,
            source: UploadSource(
              path: '${to.path}$sep${a.key}$sep$file',
              name: source.name,
              sizeBytes: source.sizeBytes,
              sha256: source.sha256,
              mimeType: source.mimeType,
            ),
            key: a.key,
            owned: true,
            id: a.key,
          ),
        );
      }
    } on FileSystemException {
      // The copies moved so far go back, so the staged files stay as they were.
      for (final key in moved) {
        final sep = Platform.pathSeparator;
        await _moveDirectory('${to.path}$sep$key', '${from.path}$sep$key');
      }
      rethrow;
    }
    _items.clear();
    _staged.clear();
    refusal = null;
    notifyListeners();
    return MessageAttachments(
      keys: [for (final a in taken) a.key],
      uploads: [for (final r in requests) r.id!],
      preview: _previewOf(taken),
      requests: requests,
    );
  }

  static List<Map<String, Object?>> _previewOf(List<PendingAttachment> items) =>
      [
        for (final a in items)
          {'key': a.key, 'name': a.name, 'size_bytes': a.sizeBytes},
      ];

  MessageAttachments _attachmentsOf(List<PendingAttachment> items) =>
      MessageAttachments(
        keys: [for (final a in items) a.key],
        uploads: [for (final a in items) ?a.entryId],
        fileIds: {for (final a in items) a.key: ?fileIdOf(a)},
        preview: _previewOf(items),
        copies: _keepsCopies
            ? {
                for (final a in items)
                  if (a.hasCopy) a.key: a.path,
              }
            : const {},
      );

  /// The upload entry of the recording [file] (`audio/mp4`, 12 8.1) and the attachments of
  /// its voice message, without touching the composer's own attachments.
  ///
  /// The recording moves into the outgoing folder first, like an attached file: a recording
  /// lies in a temporary folder the system may empty, while the upload may wait for the
  /// network for a long time, and the outbox deletes the moved file after its upload
  /// (D-M5-07-5).
  Future<MessageAttachments> voice(RecordedFile file) async {
    final key = _newKey();
    final name = file.path.split(Platform.pathSeparator).last;
    final dir = Directory(
      '${(await _outgoing()).path}${Platform.pathSeparator}$key',
    );
    await dir.create(recursive: true);
    final target = '${dir.path}${Platform.pathSeparator}$name';
    try {
      return await withMovedFile(file.path, target, () async {
        final source = await prepareUpload(
          target,
          name: name,
          mimeType: 'audio/mp4',
        );
        return _attachmentsOf([await _enqueue(source, key: key, owned: true)]);
      });
    } on Object {
      // The recording went back for another try; the empty folder of the key goes.
      try {
        if (dir.listSync().isEmpty) await dir.delete();
      } on FileSystemException {
        // Nothing to clean up.
      }
      rethrow;
    }
  }
}

/// Moves the file [from] to [to] and runs [use]; when [use] throws, the file moves back to
/// [from] before the error goes on, so the caller keeps a valid path for another try (a
/// failed voice send keeps its recording, D-M5-07-5).
@visibleForTesting
Future<T> withMovedFile<T>(
  String from,
  String to,
  Future<T> Function() use,
) async {
  await _move(from, to);
  try {
    return await use();
  } on Object {
    await _move(to, from);
    rethrow;
  }
}

/// Moves the folder [from] to [to]: a rename, or a copy of its files and a delete on another
/// volume.
Future<void> _moveDirectory(String from, String to) async {
  try {
    await Directory(from).rename(to);
  } on FileSystemException {
    await Directory(to).create(recursive: true);
    await for (final e in Directory(from).list()) {
      if (e is File) {
        await e.copy('$to${Platform.pathSeparator}${e.uri.pathSegments.last}');
      }
    }
    await Directory(from).delete(recursive: true);
  }
}

Future<void> _move(String from, String to) async {
  try {
    await File(from).rename(to);
  } on FileSystemException {
    // Another volume: copy, then delete the source.
    await File(from).copy(to);
    await File(from).delete();
  }
}

/// The drop area of the composer: files dropped on [child] go to [controller] (desktop_drop,
/// D-M4-22-4), which shows a refusal itself.
class AttachDropTarget extends StatelessWidget {
  /// Creates the drop area.
  const AttachDropTarget({
    super.key,
    required this.controller,
    required this.child,
  });

  /// The attachments.
  final AttachController controller;

  /// The composer.
  final Widget child;

  @override
  Widget build(BuildContext context) => DropTarget(
    onDragEntered: (_) => controller.setDragging(true),
    onDragExited: (_) => controller.setDragging(false),
    onDragDone: (details) {
      controller.setDragging(false);
      unawaited(
        controller.add([
          for (final f in details.files) PickedFile(path: f.path, name: f.name),
        ]),
      );
    },
    child: child,
  );
}

/// Paste (Cmd+V on macOS, Ctrl+V on Windows) of files or an image from the clipboard into
/// [controller] through [paste]; a paste without files leaves the text paste of the field. The
/// bitmap of the clipboard goes as a JPEG when that is much smaller, unless [originals]
/// (`composer.paste_originals`) says otherwise (FIX-scan-state-stale, [compactPastedImages]).
class AttachPasteShortcut extends StatelessWidget {
  /// Creates the shortcut around [child].
  const AttachPasteShortcut({
    super.key,
    required this.controller,
    required this.paste,
    required this.scratch,
    required this.child,
    this.originals = _never,
  });

  static bool _never() => false;

  /// Whether a pasted bitmap goes as it is (`composer.paste_originals`), read at each paste.
  final bool Function() originals;

  /// The attachments.
  final AttachController controller;

  /// The clipboard.
  final PasteSource paste;

  /// Where a pasted image is written.
  final Future<Directory> Function() scratch;

  /// The composer.
  final Widget child;

  Future<void> _paste() async {
    final read = await paste.read(await scratch());
    if (read.isEmpty) return;
    await controller.add(
      await compactPastedImages(read, originals: originals()),
    );
  }

  @override
  Widget build(BuildContext context) => Focus(
    canRequestFocus: false,
    skipTraversal: true,
    onKeyEvent: (node, event) {
      if (event is! KeyDownEvent ||
          event.logicalKey != LogicalKeyboardKey.keyV) {
        return KeyEventResult.ignored;
      }
      final keys = HardwareKeyboard.instance;
      final command = Platform.isMacOS
          ? keys.isMetaPressed
          : keys.isControlPressed;
      // The text of the clipboard still pastes into the field; files are added beside it.
      if (command) unawaited(_paste());
      return KeyEventResult.ignored;
    },
    child: child,
  );
}
