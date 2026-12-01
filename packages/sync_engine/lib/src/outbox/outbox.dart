// SPDX-License-Identifier: Apache-2.0

/// The outbox of the apps: every write goes through it (15 1 principle 3, 04 13.2, 15 7.5).
library;

import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';

import 'dependencies.dart';
import 'entry.dart';
import 'executors.dart';
import 'sender.dart';

/// The one write path of the apps (04 13.2, 15 7.5).
///
/// [enqueue] stores an entry with its own UUIDv7 before anything is sent; while started, a
/// worker per FIFO lane (a thread, or the lane its executor names) sends the oldest entry,
/// waits for the response and applies the outcome (`classify`): confirmed entries leave the
/// table, retries wait with full jitter between `client.outbox_retry_base` and
/// `client.outbox_retry_cap` (or `Retry-After`) and keep their ID, final errors and
/// `412 version_conflict` stay as `failed` with the reason. Entries survive a restart;
/// [start] sends them again with their stored IDs. M4-17 calls [start] after
/// `catchup.complete` and [pause] when the connection drops (04 13.4), and passes every echo
/// `message.created` to [confirmByEcho].
///
/// Example:
/// ```dart
/// final outbox = Outbox(db: db, executors: executors, config: config, ids: ids);
/// final entry = await outbox.enqueue(OutboxRequest(
///   kind: MessageOps.createMessage,
///   threadId: thread,
///   payload: {'content_md': 'Hello Sam'},
/// ));
/// await outbox.start();
/// ```
final class Outbox {
  /// Creates the outbox on [db].
  ///
  /// [executors] sends the entries; [config] gives `client.outbox_retry_base`,
  /// `client.outbox_retry_cap` and `client.outbox_stuck_after`; [ids] creates the entry IDs.
  /// The clock is the database's (`LocalDatabase.clock`); [timer] creates the timers of the
  /// backoff and of the delayed display, [random] draws the jitter (a secure source by
  /// default), and [onConfirmed] stores what a `2xx` returned before the entry leaves.
  /// [logHook] receives one line for a step that nobody awaits and that failed (a send or the
  /// next pump on a closed database), never content.
  Outbox({
    required LocalDatabase db,
    required OutboxExecutors executors,
    required AppConfig config,
    required Uuid7Generator ids,
    OutboxTimerFactory? timer,
    Random? random,
    OutboxConfirmationHook? onConfirmed,
    void Function(String line)? logHook,
  }) : _db = db,
       _dao = db.outboxDao,
       _executors = executors,
       _config = config,
       _newId = ids.next,
       _now = db.clock,
       _timer = timer ?? Timer.new,
       _deps = OutboxDependencies(db.outboxDao) {
    _sender = OutboxSender(
      dao: _dao,
      executors: executors,
      config: config,
      now: _now,
      timer: _timer,
      random: random ?? Random.secure(),
      lock: _lock,
      transaction: db.transaction,
      dependencies: _deps,
      onChanged: _changed,
      onConfirmed: onConfirmed,
      log: logHook,
    );
  }

  final LocalDatabase _db;
  final OutboxDao _dao;
  final OutboxExecutors _executors;
  final AppConfig _config;
  final String Function() _newId;
  final DateTime Function() _now;
  final OutboxTimerFactory _timer;
  final SerialLock _lock = SerialLock();
  final OutboxDependencies _deps;
  final StreamController<void> _changes = StreamController<void>.broadcast();
  late final OutboxSender _sender;

  /// Stores [request] as a `pending` entry and returns it; sends it when the outbox is
  /// started and its turn comes.
  ///
  /// The ID is `request.id` or a new UUIDv7; it is the `client_msg_id`,
  /// `client_interaction_id` or `Idempotency-Key` of every attempt (04 5). Throws when the ID
  /// exists already (sending again takes a new ID, 04 13.2 item 5).
  ///
  /// `request.dependsOn` names entries of this outbox: stored ones, or ones it confirmed,
  /// replaced or discarded since it was created. A confirmed one is dropped and a replaced one
  /// becomes its replacement; a discarded or unknown one is never taken as confirmed, so the
  /// entry is stored as failed with `dependency_discarded` (D-M4-15-10).
  ///
  /// [local] runs first in the same locked transaction: the optimistic change of a local row
  /// that the entry sends (the sidebar, the notification levels). Either both are stored or
  /// neither; when [local] throws, the error goes to the caller (#1278). A caller must not open
  /// its own transaction around [enqueue]: the sender holds the lock while it reads the
  /// database, so the two would wait for each other.
  Future<OutboxEntry> enqueue(
    OutboxRequest request, {
    Future<void> Function()? local,
  }) async {
    final entry = await _lock.run(
      () => _db.transaction(() async {
        await local?.call();
        return _store(request);
      }),
    );
    _changed();
    _sender.pumpInBackground();
    return entry;
  }

  /// Stores [requests] as `pending` entries in one transaction, in their order, and returns
  /// them; each is stored as [enqueue] stores it, and one may wait for an earlier one of the
  /// same batch (its `dependsOn` names that entry's [OutboxRequest.id]).
  ///
  /// Either every entry is stored or none: when one cannot be stored (an ID that exists
  /// already) the transaction rolls back and the error goes to the caller. The uploads of a new
  /// post and the post that attaches them go in one batch, so the app quitting between them
  /// never leaves uploads without their post (FEAT-NEW-CHAT-ATTACH, ruling FNCA/2).
  Future<List<OutboxEntry>> enqueueAll(List<OutboxRequest> requests) async {
    final entries = await _lock.run(
      () => _db.transaction(() async {
        final stored = <OutboxEntry>[];
        for (final r in requests) {
          stored.add(await _store(r));
        }
        return stored;
      }),
    );
    _changed();
    _sender.pumpInBackground();
    return entries;
  }

  /// Stores [request] with its resolved dependencies; an entry that names a discarded or
  /// unknown one is stored as failed (D-M4-15-10). Runs under the lock.
  Future<OutboxEntry> _store(OutboxRequest request) async {
    final deps = await _deps.resolve(request.dependsOn, personRetries: false);
    final e = await _insert(request.withDependsOn(deps));
    if (await _deps.readiness(e) != Readiness.broken) {
      await _dropDraftWritesBefore(e);
      return e;
    }
    await _dao.recordFailure(e.id, code: dependencyDiscarded);
    return (await _dao.byId(e.id))!;
  }

  /// A send with `clear_draft` deletes the person's draft of its thread or forum on the server
  /// (04 14), so the draft writes of its lane that are not confirmed and not in flight
  /// (operations registered with `endedByClearDraft`) leave the outbox when [send] is stored,
  /// also one in backoff that would hold the send back in the lane (#1632). A write in flight
  /// stays until its answer; when that answer asks for a retry, the sender drops it instead
  /// (`endedBySendBehind`).
  Future<void> _dropDraftWritesBefore(OutboxEntry send) async {
    if (decodePayload(send.payload)['clear_draft'] != true) return;
    final lane = _executors.laneOf(send);
    for (final e in await _deps.all()) {
      if (e.id != send.id &&
          !e.state.isFinal &&
          e.state != OutboxState.sending &&
          (_executors.lookup(e.kind)?.endedByClearDraft ?? false) &&
          _executors.laneOf(e) == lane &&
          (await _deps.dependentsOf(e.id)).isEmpty) {
        await _deps.removeEntry(e.id, into: null);
      }
    }
  }

  /// Applies the edit [payload] to entry [id] after 04 13.3 and returns the ID of the entry
  /// that now carries the change.
  ///
  /// [payload] holds the changed members; they are merged into the stored payload.
  ///
  /// - Never attempted (`attempts == 0`): the payload is changed in place; same ID.
  /// - Failed: a new entry with a new ID and the merged payload replaces it, and the entries
  ///   that waited for the failed one wait for the new one; after a `412 version_conflict` the
  ///   new entry targets the version of the kept `current` revision (member `version` and the
  ///   expected version).
  /// - Attempted and not failed: the entry may be stored on the server, so it stays as it is;
  ///   a follow-up of its operation (`followUpEdit`) waits for it, or the follow-up that has
  ///   not been sent yet is changed in place.
  ///
  /// Throws a [StateError] for an unknown ID or an operation without a follow-up edit.
  Future<String> edit(String id, Map<String, Object?> payload) async {
    final result = await _locked(() async {
      final e = await _require(id);
      if (e.state == OutboxState.failed) {
        // The person's edit is the newest text: follow-up edits queued behind the failed entry
        // carry older texts and would overwrite it after the new entry (04 13.3).
        final editKind = _executors
            .lookup(e.kind)
            ?.followUpEdit
            ?.call(e, const {})
            .kind;
        final obsolete = [
          for (final d in await _deps.chainOf(e.id))
            if (d.kind == editKind && d.attempts == 0 && !d.state.isFinal) d,
        ];
        final fresh = await _replaceFailed(e, payload);
        for (final d in obsolete) {
          await _bridge(d);
        }
        return fresh;
      }
      if (e.attempts == 0) {
        await _dao.updatePayload(
          id,
          jsonEncode({...decodePayload(e.payload), ...payload}),
        );
        return id;
      }
      final followUp = _executors.lookup(e.kind)?.followUpEdit;
      if (followUp == null) {
        throw StateError('${e.kind} cannot be edited after it was sent');
      }
      final request = followUp(e, payload);
      final tail = await _tail(e);
      if (tail.id != e.id &&
          tail.attempts == 0 &&
          tail.kind == request.kind &&
          tail.state == OutboxState.pending) {
        // The slots the outbox fills (null in a new follow-up) keep what is bound already.
        final merged = decodePayload(tail.payload);
        for (final MapEntry(:key, :value) in request.payload.entries) {
          if (value != null || !merged.containsKey(key)) merged[key] = value;
        }
        await _dao.updatePayload(tail.id, jsonEncode(merged));
        return tail.id;
      }
      return (await _insert(
        request.withDependsOn(
          await _deps.resolve([tail.id], personRetries: true),
        ),
      )).id;
    });
    _changed();
    _sender.pumpInBackground();
    return result;
  }

  /// Removes entry [id] after 04 13.3; returns the ID of a follow-up delete, or null.
  ///
  /// A never attempted or failed entry is discarded ([discard]); an attempted one stays and a
  /// follow-up delete (`followUpRemove`) waits behind it and its pending follow-ups. Throws a
  /// [StateError] for an unknown ID or an operation without a follow-up delete.
  Future<String?> remove(String id) async {
    final result = await _locked<String?>(() async {
      final e = await _require(id);
      if (e.state == OutboxState.failed || e.attempts == 0) {
        await _discard(e);
        return null;
      }
      final followUp = _executors.lookup(e.kind)?.followUpRemove;
      if (followUp == null) {
        throw StateError('${e.kind} cannot be removed after it was sent');
      }
      final tail = await _tail(e);
      return (await _insert(
        followUp(e)
            .withDependsOn(await _deps.resolve([tail.id], personRetries: true)),
      )).id;
    });
    _changed();
    _sender.pumpInBackground();
    return result;
  }

  /// Sends the failed entry [id] again with a new ID and discards the old one (04 13.2
  /// item 5); the entries that waited for it wait for the new one. Returns the new ID. Throws a [StateError] when the entry does not exist or has
  /// not failed.
  Future<String> retry(String id) async {
    final result = await _locked(() async {
      final e = await _require(id);
      if (e.state != OutboxState.failed) {
        throw StateError('only a failed entry is sent again');
      }
      return _replaceFailed(e, decodePayload(e.payload));
    });
    _changed();
    _sender.pumpInBackground();
    return result;
  }

  /// Deletes entry [id] at the person's request; the entries that depend on it fail with
  /// `dependency_discarded`, so nothing is sent without what it needs and nothing is dropped
  /// silently (04 13.2 item 5). An unknown ID changes nothing.
  Future<void> discard(String id) async {
    await _locked(() async {
      final e = await _dao.byId(id);
      if (e != null) await _discard(e);
    });
    _changed();
    _sender.pumpInBackground();
  }

  /// Confirms the entry whose ID is [clientMsgId] because its echo `message.created` arrived
  /// (04 13.2 item 6), also while its request still waits for a response (04 16.2).
  ///
  /// [result] carries what dependents need (`message_id`, `version` of the event's message).
  /// Returns false and changes nothing for an unknown ID.
  Future<bool> confirmByEcho(
    String clientMsgId, {
    Map<String, Object?> result = const {},
  }) async {
    final found = await _locked(() async {
      final e = await _dao.byId(clientMsgId);
      if (e == null) return false;
      await _sender.confirm(e, result);
      await _deps.removeEntry(e.id, into: const []);
      return true;
    });
    if (found) {
      _changed();
      _sender.pumpInBackground();
    }
    return found;
  }

  /// Starts or resumes sending (after `catchup.complete`, 04 13.4); the first call resets
  /// entries left in `sending` by an earlier run to `pending`.
  Future<void> start() => _sender.start();

  /// Stops starting requests; running ones finish and apply their outcome.
  Future<void> pause() async => _sender.pause();

  /// Stops the outbox and its streams; the stored entries stay.
  Future<void> close() async {
    await _sender.close();
    // Not awaited: a paused listener would hold the done event (D-M4-19-14).
    unawaited(_changes.close());
  }

  /// The entries of [threadId] that are not confirmed, in FIFO order, for the display after
  /// the last confirmed `thread_seq` (04 13.2 item 3); a new list on every change and when an
  /// entry becomes `delayed`. A null [threadId] watches the entries without a thread, such as
  /// the uploads of a new post (M4-47).
  Stream<List<OutboxEntryView>> watchThread(ThreadId? threadId) {
    late StreamController<List<OutboxEntryView>> controller;
    StreamSubscription<List<OutboxEntry>>? sub;
    Timer? delayTimer;
    List<OutboxEntry> last = const [];
    var generation = 0;

    Future<void> publish() async {
      final mine = ++generation;
      delayTimer?.cancel();
      final now = _now();
      final views = <OutboxEntryView>[];
      DateTime? nextDelay;
      for (final e in last) {
        if (e.state == OutboxState.confirmed) continue;
        final view = await _view(e, now);
        views.add(view);
        if (view.stateLabel == OutboxStateLabel.waiting) {
          final at = e.createdAt.add(_config.outboxStuckAfter);
          if (nextDelay == null || at.isBefore(nextDelay)) nextDelay = at;
        }
      }
      if (mine != generation || controller.isClosed) return;
      controller.add(views);
      if (nextDelay != null) {
        delayTimer = _timer(
          nextDelay.difference(now),
          () => unawaited(publish()),
        );
      }
    }

    controller = StreamController<List<OutboxEntryView>>(
      onListen: () {
        sub = _dao.watchEntriesFor(threadId).listen((entries) {
          last = entries;
          unawaited(publish());
        }, onError: controller.addError);
      },
      onCancel: () async {
        // A publish still reading the database sees the new generation and arms no timer.
        generation++;
        delayTimer?.cancel();
        await sub?.cancel();
      },
    );
    return controller.stream;
  }

  /// The number of entries that are not final, on listen and after every change (for
  /// `client.outbox.depth`, M4-31).
  Stream<int> get depth {
    late StreamController<int> controller;
    StreamSubscription<void>? sub;
    int? last;
    Future<void> emit() async {
      final count = (await _sender.allEntries())
          .where((e) => !e.state.isFinal)
          .length;
      if (count != last && !controller.isClosed) {
        last = count;
        controller.add(count);
      }
    }

    controller = StreamController<int>(
      onListen: () {
        sub = _changes.stream.listen((_) => unawaited(emit()));
        unawaited(emit());
      },
      onCancel: () => sub?.cancel(),
    );
    return controller.stream;
  }

  Future<OutboxEntryView> _view(OutboxEntry e, DateTime now) async {
    String? blockedCode;
    String? blockedReason;
    for (final id in dependenciesOf(e)) {
      final parent = await _dao.byId(id);
      if (parent != null && parent.state == OutboxState.failed) {
        blockedCode = parent.lastErrorCode;
        blockedReason = parent.lastErrorReason;
        break;
      }
    }
    final label = switch (e.state) {
      OutboxState.failed => OutboxStateLabel.failed,
      OutboxState.sending => OutboxStateLabel.sending,
      OutboxState.waiting =>
        now.difference(e.createdAt) >= _config.outboxStuckAfter
            ? OutboxStateLabel.delayed
            : OutboxStateLabel.waiting,
      _ => OutboxStateLabel.pending,
    };
    return OutboxEntryView(
      entry: e,
      stateLabel: label,
      blockedByCode: blockedCode,
      blockedByReason: blockedReason,
    );
  }

  void _changed() {
    if (!_changes.isClosed) _changes.add(null);
  }

  /// Runs [action] under the lock and in one database transaction: a change over several rows
  /// (a replacement and the delete of the failed entry, a failed chain and the delete of the
  /// discarded entry) is stored whole or not at all, also when the process ends between its
  /// steps.
  Future<T> _locked<T>(Future<T> Function() action) =>
      _lock.run(() => _db.transaction(action));

  Future<OutboxEntry> _require(String id) async {
    final e = await _dao.byId(id);
    if (e == null) throw StateError('no outbox entry $id');
    return e;
  }

  Future<OutboxEntry> _insert(OutboxRequest r) => _dao.enqueue(
    id: r.id ?? _newId(),
    kind: r.kind,
    payload: jsonEncode(r.payload),
    threadId: r.threadId,
    dependsOn: r.dependsOn.isEmpty ? null : r.dependsOn.join(','),
    expectedVersion: r.expectedVersion,
  );

  /// A new entry with a new ID replaces the failed [e] (04 13.2 item 5); after a `412` it
  /// targets the version of the kept revision (04 13.3).
  Future<String> _replaceFailed(
    OutboxEntry e,
    Map<String, Object?> payload,
  ) async {
    var expected = e.expectedVersion;
    // The edit is merged into the stored payload, so `message_id` and similar members stay.
    final next = {...decodePayload(e.payload), ...payload};
    final current = e.conflictCurrent;
    if (current != null) {
      final version = (jsonDecode(current) as Map)['version'];
      if (version is int) {
        expected = ResourceVersion(version);
        if (next.containsKey('version')) next['version'] = version;
      }
    }
    final fresh = await _insert(
      OutboxRequest(
        kind: e.kind,
        payload: next,
        threadId: e.threadId,
        dependsOn: await _deps.resolve(dependenciesOf(e), personRetries: true),
        expectedVersion: expected,
      ),
    );
    // Every entry that waited for the failed one, final ones included, now waits for its
    // replacement (D-M4-15-6, D-M4-15-10).
    await _deps.removeEntry(e.id, into: [fresh.id]);
    return fresh.id;
  }

  Future<void> _discard(OutboxEntry e) async {
    // What the discarded entry had bound (a follow-up edit holds the server's `message_id`)
    // goes to the slots its dependents still hold as null, so sending one of them again later
    // reaches the same message (04 13.3).
    final bound = <String, Object?>{
      for (final MapEntry(:key, :value) in decodePayload(e.payload).entries)
        key: ?value,
    };
    // The whole chain behind it fails, not only the direct dependents: an entry that waits for
    // a failed one would block its lane for good (04 13.2 item 2).
    await _deps.failChain(e.id, before: (d) => _sender.fillSlots(d, bound));
    await _deps.removeEntry(e.id, into: null);
  }

  /// Deletes the never sent [e] and lets the entries that waited for it wait for what [e]
  /// waited for.
  Future<void> _bridge(OutboxEntry e) async {
    final fresh = (await _dao.byId(e.id)) ?? e;
    await _deps.removeEntry(
      e.id,
      into: await _deps.resolve(dependenciesOf(fresh), personRetries: true),
    );
  }

  /// The newest entry of the follow-up chain of [e]: entries that wait for [e], then for that
  /// one, and so on (04 13.3).
  Future<OutboxEntry> _tail(OutboxEntry e) async {
    var tail = e;
    while (true) {
      final next = (await _deps.dependentsOf(tail.id))
          .where((d) => !d.state.isFinal && d.threadId == e.threadId)
          .toList();
      if (next.isEmpty) return tail;
      tail = next.last;
    }
  }
}
