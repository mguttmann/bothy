// SPDX-License-Identifier: Apache-2.0

/// The controller of the history of a thread (issue 1154; docs/spec/15-client-architecture.md 4:
/// widgets hold no domain state): loading the thread and its pages with their load state
/// (issue 1153), the jump to a message, the read position written last, the removal of the
/// thread and the loads the column needs once per channel. It listens to the providers of the
/// thread itself, so no load starts from a widget's build; the history column only reads its
/// state and reports what it sees (the newest message in view, a jump target, a key).
library;

import 'dart:async';

import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:dio/dio.dart' show DioException;
import 'package:domain/domain.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart'
    show ProviderSubscription;
import 'package:l10n/l10n.dart';
import 'package:local_store/local_store.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';
import 'package:sync_engine/sync_engine.dart';

import '../agents/commands/command_loader.dart';
import '../agents/providers.dart';
import '../app/providers/session.dart';
import '../sidebar/providers.dart';
import '../team/providers.dart';
import '../telemetry/telemetry_providers.dart';
import 'providers.dart';
import 'thread_actions.dart';

part 'history_controller.g.dart';

/// Why a read of the history failed (issue 1153): the problem code of the server's answer
/// with its reason, or `network` when no answer came.
@immutable
final class HistoryLoadFailure {
  /// Creates the failure of [code] with [reason].
  const HistoryLoadFailure(this.code, {this.reason});

  /// The failure of an expected read error (an [ApiProblem], a [DioException]), or null for
  /// any other error, which is a defect of the app.
  static HistoryLoadFailure? of(Object error) {
    final problem = error is ApiProblem ? error : ApiProblem.of(error);
    if (problem != null) {
      return HistoryLoadFailure(problem.code, reason: problem.reason);
    }
    if (error is! DioException) return null;
    final response = error.response;
    if (response == null) return const HistoryLoadFailure('network');
    final answer = ApiProblem.fromResponse(response);
    return HistoryLoadFailure(answer.code, reason: answer.reason);
  }

  /// The problem code, `network` without an answer.
  final String code;

  /// The named cause of the problem, or null.
  final String? reason;

  /// The reason in the language of [l].
  String text(AppLocalizations l) => code == 'network'
      ? l.threadLoadNoConnection
      : problemText(l, code, reason: reason);

  @override
  bool operator ==(Object other) =>
      other is HistoryLoadFailure &&
      other.code == code &&
      other.reason == reason;

  @override
  int get hashCode => Object.hash(code, reason);
}

/// What the history column of a thread shows besides its messages.
@immutable
final class HistoryViewState {
  /// Creates the state.
  const HistoryViewState({
    this.threadFailure,
    this.olderFailure,
    this.removed,
    this.deleted = false,
  });

  /// Why the thread itself could not be loaded, or null: the column then names it with
  /// "Try again" instead of staying empty.
  final HistoryLoadFailure? threadFailure;

  /// Why the last page of older messages could not be loaded, or null: the gap row then
  /// names it with "Try again", and no automatic trigger loads again until the person asks or
  /// the connection returns, so a failing read never loops.
  final HistoryLoadFailure? olderFailure;

  /// The texts of the waiting messages (entry ID, text) once access was removed (01 6.6), or
  /// null while the thread is visible.
  final List<(String, String)>? removed;

  /// Whether the removal was a deletion (01 6.18 item 8, D-DEL-5) rather than an access loss.
  final bool deleted;

  HistoryViewState _copy({
    HistoryLoadFailure? Function()? threadFailure,
    HistoryLoadFailure? Function()? olderFailure,
  }) => HistoryViewState(
    threadFailure: threadFailure == null ? this.threadFailure : threadFailure(),
    olderFailure: olderFailure == null ? this.olderFailure : olderFailure(),
    removed: removed,
    deleted: deleted,
  );
}

/// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).
@riverpod
class HistoryController extends _$HistoryController {
  bool _threadRequested = false;
  bool _loadingOlder = false;

  /// The window of the last emission, empty before the first.
  ContiguousWindow _window = const ContiguousWindow(messages: []);
  bool _windowKnown = false;

  /// The thread as last stored, so a removal that deleted it is still recognized.
  Thread? _thread;

  /// The space of [_thread]'s channel, kept for the same reason.
  String? _space;
  ProviderSubscription<AsyncValue<Channel?>>? _channelSub;

  /// The channel whose commands, and the main history whose thread list, were loaded (M4-21:
  /// once per opened channel, 15 6.1).
  ChannelId? _commandsLoaded;
  ChannelId? _startersLoaded;

  /// The newest message of the thread when its team was read last (09 3.9).
  int? _teamSeq;

  MessageId? _jumpTarget;
  bool _jumpLoaded = false;

  bool? _newestVisible;
  ThreadSeq? _markedSeq;

  /// Whether a settle step is scheduled (see [_settle]).
  bool _settling = false;

  ThreadId get _id => ThreadId.parse(threadId);

  @override
  HistoryViewState build(String threadId) {
    _threadRequested = false;
    _loadingOlder = false;
    final measurements = ref.read(appMeasurementsProvider);
    ref
      ..onDispose(() => _channelSub?.close())
      ..listen(
        storedThreadProvider(threadId),
        (_, next) => _onThread(next),
        fireImmediately: true,
      )
      ..listen(threadWindowProvider(threadId), (_, next) {
        final window = next.value;
        if (window == null) return;
        _window = window;
        _windowKnown = true;
        if (window.messages.isNotEmpty) {
          measurements.threadShown(threadId);
        } else {
          // Empty in the cache: a first message later is no open from the cache (15 19).
          measurements.threadDropped(threadId);
        }
        _settle();
      }, fireImmediately: true)
      ..listen(syncNoticesProvider, (_, next) => _onNotice(next.value))
      // A failed read loads again when the connection returns (issue 1153).
      ..listen(connectionStateProvider, (before, next) {
        final live = next.value?.phase == ConnectionPhase.live;
        if (live && before?.value?.phase != ConnectionPhase.live) {
          _deferred(retry);
        }
      })
      ..listen(windowFocusedProvider, (_, _) => _deferred(markRead));
    return const HistoryViewState();
  }

  ThreadActions? get _actions {
    final engine = ref.read(syncEngineProvider);
    final db = ref.read(localDatabaseProvider);
    return engine == null
        ? null
        : ThreadActions(engine, outboxDao: db?.outboxDao);
  }

  /// Runs [step] after the current listener or build, never inside it: a provider may not
  /// change while another one notifies or a widget builds.
  void _deferred(void Function() step) => scheduleMicrotask(() {
    if (ref.mounted) step();
  });

  void _onThread(AsyncValue<Thread?> stored) {
    final thread = stored.value;
    if (thread == null) {
      // 15 11: a thread this device never stored is loaded through REST, once per column.
      if (stored.hasValue && !_threadRequested) {
        _threadRequested = true;
        _deferred(() => unawaited(_loadThread()));
      }
      return;
    }
    final channel = thread.channelId;
    if (_thread?.channelId != channel) _followChannel(channel);
    _refreshTeam(thread);
    _thread = thread;
    _deferred(() {
      _loadCommands(channel);
      if (thread.kind == ThreadKind.main) _loadStarters(channel);
    });
    _settle();
  }

  void _followChannel(ChannelId channel) {
    _channelSub?.close();
    _channelSub = ref.listen(
      storedChannelOfRouteProvider(channel.value),
      (_, next) => _space = next.value?.spaceId?.value ?? _space,
      fireImmediately: true,
    );
  }

  /// Reads the team of a team channel again when a new message arrived in the thread: a pause
  /// and a stop post a note there, an owner's message lifts the pause (09 3.9.6).
  void _refreshTeam(Thread thread) {
    final seq = thread.lastMessageSeq.value;
    final last = _teamSeq;
    _teamSeq = seq;
    if (last == null || last == seq) return;
    final team = channelTeamProvider(thread.channelId.value);
    if (!ref.exists(team) || ref.read(team).value == null) return;
    _deferred(() => ref.invalidate(team));
  }

  /// Loads the commands of [channel] once while the column shows it, so the slash
  /// suggestions work offline (brief M4-21 Scope).
  void _loadCommands(ChannelId channel) {
    if (_commandsLoaded == channel) return;
    _commandsLoaded = channel;
    final db = ref.read(localDatabaseProvider);
    if (db == null) return;
    unawaited(
      loadChannelCommands(db, ref.read(agentReadsProvider).commands, channel),
    );
  }

  /// Loads the newest threads of [channel] once while its main history shows, so the starter
  /// lines also appear for threads created before this device's first sync.
  void _loadStarters(ChannelId channel) {
    if (_startersLoaded == channel) return;
    _startersLoaded = channel;
    unawaited(
      ref
          .read(threadReadsProvider)
          .loadChannelThreads(channel)
          .then<void>(
            (_) {},
            // Offline or refused: the lines come with the next thread events.
            onError: (Object _) {},
          ),
    );
  }

  /// After a change of the thread or its window: the jump, the read position and, for a
  /// thread never opened on this device, its newest page; once per change, after it.
  void _settle() {
    if (_settling) return;
    _settling = true;
    _deferred(() {
      _settling = false;
      unawaited(_jump());
      markRead();
      final thread = _thread;
      // A thread never opened on this device has no loaded range yet: its newest page.
      if (thread != null &&
          _windowKnown &&
          _window.messages.isEmpty &&
          thread.lastMessageSeq.value > 0) {
        unawaited(loadOlder());
      }
    });
  }

  // ---- loading (issue 1153) -------------------------------------------------------------

  /// Loads the thread, which the local database does not hold (15 11). A refused or failed
  /// read sets [HistoryViewState.threadFailure]; the target check of the route shows "Not
  /// found or no access" when the server answers `404`.
  Future<void> _loadThread() async {
    try {
      await ref.read(threadReadsProvider).loadThread(_id);
    } on Object catch (error, stack) {
      final failure = _failed(error, stack);
      if (ref.mounted) {
        state = state._copy(threadFailure: () => failure);
      }
    }
  }

  /// "Try again" of a failed thread or page, also when the connection returns.
  void retry() {
    if (!ref.mounted) return;
    if (state.threadFailure != null) {
      state = state._copy(threadFailure: () => null);
      unawaited(_loadThread());
    }
    if (state.olderFailure != null) unawaited(loadOlder(retry: true));
  }

  /// The failure of a read: an expected error (a problem of the server, a lost connection)
  /// gives its reason; anything else is a defect of the app, reported to the error handler and
  /// shown as a general failure.
  HistoryLoadFailure _failed(Object error, StackTrace stack) {
    final expected = HistoryLoadFailure.of(error);
    if (expected != null) return expected;
    FlutterError.reportError(
      FlutterErrorDetails(
        exception: error,
        stack: stack,
        library: 'client',
        context: ErrorDescription('while loading the history of a thread'),
      ),
    );
    return const HistoryLoadFailure('internal_error');
  }

  // ---- paging, jump and read state (brief M4-20 Design notes 1 and 2) ---------------------

  /// Loads the page before the window (the list near its top); after a failed page only a
  /// [retry] (the person's "Try again", the connection returning) loads again.
  Future<void> loadOlder({bool retry = false}) async {
    if (_loadingOlder || !ref.mounted) return;
    if (state.olderFailure != null && !retry) return;
    final window = _window;
    final first = window.messages.isEmpty ? null : window.messages.first;
    final limit = ref.read(historyLimitProvider(threadId));
    if (window.messages.length >= limit) {
      // Stored and loaded but cut by the limit: show more without reading.
      ref
          .read(historyLimitProvider(threadId).notifier)
          .atLeast(limit + historyPageSize);
      return;
    }
    final ThreadSeq before;
    if (first != null) {
      if (window.gapBefore == null) return;
      before = first.threadSeq;
    } else {
      final last = _thread?.lastMessageSeq;
      if (last == null || last.value == 0) return;
      before = last.next;
    }
    _loadingOlder = true;
    if (state.olderFailure != null) {
      state = state._copy(olderFailure: () => null);
    }
    try {
      await ref.read(threadReadsProvider).loadOlder(_id, before);
      if (!ref.mounted) return;
      ref
          .read(historyLimitProvider(threadId).notifier)
          .atLeast(window.messages.length + historyPageSize);
    } on Object catch (error, stack) {
      final failure = _failed(error, stack);
      if (ref.mounted) state = state._copy(olderFailure: () => failure);
    } finally {
      _loadingOlder = false;
    }
  }

  /// The message the column brings into view (`?m=`), or null; a new target loads again.
  void jumpTo(MessageId? target) {
    if (target == _jumpTarget) return;
    _jumpTarget = target;
    _jumpLoaded = false;
    _settle();
  }

  Future<void> _jump() async {
    final target = _jumpTarget;
    final window = _window;
    if (target == null || _jumpLoaded) return;
    if (window.messages.any((m) => m.id == target)) {
      _jumpLoaded = true;
      return;
    }
    if (window.messages.isEmpty) return;
    _jumpLoaded = true;
    final reads = ref.read(threadReadsProvider);
    try {
      final seq = await reads.positionOf(target);
      final first = window.messages.first.threadSeq;
      if (seq == null || !ref.mounted || seq >= first) return;
      await reads.loadRange(_id, seq, ThreadSeq(first.value - 1));
      if (!ref.mounted) return;
      ref
          .read(historyLimitProvider(threadId).notifier)
          .atLeast(window.messages.last.threadSeq.value - seq.value + 1);
    } on Object catch (error, stack) {
      // Refused or offline: the message stays out of view and the history shows the newest
      // messages (ruling AUD-PKG-R2-01/B1); a defect is reported.
      if (HistoryLoadFailure.of(error) == null) _failed(error, stack);
    }
  }

  /// Whether the newest message is in view, as the list reports it. Coming back to the newest
  /// message after reading older ones shrinks the window to one page again (issue 1253) unless
  /// [selecting] (a selection may span the rows above).
  void newestVisible({required bool visible, bool selecting = false}) {
    final before = _newestVisible;
    _newestVisible = visible;
    if (!visible) return;
    if (before == false && !selecting) {
      ref.read(historyLimitProvider(threadId).notifier).reset();
    }
    markRead();
  }

  /// Marks the thread read up to its newest message while that is on screen and the window
  /// is focused, at most once per newest message; [force] (Esc, the shortcut) marks without
  /// those conditions. The server keeps the maximum (Design note 2, 04 14).
  void markRead({bool force = false}) {
    final window = _window;
    if (window.messages.isEmpty || window.gapAfter != null) return;
    final focused = ref.read(windowFocusedProvider).value ?? false;
    if (!force && (_newestVisible == false || !focused)) return;
    final newest = window.messages.last.threadSeq;
    final read = ref.read(threadReadStateProvider(threadId))?.lastReadSeq;
    // Esc compares with the stored position only: after "Mark as unread" it marks read again.
    final done = force ? read : _markedSeq ?? read;
    if (done != null && done >= newest) return;
    _markedSeq = newest;
    unawaited(_actions?.markRead(_id, newest));
  }

  /// "Mark as unread" of [message]: the view does not mark the thread read again until a
  /// newer message arrives (Design note 2: at most once per newest message).
  Future<void> markUnread(Message message) async {
    final actions = _actions;
    final thread = _thread;
    if (actions == null || thread == null) return;
    final newest = thread.lastMessageSeq;
    final marked = _markedSeq;
    if (marked == null || marked < newest) _markedSeq = newest;
    await actions.markUnread(
      message,
      ref.read(threadReadStateProvider(threadId)),
    );
  }

  // ---- removal (brief M4-20 Design note 6) -----------------------------------------------

  void _onNotice(SyncNotice? notice) {
    if (notice is! TargetsRemoved || state.removed != null) return;
    final channel = _thread?.channelId.value;
    final space = _space;
    final hit = notice.targets.any(
      (t) =>
          t.id == threadId ||
          (channel != null && t.id == channel) ||
          (space != null && t.id == space),
    );
    if (!hit) return;
    final waiting = ref.read(threadOutboxProvider(threadId)).value ?? const [];
    state = HistoryViewState(
      threadFailure: state.threadFailure,
      olderFailure: state.olderFailure,
      deleted: notice.deleted,
      removed: [
        for (final v in waiting)
          if (v.entry.kind == MessageOps.createMessage)
            (v.id, v.payload['content_md'] as String? ?? ''),
      ],
    );
  }
}
