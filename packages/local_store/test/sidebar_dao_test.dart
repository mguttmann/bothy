// SPDX-License-Identifier: Apache-2.0

// The DAO methods M4-19 added for the sidebar and the post list (brief M4-19 Design notes 1, 2
// and 4): the local write of a sidebar state, every read state and notification preference,
// the active runs, and the Done collapse state per forum on this device (`forum_view_states`);
// and those of M4-40 (01 6.8 item 7, D-SB-6): the collapsed thread groups per channel
// (`channel_view_states`) and the pinned forum overview (`shell_view_state`); and that of M4-42
// (01 D1, D2): the hidden channel column next to an open thread (`shell_view_state`); and those
// of M4-45 (01 D1, D2): the hidden session column per layout (`shell_view_state`); and that of
// M4-46 (01 6.8 item 3): the forum groups expanded to every open post (`channel_view_states`);
// and those of FIX-device-mirroring-2 (01 6.7, R-PR-24): the collapsed spaces of this device
// (`space_view_states`).

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:test/test.dart';

import 'support/fixtures.dart';

RunSummary run(int n, RunState state, {int threadN = 1, int channelN = 1}) =>
    RunSummary(
      id: RunId.parse(uuid(0x700 + n)),
      threadId: threadId(threadN),
      channelId: ChannelId.parse(uuid(0x200 + channelN)),
      agentId: robin,
      triggeredBy: alex,
      state: state,
      version: const ResourceVersion(1),
      billingModeExpected: BillingMode.organization,
      cost: const Money(amountMicros: 0, currency: 'USD', isEstimate: true),
      stepCount: 0,
      queuedAt: at(n),
    );

void main() {
  late LocalDatabase db;
  setUp(() => db = openInMemoryForTests());
  tearDown(() => db.close());

  final spaceA = SpaceId.parse(uuid(0x101));

  test(
    'a local sidebar write keeps the version and creates a missing row',
    () async {
      final dao = db.structureDao;
      await dao.putUserSpaceStateLocally(spaceA, collapsed: true);
      var states = await dao.watchUserSpaceStates().first;
      expect(states.single.collapsed, isTrue);
      expect(states.single.sortKey, isNull);
      expect(states.single.version, const ResourceVersion(0));

      await dao.upsertUserSpaceStateIfNewer(
        UserSpaceState(
          spaceId: spaceA,
          collapsed: true,
          sortKey: 'a1',
          version: const ResourceVersion(4),
        ),
      );
      await dao.putUserSpaceStateLocally(spaceA, collapsed: false);
      states = await dao.watchUserSpaceStates().first;
      expect(states.single.collapsed, isFalse);
      expect(states.single.sortKey, 'a1', reason: 'collapse keeps the order');
      expect(states.single.version, const ResourceVersion(4));

      await dao.putUserSpaceStateLocally(
        spaceA,
        collapsed: false,
        sortKey: 'a0V',
      );
      states = await dao.watchUserSpaceStates().first;
      expect(states.single.sortKey, 'a0V');
      expect(states.single.version, const ResourceVersion(4));
    },
  );

  test('a local sidebar write sets, keeps and clears the channel order of a '
      'space (M4-51)', () async {
    final dao = db.structureDao;
    final c1 = ChannelId.parse(uuid(0x201));
    final c2 = ChannelId.parse(uuid(0x202));
    await dao.putUserSpaceStateLocally(
      spaceA,
      collapsed: false,
      channelOrder: [c2, c1],
    );
    var state = (await dao.watchUserSpaceStates().first).single;
    expect(state.channelOrder, [c2, c1]);
    expect(state.version, const ResourceVersion(0));

    await dao.putUserSpaceStateLocally(spaceA, collapsed: true);
    state = (await dao.watchUserSpaceStates().first).single;
    expect(state.collapsed, isTrue);
    expect(state.channelOrder, [c2, c1], reason: 'null keeps the order');

    await dao.putUserSpaceStateLocally(
      spaceA,
      collapsed: true,
      channelOrder: const [],
    );
    state = (await dao.watchUserSpaceStates().first).single;
    expect(state.channelOrder, isNull, reason: 'empty clears to the default');

    // A new row with an empty list stores the default order too.
    final spaceB = SpaceId.parse(uuid(0x102));
    await dao.putUserSpaceStateLocally(
      spaceB,
      collapsed: false,
      channelOrder: const [],
    );
    final b = (await dao.watchUserSpaceStates().first).firstWhere(
      (s) => s.spaceId == spaceB,
    );
    expect(b.channelOrder, isNull);
  });

  test('a space state from the server carries its channel order by the '
      'version rule (M4-51)', () async {
    final dao = db.structureDao;
    final c1 = ChannelId.parse(uuid(0x201));
    final device = DeviceId.parse(uuid(0x501));
    final state = UserSpaceState(
      spaceId: spaceA,
      collapsed: false,
      channelOrder: [c1],
      version: const ResourceVersion(3),
      updatedByDeviceId: device,
    );
    expect(await dao.upsertUserSpaceStateIfNewer(state), isTrue);
    expect((await dao.watchUserSpaceStates().first).single, state);

    // An older state does not apply; a newer one without an order clears it.
    expect(
      await dao.upsertUserSpaceStateIfNewer(
        UserSpaceState(
          spaceId: spaceA,
          collapsed: true,
          version: const ResourceVersion(2),
        ),
      ),
      isFalse,
    );
    final cleared = UserSpaceState(
      spaceId: spaceA,
      collapsed: false,
      version: const ResourceVersion(4),
    );
    expect(await dao.upsertUserSpaceStateIfNewer(cleared), isTrue);
    expect((await dao.watchUserSpaceStates().first).single, cleared);
  });

  test('the thread order of a channel: a local write at once, then the '
      'server state by the version rule (M4-51)', () async {
    final dao = db.structureDao;
    final forum = ChannelId.parse(uuid(0x201));
    final other = ChannelId.parse(uuid(0x202));
    final device = DeviceId.parse(uuid(0x501));
    expect(await dao.watchUserChannelStates().first, isEmpty);

    await dao.putUserChannelStateLocally(forum, [threadId(2), threadId(1)]);
    expect(await dao.watchUserChannelStates().first, [
      UserChannelState(
        channelId: forum,
        threadOrder: [threadId(2), threadId(1)],
        version: const ResourceVersion(0),
      ),
    ]);

    final server = UserChannelState(
      channelId: forum,
      threadOrder: [threadId(2), threadId(1)],
      version: const ResourceVersion(5),
      updatedByDeviceId: device,
    );
    expect(await dao.upsertUserChannelStateIfNewer(server), isTrue);
    expect(
      await dao.upsertUserChannelStateIfNewer(
        server.copyWith(threadOrder: [], version: const ResourceVersion(5)),
      ),
      isFalse,
      reason: 'an equal version does not apply',
    );
    expect(await dao.watchUserChannelStates().first, [server]);

    // A local write keeps the version and the device, so the server state of that write
    // and a later write of another device win by version (04 14).
    await dao.putUserChannelStateLocally(forum, [threadId(1)]);
    expect(await dao.watchUserChannelStates().first, [
      server.copyWith(threadOrder: [threadId(1)]),
    ]);

    await dao.upsertUserChannelStateIfNewer(
      UserChannelState(
        channelId: other,
        threadOrder: const [],
        version: const ResourceVersion(1),
      ),
    );
    final all = await dao.watchUserChannelStates().first;
    expect({for (final s in all) s.channelId}, {forum, other});
    expect(all.firstWhere((s) => s.channelId == other).threadOrder, isEmpty);
  });

  test(
    'the personal archive of a channel: a local write keeps the order, the '
    'version and the device; the server state carries it (PROJ-ARCHIVE)',
    () async {
      final dao = db.structureDao;
      final forum = ChannelId.parse(uuid(0x601));
      final fresh = ChannelId.parse(uuid(0x602));
      final device = DeviceId.parse(uuid(0x603));
      final at = DateTime.utc(2026, 11, 8, 9, 30);
      final server = UserChannelState(
        channelId: forum,
        threadOrder: [threadId(2), threadId(1)],
        version: const ResourceVersion(4),
        updatedByDeviceId: device,
      );
      await dao.upsertUserChannelStateIfNewer(server);

      await dao.putUserChannelHiddenLocally(forum, hiddenAt: at);
      final hidden = (await dao.watchUserChannelStates().first).single;
      expect(hidden.hiddenAt, at);
      expect(hidden.threadOrder, server.threadOrder);
      expect(hidden.version, server.version);
      expect(hidden.updatedByDeviceId, device);

      await dao.putUserChannelHiddenLocally(forum, hiddenAt: null);
      expect((await dao.watchUserChannelStates().first).single, server);

      // A channel without a row starts at version 0 with the default order.
      await dao.putUserChannelHiddenLocally(fresh, hiddenAt: at);
      final row = (await dao.watchUserChannelStates().first).firstWhere(
        (s) => s.channelId == fresh,
      );
      expect(row.version, const ResourceVersion(0));
      expect(row.threadOrder, isEmpty);
      expect(row.hidden, isTrue);

      // The server's state of another device wins by version and brings its archive.
      final other = UserChannelState(
        channelId: forum,
        threadOrder: server.threadOrder,
        version: const ResourceVersion(5),
        hiddenAt: at,
      );
      expect(await dao.upsertUserChannelStateIfNewer(other), isTrue);
      expect(
        (await dao.watchUserChannelStates().first).firstWhere(
          (s) => s.channelId == forum,
        ),
        other,
      );
    },
  );

  test('the personal pins of a channel and its posts: local writes keep the '
      'order, the archive, the version and the device; the server state '
      'carries them (FEAT-PIN-CHANNELS)', () async {
    final dao = db.structureDao;
    final forum = ChannelId.parse(uuid(0x611));
    final fresh = ChannelId.parse(uuid(0x612));
    final device = DeviceId.parse(uuid(0x613));
    final at = DateTime.utc(2026, 11, 22, 9, 30);
    final server = UserChannelState(
      channelId: forum,
      threadOrder: [threadId(2), threadId(1)],
      version: const ResourceVersion(4),
      updatedByDeviceId: device,
      hiddenAt: at,
    );
    await dao.upsertUserChannelStateIfNewer(server);

    await dao.putUserChannelPinnedLocally(forum, pinnedAt: at);
    await dao.putUserChannelPinnedThreadsLocally(forum, [
      threadId(3),
      threadId(1),
    ]);
    final pinned = (await dao.watchUserChannelStates().first).single;
    expect(pinned.pinnedAt, at);
    expect(pinned.pinnedThreads, [threadId(3), threadId(1)]);
    expect(pinned.threadOrder, server.threadOrder);
    expect(pinned.hiddenAt, at);
    expect(pinned.version, server.version);
    expect(pinned.updatedByDeviceId, device);

    await dao.putUserChannelPinnedLocally(forum, pinnedAt: null);
    await dao.putUserChannelPinnedThreadsLocally(forum, const []);
    expect((await dao.watchUserChannelStates().first).single, server);

    // A channel without a row starts at version 0 with the default order.
    await dao.putUserChannelPinnedLocally(fresh, pinnedAt: at);
    await dao.putUserChannelPinnedThreadsLocally(fresh, [threadId(4)]);
    final row = (await dao.watchUserChannelStates().first).firstWhere(
      (s) => s.channelId == fresh,
    );
    expect(row.version, const ResourceVersion(0));
    expect(row.threadOrder, isEmpty);
    expect(row.pinned, isTrue);
    expect(row.pinnedThreads, [threadId(4)]);

    // The server's state of another device wins by version and brings its pins.
    final other = UserChannelState(
      channelId: forum,
      threadOrder: server.threadOrder,
      version: const ResourceVersion(5),
      pinnedAt: at,
      pinnedThreads: [threadId(2)],
    );
    expect(await dao.upsertUserChannelStateIfNewer(other), isTrue);
    expect(
      (await dao.watchUserChannelStates().first).firstWhere(
        (s) => s.channelId == forum,
      ),
      other,
    );
  });

  test('a resync discards the personal sidebar orders: they are mirror '
      'tables (M4-51)', () {
    expect([
      for (final t in db.mirrorTables) t.actualTableName,
    ], containsAll(['user_space_states', 'user_channel_states']));
  });

  test(
    'a refused sidebar write is put back to the server row of the same '
    'version, a newer row stays, and no server row deletes it (#1278)',
    () async {
      final dao = db.structureDao;
      final c1 = ChannelId.parse(uuid(0x201));
      final c2 = ChannelId.parse(uuid(0x202));
      final server = UserSpaceState(
        spaceId: spaceA,
        collapsed: false,
        sortKey: 'a1',
        version: const ResourceVersion(4),
      );
      await dao.upsertUserSpaceStateIfNewer(server);
      await dao.putUserSpaceStateLocally(
        spaceA,
        collapsed: false,
        sortKey: 'a0V',
        channelOrder: [c2, c1],
      );
      await dao.restoreUserSpaceState(spaceA, server);
      var state = (await dao.watchUserSpaceStates().first).single;
      expect(
        (state.sortKey, state.channelOrder, state.version.value),
        ('a1', null, 4),
      );

      final newer = UserSpaceState(
        spaceId: spaceA,
        collapsed: false,
        sortKey: 'b0',
        version: const ResourceVersion(5),
      );
      await dao.upsertUserSpaceStateIfNewer(newer);
      await dao.restoreUserSpaceState(spaceA, server);
      state = (await dao.watchUserSpaceStates().first).single;
      expect(
        state.sortKey,
        'b0',
        reason: 'a newer row of another device stays',
      );

      await dao.restoreUserSpaceState(spaceA, null);
      expect(await dao.watchUserSpaceStates().first, isEmpty);

      await dao.putUserChannelHiddenLocally(c1, hiddenAt: DateTime.utc(2026));
      await dao.restoreUserChannelState(c1, null);
      expect(await dao.watchUserChannelStates().first, isEmpty);
      await dao.upsertUserChannelStateIfNewer(
        UserChannelState(
          channelId: c1,
          threadOrder: const [],
          version: const ResourceVersion(2),
        ),
      );
      await dao.putUserChannelPinnedLocally(c1, pinnedAt: DateTime.utc(2026));
      await dao.restoreUserChannelState(
        c1,
        UserChannelState(
          channelId: c1,
          threadOrder: const [],
          version: const ResourceVersion(2),
        ),
      );
      final channel = (await dao.watchUserChannelStates().first).single;
      expect((channel.pinnedAt, channel.version.value), (null, 2));
    },
  );

  test('a local level and quiet hours write keeps the version, and the '
      'server row of the same version puts the level back (#1278)', () async {
    final dao = db.personalDao;
    final target = uuid(0x201);
    await dao.putNotificationPreferenceLocally(
      NotificationTargetKind.channel,
      target,
      NotificationLevel.mute,
    );
    var pref = (await dao.notificationPreferences()).single;
    expect((pref.level, pref.version.value), (NotificationLevel.mute, 0));

    final server = NotificationPreference(
      targetKind: NotificationTargetKind.channel,
      targetId: target,
      level: NotificationLevel.all,
      version: const ResourceVersion(3),
    );
    await dao.restoreNotificationPreference(
      NotificationTargetKind.channel,
      target,
      server,
    );
    await dao.putNotificationPreferenceLocally(
      NotificationTargetKind.channel,
      target,
      NotificationLevel.mentions,
      mutedUntil: DateTime.utc(2026, 12),
    );
    pref = (await dao.notificationPreferences()).single;
    expect(
      (pref.level, pref.mutedUntil, pref.version.value),
      (NotificationLevel.mentions, DateTime.utc(2026, 12), 3),
    );
    await dao.restoreNotificationPreference(
      NotificationTargetKind.channel,
      target,
      server,
    );
    pref = (await dao.notificationPreferences()).single;
    expect(
      (pref.level, pref.mutedUntil, pref.version.value),
      (NotificationLevel.all, null, 3),
    );
    await dao.restoreNotificationPreference(
      NotificationTargetKind.channel,
      target,
      null,
    );
    expect(await dao.notificationPreferences(), isEmpty);

    final rule = QuietHours(
      id: QuietHoursId.parse(uuid(0x901)),
      weekdays: 0x1f,
      startLocal: '19:00',
      endLocal: '07:00',
      enabled: true,
      version: const ResourceVersion(3),
    );
    await dao.putQuietHoursLocally(rule);
    await dao.putQuietHoursLocally(
      QuietHours(
        id: rule.id,
        weekdays: 0x60,
        startLocal: '20:00',
        endLocal: '06:00',
        timeZone: 'Europe/Berlin',
        enabled: false,
        version: const ResourceVersion(9),
      ),
    );
    final stored = (await dao.quietHours()).single;
    expect(
      (
        stored.weekdays,
        stored.startLocal,
        stored.timeZone,
        stored.enabled,
        stored.version.value,
      ),
      (0x60, '20:00', 'Europe/Berlin', false, 3),
    );
  });

  test('every read state and every notification preference', () async {
    final dao = db.personalDao;
    for (final (n, channelN) in [(1, 1), (2, 2)]) {
      await dao.applyReadState(
        ReadState(
          threadId: threadId(n),
          channelId: ChannelId.parse(uuid(0x200 + channelN)),
          lastReadSeq: const ThreadSeq(1),
          mentionCount: n,
          version: const ResourceVersion(1),
        ),
      );
    }
    expect(await dao.watchAllReadStates().first, hasLength(2));
    await dao.upsertNotificationPreferenceIfNewer(
      NotificationPreference(
        targetKind: NotificationTargetKind.channel,
        targetId: uuid(0x201),
        level: NotificationLevel.mute,
        version: const ResourceVersion(1),
      ),
    );
    final prefs = await dao.watchNotificationPreferences().first;
    expect(prefs.single.level, NotificationLevel.mute);
  });

  test('the active runs are those not ended', () async {
    final dao = db.runsDao;
    await dao.upsertIfNewer(run(1, RunState.running));
    await dao.upsertIfNewer(run(2, RunState.waitingInput, threadN: 2));
    await dao.upsertIfNewer(run(3, RunState.completed, threadN: 3));
    await dao.upsertIfNewer(run(4, RunState.queued, threadN: 4, channelN: 2));
    final active = await dao.watchActive().first;
    expect(
      [for (final r in active) r.id],
      [
        for (final n in [1, 2, 4]) RunId.parse(uuid(0x700 + n)),
      ],
    );
  });

  test(
    'the Done section starts collapsed and keeps its state per forum',
    () async {
      final dao = db.forumViewDao;
      final forum = ChannelId.parse(uuid(0x201));
      final other = ChannelId.parse(uuid(0x202));
      expect(await dao.watchDoneCollapsed(forum).first, isTrue);
      await dao.setDoneCollapsed(forum, collapsed: false);
      expect(await dao.watchDoneCollapsed(forum).first, isFalse);
      expect(await dao.watchDoneCollapsed(other).first, isTrue);
      await dao.setDoneCollapsed(forum, collapsed: true);
      expect(await dao.watchDoneCollapsed(forum).first, isTrue);
    },
  );

  test('a resync keeps the Done state: it is no mirror table', () {
    expect([
      for (final t in db.mirrorTables) t.actualTableName,
    ], isNot(contains('forum_view_states')));
  });

  test(
    'thread groups start expanded and keep their state per channel',
    () async {
      final dao = db.forumViewDao;
      final forum = ChannelId.parse(uuid(0x201));
      final text = ChannelId.parse(uuid(0x202));
      final seen = <Set<ChannelId>>[];
      final watching = dao.watchCollapsedGroups().listen(seen.add);
      addTearDown(watching.cancel);

      Future<void> until(Set<ChannelId> expected) async {
        while (seen.isEmpty || !_sameSet(seen.last, expected)) {
          await Future<void>.delayed(Duration.zero);
        }
      }

      await until({});
      await dao.setGroupCollapsed(forum, collapsed: true);
      await until({forum});
      await dao.setGroupCollapsed(text, collapsed: true);
      await until({forum, text});
      await dao.setGroupCollapsed(forum, collapsed: false);
      await until({text});
      expect(await dao.watchCollapsedGroups().first, {text});
    },
  );

  test('forum groups show the limit until Show more is stored per channel, and '
      'the collapse state and Show more keep each other', () async {
    final dao = db.forumViewDao;
    final forum = ChannelId.parse(uuid(0x201));
    final other = ChannelId.parse(uuid(0x202));
    expect(await dao.watchPostListsShownInFull().first, <ChannelId>{});

    await dao.setPostListShownInFull(forum, inFull: true);
    expect(await dao.watchPostListsShownInFull().first, {forum});
    expect(
      await dao.watchCollapsedGroups().first,
      <ChannelId>{},
      reason: 'a new row keeps the group expanded',
    );

    await dao.setGroupCollapsed(forum, collapsed: true);
    expect(await dao.watchCollapsedGroups().first, {forum});
    expect(await dao.watchPostListsShownInFull().first, {
      forum,
    }, reason: 'collapsing the group keeps Show more');

    await dao.setPostListShownInFull(other, inFull: true);
    await dao.setPostListShownInFull(forum, inFull: false);
    expect(await dao.watchPostListsShownInFull().first, {other});
    expect(await dao.watchCollapsedGroups().first, {
      forum,
    }, reason: 'Show less keeps the collapse state');
  });

  test(
    'the overview is not pinned until it is set, read once or watched',
    () async {
      final dao = db.forumViewDao;
      expect(await dao.overviewPinned(), isFalse);
      expect(await dao.watchOverviewPinned().first, isFalse);
      final seen = <bool>[];
      final watching = dao.watchOverviewPinned().listen(seen.add);
      addTearDown(watching.cancel);
      while (seen.isEmpty) {
        await Future<void>.delayed(Duration.zero);
      }

      await dao.setOverviewPinned(pinned: true);
      expect(await dao.overviewPinned(), isTrue);
      while (seen.isEmpty || !seen.last) {
        await Future<void>.delayed(Duration.zero);
      }
      await dao.setOverviewPinned(pinned: false);
      expect(await dao.overviewPinned(), isFalse);
      while (seen.last) {
        await Future<void>.delayed(Duration.zero);
      }
      // drift may emit an unchanged value again; the changes come in order.
      final changes = [
        for (final (i, v) in seen.indexed)
          if (i == 0 || seen[i - 1] != v) v,
      ];
      expect(changes, [false, true, false]);
      // One row, like sync_state.
      final rows = await db
          .customSelect('SELECT count(*) AS n FROM shell_view_state')
          .getSingle();
      expect(rows.read<int>('n'), 1);
    },
  );

  test('the channel column is shown until it is hidden; hiding keeps the pin and back', () async {
    final dao = db.forumViewDao;
    expect(await dao.channelColumnHidden(), isFalse);
    expect(await dao.watchChannelColumnHidden().first, isFalse);

    await dao.setOverviewPinned(pinned: true);
    await dao.setChannelColumnHidden(hidden: true);
    expect(await dao.channelColumnHidden(), isTrue);
    expect(await dao.watchChannelColumnHidden().first, isTrue);
    expect(await dao.overviewPinned(), isTrue, reason: 'the pin stays');

    await dao.setOverviewPinned(pinned: false);
    expect(await dao.channelColumnHidden(), isTrue, reason: 'stays hidden');
    await dao.setChannelColumnHidden(hidden: false);
    expect(await dao.watchChannelColumnHidden().first, isFalse);
    expect(await dao.overviewPinned(), isFalse);
    final rows = await db
        .customSelect('SELECT count(*) AS n FROM shell_view_state')
        .getSingle();
    expect(rows.read<int>('n'), 1);
  });

  test(
    'the session column shows beside a forum post and is collapsed beside a '
    'thread of a text channel until stored otherwise; both are kept apart',
    () async {
      final dao = db.forumViewDao;
      // 01 D1, D2: shown in the forum layout, collapsed beside a text channel's thread.
      expect(await dao.sessionColumnHidden(textThread: false), isFalse);
      expect(await dao.sessionColumnHidden(textThread: true), isTrue);
      expect(
        await dao.watchSessionColumnHidden(textThread: false).first,
        isFalse,
      );
      expect(
        await dao.watchSessionColumnHidden(textThread: true).first,
        isTrue,
      );

      await dao.setOverviewPinned(pinned: true);
      await dao.setChannelColumnHidden(hidden: true);
      await dao.setSessionColumnHidden(textThread: false, hidden: true);
      expect(await dao.sessionColumnHidden(textThread: false), isTrue);
      expect(
        await dao.watchSessionColumnHidden(textThread: false).first,
        isTrue,
      );
      expect(
        await dao.sessionColumnHidden(textThread: true),
        isTrue,
        reason: 'the other layout keeps its own value',
      );
      expect(await dao.overviewPinned(), isTrue, reason: 'the pin stays');
      expect(
        await dao.channelColumnHidden(),
        isTrue,
        reason: 'the channel stays',
      );

      await dao.setSessionColumnHidden(textThread: true, hidden: false);
      expect(
        await dao.watchSessionColumnHidden(textThread: true).first,
        isFalse,
      );
      expect(await dao.sessionColumnHidden(textThread: false), isTrue);
      await dao.setSessionColumnHidden(textThread: false, hidden: false);
      expect(await dao.sessionColumnHidden(textThread: false), isFalse);
      expect(await dao.sessionColumnHidden(textThread: true), isFalse);
      final rows = await db
          .customSelect('SELECT count(*) AS n FROM shell_view_state')
          .getSingle();
      expect(rows.read<int>('n'), 1);
    },
  );

  test('code blocks wrap until the device stores otherwise, and the choice '
      'keeps the other view state (M4-49)', () async {
    final dao = db.forumViewDao;
    // 01 6.14 item 1: long lines wrap by default.
    expect(await dao.codeBlocksUnwrapped(), isFalse);
    expect(await dao.watchCodeBlocksUnwrapped().first, isFalse);

    await dao.setOverviewPinned(pinned: true);
    await dao.setSessionColumnHidden(textThread: false, hidden: true);
    await dao.setCodeBlocksUnwrapped(unwrapped: true);
    expect(await dao.codeBlocksUnwrapped(), isTrue);
    expect(await dao.watchCodeBlocksUnwrapped().first, isTrue);
    expect(await dao.overviewPinned(), isTrue, reason: 'the pin stays');
    expect(
      await dao.sessionColumnHidden(textThread: false),
      isTrue,
      reason: 'the session column stays',
    );

    // Another write of the row keeps the choice.
    await dao.setChannelColumnHidden(hidden: true);
    expect(await dao.codeBlocksUnwrapped(), isTrue);
    await dao.setCodeBlocksUnwrapped(unwrapped: false);
    expect(await dao.watchCodeBlocksUnwrapped().first, isFalse);
    final rows = await db
        .customSelect('SELECT count(*) AS n FROM shell_view_state')
        .getSingle();
    expect(rows.read<int>('n'), 1);
  });

  test('the collapse of a space is kept on this device and is independent of '
      'the synchronized sidebar state', () async {
    final spaceB = SpaceId.parse(uuid(0x102));
    final dao = db.forumViewDao;
    expect(await dao.watchCollapsedSpaces().first, isEmpty);
    await dao.setSpaceCollapsed(spaceA, collapsed: true);
    await dao.setSpaceCollapsed(spaceB, collapsed: true);
    expect(await dao.watchCollapsedSpaces().first, {spaceA, spaceB});
    await dao.setSpaceCollapsed(spaceB, collapsed: false);
    expect(await dao.watchCollapsedSpaces().first, {spaceA});

    // A `sidebar.updated` of another device writes `user_space_states` only.
    await db.structureDao.upsertUserSpaceStateIfNewer(
      UserSpaceState(
        spaceId: spaceA,
        collapsed: false,
        version: const ResourceVersion(5),
      ),
    );
    expect(await dao.watchCollapsedSpaces().first, {spaceA});
    expect([
      for (final t in db.mirrorTables) t.actualTableName,
    ], isNot(contains('space_view_states')));
  });

  test(
    'the section "Archived" of a space is collapsed by default and kept on '
    'this device apart from the collapse of the space (PROJ-ARCHIVE)',
    () async {
      final spaceB = SpaceId.parse(uuid(0x103));
      final dao = db.forumViewDao;
      expect(await dao.watchArchivedExpandedSpaces().first, isEmpty);
      await dao.setSpaceCollapsed(spaceA, collapsed: true);
      await dao.setArchivedExpanded(spaceA, expanded: true);
      await dao.setArchivedExpanded(spaceB, expanded: true);
      expect(await dao.watchArchivedExpandedSpaces().first, {spaceA, spaceB});
      // Neither write changes the collapse of the space, and a new row is an expanded space.
      expect(await dao.watchCollapsedSpaces().first, {spaceA});
      await dao.setSpaceCollapsed(spaceA, collapsed: false);
      expect(await dao.watchArchivedExpandedSpaces().first, {spaceA, spaceB});
      await dao.setArchivedExpanded(spaceA, expanded: false);
      expect(await dao.watchArchivedExpandedSpaces().first, {spaceB});
    },
  );

  test('a resync keeps the group and overview state: they are no mirror '
      'tables', () {
    expect(
      [for (final t in db.mirrorTables) t.actualTableName],
      isNot(
        anyOf(contains('channel_view_states'), contains('shell_view_state')),
      ),
    );
  });
}

bool _sameSet(Set<ChannelId> a, Set<ChannelId> b) =>
    a.length == b.length && a.containsAll(b);
