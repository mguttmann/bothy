// SPDX-License-Identifier: Apache-2.0

// Draft attachments that survive a restart (V3-89; 03 `drafts.file_ids`, 04 14, 12 12, 12 10)
// against the fake server: the draft names the confirmed files of the composer, the composer
// restores their chips after a restart (from the local copy) and on another device (from the
// server's description), an upload entry that waits after a restart is a chip that can be
// removed, a draft keeps its file past `file.unattached_ttl`, and a send whose file the server
// deleted anyway offers "Upload again" from the local copy.

import 'dart:convert';
import 'dart:io';

import 'package:client/composer/composer_controller.dart';
import 'package:client/composer/draft_sync.dart';
import 'package:client/files/attach_controller.dart';
import 'package:client/files/file_ports.dart';
import 'package:client/files/providers.dart' show describeDraftFile;
import 'package:client/files/upload_executor.dart';
import 'package:client/thread/thread_actions.dart';
import 'package:domain/domain.dart';
import 'package:fake_server/testing.dart' show FilesWorld;
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart' show PersonalOps;

import '../support/fake_instance.dart' show eventually;
import '../support/file_fakes.dart';

void main() {
  // flutter_test answers every HttpClient request with 400; these tests talk to the fake.
  HttpOverrides? saved;
  late UploadHarness h;
  late Directory outgoing;
  var keys = 0;

  setUp(() async {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
    h = await UploadHarness.start(partBytes: 64, drafts: true);
    outgoing = Directory('${h.folder.path}/outgoing');
  });
  tearDown(() async {
    await h.stop();
    HttpOverrides.global = saved;
  });

  ThreadId thread() => ThreadId.parse(h.seed.releaseNotes);
  ChannelId channel() => ChannelId.parse(h.seed.general);
  String newKey() =>
      '0192f4a0-7b1c-78f9-8074-${(++keys).toRadixString(16).padLeft(12, '0')}';

  /// The composer of the thread as one run of the app builds it: its attachments with their
  /// own upload progress, on the outgoing folder [folder].
  (ComposerController, AttachController) composerOf(
    UploadProgress progress, {
    Directory? folder,
  }) {
    final attach = AttachController(
      thread: thread(),
      channel: channel(),
      outbox: h.outbox,
      progress: progress,
      newKey: newKey,
      outgoing: () async => folder ?? outgoing,
      dao: h.db.outboxDao,
      describe: (id) => describeDraftFile(h.api, id),
    );
    final composer = ComposerController(
      thread: thread(),
      channel: channel(),
      actions: null,
      drafts: DraftWriter(
        outbox: h.outbox,
        dao: h.db.outboxDao,
        thread: thread(),
      ),
      editing: DraftEditingRegistry(),
    )..attach = attach;
    return (composer, attach);
  }

  Map<String, Object?>? storedDraft() =>
      h.server.world.drafts['${h.seed.alex.id}|${h.seed.releaseNotes}'];

  /// The stored draft of the server as the sync engine stores it.
  Draft serverDraft() {
    final j = storedDraft()!;
    return Draft(
      id: DraftId.parse(j['id']! as String),
      threadId: thread(),
      channelId: channel(),
      contentMd: j['content_md']! as String,
      fileIds: [
        for (final f in (j['file_ids']! as List).cast<String>())
          FileId.parse(f),
      ],
      version: ResourceVersion(j['version']! as int),
    );
  }

  Future<PickedFile> picked(String name, String text) async {
    final f = await h.file(name, utf8.encode(text));
    return PickedFile(path: f.path, name: name);
  }

  /// Attaches [name] in [attach] of [composer] and waits until the draft on the server names
  /// its confirmed file; returns the file ID.
  Future<String> attachAndSave(
    ComposerController composer,
    AttachController attach,
    String name,
  ) async {
    // As the field does: its text changes, then the composer hears of it.
    composer.text.text = 'The report is attached';
    composer.onChanged(composer.text.text);
    expect(await attach.add([await picked(name, 'quarterly numbers')]), isTrue);
    await eventually(
      'the draft names the file',
      () => (storedDraft()?['file_ids'] as List?)?.length == 1,
    );
    // The answer of the last draft write is stored before the composer goes.
    await eventually('no draft write waits', () async {
      final all = await h.db.outboxDao.allEntries();
      return !all.any((e) => e.kind == PersonalOps.putThreadDraft);
    });
    return (storedDraft()!['file_ids']! as List).single as String;
  }

  Future<OutboxEntry> sent(MessageAttachments? files, String text) =>
      h.outbox.enqueue(
        ThreadActions.messageRequest(thread(), text, attachments: files),
      );

  Future<bool> gone(String id) async => await h.db.outboxDao.byId(id) == null;

  test('the draft names the confirmed file, and after a restart the chip comes '
      'back from the local copy and is sent', () async {
    await h.outbox.start();
    final (composer, attach) = composerOf(h.progress);
    final fileId = await attachAndSave(composer, attach, 'report.txt');
    expect(storedDraft()!['content_md'], 'The report is attached');
    final copy = attach.attachments.single.path;
    expect(File(copy).existsSync(), isTrue, reason: 'kept after the upload');
    composer.dispose();
    attach.dispose();

    // The next start of the app: a new upload progress and new controllers.
    final (again, files) = composerOf(UploadProgress());
    await again.restoreUnsent();
    await again.applyStored(serverDraft());
    expect(again.text.text, 'The report is attached');
    final chip = files.attachments.single;
    expect(chip.name, 'report.txt');
    expect(chip.fileId, fileId);
    expect(chip.path, copy);
    expect(chip.entryId, isNull);
    expect(files.fileIds, [fileId]);

    final message = await sent(files.take(), again.text.text);
    await eventually('the message is confirmed', () => gone(message.id));
    final stored = h.server.world.messages.values.single;
    expect(
      [
        for (final a in stored['attachments']! as List)
          (a as Map)['file']['id'],
      ],
      [fileId],
    );
    expect(
      File(copy).parent.existsSync(),
      isFalse,
      reason: 'the confirmed message deletes the local copy',
    );
    again.dispose();
    files.dispose();
  });

  test('on another device the chip comes from the server description, without '
      'a copy', () async {
    await h.outbox.start();
    final (composer, attach) = composerOf(h.progress);
    final fileId = await attachAndSave(composer, attach, 'report.txt');
    composer.dispose();
    attach.dispose();

    final other = Directory('${h.folder.path}/other-device');
    final (second, files) = composerOf(UploadProgress(), folder: other);
    await second.restoreUnsent();
    await second.applyStored(serverDraft());
    final chip = files.attachments.single;
    expect(chip.name, 'report.txt');
    expect(chip.sizeBytes, utf8.encode('quarterly numbers').length);
    expect(chip.fileId, fileId);
    expect(chip.hasCopy, isFalse);
    second.dispose();
    files.dispose();
  });

  test('a file of the draft the server no longer has is dropped with a '
      'notice', () async {
    await h.outbox.start();
    final (composer, attach) = composerOf(h.progress);
    final fileId = await attachAndSave(composer, attach, 'report.txt');
    composer.dispose();
    attach.dispose();
    h.server.world.files.remove(fileId);

    final other = Directory('${h.folder.path}/other-device');
    final (second, files) = composerOf(UploadProgress(), folder: other);
    await second.applyStored(serverDraft());
    expect(files.attachments, isEmpty);
    expect(files.refusal, isA<FilesGone>().having((r) => r.count, 'count', 1));
    // The draft no longer names the file and keeps its text.
    await eventually(
      'the draft drops the file',
      () => (storedDraft()?['file_ids'] as List?)?.isEmpty ?? false,
    );
    expect(storedDraft()!['content_md'], 'The report is attached');
    second.dispose();
    files.dispose();
  });

  test('an upload entry that waits after a restart shows as a chip and can be '
      'removed', () async {
    // The outbox does not send: the upload waits, as after a start without network.
    final (composer, attach) = composerOf(h.progress);
    expect(await attach.add([await picked('notes.txt', 'some notes')]), isTrue);
    final entry = attach.attachments.single.entryId!;
    composer.dispose();
    attach.dispose();

    final (again, files) = composerOf(UploadProgress());
    await again.restoreUnsent();
    final chip = files.attachments.single;
    expect(chip.entryId, entry);
    expect(chip.name, 'notes.txt');
    expect(chip.hasCopy, isTrue);
    await files.remove(chip.key);
    expect(files.attachments, isEmpty);
    expect(await gone(entry), isTrue);
    expect(File(chip.path).existsSync(), isFalse);
    again.dispose();
    files.dispose();
  });

  test('an upload entry that a message waits for is no chip', () async {
    final (composer, attach) = composerOf(h.progress);
    expect(await attach.add([await picked('notes.txt', 'some notes')]), isTrue);
    await sent(attach.take(), 'with notes');
    composer.dispose();
    attach.dispose();

    final (again, files) = composerOf(UploadProgress());
    await again.restoreUnsent();
    expect(files.attachments, isEmpty);
    again.dispose();
    files.dispose();
  });

  test('with the clock past file.unattached_ttl the draft keeps its file and '
      'the send attaches it', () async {
    await h.outbox.start();
    final (composer, attach) = composerOf(h.progress);
    final fileId = await attachAndSave(composer, attach, 'report.txt');
    final later = DateTime.now().toUtc().add(
      const Duration(hours: 24, minutes: 1),
    );
    expect(h.server.world.cleanupUnattached(at: later), isEmpty);
    final message = await sent(attach.take(), 'The report');
    await eventually('the message is confirmed', () => gone(message.id));
    final stored = h.server.world.messages.values.single;
    expect((stored['attachments']! as List).single['file']['id'], fileId);
    composer.dispose();
    attach.dispose();
  });

  test(
    'a file the server deleted anyway fails the send with '
    'file_not_attachable, and Upload again sends it from the local copy',
    () async {
      await h.outbox.start();
      final (composer, attach) = composerOf(h.progress);
      final fileId = await attachAndSave(composer, attach, 'report.txt');
      final copy = attach.attachments.single.path;
      // The draft write never reached the server (the device was offline for longer than the
      // lifetime), so nothing held the file when the cleanup ran.
      h.server.world.deleteDraft(h.seed.alex.id, h.seed.releaseNotes);
      final later = DateTime.now().toUtc().add(
        const Duration(hours: 24, minutes: 1),
      );
      expect(h.server.world.cleanupUnattached(at: later), [fileId]);

      final message = await sent(attach.take(), 'The report');
      await eventually('the send fails', () async {
        final e = await h.db.outboxDao.byId(message.id);
        return e?.state == OutboxState.failed;
      });
      final failed = (await h.db.outboxDao.byId(message.id))!;
      expect(failed.lastErrorCode, 'conflict');
      expect(failed.lastErrorReason, 'file_not_attachable');
      expect(File(copy).existsSync(), isTrue, reason: 'the copy stays for it');

      final left = await ThreadActions.uploadAgainOn(
        h.outbox,
        h.db.outboxDao,
        message.id,
        channel: channel(),
        newKey: newKey,
      );
      expect(left, 0);
      expect(await gone(message.id), isTrue);
      await eventually(
        'the message is sent again',
        () => h.server.world.messages.values.any(
          (m) => m['content_md'] == 'The report',
        ),
      );
      final stored = h.server.world.messages.values.single;
      final attached = (stored['attachments']! as List).single['file'] as Map;
      expect(attached['id'], isNot(fileId));
      expect(attached['original_name'], 'report.txt');
      expect(
        h.server.world.files[attached['id']]!.bytes,
        utf8.encode('quarterly numbers'),
      );
      await eventually(
        'the copy goes with the confirmed message',
        () => !File(copy).parent.existsSync(),
      );
      composer.dispose();
      attach.dispose();
    },
  );

  test(
    'Upload again leaves out a file without a local copy and says how many',
    () async {
      await h.outbox.start();
      final (composer, attach) = composerOf(h.progress);
      final fileId = await attachAndSave(composer, attach, 'report.txt');
      composer.dispose();
      attach.dispose();
      // Another device restores the draft and sends it after the file was deleted.
      final other = Directory('${h.folder.path}/other-device');
      final (second, files) = composerOf(UploadProgress(), folder: other);
      await second.applyStored(serverDraft());
      h.server.world.files.remove(fileId);
      final message = await sent(files.take(), 'The report');
      await eventually('the send fails', () async {
        final e = await h.db.outboxDao.byId(message.id);
        return e?.state == OutboxState.failed;
      });
      final left = await ThreadActions.uploadAgainOn(
        h.outbox,
        h.db.outboxDao,
        message.id,
        channel: channel(),
        newKey: newKey,
      );
      expect(left, 1);
      await eventually(
        'the text goes without the file',
        () => h.server.world.messages.values.any(
          (m) =>
              m['content_md'] == 'The report' &&
              (m['attachments'] as List? ?? const []).isEmpty,
        ),
      );
      second.dispose();
      files.dispose();
    },
  );

  test('an upload confirmed after a restart before the thread opens comes back '
      'as a chip and the draft names it', () async {
    final (composer, attach) = composerOf(h.progress);
    expect(await attach.add([await picked('notes.txt', 'some notes')]), isTrue);
    final copy = attach.attachments.single.path;
    composer.dispose();
    attach.dispose();
    // The next start: the outbox sends the waiting upload before any composer of the thread.
    await h.outbox.start();
    await eventually('the upload is confirmed', () async {
      final all = await h.db.outboxDao.allEntries();
      return !all.any((e) => e.kind == UploadOps.upload);
    });
    final fileId = h.server.world.files.keys.single;

    final (again, files) = composerOf(UploadProgress());
    await again.restoreUnsent();
    await again.applyStored(null);
    final chip = files.attachments.single;
    expect(chip.fileId, fileId);
    expect(chip.path, copy);
    await eventually(
      'the draft names the file',
      () => (storedDraft()?['file_ids'] as List?)?.contains(fileId) ?? false,
    );
    again.dispose();
    files.dispose();
  });

  test('a chip restored on a second device goes when the first device sent '
      'its file', () async {
    await h.outbox.start();
    final (composer, attach) = composerOf(h.progress);
    await attachAndSave(composer, attach, 'report.txt');
    final other = Directory('${h.folder.path}/other-device');
    final (second, files) = composerOf(UploadProgress(), folder: other);
    await second.applyStored(serverDraft());
    expect(files.attachments, hasLength(1));

    // The first device sends (its composer goes with the send, as ComposerController.send
    // takes the chips without a draft write); the server attaches the file and deletes the
    // draft.
    final typed = composer.text.text;
    composer.dispose();
    final message = await h.outbox.enqueue(
      ThreadActions.messageRequest(thread(), typed, attachments: attach.take()),
    );
    await eventually('the message is confirmed', () => gone(message.id));
    expect(storedDraft(), isNull);
    await second.applyStored(null);
    expect(files.attachments, isEmpty);
    attach.dispose();
    second.dispose();
    files.dispose();
  });

  test('the chip of a device\'s own upload goes when another device sent its '
      'file, also after a restart', () async {
    await h.outbox.start();
    final (composer, attach) = composerOf(h.progress);
    final fileId = await attachAndSave(composer, attach, 'report.txt');
    // The answer of its draft write, as the sync engine hands it to the composer.
    await composer.applyStored(serverDraft());
    final other = Directory('${h.folder.path}/other-device');
    final (second, files) = composerOf(UploadProgress(), folder: other);
    await second.applyStored(serverDraft());
    final typed = second.text.text;
    second.dispose();
    final message = await h.outbox.enqueue(
      ThreadActions.messageRequest(thread(), typed, attachments: files.take()),
    );
    await eventually('the message is confirmed', () => gone(message.id));
    expect(storedDraft(), isNull);

    // The person left the field; a stored draft applies only then (04 14).
    composer.setFocused(false);
    await composer.applyStored(null);
    expect(attach.attachments, isEmpty, reason: 'the file is attached now');
    composer.dispose();
    attach.dispose();
    // After a restart the kept copy does not come back either.
    final (again, restored) = composerOf(UploadProgress());
    await again.restoreUnsent();
    await again.applyStored(null);
    expect(restored.attachments.where((a) => a.fileId == fileId), isEmpty);
    again.dispose();
    restored.dispose();
    files.dispose();
  });
}
