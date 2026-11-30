// SPDX-License-Identifier: Apache-2.0

/// The write of the personal sidebar: the order of a space and the own channel order of a space
/// (`putMySidebarSpace`), the own thread order of a channel (`putMySidebarChannel`, M4-51) and
/// the personal archive of a channel (`hidden`, the same operation, 01 6.22) and the personal
/// pins of a channel and its posts (`pinned`, `pinned_threads`, the same operation, 01 6.24)
/// through the outbox (components.md 7; 04 14; brief M4-19 Design note 2). The collapse of a
/// space stays on its device (01 6.7, R-PR-24) and is never written here.
library;

import 'package:api_client/api_client.dart';
import 'package:built_collection/built_collection.dart';
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../sidebar/sidebar_order.dart';
import 'op_payload.dart';
import 'optimistic_write.dart';

/// The outbox operations of the sidebar and their payloads.
///
/// | Kind | Payload | Lane |
/// |---|---|---|
/// | `putMySidebarSpace` | `space_id`, `collapsed`, optional `sort_key`, optional `channel_order` | `sidebar:<space_id>` |
/// | `putMySidebarChannel` | `channel_id`, optional `thread_order`, `hidden`, `pinned`, `pinned_threads` | `sidebar-channel:<channel_id>` |
///
/// Writes of one space or one channel run in order (the last one wins, 04 14), different ones
/// in parallel. The `Idempotency-Key` is the entry's ID (06 7).
///
/// Example: `SidebarOps.register(executors, api, db);`
abstract final class SidebarOps {
  /// `PUT /me/sidebar/spaces/{space_id}`.
  static const String putMySidebarSpace = 'putMySidebarSpace';

  /// `PUT /me/sidebar/channels/{channel_id}` (M4-51).
  static const String putMySidebarChannel = 'putMySidebarChannel';

  /// Registers the executors on [registry]; they call [api] and store the server's state in
  /// [db].
  ///
  /// The answer (API `SidebarState` or `SidebarChannelState`, with the new version) is stored
  /// by the version rule, so a later change of another device wins and an older one does not
  /// (04 14); the echo of this device is ignored by `updated_by_device_id` (M4-14). While a
  /// later write of the same space or channel waits in the outbox, the answer is not stored:
  /// that write's answer follows, and the row keeps the newer local state meanwhile. A write
  /// the server refuses for good (400, 403, 404) puts the row back to the server's state of
  /// `getMySidebar` first, or to the default when the server lists none (#1278).
  static void register(
    OutboxExecutors registry,
    ApiClient api,
    LocalDatabase db,
  ) {
    final prefs = api.getPreferencesApi();
    registry.register(putMySidebarSpace, (e, ctx) async {
      final p = SidebarSpacePayload.fromJson(decodePayload(e.payload));
      final response = await OptimisticWrite.orServerState(
        () => prefs.putMySidebarSpace(
          spaceId: p.spaceId,
          sidebarStatePut: SidebarStatePut((b) {
            b.collapsed = p.collapsed;
            if (p.sortKey case final key?) b.sortKey = key;
            if (p.channelOrder case final order?) {
              b.channelOrder = ListBuilder(order);
            }
          }),
          extra: ctx.extra,
        ),
        () => _restoreSpace(api, db, e, p.spaceId),
      );
      final state = response.data;
      if (state != null && !await _laterWriteWaits(db, e)) {
        final json = api.serializers.serializeWith(
          SidebarState.serializer,
          state,
        );
        if (json is Map) {
          await db.structureDao.upsertUserSpaceStateIfNewer(
            sidebarFromJson(json.cast<String, Object?>()),
          );
        }
      }
      return OutboxResponse(status: response.statusCode, body: state);
    }, lane: (e) => 'sidebar:${lanePart(e, _spaceKey)}');
    registry.register(putMySidebarChannel, (e, ctx) async {
      final p = SidebarChannelPayload.fromJson(decodePayload(e.payload));
      final response = await OptimisticWrite.orServerState(
        () => prefs.putMySidebarChannel(
          channelId: p.channelId,
          // An absent member keeps the stored value on the server (06 R-API-31): an archive
          // write sends only `hidden`, an order write only `thread_order`, a pin write only
          // `pinned` or `pinned_threads`.
          sidebarChannelPut: SidebarChannelPut((b) {
            if (p.threadOrder case final order?) {
              b.threadOrder = ListBuilder(order);
            }
            if (p.hidden case final hidden?) b.hidden = hidden;
            if (p.pinned case final pinned?) b.pinned = pinned;
            if (p.pinnedThreads case final threads?) {
              b.pinnedThreads = ListBuilder(threads);
            }
          }),
          extra: ctx.extra,
        ),
        () => _restoreChannel(api, db, e, p.channelId),
      );
      final state = response.data;
      if (state != null && !await _laterWriteWaits(db, e)) {
        final json = api.serializers.serializeWith(
          SidebarChannelState.serializer,
          state,
        );
        if (json is Map) {
          await db.structureDao.upsertUserChannelStateIfNewer(
            sidebarChannelFromJson(json.cast<String, Object?>()),
          );
        }
      }
      return OutboxResponse(status: response.statusCode, body: state);
    }, lane: (e) => 'sidebar-channel:${lanePart(e, _channelKey)}');
  }

  /// Puts the row of [space] back to the server's after the refused [e], unless a later write
  /// of the space waits (its answer decides).
  static Future<void> _restoreSpace(
    ApiClient api,
    LocalDatabase db,
    OutboxEntry e,
    String space,
  ) async {
    if (await _laterWriteWaits(db, e)) return;
    final list = (await api.getPreferencesApi().getMySidebar()).data!;
    UserSpaceState? server;
    for (final s in list.items) {
      if (s.spaceId != space) continue;
      final json = api.serializers.serializeWith(SidebarState.serializer, s);
      if (json is Map) server = sidebarFromJson(json.cast<String, Object?>());
    }
    await db.structureDao.restoreUserSpaceState(SpaceId.parse(space), server);
  }

  /// Puts the row of [channel] back to the server's after the refused [e], as [_restoreSpace].
  static Future<void> _restoreChannel(
    ApiClient api,
    LocalDatabase db,
    OutboxEntry e,
    String channel,
  ) async {
    if (await _laterWriteWaits(db, e)) return;
    final list = (await api.getPreferencesApi().getMySidebar()).data!;
    UserChannelState? server;
    for (final c in list.channels ?? BuiltList<SidebarChannelState>()) {
      if (c.channelId != channel) continue;
      final json = api.serializers.serializeWith(
        SidebarChannelState.serializer,
        c,
      );
      if (json is Map) {
        server = sidebarChannelFromJson(json.cast<String, Object?>());
      }
    }
    await db.structureDao.restoreUserChannelState(
      ChannelId.parse(channel),
      server,
    );
  }

  /// Whether a write of the same kind and the same space or channel as [e] waits behind it.
  static Future<bool> _laterWriteWaits(LocalDatabase db, OutboxEntry e) =>
      OptimisticWrite.laterWriteWaits(
        db,
        e,
        {e.kind},
        (other) => lanePart(
          other,
          other.kind == putMySidebarSpace ? _spaceKey : _channelKey,
        ),
      );

  static String _spaceKey(Map<String, Object?> json) =>
      SidebarSpacePayload.fromJson(json).spaceId;

  static String _channelKey(Map<String, Object?> json) =>
      member<String>(json, SidebarChannelPayload.channelIdKey);
}

/// The payload of `putMySidebarSpace`: the [spaceId], the [collapsed] the server holds, and the
/// [sortKey] and own [channelOrder] when the write changes them (an empty order returns to the
/// default, M4-51).
final class SidebarSpacePayload extends OpPayload {
  /// Creates the payload.
  const SidebarSpacePayload(
    this.spaceId, {
    required this.collapsed,
    this.sortKey,
    this.channelOrder,
  });

  /// Reads the stored payload [json].
  factory SidebarSpacePayload.fromJson(Map<String, Object?> json) =>
      SidebarSpacePayload(
        member<String>(json, 'space_id'),
        collapsed: json['collapsed'] == true,
        sortKey: optionalMember<String>(json, 'sort_key'),
        channelOrder: json['channel_order'] is List
            ? stringList(json, 'channel_order')
            : null,
      );

  /// The space.
  final String spaceId;

  /// The collapse the server holds (never changed here, R-PR-24).
  final bool collapsed;

  /// The new sort key, or null to keep it.
  final String? sortKey;

  /// The own order of the channels, or null to keep it.
  final List<String>? channelOrder;

  @override
  String get kind => SidebarOps.putMySidebarSpace;

  @override
  Map<String, Object?> toJson() => {
    'space_id': spaceId,
    'collapsed': collapsed,
    'sort_key': ?sortKey,
    'channel_order': ?channelOrder,
  };
}

/// The payload of `putMySidebarChannel`: the [channelId] and the members the write changes
/// (an absent member keeps the server's value, 06 R-API-31).
final class SidebarChannelPayload extends OpPayload {
  /// Creates the payload.
  const SidebarChannelPayload(
    this.channelId, {
    this.threadOrder,
    this.hidden,
    this.pinned,
    this.pinnedThreads,
  });

  /// Reads the stored payload [json].
  factory SidebarChannelPayload.fromJson(Map<String, Object?> json) =>
      SidebarChannelPayload(
        member<String>(json, channelIdKey),
        threadOrder: json['thread_order'] is List
            ? stringList(json, 'thread_order')
            : null,
        hidden: optionalMember<bool>(json, 'hidden'),
        pinned: optionalMember<bool>(json, 'pinned'),
        pinnedThreads: json['pinned_threads'] is List
            ? stringList(json, 'pinned_threads')
            : null,
      );

  /// The member of the channel.
  static const String channelIdKey = 'channel_id';

  /// The channel.
  final String channelId;

  /// The own order of the posts, or null to keep it (an empty list returns to the default).
  final List<String>? threadOrder;

  /// Archived in the own sidebar (01 6.22), or null to keep it.
  final bool? hidden;

  /// Pinned to the top of its space (01 6.24), or null to keep it.
  final bool? pinned;

  /// The pinned posts in pin order (01 6.24), or null to keep them.
  final List<String>? pinnedThreads;

  @override
  String get kind => SidebarOps.putMySidebarChannel;

  @override
  Map<String, Object?> toJson() => {
    channelIdKey: channelId,
    'thread_order': ?threadOrder,
    'hidden': ?hidden,
    'pinned': ?pinned,
    'pinned_threads': ?pinnedThreads,
  };
}

/// Writes the person's sidebar order: the local row changes at once, the write goes through the
/// outbox (brief M4-19 Design note 2; [OptimisticWrite]). Each write sends the `collapsed` the
/// server holds, so an order write never changes the collapse of another device (01 6.7,
/// R-PR-24).
///
/// Example:
/// ```dart
/// final writer = SidebarWriter(engine, db);
/// await writer.move(moveSpace(order, entry.space.id, 0));
/// ```
final class SidebarWriter {
  /// Creates the writer over the outbox of [engine] and the local database [db].
  SidebarWriter(this._engine, this._db);

  final SyncEngine _engine;
  final LocalDatabase _db;

  /// Stores the personal keys of [writes] (from `moveSpace`).
  Future<void> move(List<SpaceOrderWrite> writes) async {
    for (final w in writes) {
      await _write(w.spaceId, collapsed: w.collapsed, sortKey: w.sortKey);
    }
  }

  /// Stores the own [order] of the channels and forums of [space] (M4-51): the local row at
  /// once, then `putMySidebarSpace` with [collapsed] (the value the server holds) and
  /// `channel_order`. An empty [order] returns to the default order.
  Future<void> orderChannels(
    SpaceId space,
    List<ChannelId> order, {
    required bool collapsed,
  }) => _write(space, collapsed: collapsed, channelOrder: order);

  /// Stores the own [order] of the threads of [channel] (M4-51): the local row at once, then
  /// `putMySidebarChannel` with `thread_order`. An empty [order] returns to the default order.
  Future<void> orderThreads(ChannelId channel, List<ThreadId> order) =>
      OptimisticWrite.write(
        _engine,
        local: () =>
            _db.structureDao.putUserChannelStateLocally(channel, order),
        request: SidebarChannelPayload(
          channel.value,
          threadOrder: [for (final t in order) t.value],
        ).request(),
      );

  /// Archives [channel] in the person's own sidebar ([hidden] true) or restores it (false), 01
  /// 6.22: the local row at once (archived from now until the server's time arrives), then
  /// `putMySidebarChannel` with `hidden` alone, so the order of its posts stays.
  Future<void> setHidden(ChannelId channel, {required bool hidden}) =>
      OptimisticWrite.write(
        _engine,
        local: () => _db.structureDao.putUserChannelHiddenLocally(
          channel,
          hiddenAt: hidden ? DateTime.now().toUtc() : null,
        ),
        request: SidebarChannelPayload(channel.value, hidden: hidden).request(),
      );

  /// Pins [channel] to the top of its space in the person's own sidebar ([pinned] true) or
  /// unpins it (false), 01 6.24: the local row at once (pinned from now until the server's time
  /// arrives), then `putMySidebarChannel` with `pinned` alone.
  Future<void> setPinned(ChannelId channel, {required bool pinned}) =>
      OptimisticWrite.write(
        _engine,
        local: () => _db.structureDao.putUserChannelPinnedLocally(
          channel,
          pinnedAt: pinned ? DateTime.now().toUtc() : null,
        ),
        request: SidebarChannelPayload(channel.value, pinned: pinned).request(),
      );

  /// Pins the post [thread] to the top of the forum [channel] in the person's own sidebar, after
  /// the posts pinned before it, or unpins it when it is pinned (01 6.24): the local row at once,
  /// then `putMySidebarChannel` with the whole list `pinned_threads` alone.
  Future<void> togglePinnedThread(ChannelId channel, ThreadId thread) async {
    final rows = await _db.structureDao.watchUserChannelStates().first;
    final now =
        rows.where((s) => s.channelId == channel).firstOrNull?.pinnedThreads ??
        const <ThreadId>[];
    final next = now.contains(thread)
        ? [
            for (final t in now)
              if (t != thread) t,
          ]
        : [...now, thread];
    await OptimisticWrite.write(
      _engine,
      local: () =>
          _db.structureDao.putUserChannelPinnedThreadsLocally(channel, next),
      request: SidebarChannelPayload(
        channel.value,
        pinnedThreads: [for (final t in next) t.value],
      ).request(),
    );
  }

  Future<void> _write(
    SpaceId space, {
    required bool collapsed,
    String? sortKey,
    List<ChannelId>? channelOrder,
  }) => OptimisticWrite.write(
    _engine,
    local: () => _db.structureDao.putUserSpaceStateLocally(
      space,
      collapsed: collapsed,
      sortKey: sortKey,
      channelOrder: channelOrder,
    ),
    request: SidebarSpacePayload(
      space.value,
      collapsed: collapsed,
      sortKey: sortKey,
      channelOrder: channelOrder == null
          ? null
          : [for (final c in channelOrder) c.value],
    ).request(),
  );
}
