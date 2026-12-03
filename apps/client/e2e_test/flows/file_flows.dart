// SPDX-License-Identifier: Apache-2.0

// The file flows against the real server (brief M4-34 product requirement 13; 12 3, 15 7.5,
// 15 14; V3-90): Alex attaches a file and sends it, Sam sees the attachment through the API, and
// "Save as" writes the downloaded bytes, which equal the original; an image goes through the
// virus scan of the stack (`file.scan.mode = required` with the test clamd of the overlay) up to
// `clean` and shows its thumbnail; a voice message keeps the transcript state the server gives
// it and plays through a file ticket, and so does a video; an attached file survives a restart
// of the app through the draft (V3-89).

import 'dart:io';
import 'dart:typed_data';

import 'package:api_client/api_client.dart' as api show File;
import 'package:client/files/file_ports.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import '../../test/support/file_fakes.dart';
import '../support/e2e_app.dart';
import '../support/e2e_context.dart';
import '../support/e2e_keys.dart';
import '../support/e2e_media.dart';
import 'messaging_flows.dart' show composerText;

final AppLocalizations _en = lookupAppLocalizations(const Locale('en'));

/// Registers the file flows.
void fileFlows(E2eContext c) {
  final world = c.world;

  Finder button(String label) =>
      find.byWidgetPredicate((w) => w is DsTappable && w.label == label);

  /// The file [fileId] as Sam reads it (`getFile`).
  Future<api.File> samFile(String fileId) => c.network.direct(
    () async => (await c.sam.api.getFilesApi().getFile(fileId: fileId)).data!,
  );

  /// Waits until Sam sees the message [text] in the general thread with an attachment and
  /// returns the ID of its first file.
  Future<String> samSeesAttachment(E2eApp app, String text) async {
    String? fileId;
    await app.untilAsync('Sam sees the attachment of "$text"', () async {
      final messages = await c.sam.messages(world.generalThreadId);
      final m = messages.where((m) => m.contentMd == text).firstOrNull;
      if (m == null || m.attachments.isEmpty) return false;
      fileId = m.attachments.first.file.id;
      return true;
    });
    return fileId!;
  }

  /// Waits until the server's scan of [fileId] ended `clean` and the file is complete; the
  /// stack scans with clamd, so `skipped` would mean the scan was off.
  Future<api.File> scannedClean(E2eApp app, String fileId) async {
    api.File? file;
    await app.untilAsync('the scan of $fileId ends clean', () async {
      file = await samFile(fileId);
      return file!.scanStatus.name == 'clean' &&
          file!.uploadState.name == 'complete';
    });
    return file!;
  }

  /// The bytes behind the file ticket [url] (12 9.2: no DPoP, the ticket is the credential).
  Future<Uint8List> ticketBytes(Uri url) => c.network.direct(() async {
    final client = HttpClient();
    try {
      final response = await (await client.getUrl(url)).close();
      expect(response.statusCode, 200, reason: 'the ticket download $url');
      final out = BytesBuilder(copy: false);
      await response.forEach(out.add);
      return out.takeBytes();
    } finally {
      client.close(force: true);
    }
  });

  /// Attaches the files of [picker] in the composer of the general thread and sends them with
  /// [text] by Enter.
  Future<void> attachAndSend(
    WidgetTester tester,
    E2eApp app,
    String name,
    String text,
  ) async {
    await app.tapFinder(button(_en.composerAttach));
    await app.waitFor(
      find.descendant(
        of: find.byKey(const ValueKey('composer.attachments')),
        matching: find.textContaining(name),
      ),
    );
    await tester.enterText(composerText, text);
    await tester.pump();
    await tester.sendKeyEvent(
      LogicalKeyboardKey.enter,
      // A profile build has no debug names to look the physical key up (the performance level).
      physicalKey: PhysicalKeyboardKey.enter,
    );
    await tester.pump();
  }

  testWidgets('upload a file and download it again', (tester) async {
    final nonce = randomNonce().substring(0, 8);
    final picker = FakePicker();
    final dir = await Directory.systemTemp.createTemp('e2e-files');
    final original = File('${dir.path}/report-$nonce.txt')
      ..writeAsStringSync('The quarterly report $nonce\n' * 64);
    picker
      ..next = [PickedFile(path: original.path, name: 'report-$nonce.txt')]
      ..saveTo = '${dir.path}/saved.txt';
    final app = await E2eApp.start(
      tester,
      world,
      files: fakeFilePorts(picker: picker),
    );
    try {
      await app.signIn(await c.alexCode());
      await app.openChannel(world.generalId);
      await app.waitFor(find.byKey(const ValueKey('composer')));
      await attachAndSend(
        tester,
        app,
        'report-$nonce.txt',
        'The report $nonce',
      );

      final fileId = await samSeesAttachment(app, 'The report $nonce');
      // The scan is on in the stack: the file is served once it ended clean.
      await scannedClean(app, fileId);

      await app.tap('file.$fileId.save');
      final saved = File(picker.saveTo!);
      await app.until(
        'the saved file',
        () => saved.existsSync() && saved.lengthSync() == original.lengthSync(),
      );
      expect(saved.readAsBytesSync(), original.readAsBytesSync());
      expect(picker.asked, contains('report-$nonce.txt'));
    } finally {
      await app.stop();
      await dir.delete(recursive: true);
    }
  });

  testWidgets('an image passes the virus scan up to clean and shows its '
      'thumbnail', (tester) async {
    final nonce = randomNonce().substring(0, 8);
    final picker = FakePicker();
    final dir = await Directory.systemTemp.createTemp('e2e-image');
    final png = File('${dir.path}/chart-$nonce.png')
      ..writeAsBytesSync(e2ePng());
    picker.next = [PickedFile(path: png.path, name: 'chart-$nonce.png')];
    final app = await E2eApp.start(
      tester,
      world,
      files: fakeFilePorts(picker: picker),
    );
    try {
      await app.signIn(await c.alexCode());
      await app.openChannel(world.generalId);
      await app.waitFor(find.byKey(const ValueKey('composer')));
      await attachAndSend(tester, app, 'chart-$nonce.png', 'The chart $nonce');

      final fileId = await samSeesAttachment(app, 'The chart $nonce');
      final file = await scannedClean(app, fileId);
      expect(file.mimeType, 'image/png');
      expect(file.thumbnails, isNotEmpty, reason: 'the image job ran');
      // The app follows file.updated from "being checked" to the image from the server.
      await app.waitFor(find.byKey(ValueKey('file.$fileId.thumbnail')));
    } finally {
      await app.stop();
      await dir.delete(recursive: true);
    }
  });

  testWidgets('a voice message keeps its transcript state and plays through a '
      'file ticket, and so does a video', (tester) async {
    final nonce = randomNonce().substring(0, 8);
    final audio = e2eM4a();
    final recorder = FakeRecorder(bytes: audio)
      ..duration = const Duration(seconds: 2);
    final dir = await Directory.systemTemp.createTemp('e2e-media');
    final clip = File('${dir.path}/clip-$nonce.mp4')
      ..writeAsBytesSync(e2eM4a(brand: 'isom'));
    final picker = FakePicker()
      ..next = [PickedFile(path: clip.path, name: 'clip-$nonce.mp4')];
    final videos = <Uri>[];
    FakePlayer.created.clear();
    final app = await E2eApp.start(
      tester,
      world,
      files: FilePorts(
        picker: picker,
        paste: FakePaste(),
        opener: FakeOpener(),
        recorder: () => recorder,
        player: FakePlayer.new,
        video: (url, renew) {
          videos.add(url);
          return const SizedBox(key: ValueKey('file.video.surface'));
        },
        media: FakeMediaPort.new,
        temporary: () async => dir,
      ),
    );
    try {
      await app.signIn(await c.alexCode());
      await app.openChannel(world.generalId);
      await app.waitFor(find.byKey(const ValueKey('composer')));

      // The voice message: record, send, and Sam reads it with its file.
      await app.tapFinder(button(_en.composerVoice));
      await app.waitFor(find.byKey(const ValueKey('voice.bar')));
      await app.tap('voice.send');
      String? voiceId;
      await app.untilAsync('Sam sees the voice message', () async {
        final messages = await c.sam.messages(world.generalThreadId);
        final m = messages
            .where((m) => m.kind.name == 'voice' && m.attachments.isNotEmpty)
            .where((m) => m.attachments.first.file.sizeBytes == audio.length)
            .lastOrNull;
        voiceId = m?.attachments.first.file.id;
        return voiceId != null;
      });
      final voice = await scannedClean(app, voiceId!);
      // The server's detection names MP4 audio of brand `M4A ` `audio/x-m4a`, a voice format
      // (12 8.1; TestIsVoiceFormat).
      expect(voice.mimeType, 'audio/x-m4a');
      expect(voice.durationMs, 2000);
      // The stack transcribes through agents (`voice.transcription_mode = agent`): the file
      // keeps `none` and the app offers no request of the server's transcription (12 8.2).
      expect(voice.transcriptStatus.name, 'none');
      await app.waitFor(find.byKey(ValueKey('voice.$voiceId')));
      expect(find.byKey(const ValueKey('transcript.request')), findsNothing);

      // Play: the player gets a file ticket, which serves the bytes without DPoP.
      await app.tapFinder(
        find.descendant(
          of: find.byKey(ValueKey('voice.$voiceId')),
          matching: find.byKey(const ValueKey('voice.play')),
        ),
      );
      await app.until(
        'the player gets a ticket',
        () => FakePlayer.created.any((p) => p.played.isNotEmpty),
      );
      final played = FakePlayer.created
          .firstWhere((p) => p.played.isNotEmpty)
          .played
          .single;
      expect(await ticketBytes(played), audio);

      // The video: attach, send, and its dialog plays it through a ticket.
      await attachAndSend(tester, app, 'clip-$nonce.mp4', 'The clip $nonce');
      final videoId = await samSeesAttachment(app, 'The clip $nonce');
      final video = await scannedClean(app, videoId);
      expect(video.mimeType, 'video/mp4');
      await app.tap('file.$videoId.play');
      await app.waitFor(find.byKey(const ValueKey('file.video.surface')));
      expect(await ticketBytes(videos.last), clip.readAsBytesSync());
    } finally {
      await app.stop();
      await dir.delete(recursive: true);
    }
  });

  testWidgets('an attached file survives a restart of the app through the '
      'draft and is sent', (tester) async {
    final nonce = randomNonce().substring(0, 8);
    final picker = FakePicker();
    final dir = await Directory.systemTemp.createTemp('e2e-draft');
    final original = File('${dir.path}/notes-$nonce.txt')
      ..writeAsStringSync('Notes $nonce\n' * 16);
    picker.next = [PickedFile(path: original.path, name: 'notes-$nonce.txt')];
    final app = await E2eApp.start(
      tester,
      world,
      files: fakeFilePorts(picker: picker),
    );
    try {
      await app.signIn(await c.alexCode());
      await app.openChannel(world.generalId);
      await app.waitFor(find.byKey(const ValueKey('composer')));
      await app.tapFinder(button(_en.composerAttach));
      final chip = find.descendant(
        of: find.byKey(const ValueKey('composer.attachments')),
        matching: find.textContaining('notes-$nonce.txt'),
      );
      await app.waitFor(chip);
      await tester.enterText(composerText, 'Notes $nonce');
      await tester.pump();

      // The draft on the server names the uploaded file (03 drafts.file_ids).
      String? fileId;
      await app.untilAsync('the draft names the file', () async {
        final drafts = await c.network.direct(
          () async =>
              (await c.owner.api.getPreferencesApi().listMyDrafts()).data!,
        );
        final d = drafts.items
            .where((d) => d.threadId == world.generalThreadId)
            .firstOrNull;
        if (d == null || d.fileIds.isEmpty) return false;
        fileId = d.fileIds.single;
        return d.contentMd == 'Notes $nonce';
      });

      await app.restart();
      await app.openChannel(world.generalId);
      await app.waitFor(chip);
      await app.until(
        'the draft text is back',
        () =>
            tester.widget<TextField>(composerText).controller!.text ==
            'Notes $nonce',
      );
      // The field has no focus after the start: the send button sends.
      await app.tapFinder(button(_en.composerSend));
      expect(await samSeesAttachment(app, 'Notes $nonce'), fileId);
    } finally {
      await app.stop();
      await dir.delete(recursive: true);
    }
  });
}
