// SPDX-License-Identifier: Apache-2.0

/// Durable follow-up reads (AUD-PKG-Q18-client-sync-engine, #1502; 04 7, 15 7.3): the REST
/// reads that belong to a committed page or snapshot are stored in `pending_reads` in the
/// transaction of the page and its cursor, so the cursor never passes an event whose read is
/// lost. [CatchUpListener] runs them after the commit, deletes a row when its read stored the
/// result or found its target gone, and runs every stored row again when the next session goes
/// live, also in a later process.
library;

import 'package:dio/dio.dart' show DioException;
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';

import 'appliers/message_appliers.dart';
import 'appliers/principal_appliers.dart';
import 'appliers/structure_appliers.dart';
import 'appliers/thread_appliers.dart';
import 'dispatcher.dart';

/// The kinds of follow-up reads, the `kind` of a `pending_reads` row.
abstract final class FollowUpKind {
  /// The structure of a space the person gained or whose deletion was undone
  /// (`loadStructureOf`, 04 8.4).
  static const String spaceStructure = 'space.structure';

  /// The structure of a channel the person gained or whose deletion was undone.
  static const String channelStructure = 'channel.structure';

  /// The view of a stored space (`getSpace`): `access.changed` with `changed`, a truncated
  /// `space.*`.
  static const String space = 'space';

  /// The view of a stored channel (`getChannel`): `access.changed` with `changed`, a truncated
  /// `channel.*`.
  static const String channel = 'channel';

  /// A truncated `thread.*` (`getThread`).
  static const String thread = 'thread';

  /// A truncated `message.updated` or `message.deleted` (`getMessage`).
  static const String message = 'message';

  /// A truncated `message.created` (`getMessage` with the rules of a new message; the
  /// `client_msg_id` of the envelope in the arguments).
  static const String messageCreated = 'message.created';

  /// The drafts of the person (`listMyDrafts`): a truncated `draft.updated`, newer drafts named
  /// by a snapshot.
  static const String drafts = 'drafts';

  /// The instance information (`getInstance`): `instance.updated`, a snapshot; the flags of the
  /// snapshot in the arguments.
  static const String instance = 'instance';

  /// The read states of a channel with unread threads in a snapshot (`listMyReadStates`).
  static const String readStates = 'read_states';

  /// Every open post of a forum of a snapshot (`listChannelThreads` with `state=open`).
  static const String openPosts = 'open_posts';

  /// The card of an agent a snapshot names only by ID (`getAgent`).
  static const String agent = 'agent';
}

/// Stores [read] in `pending_reads` through [db], the database of the open page transaction, and
/// queues it for the run after the commit in [after]. A page that rolls back leaves neither.
Future<void> recordFollowUp(
  LocalDatabase db,
  AfterCommit after,
  PendingRead read,
) async {
  await db.pendingReadsDao.record(read);
  after.followUps.add(read);
}

/// Whether [error] of a follow-up read is final: the server refused the read for good (a `4xx`
/// other than `401`, `408` and `429`: the target is gone or no longer visible), or the answer
/// cannot be mapped (a mapping error, or a `2xx` whose body the generated client cannot
/// deserialize, which reaches the caller as a [DioException] with that response). Such a read
/// is dropped; any other failure (the network, a `5xx`, a database error) keeps its row for the
/// next session.
bool isFinalFollowUpError(Object error) {
  if (error is FormatException || error is ArgumentError) return true;
  if (error is! DioException) return false;
  final status = error.response?.statusCode;
  if (status == null) return false;
  if (status >= 200 && status < 300) return true;
  if (status < 400 || status >= 500) return false;
  return status != 401 && status != 408 && status != 429;
}

/// Runs the follow-up [read] and stores its result by the same rules as the reads in memory
/// before: nothing for a target removed meanwhile (04 8.3), drafts not while typed here (04 14),
/// the version rule. [openPosts] loads the open posts of a forum. Throws what the read throws;
/// a kind of a newer app is logged and counts as done.
Future<void> runFollowUp(
  SyncContext sync,
  PendingRead read, {
  required Future<void> Function(ChannelId forum) openPosts,
}) async {
  final id = read.targetId;
  final db = sync.db;
  switch (read.kind) {
    case FollowUpKind.spaceStructure:
      await loadStructureOf(sync, [TargetRef.space(SpaceId.parse(id))]);
    case FollowUpKind.channelStructure:
      await loadStructureOf(sync, [TargetRef.channel(ChannelId.parse(id))]);
    case FollowUpKind.space:
      final view = await sync.fetcher.space(SpaceId.parse(id));
      await db.transaction(() async {
        final known = await db.structureDao.spaceById(view.space.id);
        if (known != null && !sync.removedTargets.contains(id)) {
          await storeSpaceView(db, view);
        }
      });
    case FollowUpKind.channel:
      final view = await sync.fetcher.channel(ChannelId.parse(id));
      await db.transaction(() async {
        if (await sync.holdsChannel(db, view.channel.id)) {
          await storeChannelView(db, view);
        }
      });
    case FollowUpKind.thread:
      final thread = await sync.fetcher.thread(ThreadId.parse(id));
      await db.transaction(() async {
        if (await sync.holdsContent(db, thread.channelId, thread.id)) {
          await storeThread(db, thread);
        }
      });
    case FollowUpKind.message || FollowUpKind.messageCreated:
      final bundle = await sync.fetcher.message(MessageId.parse(id));
      await storeFetchedMessage(
        sync,
        bundle,
        created: read.kind == FollowUpKind.messageCreated,
        clientMsgId: read.args?['client_msg_id'] as String?,
        seq: read.seq,
      );
    case FollowUpKind.drafts:
      await _loadDrafts(sync);
    case FollowUpKind.instance:
      final info = await sync.fetcher.instance();
      final flags = read.args?['features'];
      await db.instanceDao.put(
        flags is Map
            ? info.copyWith(features: flags.cast<String, bool>())
            : info,
      );
    case FollowUpKind.readStates:
      final states = await sync.fetcher.myReadStates(ChannelId.parse(id));
      await db.transaction(() async {
        for (final r in states) {
          if (await sync.holdsChannel(db, r.channelId)) {
            await db.personalDao.applyReadState(r);
          }
        }
      });
    case FollowUpKind.openPosts:
      await openPosts(ChannelId.parse(id));
    case FollowUpKind.agent:
      final agent = PrincipalId.parse(id);
      if (await db.principalsDao.byId(agent) != null) return;
      final card = await sync.fetcher.agent(agent);
      await db.transaction(() => storeAgentCard(db, card));
    default:
      sync.log('follow-up read ${read.kind} unknown, dropped');
  }
}

/// `listMyDrafts`: drafts by version; a draft being typed here keeps its text (04 14).
Future<void> _loadDrafts(SyncContext sync) async {
  final db = sync.db;
  final drafts = await sync.fetcher.myDrafts();
  await db.transaction(() async {
    for (final d in drafts) {
      if (sync.draftEditing.isEditing(
        channelId: d.channelId,
        threadId: d.threadId,
      )) {
        continue;
      }
      if (!await sync.holdsChannel(db, d.channelId)) continue;
      await db.personalDao.upsertDraftIfNewer(d);
    }
  });
}
