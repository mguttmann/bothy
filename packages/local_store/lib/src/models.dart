// SPDX-License-Identifier: Apache-2.0

/// Value types of the local store that `domain` (M4-08) does not have: the caller's access to a
/// space or channel, removed targets, outbox entries, the sync state, file cache rows, share
/// entries, search hits, pending transcripts, recent targets and the seen marks of the sidebar status dots. They describe local storage only and hold no rules of the server.
library;

import 'package:domain/domain.dart';

/// Effective grant level on a space or channel (API `Level`, ordered `read` < `write` <
/// `trigger`).
enum AccessLevel implements Coded {
  /// Read.
  read('read'),

  /// Write.
  write('write'),

  /// Trigger agents.
  trigger('trigger'),

  /// A value of a newer server.
  unknown('');

  const AccessLevel(this.code);

  @override
  final String code;

  /// Decodes [code]; a value this version does not know is [unknown].
  static AccessLevel fromCode(String code) {
    for (final value in values) {
      if (value.code == code && code.isNotEmpty) return value;
    }
    return unknown;
  }
}

/// The caller's level and capabilities on a space or channel as the server reported them in
/// `SpaceView` or `ChannelView` (snapshot, `getSpace`, `getChannel`). The interface shows
/// controls by this answer, never by a derivation from grants (15 1 principle 1).
final class AccessView {
  /// Creates an [AccessView].
  const AccessView({required this.level, required this.capabilities});

  /// Effective level.
  final AccessLevel level;

  /// Additional capabilities.
  final List<Capability> capabilities;

  @override
  bool operator ==(Object other) =>
      other is AccessView &&
      other.level == level &&
      _sameList(other.capabilities, capabilities);

  @override
  int get hashCode => Object.hash(level, Object.hashAll(capabilities));
}

bool _sameList<T>(List<T> a, List<T> b) {
  if (a.length != b.length) return false;
  for (var i = 0; i < a.length; i++) {
    if (a[i] != b[i]) return false;
  }
  return true;
}

/// Kind of a removed target: `space`, `channel` and `host` as `AccessTargetKind` of
/// `access.changed` names them (04 8.3), plus `thread` for `thread.moved_out` (M4-14).
enum RemovedTargetKind {
  /// A space with its channels.
  space,

  /// A channel with its threads.
  channel,

  /// A thread.
  thread,

  /// A host of the terminal; ignored here, M4-36 handles its pins.
  host,
}

/// A target whose local content is deleted (04 8.3).
final class TargetRef {
  /// Creates a reference to the target [id] of [kind].
  const TargetRef(this.kind, this.id);

  /// A space.
  TargetRef.space(SpaceId id) : this(RemovedTargetKind.space, id.value);

  /// A channel.
  TargetRef.channel(ChannelId id) : this(RemovedTargetKind.channel, id.value);

  /// A thread.
  TargetRef.thread(ThreadId id) : this(RemovedTargetKind.thread, id.value);

  /// Kind.
  final RemovedTargetKind kind;

  /// Canonical UUID text of the target.
  final String id;

  @override
  bool operator ==(Object other) =>
      other is TargetRef && other.kind == kind && other.id == id;

  @override
  int get hashCode => Object.hash(kind, id);
}

/// State of an outbox entry (15 7.5).
enum OutboxState implements Coded {
  /// Waits for its predecessor in the thread.
  pending('pending'),

  /// In flight.
  sending('sending'),

  /// Backing off after a network error, timeout, `5xx` or `429`.
  waiting('waiting'),

  /// Failed for good (`400`, `404`, `410`, `412`, `413`, `422`); the text stays for copying.
  failed('failed'),

  /// Confirmed by a `2xx` or the echo; the entry leaves the outbox.
  confirmed('confirmed');

  const OutboxState(this.code);

  @override
  final String code;

  /// Whether no further send follows (`failed`, `confirmed`).
  bool get isFinal => this == failed || this == confirmed;

  /// Decodes [code]; throws a [FormatException] for a code this version never writes.
  static OutboxState fromCode(String code) {
    for (final value in values) {
      if (value.code == code) return value;
    }
    throw FormatException('unknown outbox state of ${code.length} characters');
  }
}

/// An entry of the outbox (04 13.2, 15 7.5).
final class OutboxEntry {
  /// Creates an [OutboxEntry].
  const OutboxEntry({
    required this.id,
    required this.kind,
    required this.payload,
    required this.state,
    required this.attempts,
    required this.createdAt,
    required this.stateChangedAt,
    this.threadId,
    this.dependsOn,
    this.expectedVersion,
    this.nextAttemptAt,
    this.lastErrorCode,
    this.lastErrorReason,
    this.conflictCurrent,
  });

  /// UUIDv7: `client_msg_id`, `client_interaction_id` or `Idempotency-Key`.
  final String id;

  /// Name of the operation.
  final String kind;

  /// Thread of the write, if any.
  final ThreadId? threadId;

  /// Entry that must be confirmed first.
  final String? dependsOn;

  /// Request body as JSON text.
  final String payload;

  /// `If-Match` version of an edit.
  final ResourceVersion? expectedVersion;

  /// State.
  final OutboxState state;

  /// Send attempts so far.
  final int attempts;

  /// Earliest next attempt.
  final DateTime? nextAttemptAt;

  /// Problem code of the last failure.
  final String? lastErrorCode;

  /// Reason of the last failure.
  final String? lastErrorReason;

  /// JSON of the `current` revision of a `412`.
  final String? conflictCurrent;

  /// Creation time.
  final DateTime createdAt;

  /// Time of the last state change.
  final DateTime stateChangedAt;

  @override
  bool operator ==(Object other) =>
      other is OutboxEntry &&
      other.id == id &&
      other.kind == kind &&
      other.threadId == threadId &&
      other.dependsOn == dependsOn &&
      other.payload == payload &&
      other.expectedVersion == expectedVersion &&
      other.state == state &&
      other.attempts == attempts &&
      other.nextAttemptAt == nextAttemptAt &&
      other.lastErrorCode == lastErrorCode &&
      other.lastErrorReason == lastErrorReason &&
      other.conflictCurrent == conflictCurrent &&
      other.createdAt == createdAt &&
      other.stateChangedAt == stateChangedAt;

  @override
  int get hashCode => Object.hash(
    id,
    kind,
    threadId,
    dependsOn,
    payload,
    expectedVersion,
    state,
    attempts,
    nextAttemptAt,
    lastErrorCode,
    lastErrorReason,
    conflictCurrent,
    createdAt,
    stateChangedAt,
  );
}

/// The stored sync state (04 7.1, 7.5; 15 6.1 `sync_state`).
final class SyncState {
  /// Creates a [SyncState].
  const SyncState({
    this.cursor,
    this.syncEpoch,
    this.headSeq,
    this.permissionVersion,
    this.gatewaySessionId,
    this.disconnectedAt,
    this.lastSnapshotAt,
  });

  /// Nothing stored yet.
  static const SyncState empty = SyncState();

  /// Cursor; null means "connect without a cursor" (resync).
  final GlobalSeq? cursor;

  /// Sync epoch stored with the cursor.
  final String? syncEpoch;

  /// `head_seq` of the last `ready`.
  final GlobalSeq? headSeq;

  /// `permission_version` of the last `ready`.
  final PermissionVersion? permissionVersion;

  /// Gateway session for `resume`.
  final String? gatewaySessionId;

  /// Time the connection was lost.
  final DateTime? disconnectedAt;

  /// Time of the last snapshot.
  final DateTime? lastSnapshotAt;

  @override
  bool operator ==(Object other) =>
      other is SyncState &&
      other.cursor == cursor &&
      other.syncEpoch == syncEpoch &&
      other.headSeq == headSeq &&
      other.permissionVersion == permissionVersion &&
      other.gatewaySessionId == gatewaySessionId &&
      other.disconnectedAt == disconnectedAt &&
      other.lastSnapshotAt == lastSnapshotAt;

  @override
  int get hashCode => Object.hash(
    cursor,
    syncEpoch,
    headSeq,
    permissionVersion,
    gatewaySessionId,
    disconnectedAt,
    lastSnapshotAt,
  );
}

/// A row of the file cache: where the bytes of one variant of a file lie (15 6.1).
final class FileCacheEntry {
  /// Creates a [FileCacheEntry].
  const FileCacheEntry({
    required this.fileId,
    required this.variant,
    required this.path,
    required this.sizeBytes,
    required this.lastAccessedAt,
  });

  /// The file.
  final FileId fileId;

  /// `original` or a thumbnail variant code.
  final String variant;

  /// Path of the bytes.
  final String path;

  /// Size on disk.
  final int sizeBytes;

  /// Last access.
  final DateTime lastAccessedAt;

  @override
  bool operator ==(Object other) =>
      other is FileCacheEntry &&
      other.fileId == fileId &&
      other.variant == variant &&
      other.path == path &&
      other.sizeBytes == sizeBytes &&
      other.lastAccessedAt == lastAccessedAt;

  @override
  int get hashCode =>
      Object.hash(fileId, variant, path, sizeBytes, lastAccessedAt);
}

/// A file attached to a message of a thread, as the section "Files" of the session column
/// lists it (01 5.1 D1, M4-22).
final class AttachedFile {
  /// Creates an [AttachedFile].
  const AttachedFile({
    required this.messageId,
    required this.threadSeq,
    required this.position,
    required this.file,
  });

  /// The message the file is attached to.
  final MessageId messageId;

  /// The position of that message in its thread.
  final ThreadSeq threadSeq;

  /// The position of the file among the attachments of the message.
  final int position;

  /// The metadata of the file.
  final FileMeta file;

  @override
  bool operator ==(Object other) =>
      other is AttachedFile &&
      other.messageId == messageId &&
      other.threadSeq == threadSeq &&
      other.position == position &&
      other.file == file;

  @override
  int get hashCode => Object.hash(messageId, threadSeq, position, file);
}

/// A share entry taken over from an extension (15 12).
final class ShareInboxEntry {
  /// Creates a [ShareInboxEntry].
  const ShareInboxEntry({
    required this.id,
    required this.payload,
    required this.filePaths,
    required this.createdAt,
    this.targetThreadId,
  });

  /// The `client_msg_id` the extension created.
  final String id;

  /// Thread the person chose, if any.
  final ThreadId? targetThreadId;

  /// Shared text and metadata as JSON text.
  final String payload;

  /// Paths of the shared files.
  final List<String> filePaths;

  /// Creation time.
  final DateTime createdAt;

  @override
  bool operator ==(Object other) =>
      other is ShareInboxEntry &&
      other.id == id &&
      other.targetThreadId == targetThreadId &&
      other.payload == payload &&
      _sameList(other.filePaths, filePaths) &&
      other.createdAt == createdAt;

  @override
  int get hashCode => Object.hash(
    id,
    targetThreadId,
    payload,
    Object.hashAll(filePaths),
    createdAt,
  );
}

/// What a row of the offline search index stands for (14 6).
enum SearchKind implements Coded {
  /// A message.
  message('message'),

  /// The title of a thread.
  threadTitle('thread_title'),

  /// The transcript of a voice message.
  transcript('transcript');

  const SearchKind(this.code);

  @override
  final String code;

  /// Decodes [code]; throws a [FormatException] for a code this version never writes.
  static SearchKind fromCode(String code) {
    for (final value in values) {
      if (value.code == code) return value;
    }
    throw FormatException('unknown search kind of ${code.length} characters');
  }
}

/// A hit of the offline search (14 6).
final class SearchHit {
  /// Creates a [SearchHit].
  const SearchHit({
    required this.kind,
    required this.targetId,
    required this.snippet,
    required this.rank,
    this.threadId,
    this.channelId,
    this.spaceId,
  });

  /// What was found.
  final SearchKind kind;

  /// Message, thread or file ID.
  final String targetId;

  /// Thread of the hit.
  final ThreadId? threadId;

  /// Channel of the hit.
  final ChannelId? channelId;

  /// Space of the hit.
  final SpaceId? spaceId;

  /// Part of the text with each match between [SearchDaoMarks.open] and [SearchDaoMarks.close].
  final String snippet;

  /// `bm25` score; lower is more relevant.
  final double rank;
}

/// A voice file whose done transcript is not in the offline search yet (14 6), with the
/// location of the stored message that attaches it; `SearchDao.watchTranscriptsToIndex` hands
/// it out and `SearchDao.indexTranscript` takes it.
final class PendingTranscript {
  /// Creates a [PendingTranscript].
  const PendingTranscript({
    required this.fileId,
    required this.threadId,
    required this.channelId,
    this.spaceId,
  });

  /// The file with the transcript.
  final FileId fileId;

  /// Thread of the attaching message.
  final ThreadId threadId;

  /// Channel of the attaching message.
  final ChannelId channelId;

  /// Space of the channel; null for direct messages or a channel not stored.
  final SpaceId? spaceId;

  @override
  bool operator ==(Object other) =>
      other is PendingTranscript &&
      other.fileId == fileId &&
      other.threadId == threadId &&
      other.channelId == channelId &&
      other.spaceId == spaceId;

  @override
  int get hashCode => Object.hash(fileId, threadId, channelId, spaceId);
}

/// Kind of a recently visited target of the quick switcher (brief M4-23 Design note 3).
enum RecentTargetKind implements Coded {
  /// A space.
  space('space'),

  /// A channel.
  channel('channel'),

  /// A thread.
  thread('thread');

  const RecentTargetKind(this.code);

  @override
  final String code;

  /// Decodes [code]; throws a [FormatException] for a code this version never writes.
  static RecentTargetKind fromCode(String code) {
    for (final value in values) {
      if (value.code == code) return value;
    }
    throw FormatException(
      'unknown recent target kind of ${code.length} characters',
    );
  }
}

/// A recently visited space, channel or thread on this device (`recent_targets`, 01 D6).
final class RecentTarget {
  /// Creates a [RecentTarget].
  const RecentTarget({
    required this.kind,
    required this.targetId,
    required this.visitedAt,
  });

  /// What was visited.
  final RecentTargetKind kind;

  /// Canonical UUID text of the space, channel or thread.
  final String targetId;

  /// Time of the last visit, in UTC.
  final DateTime visitedAt;

  @override
  bool operator ==(Object other) =>
      other is RecentTarget &&
      other.kind == kind &&
      other.targetId == targetId &&
      other.visitedAt == visitedAt;

  @override
  int get hashCode => Object.hash(kind, targetId, visitedAt);
}

/// The run and its state a chat showed when the person last had it open on this device
/// (`thread_seen_states`, 01 6.17).
final class ThreadSeenState {
  /// Creates a [ThreadSeenState].
  const ThreadSeenState({
    required this.threadId,
    required this.runId,
    required this.runState,
  });

  /// The chat.
  final ThreadId threadId;

  /// Its newest run when the person last saw it.
  final RunId runId;

  /// The state of that run then; a code of a newer app reads [RunState.unknown].
  final RunState runState;

  @override
  bool operator ==(Object other) =>
      other is ThreadSeenState &&
      other.threadId == threadId &&
      other.runId == runId &&
      other.runState == runState;

  @override
  int get hashCode => Object.hash(threadId, runId, runState);

  @override
  String toString() =>
      'ThreadSeenState(${threadId.value}, ${runId.value}, ${runState.code})';
}

/// A REST read that follows a committed page or snapshot of the sync engine and has not stored
/// its result yet (`pending_reads`, version 19). The sync engine names the reads; this package
/// only keeps them.
final class PendingRead {
  /// Creates a [PendingRead].
  const PendingRead({
    required this.kind,
    this.targetId = '',
    required this.seq,
    this.args,
  });

  /// The read, for example `channel.structure` or `message`.
  final String kind;

  /// The object of the read; empty when the read has none.
  final String targetId;

  /// The highest global `seq` that asked for the read.
  final int seq;

  /// Arguments of the read (JSON values), or null.
  final Map<String, Object?>? args;

  @override
  bool operator ==(Object other) =>
      other is PendingRead &&
      other.kind == kind &&
      other.targetId == targetId &&
      other.seq == seq;

  @override
  int get hashCode => Object.hash(kind, targetId, seq);

  @override
  String toString() => 'PendingRead($kind, $targetId, $seq)';
}

/// The pinned key of one host on this device (`host_key_pins`, 15 6.1 and 23.3).
final class StoredHostKeyPin {
  /// Creates a [StoredHostKeyPin].
  const StoredHostKeyPin({
    required this.hostId,
    required this.noisePublicKey,
    required this.keyGeneration,
    required this.keyFingerprint,
    required this.firstSeenAt,
  });

  /// The host.
  final HostId hostId;

  /// The static X25519 key of the host, base64url without padding as in `Host`.
  final String noisePublicKey;

  /// `key_generation` of the host when the pin was written.
  final int keyGeneration;

  /// `key_fingerprint` of the host when the pin was written.
  final String keyFingerprint;

  /// When this device first saw the key, in UTC.
  final DateTime firstSeenAt;

  @override
  bool operator ==(Object other) =>
      other is StoredHostKeyPin &&
      other.hostId == hostId &&
      other.noisePublicKey == noisePublicKey &&
      other.keyGeneration == keyGeneration &&
      other.keyFingerprint == keyFingerprint &&
      other.firstSeenAt == firstSeenAt;

  @override
  int get hashCode => Object.hash(
    hostId,
    noisePublicKey,
    keyGeneration,
    keyFingerprint,
    firstSeenAt,
  );
}

/// The markers of a [SearchHit.snippet]: control characters that never occur in Markdown, so
/// the interface can split the text without escaping.
abstract final class SearchDaoMarks {
  /// Start of a match.
  static const String open = '\u0002';

  /// End of a match.
  static const String close = '\u0003';

  /// Text left out.
  static const String ellipsis = '…';
}

/// The contiguous window of a thread (15 7.3 item 4): the messages of the loaded range that ends
/// at the newest loaded message, and the gaps next to it, where M4-14 shows a loading row.
///
/// Two windows with equal messages in the same order and equal gaps are equal, so a watcher
/// can tell a window that changed from one that was only read again.
final class ContiguousWindow {
  /// Creates a [ContiguousWindow].
  const ContiguousWindow({
    required this.messages,
    this.gapBefore,
    this.gapAfter,
  });

  /// Messages in ascending `thread_seq`.
  final List<Message> messages;

  /// Missing positions directly before the window, if any.
  final SeqRange? gapBefore;

  /// Missing positions between the window and the thread's `last_message_seq`, if any.
  final SeqRange? gapAfter;

  @override
  bool operator ==(Object other) {
    if (identical(this, other)) return true;
    if (other is! ContiguousWindow ||
        other.gapBefore != gapBefore ||
        other.gapAfter != gapAfter ||
        other.messages.length != messages.length) {
      return false;
    }
    for (var i = 0; i < messages.length; i++) {
      if (other.messages[i] != messages[i]) return false;
    }
    return true;
  }

  @override
  int get hashCode =>
      Object.hash(Object.hashAll(messages), gapBefore, gapAfter);
}

/// Why the local database cannot be read with the key of the key source (FIX-client-db-key).
enum LocalStoreKeyReason {
  /// The key does not decrypt the file (`SQLITE_NOTADB`, `SQLITE_CORRUPT`).
  wrongKey('wrong_key'),

  /// The secret store has no key while the database file of the key exists: the key source
  /// creates no new one, because a new key never opens the file.
  keyMissing('key_missing');

  const LocalStoreKeyReason(this.code);

  /// The fixed reason code for logs; never a secret.
  final String code;
}

/// The key of the key source does not open the database file, or the key is gone while the
/// file exists ([reason]). The message never contains the key.
///
/// A file the device cannot read at the moment is no key error but a
/// [LocalStoreUnavailableError].
final class LocalStoreKeyError implements Exception {
  /// Creates the error with its [reason].
  const LocalStoreKeyError([this.reason = LocalStoreKeyReason.wrongKey]);

  /// Why the key does not open the file.
  final LocalStoreKeyReason reason;

  @override
  String toString() =>
      'LocalStoreKeyError: the key does not open the local database (${reason.code})';
}

/// The database file cannot be read at the moment (FIX-client-db-key): SQLite answered with a
/// code other than `SQLITE_NOTADB` and `SQLITE_CORRUPT`, for example the iOS file protection of
/// a locked device (`SQLITE_CANTOPEN`, `SQLITE_IOERR`, `SQLITE_PERM`, `SQLITE_AUTH`) or a busy
/// or locked file. Nothing about the key or the file is wrong, so the caller tries again later
/// and never deletes the file for it.
final class LocalStoreUnavailableError implements Exception {
  /// Creates the error with the primary SQLite result code [resultCode].
  const LocalStoreUnavailableError(this.resultCode);

  /// The primary SQLite result code (the extended code masked with `0xFF`).
  final int resultCode;

  static const Map<int, String> _names = {
    3: 'perm',
    5: 'busy',
    6: 'locked',
    7: 'nomem',
    10: 'ioerr',
    13: 'full',
    14: 'cantopen',
    23: 'auth',
  };

  /// The fixed reason code for logs; never a secret.
  String get code => _names[resultCode] ?? 'other';

  @override
  String toString() =>
      'LocalStoreUnavailableError: sqlite $resultCode ($code), try again later';
}

/// The SQLite library lacks a feature the store needs (encryption or FTS5), or the key source
/// returned a key of the wrong length. The message never contains the key.
final class LocalStoreSetupError implements Exception {
  /// Creates the error with a [message] that names the missing feature.
  const LocalStoreSetupError(this.message);

  /// What is missing.
  final String message;

  @override
  String toString() => 'LocalStoreSetupError: $message';
}
