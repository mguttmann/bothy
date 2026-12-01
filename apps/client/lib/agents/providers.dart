// SPDX-License-Identifier: Apache-2.0

/// Riverpod providers of the agent interface over the local database, the run store and the
/// REST reads (brief M4-21 Design notes 1 to 5; 15 4: one provider per query). Widgets never
/// query the database or the engine themselves (R-CL-03).
library;

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';
import 'package:sync_engine/sync_engine.dart';

import '../app/providers/session.dart';
import '../sidebar/providers.dart';
import 'agent_reads.dart';
import 'commands/command_suggestions.dart';
import 'thread_runs_loader.dart';
import 'wakes/wake_loader.dart';

part 'providers.g.dart';

/// The REST reads of the agent interface; tests override it.
@riverpod
AgentReads agentReads(Ref ref) {
  final engine = ref.watch(syncEngineProvider);
  return engine == null ? const NoAgentReads() : EngineAgentReads(engine);
}

/// The run summaries of [threadId] from the local `runs` table, oldest first (the summary
/// of `run.state_changed`, 04 11.3, and of [threadRunsBackfill] for the runs that ended before
/// this device knew them).
@riverpod
Stream<List<RunSummary>> threadRuns(Ref ref, String threadId) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(const [])
      : db.runsDao.watchForThread(ThreadId.parse(threadId));
}

/// The loader of a thread's runs for an anchor whose run the local table lacks; tests override
/// it.
@riverpod
ThreadRunsLoader threadRunsLoader(Ref ref) {
  final engine = ref.watch(syncEngineProvider);
  final db = ref.watch(localDatabaseProvider);
  return engine == null || db == null
      ? const NoThreadRunsLoader()
      : EngineThreadRunsLoader(engine, db);
}

/// Loads the runs of [threadId] into the local `runs` table (ruling AUD-CA01/1). The table
/// knows a run only from the active runs of the snapshot and from `run.state_changed` since
/// then, so a new device and a device after a resync hold no run that ended before. The anchor
/// of a run the table lacks watches this provider: one load per thread while such an anchor
/// shows, none while every anchor on screen has its run. A failed read keeps what the table
/// holds (the read retry of the API client has run by then); the anchor asks again the next
/// time it shows.
@riverpod
Future<void> threadRunsBackfill(Ref ref, String threadId) async {
  try {
    await ref.watch(threadRunsLoaderProvider).load(ThreadId.parse(threadId));
  } on Exception {
    // Offline or refused: the anchors stay empty.
  }
}

/// The wake-ups of [threadId] from the local `run_wakes` table in the order they fire (01 6.21,
/// AR-08); `run.wake_changed` and [wakeLoader] keep the table current.
@riverpod
Stream<List<RunWake>> threadWakes(Ref ref, String threadId) {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? Stream.value(const [])
      : db.runsDao.watchWakesForThread(ThreadId.parse(threadId));
}

/// The loader of a thread's wake-ups when its view opens; tests override it.
@riverpod
WakeLoader wakeLoader(Ref ref) {
  final engine = ref.watch(syncEngineProvider);
  return engine == null ? const NoWakeLoader() : EngineWakeLoader(engine);
}

/// Where the live box reads the document of a run: the engine's run store, at most one state
/// per frame (04 11.3; 15 7.4).
abstract interface class RunSource {
  /// The document of [run] of [thread] while listened to; the run is focused (its thread
  /// joins the gateway focus, so patches arrive) until the listener cancels.
  ///
  /// With [background] the thread joins `background_thread_ids` instead of `thread_ids`
  /// (04 6.2): the run graph shows the run without the thread's messages (brief M4-39).
  Stream<RunDocument?> watch(
    RunId run,
    ThreadId thread, {
    bool background = false,
  });
}

/// [RunSource] on the engine: `EngineFocus.focusRun` and `RunStore.watch`.
final class EngineRunSource implements RunSource {
  /// Creates the source on [engine].
  const EngineRunSource(this.engine);

  /// The engine.
  final SyncEngine engine;

  @override
  Stream<RunDocument?> watch(
    RunId run,
    ThreadId thread, {
    bool background = false,
  }) {
    StreamSubscription<RunDocument?>? sub;
    late final StreamController<RunDocument?> controller;
    controller = StreamController<RunDocument?>(
      onListen: () {
        engine.focus.focusRun(run, thread, background: background);
        sub = engine.runs
            .watch(run)
            .listen(controller.add, onError: controller.addError);
      },
      onCancel: () async {
        engine.focus.unfocusRun(run, background: background);
        await sub?.cancel();
      },
    );
    return controller.stream;
  }
}

/// The run source of the signed-in engine, or null; tests override it.
@riverpod
RunSource? runSource(Ref ref) {
  final engine = ref.watch(syncEngineProvider);
  return engine == null ? null : EngineRunSource(engine);
}

/// The document of [runId] in [threadId] while the live box shows it.
@riverpod
Stream<RunDocument?> runDocument(Ref ref, String runId, String threadId) {
  final source = ref.watch(runSourceProvider);
  return source == null
      ? Stream.value(null)
      : source.watch(RunId.parse(runId), ThreadId.parse(threadId));
}

/// The retry rule of a provider that reads through the API client and passes the failure on:
/// Riverpod never runs it again (ruling AUD-CA01/2). The read retry of the API client has
/// decided about a refused read by then (network error, timeout, `429`, `503`; D-M4-02-5);
/// Riverpod's default would run the provider, and with it every attempt of that retry, several
/// more times.
Duration? noProviderRetry(int retryCount, Object error) => null;

/// The document of the ended run [runId], loaded once when its collapsed line is expanded
/// (`getRun`, 01 6.2; brief M4-21 Design note 1). A failed read is an error of this provider
/// and is not repeated by Riverpod ([noProviderRetry]); the line loads again when it is
/// expanded or built again.
@Riverpod(retry: noProviderRetry)
Future<RunDocument?> endedRunDocument(Ref ref, String runId) async {
  final json = await ref.watch(agentReadsProvider).run(RunId.parse(runId));
  if (json == null) return null;
  try {
    return RunDocument.fromJson(json);
  } on FormatException {
    return null;
  }
}

/// The components of the card [messageId] at its [version]: the echo `message.updated`
/// raises the version, which reads them again.
@riverpod
Future<List<MessageComponent>> messageComponents(
  Ref ref,
  String messageId,
  int version,
) async {
  final db = ref.watch(localDatabaseProvider);
  return db == null
      ? const []
      : db.messagesDao.componentsOf(MessageId.parse(messageId));
}

/// The registered commands that apply in [channelId] (`commandsForChannel`), from the local
/// `commands` table (15 6.1: suggestions work offline).
@riverpod
Stream<List<Command>> channelCommands(Ref ref, String channelId) {
  final db = ref.watch(localDatabaseProvider);
  if (db == null) return Stream.value(const []);
  final channel = ref.watch(storedChannelOfRouteProvider(channelId)).value;
  final id = ChannelId.parse(channelId);
  return db.commandsDao.watchAll().map(
    (all) => commandsForChannel(all, channel: id, spaceId: channel?.spaceId),
  );
}

/// The presence of [agentId] from the engine's ephemeral store (04 12 item 2).
@riverpod
Stream<AgentPresence?> agentPresence(Ref ref, String agentId) {
  final engine = ref.watch(syncEngineProvider);
  return engine == null
      ? Stream.value(null)
      : engine.ephemeral.watchPresence(PrincipalId.parse(agentId));
}

/// The agent [agentId] as `getAgent` answers it.
@riverpod
Future<AgentInfo?> agentInfo(Ref ref, String agentId) =>
    ref.watch(agentReadsProvider).agent(PrincipalId.parse(agentId));

/// Reads the provider of [ref] again when the agent sessions of [threadId] change
/// (`agent_session.changed`, after `/new`, `/resume` or a change of the operator) and when a
/// run of the thread ends (`run.state_changed` with an end state), which books its cost
/// (issue 775). The value read before stays shown while the new one loads.
void _reloadOnSessionChange(Ref ref, String threadId) {
  final id = ThreadId.parse(threadId);
  final engine = ref.watch(syncEngineProvider);
  if (engine != null) {
    final sub = engine.catchUp.agentSessionChanges
        .where((t) => t == id)
        .listen((_) => ref.invalidateSelf());
    ref.onDispose(sub.cancel);
  }
  ref.listen(threadRunsProvider(threadId), (before, next) {
    final had = before?.value;
    final now = next.value;
    if (had == null || now == null) return;
    if (_endedRuns(now).difference(_endedRuns(had)).isNotEmpty) {
      ref.invalidateSelf();
    }
  });
}

Set<RunId> _endedRuns(List<RunSummary> runs) => {
  for (final r in runs)
    if (r.state == RunState.completed ||
        r.state == RunState.failed ||
        r.state == RunState.cancelled)
      r.id,
};

/// The agent sessions of [threadId], newest first; read again when they change.
@riverpod
Future<List<AgentSessionView>> agentSessions(Ref ref, String threadId) {
  _reloadOnSessionChange(ref, threadId);
  return ref.watch(agentReadsProvider).sessions(ThreadId.parse(threadId));
}

/// The cost totals of [threadId]; read again when a run ends or the sessions change.
@riverpod
Future<List<ThreadCost>?> threadCosts(Ref ref, String threadId) {
  _reloadOnSessionChange(ref, threadId);
  return ref.watch(agentReadsProvider).threadCosts(ThreadId.parse(threadId));
}

/// The number of runs of [threadId]; read again when a run ends or the sessions change.
@riverpod
Future<({int count, bool more})?> threadRunCount(Ref ref, String threadId) {
  _reloadOnSessionChange(ref, threadId);
  return ref.watch(agentReadsProvider).runCount(ThreadId.parse(threadId));
}

/// The project binding of [channelId].
@riverpod
Future<String?> channelProject(Ref ref, String channelId) =>
    ref.watch(agentReadsProvider).project(ChannelId.parse(channelId));

/// The runs whose box the person expanded or collapsed by hand, by run ID: true expanded,
/// false collapsed (local state; the keyboard binding is M4-24). It lasts while the app runs.
@Riverpod(keepAlive: true)
class RunExpansion extends _$RunExpansion {
  @override
  Map<String, bool> build() => const {};

  /// Sets the box of [runId] to [expanded].
  void set(String runId, {required bool expanded}) =>
      state = {...state, runId: expanded};
}
