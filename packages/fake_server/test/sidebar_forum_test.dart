// SPDX-License-Identifier: Apache-2.0

// The handlers M4-19 added to the fake (brief M4-19 Scope): the personal sidebar with the
// `fracindex` check of the server, forum tags, forum posts with their first message, closing
// and reopening by a new message, paged thread lists, and the instance logo.

import 'dart:typed_data';

import 'package:api_client/api_client.dart';
import 'package:built_collection/built_collection.dart';
import 'package:dio/dio.dart';
import 'package:test/test.dart';

import 'support.dart';

void main() {
  late FakeWorldHarness h;
  late String forum;
  late String bug;
  late String idea;

  setUp(() async {
    h = await FakeWorldHarness.start();
    final w = h.seed;
    forum = h.server.world.addForum(w.space, 'questions', {
      w.alex.id: 'write',
      w.sam.id: 'write',
    });
    bug = h.server.world.addForumTag(forum, 'bug', color: 'rowan');
    idea = h.server.world.addForumTag(forum, 'idea');
  });
  tearDown(() => h.stop());

  Future<DioException?> failure(Future<Object?> call) =>
      call.then((_) => null, onError: (Object e) => e as DioException);

  test('the sidebar state of a space: put, list, event and snapshot', () async {
    final alex = h.device();
    await signedIn(h, alex);
    final prefs = alex.api.getPreferencesApi();
    final put = (await prefs.putMySidebarSpace(
      spaceId: h.seed.space,
      sidebarStatePut: SidebarStatePut(
        (b) => b
          ..collapsed = true
          ..sortKey = 'a0V',
      ),
    )).data!;
    expect(put.collapsed, isTrue);
    expect(put.sortKey, 'a0V');
    expect(put.version, 1);

    // Collapse alone keeps the order.
    final again = (await prefs.putMySidebarSpace(
      spaceId: h.seed.space,
      sidebarStatePut: SidebarStatePut((b) => b..collapsed = false),
    )).data!;
    expect(again.sortKey, 'a0V');
    expect(again.version, 2);

    final listed = (await prefs.getMySidebar()).data!.items;
    expect(listed.single.spaceId, h.seed.space);
    final event = h.server.world.log.lastWhere(
      (e) => e.type == 'sidebar.updated',
    );
    expect(event.audience, h.seed.alex.id);
    expect(
      (event.envelope['payload']! as Map<String, Object?>)['state'],
      isA<Map<String, Object?>>(),
    );
    expect(
      (h.server.world.snapshot(h.seed.alex.id)['sidebar']! as List).single,
      containsPair('sort_key', 'a0V'),
    );
    expect(h.server.violations, isEmpty);
  });

  test('a key outside the fractional index is refused with 400', () async {
    final alex = h.device();
    await signedIn(h, alex);
    final e = await failure(
      alex.api.getPreferencesApi().putMySidebarSpace(
        spaceId: h.seed.space,
        sidebarStatePut: SidebarStatePut(
          (b) => b
            ..collapsed = false
            ..sortKey = 'a00',
        ),
      ),
    );
    expect(e?.response?.statusCode, 400);
    expect(
      ((e?.response?.data as Map)['errors'] as List).single,
      containsPair('pointer', '/sort_key'),
    );
  });

  test(
    'the channel order of a space: set, keep, clear and duplicates (M4-51)',
    () async {
      final alex = h.device();
      await signedIn(h, alex);
      final prefs = alex.api.getPreferencesApi();
      final order = [h.seed.support, h.seed.general];
      final set = (await prefs.putMySidebarSpace(
        spaceId: h.seed.space,
        sidebarStatePut: SidebarStatePut(
          (b) => b
            ..collapsed = false
            ..channelOrder = ListBuilder(order),
        ),
      )).data!;
      expect(set.channelOrder?.toList(), order);

      // Absent keeps the stored list.
      final kept = (await prefs.putMySidebarSpace(
        spaceId: h.seed.space,
        sidebarStatePut: SidebarStatePut((b) => b..collapsed = true),
      )).data!;
      expect(kept.channelOrder?.toList(), order);
      expect(
        (h.server.world.snapshot(h.seed.alex.id)['sidebar']! as List).single,
        containsPair('channel_order', order),
      );

      // An empty list returns to the default order: the member is absent.
      final cleared = (await prefs.putMySidebarSpace(
        spaceId: h.seed.space,
        sidebarStatePut: SidebarStatePut(
          (b) => b
            ..collapsed = true
            ..channelOrder = ListBuilder(<String>[]),
        ),
      )).data!;
      expect(cleared.channelOrder, isNull);

      final e = await failure(
        prefs.putMySidebarSpace(
          spaceId: h.seed.space,
          sidebarStatePut: SidebarStatePut(
            (b) => b
              ..collapsed = true
              ..channelOrder = ListBuilder([h.seed.general, h.seed.general]),
          ),
        ),
      );
      expect(e?.response?.statusCode, 400);
      expect(
        ((e?.response?.data as Map)['errors'] as List).single,
        allOf(
          containsPair('pointer', '/channel_order'),
          containsPair('code', 'duplicate'),
        ),
      );
      expect(h.server.violations, isEmpty);
    },
  );

  test(
    'the thread order of a channel: put, event, list and snapshot (M4-51)',
    () async {
      final alex = h.device();
      await signedIn(h, alex);
      final prefs = alex.api.getPreferencesApi();
      final order = [h.seed.releaseNotes, h.server.world.nextId()];
      final put = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut(
          (b) => b..threadOrder = ListBuilder(order),
        ),
      )).data!;
      expect(put.channelId, h.seed.general);
      expect(put.threadOrder.toList(), order);
      expect(put.version, 1);
      expect(put.updatedByDeviceId, isNotNull);

      final again = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut(
          (b) => b..threadOrder = ListBuilder(<String>[]),
        ),
      )).data!;
      expect(again.threadOrder, isEmpty);
      expect(again.version, 2);

      final event = h.server.world.log.lastWhere(
        (e) => e.type == 'sidebar_channel.updated',
      );
      expect(event.audience, h.seed.alex.id);
      expect(
        (event.envelope['payload']! as Map<String, Object?>)['state'],
        containsPair('version', 2),
      );
      final listed = (await prefs.getMySidebar()).data!.channels!;
      expect(listed.single.channelId, h.seed.general);
      expect(
        (h.server.world.snapshot(h.seed.alex.id)['sidebar_channels']! as List)
            .single,
        containsPair('channel_id', h.seed.general),
      );
      expect(
        h.server.world.snapshot(h.seed.sam.id)['sidebar_channels'],
        isEmpty,
        reason: 'the rows of another person',
      );

      final hidden = await failure(
        prefs.putMySidebarChannel(
          channelId: h.seed.private,
          sidebarChannelPut: SidebarChannelPut(
            (b) => b..threadOrder = ListBuilder(<String>[]),
          ),
        ),
      );
      expect(hidden?.response?.statusCode, 404);
      final twice = await failure(
        prefs.putMySidebarChannel(
          channelId: h.seed.general,
          sidebarChannelPut: SidebarChannelPut(
            (b) => b..threadOrder = ListBuilder([order.first, order.first]),
          ),
        ),
      );
      expect(twice?.response?.statusCode, 400);
      expect(
        ((twice?.response?.data as Map)['errors'] as List).single,
        allOf(
          containsPair('pointer', '/thread_order'),
          containsPair('code', 'duplicate'),
        ),
      );
      expect(h.server.violations, isEmpty);
    },
  );

  test(
    'the personal archive of a channel: set, no change, clear and the snapshot '
    '(PROJ-ARCHIVE)',
    () async {
      final alex = h.device();
      await signedIn(h, alex);
      final prefs = alex.api.getPreferencesApi();
      final order = [h.seed.releaseNotes];
      await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut(
          (b) => b..threadOrder = ListBuilder(order),
        ),
      );
      int events() => h.server.world.log
          .where((e) => e.type == 'sidebar_channel.updated')
          .length;
      final before = events();

      final hidden = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut((b) => b..hidden = true),
      )).data!;
      expect(hidden.hiddenAt, isNotNull);
      expect(hidden.threadOrder.toList(), order, reason: 'the order stays');
      expect(hidden.version, 2);
      expect(events(), before + 1);

      final again = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut((b) => b..hidden = true),
      )).data!;
      expect(again.hiddenAt, hidden.hiddenAt);
      expect(again.version, 2, reason: 'no change, no new version');
      expect(events(), before + 1, reason: 'no change, no event');
      expect(
        (h.server.world.snapshot(h.seed.alex.id)['sidebar_channels']! as List)
            .single,
        contains('hidden_at'),
      );

      final shown = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut((b) => b..hidden = false),
      )).data!;
      expect(shown.hiddenAt, isNull);
      expect(shown.version, 3);
      expect(events(), before + 2);

      final empty = await failure(
        prefs.putMySidebarChannel(
          channelId: h.seed.general,
          sidebarChannelPut: SidebarChannelPut((b) => b),
        ),
      );
      expect(empty?.response?.statusCode, 400);
      expect(
        h.server.violations.single,
        'request putMySidebarChannel: /: invalid (at least 1 members)',
        reason: 'minProperties of SidebarChannelPut',
      );
    },
  );

  test(
    'the personal pins of a channel and its posts: set, no change, clear and '
    'the snapshot (FEAT-PIN-CHANNELS)',
    () async {
      final alex = h.device();
      await signedIn(h, alex);
      final prefs = alex.api.getPreferencesApi();
      int events() => h.server.world.log
          .where((e) => e.type == 'sidebar_channel.updated')
          .length;
      final before = events();

      final pinned = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut((b) => b..pinned = true),
      )).data!;
      expect(pinned.pinnedAt, isNotNull);
      expect(pinned.pinnedThreads?.toList(), isEmpty);
      expect(pinned.version, 1);
      expect(events(), before + 1);

      final again = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut((b) => b..pinned = true),
      )).data!;
      expect(again.pinnedAt, pinned.pinnedAt);
      expect(again.version, 1, reason: 'no change, no new version');
      expect(events(), before + 1, reason: 'no change, no event');

      final posts = [h.seed.releaseNotes];
      final withPosts = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut(
          (b) => b..pinnedThreads = ListBuilder(posts),
        ),
      )).data!;
      expect(withPosts.pinnedThreads?.toList(), posts);
      expect(withPosts.pinnedAt, pinned.pinnedAt, reason: 'the pin stays');
      expect(withPosts.version, 2);
      expect(
        (h.server.world.snapshot(h.seed.alex.id)['sidebar_channels']! as List)
            .single,
        allOf(contains('pinned_at'), containsPair('pinned_threads', posts)),
      );

      final twice = await failure(
        prefs.putMySidebarChannel(
          channelId: h.seed.general,
          sidebarChannelPut: SidebarChannelPut(
            (b) => b..pinnedThreads = ListBuilder([...posts, ...posts]),
          ),
        ),
      );
      expect(
        ((twice?.response?.data as Map)['errors'] as List).single,
        allOf(
          containsPair('pointer', '/pinned_threads'),
          containsPair('code', 'duplicate'),
        ),
      );

      final unpinned = (await prefs.putMySidebarChannel(
        channelId: h.seed.general,
        sidebarChannelPut: SidebarChannelPut((b) => b..pinned = false),
      )).data!;
      expect(unpinned.pinnedAt, isNull);
      expect(unpinned.pinnedThreads?.toList(), posts);
      expect(unpinned.version, 3);
      expect(events(), before + 3);
      expect(h.server.violations, isEmpty);
    },
  );

  test('forum tags and a post with its first message', () async {
    final alex = h.device();
    await signedIn(h, alex);
    final tags = (await alex.api.getChannelsApi().listForumTags(
      channelId: forum,
    )).data!.items;
    expect([for (final t in tags) t.name], ['bug', 'idea']);

    final threads = alex.api.getThreadsApi();
    final refused = await failure(
      threads.createThread(
        channelId: forum,
        threadCreate: ThreadCreate((b) => b..title = 'No first message'),
      ),
    );
    expect(refused?.response?.statusCode, 400);
    expect(
      ((refused?.response?.data as Map)['errors'] as List).single,
      containsPair('code', 'required_for_forum_post'),
    );

    final created = (await threads.createThread(
      channelId: forum,
      threadCreate: ThreadCreate(
        (b) => b
          ..title = 'Printer jams'
          ..tagIds = ListBuilder([bug])
          ..firstMessage.clientMsgId = h.server.world.nextId()
          ..firstMessage.contentMd = 'Since Monday',
      ),
    ));
    expect(created.statusCode, 201);
    final thread = created.data!.thread;
    expect(thread.title, 'Printer jams');
    expect(thread.tagIds, [bug]);
    expect(created.data!.firstMessage!.contentMd, 'Since Monday');
    expect(
      h.server.world.log.map((e) => e.type),
      containsAllInOrder(['thread.created', 'message.created']),
    );
    expect(h.server.violations, isEmpty);
  });

  test('closing a post and reopening it by a new message', () async {
    final w = h.seed;
    final post = h.server.world.addThread(
      forum,
      'Login loop',
      createdBy: w.sam.id,
    );
    h.server.world.closeThread(post, actor: w.alex.id);
    expect(h.server.world.threads[post]!['state'], 'closed');
    expect(h.server.world.log.last.type, 'thread.closed');
    w.post(w.sam, post, 'Still broken');
    expect(h.server.world.threads[post]!['state'], 'open');
    expect(
      h.server.world.log.map((e) => e.type),
      containsAllInOrder([
        'thread.closed',
        'thread.reopened',
        'message.created',
      ]),
    );
  });

  test('threads come in pages, filtered and sorted', () async {
    final w = h.seed;
    final world = h.server.world;
    final ids = [
      for (var i = 0; i < 5; i++)
        world.addThread(forum, 'Post $i', createdBy: w.sam.id),
    ];
    world.closeThread(ids[1]);
    world.threads[ids[0]]!['tag_ids'] = [idea];
    final alex = h.device();
    await signedIn(h, alex);
    final api = alex.api.getThreadsApi();
    final first = (await api.listChannelThreads(
      channelId: forum,
      limit: 2,
      sort: ForumSort.created,
    )).data!;
    expect([for (final t in first.items) t.title], ['Post 4', 'Post 3']);
    final second = (await api.listChannelThreads(
      channelId: forum,
      limit: 2,
      sort: ForumSort.created,
      cursor: first.nextCursor,
    )).data!;
    expect([for (final t in second.items) t.title], ['Post 2', 'Post 1']);
    final last = (await api.listChannelThreads(
      channelId: forum,
      limit: 2,
      sort: ForumSort.created,
      cursor: second.nextCursor,
    )).data!;
    expect(last.nextCursor, isNull);
    final closed = (await api.listChannelThreads(
      channelId: forum,
      state: ThreadState.closed,
    )).data!;
    expect([for (final t in closed.items) t.title], ['Post 1']);
    final tagged = (await api.listChannelThreads(
      channelId: forum,
      tagId: idea,
    )).data!;
    expect([for (final t in tagged.items) t.title], ['Post 0']);
  });

  test('the logo of the instance', () async {
    final alex = h.device();
    final discovery = alex.api.getDiscoveryApi();
    expect(
      (await failure(discovery.getBrandingLogo()))?.response?.statusCode,
      404,
    );
    expect((await discovery.getDiscovery()).data!.branding.logoUrl, isNull);
    h.server.world.logo = Uint8List.fromList([137, 80, 78, 71]);
    expect((await discovery.getBrandingLogo()).data, [137, 80, 78, 71]);
    expect((await discovery.getDiscovery()).data!.branding.logoUrl, isNotNull);
    expect(h.server.violations, isEmpty);
  });
}
