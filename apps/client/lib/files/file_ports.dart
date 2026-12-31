// SPDX-License-Identifier: Apache-2.0

/// The outside world of files and voice (brief M4-22 Scope and Design note 4): the file
/// picker and save dialog, the clipboard, opening a file with the system, the microphone,
/// the media players and, on the phone, the camera and the photo picker (brief M5-07). The
/// app takes them from `AppPorts.files`; tests replace them.
library;

import 'dart:io';

import 'package:file_selector/file_selector.dart' as selector;
import 'package:flutter/widgets.dart';
import 'package:pasteboard/pasteboard.dart';
import 'package:path_provider/path_provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../phone/compose/media_picker.dart';
import '../voice/recorder.dart';
import 'ticket_player.dart';

/// A file the person picked, dropped or pasted: where it lies and its name.
final class PickedFile {
  /// Creates the file at [path] named [name]; [owned] marks a file the app wrote itself (a
  /// pasted image), which goes once its upload is complete.
  const PickedFile({
    required this.path,
    required this.name,
    this.owned = false,
  });

  /// The file on disk.
  final String path;

  /// The name to send (the last path segment; the server sanitizes it again, 12 6.2).
  final String name;

  /// Whether the app wrote the file (it deletes it after the upload).
  final bool owned;
}

/// Where a file is written that the person saves.
///
/// Write the file at [path], then call [finish], and call [dispose] in every outcome. On a
/// desktop the person chose [path] before, so both do nothing; on a phone `PhoneFiles` hands
/// out a temporary copy, which [finish] stores with the system's dialog and [dispose] deletes.
base class SaveTarget {
  /// Creates the target of the file at [path].
  const SaveTarget(this.path);

  /// The file to write.
  final String path;

  /// Stores the written file; false when the person cancelled. Throws [SaveFailed].
  Future<bool> finish() async => true;

  /// Removes what was only temporary.
  Future<void> dispose() async {}
}

/// A file could not be stored or shared; the cause is in the diagnostic log.
final class SaveFailed implements Exception {
  /// Creates the failure.
  const SaveFailed();
}

/// The open and save dialogs of the platform.
abstract interface class FilePicker {
  /// Lets the person pick files; empty when cancelled.
  Future<List<PickedFile>> pickFiles();

  /// Where to write a file to save as [suggestedName]; null when the person cancelled. Throws
  /// [SaveFailed].
  Future<SaveTarget?> saveTarget(String suggestedName);
}

/// The files of the clipboard (paste, brief M4-22 Scope).
abstract interface class PasteSource {
  /// The files on the clipboard, or an image written into [scratch] as a PNG; empty when the
  /// clipboard holds neither.
  Future<List<PickedFile>> read(Directory scratch);
}

/// Opens a local file outside the app: with the system's default app on a desktop, through the
/// share sheet on a phone (`PhoneFiles`).
abstract interface class FileOpener {
  /// Opens [path]; false when the system refused.
  Future<bool> open(String path);
}

/// Builds the video surface of a ticket URL (12 9.2); the URL is a bearer secret for a short
/// time, so the surface keeps it in memory only, and `renew` mints a new one when it expired
/// during the playback.
typedef VideoSurfaceBuilder = Widget Function(
  Uri ticketUrl,
  Future<Uri> Function() renew,
);

/// The ports of files and voice.
///
/// Example: `FilePorts(picker: fakePicker, recorder: FakeRecorder.new)` in a test.
final class FilePorts {
  /// Creates the ports; every one has the platform implementation as its default.
  FilePorts({
    FilePicker? picker,
    PasteSource? paste,
    FileOpener? opener,
    VoiceRecorder Function()? recorder,
    TicketPlayer Function()? player,
    VideoSurfaceBuilder? video,
    MediaPickerPort Function()? media,
    Future<Directory> Function()? temporary,
  }) : picker = picker ?? const SelectorFilePicker(),
       paste = paste ?? const PasteboardSource(),
       opener = opener ?? const LauncherFileOpener(),
       recorder = recorder ?? RecordVoiceRecorder.new,
       player = player ?? AudioTicketPlayer.new,
       video =
           video ?? ((url, renew) => TicketVideoView(url: url, renew: renew)),
       media = media ?? ImagePickerPort.new,
       temporary = temporary ?? getTemporaryDirectory;

  /// The open and save dialogs.
  final FilePicker picker;

  /// The clipboard.
  final PasteSource paste;

  /// Opens files with the system.
  final FileOpener opener;

  /// Creates a recorder for one recording (package `record`, 15 13).
  final VoiceRecorder Function() recorder;

  /// Creates an audio player for one playback.
  final TicketPlayer Function() player;

  /// Builds the video surface of a ticket URL.
  final VideoSurfaceBuilder video;

  /// Creates the camera and photo picker of the phone (brief M5-07 Design note 4); created on
  /// the first use, so a desktop build never touches it.
  final MediaPickerPort Function() media;

  /// The app's temporary folder, where the phone records voice messages and writes photos
  /// before the outbox takes them (brief M5-07 requirement 16): private to the app, never a
  /// shared or public location.
  final Future<Directory> Function() temporary;
}

/// [FilePicker] over package `file_selector`. Only its desktop implementations have a save
/// dialog; on a phone `PhoneFiles` saves.
final class SelectorFilePicker implements FilePicker {
  /// Creates the picker.
  const SelectorFilePicker();

  @override
  Future<List<PickedFile>> pickFiles() async => [
    for (final f in await selector.openFiles())
      PickedFile(path: f.path, name: f.name),
  ];

  @override
  Future<SaveTarget?> saveTarget(String suggestedName) async {
    final chosen = await selector.getSaveLocation(suggestedName: suggestedName);
    return chosen == null ? null : SaveTarget(chosen.path);
  }
}

/// [PasteSource] over package `pasteboard`: copied files, else a copied image.
final class PasteboardSource implements PasteSource {
  /// Creates the source.
  const PasteboardSource();

  @override
  Future<List<PickedFile>> read(Directory scratch) async {
    final paths = await Pasteboard.files();
    if (paths.isNotEmpty) {
      return [
        for (final p in paths)
          PickedFile(path: p, name: p.split(Platform.pathSeparator).last),
      ];
    }
    final image = await Pasteboard.image;
    if (image == null || image.isEmpty) return const [];
    await scratch.create(recursive: true);
    final name = 'pasted-${DateTime.now().toUtc().millisecondsSinceEpoch}.png';
    final file = File('${scratch.path}${Platform.pathSeparator}$name');
    await file.writeAsBytes(image, flush: true);
    return [PickedFile(path: file.path, name: name, owned: true)];
  }
}

/// [FileOpener] of the desktop over package `url_launcher` with a `file:` URI. Never on a
/// phone: iOS hands the file to an app of its own choice and Android refuses the URI.
final class LauncherFileOpener implements FileOpener {
  /// Creates the opener.
  const LauncherFileOpener();

  @override
  Future<bool> open(String path) => launchUrl(Uri.file(path));
}
