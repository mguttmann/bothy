// SPDX-License-Identifier: Apache-2.0

/// Access to the sidebar structure: spaces, sidebar states, channels with their operator
/// setting, forum tags and the caller's access as the server reported it (15 6.1).
library;

import 'package:domain/domain.dart';
import 'package:drift/drift.dart';

import '../database.dart';
import '../mappers/codec.dart';
import '../mappers/structure.dart';
import '../models.dart';
import 'upsert.dart';

/// Data access object of the structure tables; hands out domain types only.
final class StructureDao {
  /// Creates the DAO on a database; use `LocalDatabase.structureDao`.
  StructureDao(this._db);

  final LocalDatabase _db;

  /// Stores [space] if its version is greater than the stored one (04 9 item 3); returns
  /// whether it applied.
  Future<bool> upsertSpaceIfNewer(Space space) {
    final row = spaceToCompanion(space);
    return upsertIfNewerVersion(
      _db,
      _db.spaces,
      row,
      update: row,
      version: (t) => t.version,
    );
  }

  /// The space [id], or null.
  Future<Space?> spaceById(SpaceId id) async {
    final row = await (_db.select(
      _db.spaces,
    )..where((t) => t.id.equals(id.value))).getSingleOrNull();
    return row == null ? null : spaceFromRow(row);
  }

  /// All spaces in global order (`sort_key`, compared as bytes).
  Stream<List<Space>> watchSpaces() =>
      (_db.select(_db.spaces)
            ..orderBy([(t) => OrderingTerm(expression: t.sortKey)]))
          .map(spaceFromRow)
          .watch();

  /// Stores the caller's [access] to space [id] from a `SpaceView`; does nothing when the
  /// space is not stored.
  Future<void> putSpaceAccess(SpaceId id, AccessView access) async {
    final columns = accessToColumns(access);
    await (_db.update(_db.spaces)..where((t) => t.id.equals(id.value))).write(
      SpacesCompanion(
        level: Value(columns.level),
        capabilities: Value(columns.capabilities),
      ),
    );
  }

  /// The caller's access to space [id], or null when none was reported or the space is not
  /// stored.
  Future<AccessView?> spaceAccess(SpaceId id) async {
    final row = await (_db.select(
      _db.spaces,
    )..where((t) => t.id.equals(id.value))).getSingleOrNull();
    return row == null ? null : accessFromColumns(row.level, row.capabilities);
  }

  /// The stored spaces whose access no `SpaceView` reported yet (`level` is null): a space
  /// first learned through `space.created`.
  Future<List<SpaceId>> spacesWithoutAccess() async {
    final rows = await (_db.select(
      _db.spaces,
    )..where((t) => t.level.isNull())).get();
    return [for (final r in rows) SpaceId.parse(r.id)];
  }

  /// The caller's access to space [id], or null when none was reported.
  Stream<AccessView?> watchSpaceAccess(SpaceId id) =>
      (_db.select(_db.spaces)..where((t) => t.id.equals(id.value)))
          .map((row) => accessFromColumns(row.level, row.capabilities))
          .watchSingleOrNull();

  /// Stores the sidebar [state] if its version is newer; returns whether it applied.
  Future<bool> upsertUserSpaceStateIfNewer(UserSpaceState state) {
    final row = userSpaceStateToCompanion(state);
    return upsertIfNewerVersion(
      _db,
      _db.userSpaceStates,
      row,
      update: row,
      version: (t) => t.version,
    );
  }

  /// Writes the sidebar state of [spaceId] at once on this device, before the server confirms
  /// it (brief M4-19 Design note 2): [collapsed], [sortKey] when given (null keeps the stored
  /// order) and [channelOrder] when given (null keeps the stored list, an empty list clears it
  /// to the default order; M4-51). The version stays, so the server's state of the write
  /// (stored by the executor) and a later change of another device win by version (04 14); a
  /// missing row starts at version 0.
  Future<void> putUserSpaceStateLocally(
    SpaceId spaceId, {
    required bool collapsed,
    String? sortKey,
    List<ChannelId>? channelOrder,
  }) => _db.transaction(() async {
    final order = channelOrder == null
        ? const Value<String?>.absent()
        : Value(encodeChannelOrder(channelOrder));
    final updated =
        await (_db.update(
          _db.userSpaceStates,
        )..where((t) => t.spaceId.equals(spaceId.value))).write(
          UserSpaceStatesCompanion(
            collapsed: Value(collapsed),
            sortKey: sortKey == null ? const Value.absent() : Value(sortKey),
            channelOrder: order,
          ),
        );
    if (updated > 0) return;
    await _db
        .into(_db.userSpaceStates)
        .insert(
          UserSpaceStatesCompanion.insert(
            spaceId: spaceId.value,
            collapsed: collapsed,
            sortKey: Value(sortKey),
            channelOrder: order,
            version: 0,
          ),
        );
  });

  /// Puts the sidebar row of [spaceId] back to the server's [state] after a write the server
  /// refused for good (#1278). The local write kept the version, so the server's row of the
  /// same version replaces it, and a newer row (a later change of another device) stays. A null
  /// [state] (the server lists no row) deletes the local row, so the default shows.
  Future<void> restoreUserSpaceState(SpaceId spaceId, UserSpaceState? state) =>
      _db.transaction(() async {
        if (state == null) {
          await (_db.delete(
            _db.userSpaceStates,
          )..where((t) => t.spaceId.equals(spaceId.value))).go();
          return;
        }
        final row = userSpaceStateToCompanion(state);
        await upsertIfNewerVersion(
          _db,
          _db.userSpaceStates,
          row,
          update: row,
          version: (t) => t.version,
          orEqual: true,
        );
      });

  /// The sidebar states of all spaces.
  Stream<List<UserSpaceState>> watchUserSpaceStates() =>
      _db.select(_db.userSpaceStates).map(userSpaceStateFromRow).watch();

  /// Stores the channel sidebar [state] (the own thread order) if its version is newer
  /// (04 9 item 3, 04 14); returns whether it applied (M4-51).
  Future<bool> upsertUserChannelStateIfNewer(UserChannelState state) {
    final row = userChannelStateToCompanion(state);
    return upsertIfNewerVersion(
      _db,
      _db.userChannelStates,
      row,
      update: row,
      version: (t) => t.version,
    );
  }

  /// Writes the own [threadOrder] of [channelId] at once on this device, before the server
  /// confirms it, as [putUserSpaceStateLocally] does (M4-51, D-M4-51-3): the version and the
  /// device of the last write stay, so the server's state of the write and a later change of
  /// another device win by version (04 14); a missing row starts at version 0.
  Future<void> putUserChannelStateLocally(
    ChannelId channelId,
    List<ThreadId> threadOrder,
  ) => _db.transaction(() async {
    final order = encodeTexts(threadOrder);
    final updated =
        await (_db.update(_db.userChannelStates)
              ..where((t) => t.channelId.equals(channelId.value)))
            .write(UserChannelStatesCompanion(threadOrder: Value(order)));
    if (updated > 0) return;
    await _db
        .into(_db.userChannelStates)
        .insert(
          UserChannelStatesCompanion.insert(
            channelId: channelId.value,
            threadOrder: Value(order),
            version: 0,
          ),
        );
  });

  /// Writes whether the person archived [channelId] in the own sidebar at once on this device,
  /// before the server confirms it (PROJ-ARCHIVE, 01 6.22): [hiddenAt] null restores it. As
  /// [putUserChannelStateLocally], the version, the device and the thread order stay; a missing
  /// row starts at version 0 with the default order.
  Future<void> putUserChannelHiddenLocally(
    ChannelId channelId, {
    required DateTime? hiddenAt,
  }) => _db.transaction(() async {
    final at = Value(hiddenAt?.toUtc());
    final updated =
        await (_db.update(_db.userChannelStates)
              ..where((t) => t.channelId.equals(channelId.value)))
            .write(UserChannelStatesCompanion(hiddenAt: at));
    if (updated > 0) return;
    await _db
        .into(_db.userChannelStates)
        .insert(
          UserChannelStatesCompanion.insert(
            channelId: channelId.value,
            version: 0,
            hiddenAt: at,
          ),
        );
  });

  /// Writes whether the person pinned [channelId] to the top of its space at once on this
  /// device, before the server confirms it (FEAT-PIN-CHANNELS, 01 6.24): [pinnedAt] null unpins
  /// it. As [putUserChannelHiddenLocally], everything else of the row stays; a missing row starts
  /// at version 0 with the default order.
  Future<void> putUserChannelPinnedLocally(
    ChannelId channelId, {
    required DateTime? pinnedAt,
  }) => _putUserChannelLocally(
    channelId,
    UserChannelStatesCompanion(pinnedAt: Value(pinnedAt?.toUtc())),
  );

  /// Writes the posts of [channelId] the person pinned to the top of the forum, in pin order,
  /// at once on this device, before the server confirms it (FEAT-PIN-CHANNELS, 01 6.24); an
  /// empty [threads] unpins every post. Everything else of the row stays, as in
  /// [putUserChannelPinnedLocally].
  Future<void> putUserChannelPinnedThreadsLocally(
    ChannelId channelId,
    List<ThreadId> threads,
  ) => _putUserChannelLocally(
    channelId,
    UserChannelStatesCompanion(pinnedThreads: Value(encodeTexts(threads))),
  );

  /// Writes the members of [change] into the row of [channelId], or inserts a row at version 0
  /// with them.
  Future<void> _putUserChannelLocally(
    ChannelId channelId,
    UserChannelStatesCompanion change,
  ) => _db.transaction(() async {
    final updated = await (_db.update(
      _db.userChannelStates,
    )..where((t) => t.channelId.equals(channelId.value))).write(change);
    if (updated > 0) return;
    await _db
        .into(_db.userChannelStates)
        .insert(
          change.copyWith(
            channelId: Value(channelId.value),
            version: const Value(0),
          ),
        );
  });

  /// Puts the channel sidebar row of [channelId] back to the server's [state] after a write
  /// the server refused for good, as [restoreUserSpaceState] does (#1278).
  Future<void> restoreUserChannelState(
    ChannelId channelId,
    UserChannelState? state,
  ) => _db.transaction(() async {
    if (state == null) {
      await (_db.delete(
        _db.userChannelStates,
      )..where((t) => t.channelId.equals(channelId.value))).go();
      return;
    }
    final row = userChannelStateToCompanion(state);
    await upsertIfNewerVersion(
      _db,
      _db.userChannelStates,
      row,
      update: row,
      version: (t) => t.version,
      orEqual: true,
    );
  });

  /// The sidebar states of all channels that have one (M4-51).
  Stream<List<UserChannelState>> watchUserChannelStates() =>
      _db.select(_db.userChannelStates).map(userChannelStateFromRow).watch();

  /// Stores [channel] and its operator setting if its version is newer, in one transaction;
  /// returns whether it applied.
  Future<bool> upsertChannelIfNewer(Channel channel) =>
      _db.transaction(() async {
        final row = channelToCompanion(channel);
        final applied = await upsertIfNewerVersion(
          _db,
          _db.channels,
          row,
          update: row,
          version: (t) => t.version,
        );
        if (applied) {
          await _db
              .into(_db.channelOperators)
              .insertOnConflictUpdate(channelOperatorToCompanion(channel));
        }
        return applied;
      });

  /// Stores `allow_autonomous_runs` [allowed] of channel [id] as the server reported it at
  /// [version] (`getChannel` or the answer of `setChannelAutonomousRuns`), also when the row
  /// already holds [version] from a channel event, which carries no such member (AR-08). A row
  /// of a newer version keeps a value it already has; a channel that is not stored stays so.
  Future<void> putChannelAutonomousRuns(
    ChannelId id,
    ResourceVersion version, {
    required bool allowed,
  }) =>
      (_db.update(_db.channels)..where(
            (t) =>
                t.id.equals(id.value) &
                (t.version.isSmallerOrEqualValue(version.value) |
                    t.allowAutonomousRuns.isNull()),
          ))
          .write(ChannelsCompanion(allowAutonomousRuns: Value(allowed)));

  /// The channel [id], or null.
  Future<Channel?> channelById(ChannelId id) async {
    final rows = await _channelQuery((t) => t.id.equals(id.value)).get();
    return rows.isEmpty ? null : rows.first;
  }

  /// The channel [id] on every change, null while it is not stored.
  Stream<Channel?> watchChannel(ChannelId id) =>
      _channelQuery((t) => t.id.equals(id.value)).watchSingleOrNull();

  /// The channels of space [spaceId] in their order; with null the direct messages.
  Stream<List<Channel>> watchChannels(SpaceId? spaceId) => _channelQuery(
    (t) =>
        spaceId == null ? t.spaceId.isNull() : t.spaceId.equals(spaceId.value),
  ).watch();

  /// Every stored channel, direct messages included, in their order, on every change: one
  /// stream for the quick switcher instead of one per space (finding #1298).
  Stream<List<Channel>> watchAllChannels() =>
      _channelQuery((_) => const Constant(true)).watch();

  Selectable<Channel> _channelQuery(
    Expression<bool> Function($ChannelsTable) filter,
  ) {
    final query =
        _db.select(_db.channels).join([
            leftOuterJoin(
              _db.channelOperators,
              _db.channelOperators.channelId.equalsExp(_db.channels.id),
            ),
          ])
          ..where(filter(_db.channels))
          ..orderBy([OrderingTerm(expression: _db.channels.sortKey)]);
    return query.map(
      (r) => channelFromRow(
        r.readTable(_db.channels),
        r.readTableOrNull(_db.channelOperators),
      ),
    );
  }

  /// Stores the caller's [access] to channel [id] from a `ChannelView`; does nothing when the
  /// channel is not stored.
  Future<void> putChannelAccess(ChannelId id, AccessView access) async {
    final columns = accessToColumns(access);
    await (_db.update(_db.channels)..where((t) => t.id.equals(id.value))).write(
      ChannelsCompanion(
        level: Value(columns.level),
        capabilities: Value(columns.capabilities),
      ),
    );
  }

  /// The caller's access to channel [id], or null when none was reported or the channel is not
  /// stored.
  Future<AccessView?> channelAccess(ChannelId id) async {
    final row = await (_db.select(
      _db.channels,
    )..where((t) => t.id.equals(id.value))).getSingleOrNull();
    return row == null ? null : accessFromColumns(row.level, row.capabilities);
  }

  /// The stored channels whose access no `ChannelView` reported yet (`level` is null): a
  /// channel first learned through `channel.created`.
  Future<List<ChannelId>> channelsWithoutAccess() async {
    final rows = await (_db.select(
      _db.channels,
    )..where((t) => t.level.isNull())).get();
    return [for (final r in rows) ChannelId.parse(r.id)];
  }

  /// The caller's access to channel [id], or null when none was reported.
  Stream<AccessView?> watchChannelAccess(ChannelId id) =>
      (_db.select(_db.channels)..where((t) => t.id.equals(id.value)))
          .map((row) => accessFromColumns(row.level, row.capabilities))
          .watchSingleOrNull();

  /// Replaces the forum tags of [channelId] with [tags] in one transaction (a tag change
  /// raises the channel version and the client reloads all tags, 03 `forum_tags`).
  Future<void> putForumTags(ChannelId channelId, List<ForumTag> tags) =>
      _db.transaction(() async {
        await (_db.delete(
          _db.forumTags,
        )..where((t) => t.channelId.equals(channelId.value))).go();
        await _db.batch(
          (b) => b.insertAll(_db.forumTags, tags.map(forumTagToCompanion)),
        );
      });

  /// The forum tags of [channelId] in their order.
  Stream<List<ForumTag>> watchForumTags(ChannelId channelId) =>
      (_db.select(_db.forumTags)
            ..where((t) => t.channelId.equals(channelId.value))
            ..orderBy([(t) => OrderingTerm(expression: t.sortKey)]))
          .map(forumTagFromRow)
          .watch();
}
