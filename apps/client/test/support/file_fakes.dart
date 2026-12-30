// SPDX-License-Identifier: Apache-2.0

// Fakes of the file and voice ports (brief M4-22 Tests: fake recorder, fake players, no
// dialogs) and a harness of the upload path: the fake server of M4-17 on 127.0.0.1, Alex's
// REST client, an in-memory database and an outbox with the app's executors.

import 'dart:async';
import 'dart:io';

import 'package:api_client/api_client.dart' hide File;
import 'package:client/files/file_ports.dart';
import 'package:client/files/phone_files.dart';
import 'package:client/files/ticket_player.dart';
import 'package:client/files/upload_executor.dart';
import 'package:client/phone/compose/media_picker.dart';
import 'package:client/sync/thread_ops.dart';
import 'package:client/voice/recorder.dart';
import 'package:domain/domain.dart';
import 'package:fake_server/testing.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter/widgets.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import 'fakes.dart';
import 'other_device.dart';

/// A picker that returns what the test sets.
class FakePicker implements FilePicker {
  /// The files the next [pickFiles] returns.
  List<PickedFile> next = const [];

  /// The path the next [saveTarget] returns, or null for "cancelled".
  String? saveTo;

  /// The names asked for in [saveTarget].
  final List<String> asked = [];

  @override
  Future<List<PickedFile>> pickFiles() async => next;

  @override
  Future<SaveTarget?> saveTarget(String suggestedName) async {
    asked.add(suggestedName);
    final path = saveTo;
    return path == null ? null : SaveTarget(path);
  }
}

/// The save dialog and the share sheet of a phone: records the name and the bytes of each file
/// the system would see, then ends as the test sets.
class FakePhoneDialogs {
  /// Creates the dialogs with the temporary folder [temporary].
  FakePhoneDialogs(this.temporary);

  /// The app's temporary folder.
  final Directory temporary;

  /// The stored files: name and bytes.
  final List<(String, List<int>)> saved = [];

  /// The shared files: name and bytes.
  final List<(String, List<int>)> shared = [];

  /// The paths the system got.
  final List<String> paths = [];

  /// When set, the next dialogs throw it; [cancelled] is what the runners throw on Cancel.
  Object? error;

  /// When set, a dialog stays open until it completes.
  Completer<void>? gate;

  /// The lines of the log.
  final List<String> log = [];

  /// The person closed the dialog.
  static final Object cancelled = PlatformException(code: 'cancelled');

  /// The ports over these dialogs.
  late final PhoneFiles files = phoneFiles();

  /// The app's adapter; [keepShared] as on Android.
  PhoneFiles phoneFiles({bool keepShared = false}) => PhoneFiles(
    save: (path) => _show(path, saved),
    share: (path) => _show(path, shared),
    temporary: () async => temporary,
    keepShared: keepShared,
    log: log.add,
  );

  Future<void> _show(String path, List<(String, List<int>)> to) async {
    final file = File(path);
    paths.add(path);
    final entry = (file.uri.pathSegments.last, file.readAsBytesSync());
    await gate?.future;
    if (error case final e?) throw e;
    to.add(entry);
  }

  /// The files that are still in the temporary folder.
  List<File> get leftovers => temporary.existsSync()
      ? temporary.listSync(recursive: true).whereType<File>().toList()
      : const [];
}

/// A clipboard with the files the test sets.
class FakePaste implements PasteSource {
  /// The files on the clipboard.
  List<PickedFile> files = const [];

  @override
  Future<List<PickedFile>> read(Directory scratch) async => files;
}

/// An opener that records the paths.
class FakeOpener implements FileOpener {
  /// Creates the opener; [answer] is what the system says.
  FakeOpener({this.answer = true});

  /// What [open] answers.
  final bool answer;

  /// The opened paths.
  final List<String> opened = [];

  @override
  Future<bool> open(String path) async {
    opened.add(path);
    return answer;
  }
}

/// A recorder that writes [bytes] as the recording.
class FakeRecorder implements VoiceRecorder {
  /// Creates the recorder; [permitted] answers [hasPermission].
  FakeRecorder({this.permitted = true, List<int>? bytes})
    : bytes = bytes ?? _m4a;

  /// Whether the microphone may be used.
  bool permitted;

  /// The bytes of the recording.
  final List<int> bytes;

  /// The calls, for assertions.
  final List<String> calls = [];

  /// The bit rate of the last start.
  int? bitRate;

  /// When set, [start] waits for it, so a test can act while a start is pending.
  Completer<void>? startGate;

  /// When set, [stop] waits for it, so a test can act while the recorder finishes the file.
  Completer<void>? stopGate;

  /// When set, [stop] throws it.
  Object? stopError;

  /// When set, the duration [stop] reports (the `mvhd` duration of a real recording);
  /// otherwise the real time since [start].
  Duration? duration;

  String? _path;
  DateTime? _started;
  final StreamController<double> _levels = StreamController.broadcast();

  @override
  Future<bool> hasPermission() async {
    calls.add('permission');
    return permitted;
  }

  @override
  Future<void> start({required String path, required int bitRate}) async {
    calls.add('start');
    await startGate?.future;
    this.bitRate = bitRate;
    _path = path;
    _started = DateTime.now();
  }

  @override
  Future<RecordedFile?> stop() async {
    calls.add('stop');
    await stopGate?.future;
    final error = stopError;
    if (error != null) throw error;
    final path = _path;
    if (path == null) return null;
    await File(path).writeAsBytes(bytes, flush: true);
    return RecordedFile(
      path: path,
      duration: duration ?? DateTime.now().difference(_started!),
      sizeBytes: bytes.length,
    );
  }

  @override
  Future<void> cancel() async {
    calls.add('cancel');
    _path = null;
  }

  @override
  Stream<double> get amplitude => _levels.stream;

  @override
  Future<void> dispose() async {
    calls.add('dispose');
    await _levels.close();
  }

  /// The start of an MP4 file (`ftyp` box of an `.m4a`), so the fake server detects
  /// `audio/mp4`.
  static const List<int> _m4a = [
    0x00, 0x00, 0x00, 0x18, 0x66, 0x74, 0x79, 0x70, 0x4d, 0x34, 0x41, 0x20, //
    0x00, 0x00, 0x00, 0x00, 0x4d, 0x34, 0x41, 0x20, 0x69, 0x73, 0x6f, 0x6d,
  ];
}

/// A player that records what it was asked to do.
class FakePlayer implements TicketPlayer {
  /// Every player created, for assertions.
  static final List<FakePlayer> created = [];

  /// Creates the player and records it in [created].
  FakePlayer() {
    created.add(this);
  }

  /// The URLs played.
  final List<Uri> played = [];

  /// The speeds set.
  final List<double> speeds = [];

  /// Whether [dispose] ran.
  bool disposed = false;

  final StreamController<PlayerPhase> _phases = StreamController.broadcast();
  final StreamController<Duration> _position = StreamController.broadcast();

  @override
  Future<void> play(Uri url) async {
    played.add(url);
    _phases.add(PlayerPhase.playing);
  }

  @override
  Future<void> pause() async => _phases.add(PlayerPhase.paused);

  /// How often [resume] ran.
  int resumed = 0;

  @override
  Future<void> resume() async {
    resumed++;
    _phases.add(PlayerPhase.playing);
  }

  @override
  Future<void> setSpeed(double speed) async => speeds.add(speed);

  @override
  Stream<Duration> get position => _position.stream;

  @override
  Stream<PlayerPhase> get phases => _phases.stream;

  /// Ends the playback.
  void complete() => _phases.add(PlayerPhase.completed);

  @override
  Future<void> dispose() async {
    disposed = true;
    await _phases.close();
    await _position.close();
  }
}

/// The ports of files and voice with the fakes above.
FilePorts fakeFilePorts({
  FilePicker? picker,
  FakePaste? paste,
  FileOpener? opener,
  FakeRecorder? recorder,
  FakeMediaPort? media,
  Directory? temporary,
}) => FilePorts(
  picker: picker ?? FakePicker(),
  paste: paste ?? FakePaste(),
  opener: opener ?? FakeOpener(),
  recorder: () => recorder ?? FakeRecorder(),
  player: FakePlayer.new,
  video: (url, renew) => const SizedBox(key: ValueKey('file.video.surface')),
  media: () => media ?? FakeMediaPort(),
  // The phone's temporary folder (brief M5-07): the test's own, or one below the host's.
  temporary: () async =>
      temporary ?? Directory.systemTemp.createTempSync('phone-temp'),
);

/// A camera and photo picker that return what the test sets (brief M5-07 Tests, M5-16).
class FakeMediaPort implements MediaPickerPort {
  /// The next photo of the camera, and of the library while [many] is null: a file the test
  /// wrote, or null for "cancelled".
  RawMedia? next;

  /// The next photos of the library, in the picker's order; an empty list is "cancelled".
  List<RawMedia>? many;

  /// When set, the picker throws it (for example [MediaAccessDenied]).
  Object? error;

  /// The sources asked for, in order.
  final List<MediaSource> asked = [];

  /// The limit of every library call, in order.
  final List<int?> limits = [];

  /// The files of a pick during which the system ended the app; [takeLost] hands them out
  /// once.
  List<RawMedia> lost = [];

  /// When set, [takeLost] throws it (the platform cannot be asked).
  Object? lostError;

  /// How often [takeLost] was called.
  int lostTaken = 0;

  @override
  Future<List<RawMedia>> takeLost() async {
    lostTaken++;
    final e = lostError;
    if (e != null) throw e;
    final out = lost;
    lost = [];
    return out;
  }

  @override
  Future<RawMedia?> camera() async {
    asked.add(MediaSource.camera);
    final e = error;
    if (e != null) throw e;
    return next;
  }

  @override
  Future<List<RawMedia>> library({int? limit}) async {
    asked.add(MediaSource.library);
    limits.add(limit);
    final e = error;
    if (e != null) throw e;
    final one = next;
    return many ?? [?one];
  }
}

/// The fake server with Alex's REST client, an in-memory database and an outbox with the
/// message, upload and attaching executors of the app (brief M4-22 Design notes 1 and 2).
class UploadHarness {
  UploadHarness._(
    this.server,
    this.seed,
    this.alex,
    this.db,
    this.outbox,
    this.progress,
    this.folder,
  );

  /// Starts the fake (parts of [partBytes]) and the outbox (not started); [readRetry] is the
  /// read retry of Alex's REST client (none by default). With [posts] the outbox also sends new
  /// forum posts (`createThread` and the forum's draft writes, as the app registers them); with
  /// [drafts] the draft writes of a thread (`putThreadDraft`). [now] is the fake's clock.
  static Future<UploadHarness> start({
    int partBytes = 4,
    ReadRetryPolicy? readRetry,
    bool posts = false,
    bool drafts = false,
    DateTime Function()? now,
  }) async {
    final server = await FakeServer.start(options: FakeServerOptions(now: now));
    final seed = WorldSeed.standard(server.world);
    server.world.fileSettings.partBytes = partBytes;
    final alex = OtherDevice(server, readRetry: readRetry);
    await alex.signIn();
    final db = openInMemoryForTests();
    final progress = UploadProgress();
    final executors = OutboxExecutors();
    MessageOps.register(executors, alex.auth.api);
    if (posts) ThreadOps.register(executors, alex.auth.api, (_) async {});
    if (drafts) PersonalOps.register(executors, alex.auth.api);
    UploadOps.register(
      executors,
      alex.auth.api,
      progress,
      baseUrl: server.baseUri,
      sendIdle: AppConfig.defaults().httpSendIdleTimeout,
    );
    AttachmentMessageOps.wrap(executors, progress);
    final folder = await Directory.systemTemp.createTemp('uploads');
    return UploadHarness._(
      server,
      seed,
      alex,
      db,
      _outboxOn(db, executors),
      progress,
      folder,
    ).._executors = executors;
  }

  static int _n = 0;

  static Outbox _outboxOn(LocalDatabase db, OutboxExecutors executors) =>
      Outbox(
        db: db,
        executors: executors,
        config: AppConfig.defaults().withOverrides(fastConfig),
        ids: Uuid7Generator(
          nowMillis: () => DateTime.now().millisecondsSinceEpoch,
          random: (bits) => (_n++ * 7919) % (1 << (bits > 30 ? 30 : bits)),
        ),
      );

  late OutboxExecutors _executors;

  /// A new outbox on the same database and executors, as the next start of the app builds
  /// it; the caller closes it.
  Outbox reopen() => _outboxOn(db, _executors);

  /// The fake.
  final FakeServer server;

  /// Alex, Sam and their channels.
  final WorldSeed seed;

  /// Alex's device.
  final OtherDevice alex;

  /// The local database.
  final LocalDatabase db;

  /// The outbox.
  final Outbox outbox;

  /// The upload progress.
  final UploadProgress progress;

  /// A temporary folder for the files to send.
  final Directory folder;

  /// Alex's REST client.
  ApiClient get api => alex.auth.api;

  /// Writes [bytes] as [name] into [folder].
  Future<File> file(String name, List<int> bytes) async {
    final f = File('${folder.path}/$name');
    await f.writeAsBytes(bytes, flush: true);
    return f;
  }

  /// Stops the outbox, the database and the fake and deletes [folder].
  Future<void> stop() async {
    await outbox.close();
    await db.close();
    await alex.dispose();
    await server.stop();
    if (folder.existsSync()) await folder.delete(recursive: true);
  }
}
