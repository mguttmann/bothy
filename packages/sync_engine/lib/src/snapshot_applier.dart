// SPDX-License-Identifier: Apache-2.0

/// The snapshot of `ready` and `GET /api/v1/sync/snapshot` (04 6.3 item 4, 04 7.3; brief
/// M4-14 Design note 1): the whole snapshot on the first connection and after a resync, the
/// active threads of the sidebar included (R-SY-28, brief M4-40 Design note 5), only the parts
/// that are not events (counters, presence, feature flags, active run summaries) on a connection
/// that continues from a cursor.
library;

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';

import 'appliers/structure_appliers.dart';
import 'appliers/thread_appliers.dart';
import 'dispatcher.dart';
import 'follow_ups.dart';
import 'wire.dart';

/// Writes a [SnapshotData] into the local database and the in-memory stores.
///
/// Example:
/// ```dart
/// await db.syncStateDao.commitPage((txn) async {
///   await db.syncStateDao.clearMirror(txn, visibleChannels: channelsOf(snapshot));
///   await snapshots.applyFull(txn, snapshot, after);
/// }, cursor: snapshot.headSeq, syncEpoch: snapshot.syncEpoch);
/// ```
final class SnapshotApplier {
  /// Creates the applier over [sync].
  SnapshotApplier(this.sync);

  /// The shared context.
  final SyncContext sync;

  /// Applies the whole snapshot inside [txn] (the caller empties the mirror first and stores
  /// cursor and epoch in the same transaction): spaces and channels with access, the active
  /// threads of the held channels, sidebar (with the own channel and thread orders, M4-51), the
  /// person, settings and active runs; after the commit the counters, presence and flags,
  /// and in the background the drafts newer than the local ones, the read states, the
  /// instance information, the names of its agents and the open posts of its forums, which the
  /// snapshot names only by version, by reference or not at all (stored follow-up reads).
  Future<void> applyFull(
    LocalTxn txn,
    SnapshotData s,
    AfterCommit after,
  ) async {
    final db = txn.db;
    // What the snapshot lists is visible again.
    sync.markVisible(after, [
      for (final v in s.spaces) v.space.id.value,
      for (final v in s.channels) v.channel.id.value,
      for (final t in s.activeThreads) t.id.value,
    ]);
    for (final v in s.spaces) {
      await storeSpaceView(db, v);
    }
    for (final v in s.channels) {
      await storeChannelView(db, v);
    }
    // R-SY-28, D-SB-11: the sidebar lists the open threads of every channel without one list
    // request per channel. Only here, on the first connection and a resync: a connection that
    // continues from a cursor replays the `thread.*` events after it, which keep the threads
    // current, and the snapshot's state (as of `head_seq`) stored before those older events
    // could be undone by one of them, for example a replayed `thread.moved_out`.
    for (final thread in s.activeThreads) {
      if (await sync.holdsChannel(db, thread.channelId)) {
        await storeThread(db, thread);
      }
    }
    for (final state in s.sidebar) {
      await db.structureDao.upsertUserSpaceStateIfNewer(state);
    }
    for (final state in s.sidebarChannels) {
      await db.structureDao.upsertUserChannelStateIfNewer(state);
    }
    await db.principalsDao.put(s.principal);
    for (final setting in s.settings) {
      await db.personalDao.upsertSettingIfNewer(setting);
    }
    await applyNonEvent(txn, s, after);
    // The reads of what the snapshot names only by version, by reference or not at all are
    // stored with it (#1502), so a read that fails or never runs is read again when the next
    // session goes live.
    final seq = s.headSeq.value;
    Future<void> read(String kind, [String id = '', Json? args]) =>
        recordFollowUp(
          db,
          after,
          PendingRead(kind: kind, targetId: id, seq: seq, args: args),
        );
    if (await _newerDrafts(db, s.drafts)) await read(FollowUpKind.drafts);
    // `listMyReadStates` reads one channel; the channels with unread threads are the ones
    // whose read position the interface shows (D-M4-14-2).
    for (final channel in {for (final u in s.unreadThreads) u.channelId}) {
      await read(FollowUpKind.readStates, channel.value);
    }
    await read(FollowUpKind.instance, '', {'features': s.features});
    // The snapshot names its agents only by ID, and a new device never received their
    // `agent.updated`: one read per agent this database does not name yet.
    for (final agent in {
      ...s.agents.keys,
      for (final r in s.activeRuns) r.agentId,
    }) {
      await read(FollowUpKind.agent, agent.value);
    }
    // Brief M4-46 Design note 6, D-M4-46-5: `active_threads` carries only the unread, running
    // and recently active posts, while the sidebar lists every open post of a forum, so a new
    // device or a resync would otherwise show a forum's older open posts only after its post
    // list was opened.
    for (final v in s.channels) {
      if (v.channel.kind == ChannelKind.forum) {
        await read(FollowUpKind.openPosts, v.channel.id.value);
      }
    }
  }

  /// Applies the parts of the snapshot that are not events (Design note 1): the run summaries
  /// by version inside [txn]; after the commit the counters, the agent presence and the
  /// feature flags, and in the background the views of the stored spaces and channels that
  /// hold no access yet.
  Future<void> applyNonEvent(
    LocalTxn txn,
    SnapshotData s,
    AfterCommit after,
  ) async {
    final db = txn.db;
    for (final run in s.activeRuns) {
      await db.runsDao.upsertIfNewer(run);
    }
    final instance = await db.instanceDao.get();
    if (instance != null) {
      await db.instanceDao.put(instance.copyWith(features: s.features));
    }
    // A space or channel stored without the caller's access (learned through `*.created`
    // before its view was loaded) loads its view after the commit (FIX-access-on-created).
    await queueMissingAccess(sync, db, after);
    final floors = <ThreadId, ThreadSeq>{};
    for (final u in s.unreadThreads) {
      final thread = await db.threadsDao.byId(u.threadId);
      if (thread != null) floors[u.threadId] = thread.unreadFloorSeq;
    }
    after.steps.add(() {
      sync.me = s.principal.id;
      sync.ephemeral.seedPresence(s.agents);
      final previous = sync.countedThreads.toSet();
      // The counters of the snapshot hold every event up to its head (04 14).
      sync.counter = UnreadCounter(heldUpTo: s.headSeq);
      sync.countedThreads.clear();
      sync.counterChannels.clear();
      for (final u in s.unreadThreads) {
        sync.counter.resetFrom(
          ReadState(
            threadId: u.threadId,
            channelId: u.channelId,
            lastReadSeq: u.lastReadSeq,
            mentionCount: u.mentionCount,
            unreadCount: u.unreadCount,
            // The counters of the snapshot carry no version; this state only seeds the
            // counter and is never stored.
            version: const ResourceVersion(0),
          ),
          lastMessageSeq: u.lastMessageSeq,
          unreadFloorSeq: floors[u.threadId] ?? const ThreadSeq(0),
        );
        sync.countedThreads.add(u.threadId);
        sync.counterChannels[u.threadId] = u.channelId;
      }
      for (final t in {...previous, ...sync.countedThreads}) {
        sync.counterChanges.add(t);
      }
    });
  }

  Future<bool> _newerDrafts(LocalDatabase db, List<DraftRef> refs) async {
    if (refs.isEmpty) return false;
    final local = {
      for (final d in await db.personalDao.allDrafts()) d.id: d.version,
    };
    return refs.any((r) {
      final v = local[r.id];
      return v == null || r.version > v;
    });
  }
}
