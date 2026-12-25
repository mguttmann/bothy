// SPDX-License-Identifier: Apache-2.0

/// Catch-up and reconciliation (15 7.3, 04 7; brief M4-14 Design note 1): the
/// [SessionListener] that applies the snapshot of `ready`, the pages of the catch-up, live
/// events, `cursor`, `catchup.complete` and `resync_required`, and wipes the account on a
/// revocation (04 8.5).
library;

import 'dart:async';

import 'package:api_client/api_client.dart'
    show
        GatewayReady,
        GatewayResumed,
        GatewayResyncRequired,
        GatewayResyncRequiredReasonEnum,
        Snapshot,
        standardSerializers;
import 'package:auth/auth.dart';
import 'package:built_value/serializer.dart';
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';

import 'appliers/message_appliers.dart';
import 'appliers/personal_appliers.dart';
import 'appliers/thread_appliers.dart';
import 'appliers/wake_appliers.dart' as wakes;
import 'backoff.dart';
import 'connection_state.dart';
import 'dispatcher.dart';
import 'ephemeral_store.dart';
import 'fetcher.dart';
import 'follow_ups.dart';
import 'frames.dart';
import 'gap_filler.dart';
import 'host_events.dart';
import 'isolate_decode.dart';
import 'notifications.dart';
import 'ports.dart';
import 'session_listener.dart';
import 'snapshot_applier.dart';
import 'status_events.dart';
import 'sync_events.dart';
import 'wire.dart';

/// Keeps the local database equal to what the server lets the person see (15 7.3).
///
/// A gateway page is the run of `dispatch` frames up to the next `cursor` frame or
/// `catchup.complete`; it is applied in one transaction with the cursor of that frame
/// (D-M4-14-1). In the live phase every durable event is its own transaction with `cursor =
/// seq`. `resync_required` empties the mirror (never outbox, drafts or share inbox), loads the
/// snapshot and continues live on the same connection (04 7.3). `4012` (watched through
/// [watchConnection]) and `session.revoked` of this session wipe the database and emit
/// [SignedOutNotice]; nothing is applied after that.
///
/// A commit that fails (a page, the snapshot of `ready` or of a resync) leaves rows and cursor
/// as they were; the listener applies nothing more of that session and asks the connection to
/// reconnect ([SessionControl.reconnect]) after the reconnect backoff, so the next session
/// repeats the page from the stored cursor. A page that fails again at the same cursor is
/// passed by a snapshot, reported as [Resynced] with [Resynced.pageFailed]
/// (docs/decisions.d/AUD-pkg-sync-engine-01.md).
///
/// The hooks are no-ops by default; M4-17 wires the outbox ([onEcho]), the run store
/// ([onRunUpdated]) and the outbox start ([onLive]).
///
/// Example:
/// ```dart
/// final catchUp = CatchUpListener(
///   db: db,
///   fetcher: ApiFetcher(apiClient),
///   config: appConfig,
///   clock: const SystemClock(),
///   identity: AuthIdentity(authSession),
/// );
/// final connection = GatewayConnection(/* ... */ listener: catchUp);
/// catchUp.watchConnection(connection.states);
/// catchUp.notices.listen(handleNotice);
/// ```
final class CatchUpListener implements SessionListener {
  /// Creates the listener.
  ///
  /// [config] supplies `client.sync.parse_offload_bytes`, `sync.typing_ttl` (D-W-115) and the
  /// bounds of the frames held in memory, `client.sync.max_page_events` and
  /// `client.sync.max_held_frames`;
  /// [openThreads] names the threads in focus, reloaded after a resync; [random] draws the
  /// jitter of the snapshot retries of a resync and of the reconnects after a failed commit
  /// (`sync.reconnect_backoff_base`, `sync.reconnect_backoff_cap`); [logHook] receives one
  /// line per notable step, never content.
  CatchUpListener({
    required LocalDatabase db,
    required Fetcher fetcher,
    required AppConfig config,
    required Clock clock,
    LocalIdentity identity = const FixedIdentity(),
    FileCacheEraser? eraser,
    DraftEditing? draftEditing,
    Iterable<ThreadId> Function()? openThreads,
    EchoHook? onEcho,
    RunUpdatedHook? onRunUpdated,
    void Function()? onLive,
    void Function()? onWipe,
    this._logHook,
    RandomSource? random,
  }) : _db = db,
       _clock = clock,
       _offloadBytes = config.syncParseOffloadBytes,
       _maxPageEvents = config.syncMaxPageEvents,
       _maxHeldFrames = config.syncMaxHeldFrames,
       _openThreads = openThreads ?? (() => const <ThreadId>[]),
       _onLive = onLive ?? _noop,
       _onWipe = onWipe ?? _noop {
    ephemeral = EphemeralStore(clock: clock, typingTtl: config.typingTtl);
    _sync = SyncContext(
      db: db,
      fetcher: fetcher,
      identity: identity,
      draftEditing: draftEditing ?? const _NobodyTyping(),
      eraser: eraser ?? const _NoEraser(),
      ephemeral: ephemeral,
      gaps: gaps,
      notify: _notify,
      onEcho: onEcho ?? (_, _) {},
      onRunUpdated: onRunUpdated ?? (_) {},
      onNotification: _hint,
      log: _log,
    );
    final jitter = random ?? SystemRandomSource();
    _resyncBackoff = ReconnectBackoff(
      base: config.reconnectBackoffBase,
      cap: config.reconnectBackoffCap,
      random: jitter,
    );
    _failureBackoff = ReconnectBackoff(
      base: config.reconnectBackoffBase,
      cap: config.reconnectBackoffCap,
      random: jitter,
    );
    _dispatcher = Dispatcher(_sync);
    _snapshots = SnapshotApplier(_sync);
  }

  static void _noop() {}

  final LocalDatabase _db;
  final Clock _clock;
  final int _offloadBytes;
  final int _maxPageEvents;
  final int _maxHeldFrames;
  final Iterable<ThreadId> Function() _openThreads;
  final void Function() _onLive;

  /// Called when a wipe begins, before the database closes, so its readers can let go of it
  /// (docs/decisions.d/FIX-LOGOUT-DB-ORDER.md, LDO/5).
  final void Function() _onWipe;
  final void Function(String line)? _logHook;
  late final SyncContext _sync;
  late final Dispatcher _dispatcher;
  late final SnapshotApplier _snapshots;

  /// Typing and agent presence in memory.
  late final EphemeralStore ephemeral;

  /// The gaps of thread positions; [onFocus] retries a failed fill.
  final GapFiller gaps = GapFiller();

  final StreamController<SyncNotice> _notices =
      StreamController<SyncNotice>.broadcast(sync: true);
  final StreamController<NotificationCreated> _hints =
      StreamController<NotificationCreated>.broadcast(sync: true);
  final List<Map<String, Object?>> _page = [];
  StreamSubscription<ConnectionState>? _states;
  Future<void> _background = Future<void>.value();
  int _pendingReads = 0;

  /// The follow-up reads queued in this process, by kind and target, with the `seq` each was
  /// queued for (#1502).
  final Map<String, int> _queuedFollowUps = {};
  bool _disposed = false;
  bool _live = false;
  bool _halted = false;
  bool _resyncing = false;

  /// The session whose held frames are being drained, or null; a drain of an ended session
  /// does not hold the frames of the next one.
  int? _drainingSession;
  int _session = 0;
  String _resyncReason = '';
  final List<GatewayFrame> _held = [];
  late final ReconnectBackoff _resyncBackoff;

  /// The waits before the reconnects after failed commits; starts again with a commit.
  late final ReconnectBackoff _failureBackoff;

  /// The stored cursor at which the last page failed, or null after a commit: a second
  /// failure at the same cursor is passed by a snapshot.
  GlobalSeq? _failedCursor;
  bool _wiped = false;

  /// The notices to the app: removed targets, an overwritten draft, a resync, a sign-out.
  Stream<SyncNotice> get notices => _notices.stream;

  /// The hints of `notification.created` (13 6.3), live or after the commit of the catch-up
  /// page that carried them; never stored. Hints after [dispose] are dropped silently.
  Stream<NotificationCreated> get notifications => _hints.stream;

  /// The changes of hosts and of the person's terminal sessions (brief M4-36): `host.updated`
  /// and `terminal_session.changed` after the commit of their page, `host.presence_changed` at
  /// once, `access.changed` entries of kind `host`; never stored.
  Stream<HostEvent> get hostEvents => _sync.hosts.events;

  /// The changes of the status page (brief M7-21): `status.updated` after the commit of its
  /// page; never stored.
  Stream<StatusUpdated> get statusUpdates => _sync.status.events;

  /// The threads whose agent sessions changed (`agent_session.changed` after the commit of
  /// its page, 09 9.2 and 9.4; issue 775): the session column reads the sessions, costs and
  /// run count of such a thread again; never stored.
  Stream<ThreadId> get agentSessionChanges => _sync.agentSessionChanges.stream;

  /// Unread messages and mentions of [threadId] between two server values (04 14).
  ThreadCounts countsOf(ThreadId threadId) => _sync.counter.countsOf(threadId);

  /// The threads whose counts changed.
  Stream<ThreadId> get countChanges => _sync.counterChanges.stream;

  /// The signed-in person as the last snapshot named it (`principal`), or null before the
  /// first `ready` of this process (brief M4-19: "Waiting for me" and the own avatar).
  PrincipalId? get me => _sync.me;

  /// The counts of every thread of [channelId] this engine counts (04 14: the server's values
  /// plus what it counted since), by thread. A thread whose counter it never touched is
  /// absent; the caller then uses the stored read state. The sidebar sums them per channel
  /// (brief M4-19 Design note 1).
  Map<ThreadId, ThreadCounts> countsOfChannel(ChannelId channelId) => {
    for (final t in _sync.countedThreads)
      if (_sync.counterChannels[t] == channelId) t: _sync.counter.countsOf(t),
  };

  /// Loads one page of the threads of [channelId] (`listChannelThreads`, newest first by
  /// [sort]) from [cursor] and stores them by the version rule; returns the cursor of the next
  /// page, null on the last one (brief M4-19 Design note 3: the post list loads further pages
  /// when scrolled near the end). Nothing is stored for a channel this device does not hold
  /// or that was removed meanwhile, nor after a wipe; [openOnly] lists only open threads.
  /// Throws what the read throws.
  Future<String?> loadThreadPage(
    ChannelId channelId, {
    String? cursor,
    ForumSort? sort,
    int? limit,
    bool openOnly = false,
  }) async {
    if (_wiped) return null;
    final page = await _sync.fetcher.channelThreads(
      channelId,
      cursor: cursor,
      sort: sort,
      limit: limit,
      openOnly: openOnly,
    );
    await _db.transaction(() async {
      if (_wiped || !await _sync.holdsChannel(_db, channelId)) return;
      for (final thread in page.threads) {
        if (thread.channelId != channelId ||
            _sync.removedTargets.contains(thread.id.value)) {
          continue;
        }
        await storeThread(_db, thread);
      }
    });
    return page.nextCursor;
  }

  /// Loads the page of [threadId] before [before] (`listThreadMessages` `before_seq`, at most
  /// [limit] messages, null: the server's page size) and stores it with its loaded range, so
  /// it joins the window that `MessagesDao.watchContiguous` shows (brief M4-20 Design note 1:
  /// paging up). Returns whether older messages exist. Nothing is stored for a removed
  /// thread or channel, nor after a wipe. Throws what the read throws.
  Future<bool> loadOlderMessages(
    ThreadId threadId, {
    required ThreadSeq before,
    int? limit,
  }) async {
    if (_wiped) return false;
    final page = await _sync.fetcher.threadPage(
      threadId,
      before: before,
      limit: limit,
    );
    if (page.messages.isEmpty) return false;
    await _storeLoaded(
      threadId,
      page.messages,
      page.messages.first.message.threadSeq,
      ThreadSeq(before.value - 1),
    );
    return page.hasMoreBefore;
  }

  /// Loads the messages of [threadId] from [from] to [to] (`Fetcher.range`) and marks the
  /// range as loaded, so a jump to a message older than the window shows it in order
  /// (brief M4-20 Design note 1, `/t/{thread_id}?m={message_id}`). The same removal and wipe
  /// rules as [loadOlderMessages] apply. Throws what the read throws.
  Future<void> loadMessageRange(
    ThreadId threadId,
    ThreadSeq from,
    ThreadSeq to,
  ) async {
    if (_wiped || to < from) return;
    final bundles = await _sync.fetcher.range(threadId, from, to);
    await _storeLoaded(threadId, bundles, from, to);
  }

  /// Stores [bundles] of [threadId] and adds [from] to [to] to its loaded ranges in one
  /// transaction; a removal during the read wins (04 8.3).
  Future<void> _storeLoaded(
    ThreadId threadId,
    List<MessageBundle> bundles,
    ThreadSeq from,
    ThreadSeq to,
  ) async {
    final erased = <String>[];
    await _db.transaction(() async {
      if (_wiped || _sync.removedTargets.contains(threadId.value)) return;
      final thread = await _db.threadsDao.byId(threadId);
      if (thread == null ||
          !await _sync.holdsContent(_db, thread.channelId, threadId)) {
        return;
      }
      for (final b in bundles) {
        if (b.message.threadId != threadId) continue;
        await storeMessage(_db, b, me: _sync.me, onErased: erased.addAll);
      }
      await _db.messagesDao.addLoadedRange(threadId, from, to);
    });
    if (erased.isNotEmpty) await _sync.eraser.erase(erased);
  }

  /// Loads every page of the open posts of [forum], newest activity first; stops after a wipe
  /// or when the forum is no longer held.
  Future<void> _loadOpenPosts(ChannelId forum) async {
    String? cursor;
    do {
      if (_wiped || !await _sync.holdsChannel(_db, forum)) return;
      cursor = await loadThreadPage(
        forum,
        cursor: cursor,
        sort: ForumSort.lastActivity,
        openOnly: true,
      );
    } while (cursor != null);
  }

  /// Whether the database was wiped after a revocation; nothing is applied any more.
  bool get wiped => _wiped;

  /// Watches the [states] of the connection: `signedOut` with the reason `revoked` (`4012`,
  /// 04 8.5) wipes the database and emits [SignedOutNotice].
  void watchConnection(Stream<ConnectionState> states) {
    unawaited(_states?.cancel());
    _states = states.listen((s) {
      if (s.phase == ConnectionPhase.signedOut &&
          s.reason == ConnectionReason.revoked) {
        unawaited(_wipe());
      }
    });
  }

  @override
  Future<void> onReady(GatewayReady ready, SessionControl control) async {
    if (_wiped) return;
    _startSession(control);
    final session = _session;
    _sync.me = PrincipalId.parse(ready.principal.id);
    final GlobalSeq? stored;
    final after = AfterCommit();
    final SnapshotData snapshot;
    try {
      snapshot = snapshotFromJson(
        (standardSerializers.serialize(
          ready.snapshot,
          specifiedType: const FullType(Snapshot),
        ) as Map).cast<String, Object?>(),
      );
      stored = (await _db.syncStateDao.read()).cursor;
      if (stored == null) {
        // The first connection: whatever the mirror holds belongs to no known time line, so
        // it is replaced by the snapshot (D-M4-14-2).
        await _replaceMirror(
          snapshot,
          after,
          cursor: GlobalSeq(ready.headSeq),
          syncEpoch: ready.syncEpoch,
        );
      } else {
        // The catch-up from the cursor delivers the events; only what is not an event comes
        // from the snapshot (Design note 1).
        await _db.syncStateDao.commitPage(
          (txn) => _snapshots.applyNonEvent(txn, snapshot, after),
          cursor: stored,
        );
      }
    } on Object catch (e) {
      after.rollBack();
      _commitFailed('snapshot of ready failed', e, control, session);
      return;
    }
    if (stored == null) {
      final head = GlobalSeq(ready.headSeq);
      _committed();
      gaps.clear();
      await _markSnapshot();
      control.lastProcessedSeq = head;
      await _afterCommit(after);
      // Without a cursor in identify the server sends no catch-up and no catchup.complete:
      // the session is live right after ready (04 6.3 item 4).
      _goLive(control);
      return;
    }
    control.lastProcessedSeq = stored;
    await _afterCommit(after);
    _liveWithoutCatchUp(ready.headSeq, stored, control);
  }

  @override
  Future<void> onResumed(GatewayResumed resumed, SessionControl control) async {
    if (_wiped) return;
    _startSession(control);
    final stored = (await _db.syncStateDao.read()).cursor;
    if (stored != null) control.lastProcessedSeq = stored;
    _liveWithoutCatchUp(resumed.headSeq, stored, control);
  }

  /// Goes live when [headSeq] of `ready` or `resumed` equals the [cursor]: the catch-up from
  /// the cursor has no event, and the server goes live without a `catchup.complete` (04 7.2; the
  /// server's no-gap path). A head below the cursor is no such case (the server answers it with
  /// `resync_required`), and a `catchup.complete` that still comes changes nothing.
  void _liveWithoutCatchUp(
    int headSeq,
    GlobalSeq? cursor,
    SessionControl control,
  ) {
    if (_wiped || _halted || cursor == null || headSeq != cursor.value) return;
    _goLive(control);
  }

  void _startSession(SessionControl control) {
    _endSession();
    _live = false;
    _halted = false;
    control.setPhase(ConnectionPhase.catchingUp);
  }

  @override
  Future<void> onFrame(GatewayFrame frame, SessionControl control) async {
    if (_wiped || _halted) return;
    if (_resyncing || _drainingSession == _session) {
      if (_held.length >= _maxHeldFrames) {
        _bufferFull('held frames', _maxHeldFrames, control);
        return;
      }
      _held.add(frame);
      return;
    }
    await _handle(frame, control);
  }

  Future<void> _handle(GatewayFrame frame, SessionControl control) async {
    switch (frame) {
      case DispatchFrame(:final envelope):
        if (!_live) {
          if (_page.length >= _maxPageEvents) {
            _bufferFull('page', _maxPageEvents, control);
            return;
          }
          _page.add(envelope);
          return;
        }
        final seq = envelope['seq'];
        if (seq is int) {
          await _commit([envelope], seq, control);
        } else {
          final decoded = (await decodeEnvelopes([
            envelope,
          ], offloadBytes: _offloadBytes)).single.event;
          if (decoded != null) _dispatcher.applyEphemeral(decoded);
        }
      case CursorFrame(:final model):
        await _commit(_takePage(), model.seq, control);
      case CatchupCompleteFrame(:final model):
        await _commit(_takePage(), model.headSeq, control);
        // A page that failed ended the session or started a resync, which goes live itself.
        if (_wiped || _halted || _resyncing) return;
        _goLive(control);
      case ResyncRequiredFrame(:final model):
        _resync(model, control);
      case _:
        break;
    }
  }

  @override
  void onDisconnected() {
    // An unfinished page is dropped: its events come again from the stored cursor (04 9).
    _endSession();
    ephemeral.clearTyping();
  }

  void _endSession() {
    _session++;
    _page.clear();
    _held.clear();
    _live = false;
    _resyncing = false;
  }

  List<Map<String, Object?>> _takePage() {
    final page = List.of(_page);
    _page.clear();
    return page;
  }

  void _goLive(SessionControl control) {
    final wasLive = _live;
    _live = true;
    control.setPhase(ConnectionPhase.live);
    if (wasLive) return;
    _onLive();
    _replayFollowUps();
  }

  /// Applies [envelopes] in one transaction with the cursor [cursorSeq] (never below the
  /// stored one) and the sync epoch (04 7.5 item 2). A failing page leaves rows and cursor as
  /// they were (D-M4-14-8) and ends the session ([_pageFailed]); `session.revoked` of this
  /// session stops the page and wipes.
  Future<void> _commit(
    List<Map<String, Object?>> envelopes,
    int cursorSeq,
    SessionControl control,
  ) async {
    final session = _session;
    final decoded = await decodeEnvelopes(
      envelopes,
      offloadBytes: _offloadBytes,
    );
    if (_wiped) return;
    final stored = (await _db.syncStateDao.read()).cursor;
    final target = GlobalSeq(
      stored != null && stored.value > cursorSeq ? stored.value : cursorSeq,
    );
    final after = AfterCommit();
    try {
      await _db.syncStateDao.commitPage(
        (txn) async {
          for (final e in decoded) {
            final outcome = await _dispatcher.apply(
              txn,
              e,
              cursor: stored,
              after: after,
            );
            if (outcome == ApplyOutcome.stopped) throw const _Revoked();
          }
        },
        cursor: target,
        syncEpoch: control.syncEpoch,
      );
    } on _Revoked {
      after.rollBack();
      await _wipe();
      return;
    } on Object catch (e) {
      after.rollBack();
      _pageFailed(e, stored, control, session);
      return;
    }
    _committed();
    control.lastProcessedSeq = target;
    await _afterCommit(after);
  }

  /// A commit worked: the next failure is a first one again.
  void _committed() {
    _failedCursor = null;
    _failureBackoff.reset();
  }

  /// A page failed at the stored cursor [stored]. The first time the session ends and the next
  /// one repeats the page from the cursor; a failure at the same cursor again means the page
  /// cannot be applied (an event that breaks its mapping), so the mirror is replaced by the
  /// snapshot on this connection, which passes the event.
  void _pageFailed(
    Object error,
    GlobalSeq? stored,
    SessionControl control,
    int session,
  ) {
    if (_wiped || session != _session) return;
    if (stored != null && stored == _failedCursor) {
      _failedCursor = null;
      _log(
        'page failed again at the same cursor (${error.runtimeType}), '
        'loading the snapshot',
      );
      _startResync(Resynced.pageFailed, control);
      return;
    }
    _failedCursor = stored;
    _commitFailed('page failed', error, control, session);
  }

  /// A commit failed ([what], [error]): nothing more of this session is applied, and the
  /// connection reconnects after the backoff of failed commits, so no failure leaves the sync
  /// standing still on an open connection. A failure of an ended [session] changes nothing.
  void _commitFailed(
    String what,
    Object error,
    SessionControl control,
    int session,
  ) {
    if (_wiped || session != _session) return;
    _halted = true;
    final wait = _failureBackoff.next();
    _log(
      '$what (${error.runtimeType}), '
      'reconnect in ${wait.inMilliseconds} ms',
    );
    control.reconnect(after: wait);
  }

  /// The frames held in memory reached their bound [bound] ([what]: the events of a catch-up
  /// page, `client.sync.max_page_events`, or the frames that wait for a resync snapshot,
  /// `client.sync.max_held_frames`; #1634): the session ends with what it held, nothing of it
  /// is applied, and the connection reconnects after the backoff of failed commits, so the
  /// next session starts again from the stored cursor.
  void _bufferFull(String what, int bound, SessionControl control) {
    _endSession();
    _halted = true;
    final wait = _failureBackoff.next();
    _log(
      '$what above $bound frames, '
      'reconnect in ${wait.inMilliseconds} ms',
    );
    control.reconnect(after: wait);
  }

  /// Stores the time of a committed snapshot. Mirror and cursor are committed before, and
  /// nothing reads the time, so a failure is logged and the session goes on: it must neither
  /// leave a resync standing (frames held, the phase `resyncing`) nor end a `ready`.
  Future<void> _markSnapshot() async {
    try {
      await _db.syncStateDao.markSnapshot(_clock.now());
    } on Object catch (e) {
      _log('snapshot time not stored (${e.runtimeType})');
    }
  }

  /// 04 7.3: the connection stays; the mirror is replaced by the snapshot, cursor and epoch
  /// are its values, outbox, drafts and share inbox stay, the focused threads load again.
  void _resync(GatewayResyncRequired model, SessionControl control) =>
      _startResync(
        standardSerializers.serialize(
              model.reason,
              specifiedType: const FullType(GatewayResyncRequiredReasonEnum),
            )!
            as String,
        control,
      );

  /// Starts the resync reported as [reason]: the one the server asked for, or the engine's
  /// own after a page failed twice at the same cursor ([Resynced.pageFailed]). The snapshot
  /// loads outside the frame queue of the connection, the first attempt like its retries, so
  /// the frames that arrive meanwhile wait in memory and the close of the socket is handled
  /// while a read is still on its way.
  void _startResync(String reason, SessionControl control) {
    control.setPhase(ConnectionPhase.resyncing);
    _page.clear();
    _live = false;
    _resyncing = true;
    _resyncBackoff.reset();
    _resyncReason = reason;
    unawaited(
      _attemptResync(
        control,
        _session,
      ).catchError((Object e) => _log('resync failed: ${e.runtimeType}')),
    );
  }

  /// Loads the snapshot and replaces the mirror. A failed load is retried after the reconnect
  /// backoff on the same connection while frames wait in memory; mirror and cursor stay until
  /// a snapshot arrives, and a disconnect ends the retries (the next session gets
  /// `resync_required` again from its stored cursor) (D-M4-14-9). Every attempt runs outside
  /// the frame queue of the connection, so it checks its session after its awaits: a new
  /// session that started meanwhile is never set live or reported as resynced by it, while the
  /// follow-up steps of a committed snapshot still run.
  Future<void> _attemptResync(SessionControl control, int session) async {
    final SnapshotData snapshot;
    try {
      snapshot = await _sync.fetcher.snapshot();
    } on Object catch (e) {
      if (_wiped || session != _session || !_resyncing) return;
      final wait = _resyncBackoff.next();
      _log(
        'resync snapshot failed (${e.runtimeType}), '
        'retry in ${wait.inMilliseconds} ms',
      );
      unawaited(
        _clock.delay(wait).then((_) async {
          if (_wiped || session != _session || !_resyncing) return;
          await _attemptResync(control, session);
        }),
      );
      return;
    }
    if (_wiped || session != _session) return;
    final after = AfterCommit();
    try {
      await _replaceMirror(
        snapshot,
        after,
        cursor: snapshot.headSeq,
        syncEpoch: snapshot.syncEpoch,
      );
    } on Object catch (e) {
      after.rollBack();
      _commitFailed('resync snapshot not stored', e, control, session);
      return;
    }
    _committed();
    // The steps that belong to the committed snapshot run even when the session ended meanwhile
    // (the instance row and the read states come only from its reads); what the session sees
    // runs only for the session of the retry.
    gaps.clear();
    await _markSnapshot();
    for (final threadId in _openThreads()) {
      after.reads.add(() => _loadNewestPage(threadId));
    }
    await _afterCommit(after);
    if (_wiped || session != _session) return;
    control.lastProcessedSeq = snapshot.headSeq;
    _resyncing = false;
    _goLive(control);
    _notify(Resynced(_resyncReason));
    await _drainHeld(control, session);
  }

  /// Replaces the mirror with the whole [snapshot] in one transaction with [cursor] and
  /// [syncEpoch] (a first connection and the resync of 04 7.3). A snapshot names what the
  /// person sees now and brings no `access.changed` for a channel lost in the meantime, so the
  /// cached files of the stored channels it no longer lists go with the mirror, and their bytes
  /// with the steps of [after] (04 8.3 item 3). Drafts stay (04 7.3).
  Future<void> _replaceMirror(
    SnapshotData snapshot,
    AfterCommit after, {
    required GlobalSeq cursor,
    required String syncEpoch,
  }) async {
    var erased = const <String>[];
    await _db.syncStateDao.commitPage(
      (txn) async {
        erased = await _db.syncStateDao.clearMirror(
          txn,
          visibleChannels: {for (final v in snapshot.channels) v.channel.id},
        );
        await _snapshots.applyFull(txn, snapshot, after);
      },
      cursor: cursor,
      syncEpoch: syncEpoch,
      replace: true,
    );
    // First, so the follow-up reads of the snapshot meet the guards of its mirror (#1633); the
    // guards of targets it does not list go only behind the reads that started before it.
    after.steps.insert(0, () {
      final stale = _sync.mirrorReplaced();
      unawaited(_inBackground(() async => _sync.dropStaleGuards(stale)));
    });
    if (erased.isNotEmpty) after.steps.add(() => _sync.eraser.erase(erased));
  }

  /// Applies the frames that arrived during a resync, in order, with the duplicate rule (04
  /// 7.3); new frames keep waiting behind them.
  Future<void> _drainHeld(SessionControl control, int session) async {
    if (_drainingSession == session) return;
    _drainingSession = session;
    try {
      while (_held.isNotEmpty &&
          !_resyncing &&
          !_wiped &&
          !_halted &&
          session == _session) {
        await _handle(_held.removeAt(0), control);
      }
    } finally {
      if (_drainingSession == session) _drainingSession = null;
    }
  }

  /// The newest page of [threadId] through REST, stored with its loaded range.
  Future<void> _loadNewestPage(ThreadId threadId) async {
    final page = await _sync.fetcher.threadPage(threadId);
    if (page.messages.isEmpty) return;
    final erased = <String>[];
    await _db.transaction(() async {
      for (final b in page.messages) {
        final m = b.message;
        if (!await _sync.holdsContent(_db, m.channelId, threadId)) return;
        await storeMessage(_db, b, me: _sync.me, onErased: erased.addAll);
      }
      await _db.messagesDao.addLoadedRange(
        threadId,
        page.messages.first.message.threadSeq,
        page.messages.last.message.threadSeq,
      );
    });
    if (erased.isNotEmpty) await _sync.eraser.erase(erased);
  }

  /// The thread [threadId] got the focus: a recorded gap, or one the stored messages show after
  /// an app start, is loaded again (Design note 4).
  Future<void> onFocus(ThreadId threadId) async {
    if (_wiped) return;
    await _inBackground(() async {
      if (await gaps.recover(_db, threadId)) await gaps.fill(_sync, threadId);
    });
  }

  /// Loads the wake-ups of [id] through REST (`listThreadWakes`, 09 5.8.2) and replaces the
  /// stored ones, so a thread view shows its pending wake-ups when it opens (01 6.21; AR-08):
  /// `run.wake_changed` keeps them current afterwards. A thread this device does not hold or
  /// that was removed is not stored; a server before stage AR (`404`) changes nothing; after a
  /// wipe nothing happens. Throws what the read throws.
  Future<void> loadThreadWakes(ThreadId id) async {
    if (_wiped) return;
    await wakes.loadThreadWakes(_sync, id);
  }

  /// Stores the server message a confirmed write returned (API `Message` of `createMessage`
  /// or `updateMessage`), so the entry that leaves the outbox is replaced by it at once and
  /// not only by its echo (04 13.2 item 6). The version rule applies; a message of a removed
  /// channel or thread is not stored; after a wipe nothing happens. [created] marks the answer
  /// of a new message (gap and counter rules of `message.created`).
  Future<void> storeConfirmedMessage(
    Map<String, Object?> message, {
    required bool created,
  }) async {
    if (_wiped) return;
    await storeFetchedMessage(
      _sync,
      messageFromJson(message),
      created: created,
    );
  }

  /// Loads the thread [id] through REST (`getThread`) and stores it by the version rule with
  /// its title indexed (14 6), so a view opens a thread this device never received an event
  /// for (15 11: a target is loaded locally or through REST). A device that signs in after a
  /// channel was created never sees the `thread.created` of its main thread. A thread of a
  /// channel this device does not hold or of a removed target is not stored; after a wipe
  /// nothing happens. Throws what the read throws.
  Future<void> loadThread(ThreadId id) async {
    if (_wiped) return;
    final thread = await _sync.fetcher.thread(id);
    await _db.transaction(() async {
      if (_wiped ||
          _sync.removedTargets.contains(thread.id.value) ||
          !await _sync.holdsChannel(_db, thread.channelId)) {
        return;
      }
      await storeThread(_db, thread);
    });
  }

  /// Stores the thread a confirmed `createThread` returned (API `Thread`), so the new post
  /// shows at once and not only by its `thread.created`. The version rule applies and the
  /// title is indexed (14 6); a thread of a channel this device does not hold or of a removed
  /// target is not stored; after a wipe nothing happens.
  Future<void> storeConfirmedThread(Map<String, Object?> json) async {
    if (_wiped) return;
    final thread = threadFromJson(json);
    await _db.transaction(() async {
      if (_wiped ||
          _sync.removedTargets.contains(thread.id.value) ||
          !await _sync.holdsChannel(_db, thread.channelId)) {
        return;
      }
      await storeThread(_db, thread);
    });
  }

  /// Stores the answer of `putThreadDraft` of the app's write path (API `DraftPutResult`) and
  /// emits [DraftOverwritten] when it reports `overwrote_newer` (04 14).
  Future<void> applyDraftPutResult(Map<String, Object?> result) =>
      storeDraftPutResult(_sync, result);

  Future<void> _afterCommit(AfterCommit after) async {
    for (final step in after.steps) {
      if (_wiped) return;
      try {
        await step();
      } on Object catch (e) {
        _log('after-commit step failed: ${e.runtimeType}');
      }
    }
    for (final read in after.reads) {
      unawaited(_inBackground(read));
    }
    after.followUps.forEach(_scheduleFollowUp);
  }

  /// Runs every stored follow-up read again (#1502): the session went live, so a read that
  /// failed, or never ran before the process ended, gets its next try; one already queued in
  /// this process is not queued twice.
  void _replayFollowUps() {
    unawaited(
      _inBackground(() async {
        (await _db.pendingReadsDao.all()).forEach(_scheduleFollowUp);
      }),
    );
  }

  /// Queues the follow-up [read] behind the other background reads, unless the same read for a
  /// `seq` not below its own is queued already. A read that stored its result, or whose target
  /// is gone or no longer visible ([isFinalFollowUpError]), deletes its row up to its `seq`; any
  /// other failure keeps the row for the next session and is logged without content.
  void _scheduleFollowUp(PendingRead read) {
    final key = '${read.kind} ${read.targetId}';
    final queued = _queuedFollowUps[key];
    if (queued != null && queued >= read.seq) return;
    _queuedFollowUps[key] = read.seq;
    unawaited(
      _inBackground(() async {
        try {
          await runFollowUp(_sync, read, openPosts: _loadOpenPosts);
        } on Object catch (e) {
          if (!isFinalFollowUpError(e)) rethrow;
          _log('follow-up read ${read.kind} dropped: ${e.runtimeType}');
        } finally {
          if (_queuedFollowUps[key] == read.seq) _queuedFollowUps.remove(key);
        }
        if (_wiped) return;
        await _db.pendingReadsDao.remove(
          read.kind,
          read.targetId,
          upTo: read.seq,
        );
      }),
    );
  }

  /// Runs [read] after every earlier background read; its error is logged, never thrown, so a
  /// failed REST read (kept as a gap or a truncated row) never stops the sync.
  Future<void> _inBackground(Future<void> Function() read) {
    _pendingReads++;
    final run = _background.then((_) async {
      if (_wiped || _disposed) return;
      try {
        await read();
      } on Object catch (e) {
        _log('background read failed: ${e.runtimeType}');
      }
    });
    _background = run.whenComplete(() => _pendingReads--);
    return _background;
  }

  /// Completes when every background read scheduled so far is done.
  Future<void> idle() async {
    while (_pendingReads > 0) {
      await _background;
    }
  }

  /// R-SY-14: everything of the account goes; nothing is applied after that.
  Future<void> _wipe() async {
    if (_wiped) return;
    _wiped = true;
    _onWipe();
    _page.clear();
    ephemeral.clearTyping();
    try {
      await _db.wipe();
    } on Object catch (e) {
      _log('wipe failed: ${e.runtimeType}');
    }
    _notify(const SignedOutNotice(deleteLocalData: true));
  }

  void _notify(SyncNotice notice) {
    if (!_notices.isClosed) _notices.add(notice);
  }

  void _hint(NotificationCreated n) {
    if (!_hints.isClosed) _hints.add(n);
  }

  void _log(String line) => _logHook?.call('catch-up: $line');

  /// Stops watching the connection and closes the streams.
  ///
  /// Background reads that still wait for the network are not awaited: a read that never gets
  /// its answer would keep the engine, and with it the database, open. Queued reads do not
  /// start; a running read that ends later fails on the closed database and is logged like
  /// every failed read (D-M4-19-15).
  Future<void> dispose() async {
    _disposed = true;
    await _states?.cancel();
    await ephemeral.dispose();
    // Not awaited: a paused listener would hold the done event (D-M4-25-8, D-M4-19-14).
    unawaited(_sync.counterChanges.close());
    unawaited(_notices.close());
    unawaited(_hints.close());
    unawaited(_sync.hosts.close());
    unawaited(_sync.status.close());
    unawaited(_sync.agentSessionChanges.close());
  }
}

final class _Revoked implements Exception {
  const _Revoked();
}

final class _NobodyTyping implements DraftEditing {
  const _NobodyTyping();

  @override
  bool isEditing({required ChannelId channelId, ThreadId? threadId}) => false;
}

final class _NoEraser implements FileCacheEraser {
  const _NoEraser();

  @override
  Future<void> erase(List<String> paths) async {}
}
