// SPDX-License-Identifier: Apache-2.0

// The writes of the personal sidebar orders (M4-51, 04 14): `SidebarWriter` changes the local
// row at once and queues the write; the executor of `putMySidebarSpace` passes `channel_order`,
// the executor of `putMySidebarChannel` runs in the lane of its channel and stores the answer
// by the version rule unless a later write of the same channel waits.

import 'dart:convert';
import 'dart:typed_data';

import 'package:api_client/api_client.dart' show ApiClient;
import 'package:auth/auth.dart' show AuthSession;
import 'package:client/sync/sidebar_ops.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../support/engine.dart';

/// Answers each request by method and path from [routes] and records the request bodies.
class _Adapter implements HttpClientAdapter {
  _Adapter(this.routes);

  final Map<String, Map<String, Object?>> routes;

  /// The requests seen, as `METHOD path` with the decoded JSON body.
  final List<(String, Object?)> seen = [];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    final key = '${options.method} ${options.uri.path}';
    final bytes = requestStream == null
        ? <int>[]
        : [for (final chunk in await requestStream.toList()) ...chunk];
    seen.add((key, bytes.isEmpty ? null : jsonDecode(utf8.decode(bytes))));
    final body = routes[key];
    return ResponseBody.fromString(
      body == null ? '' : jsonEncode(body),
      body == null ? 404 : 200,
      headers: {
        if (body != null) Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

/// Answers each request by method and path from [routes] with status and JSON body; an
/// unknown route is a 404 without a body.
class _StatusAdapter implements HttpClientAdapter {
  _StatusAdapter(this.routes);

  final Map<String, (int, Object?)> routes;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    final (status, body) =
        routes['${options.method} ${options.uri.path}'] ?? (404, null);
    return ResponseBody.fromString(
      body == null ? '' : jsonEncode(body),
      status,
      headers: {
        if (body != null) Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

String _id(int n) =>
    '0192f4a0-7b1c-78f9-8074-${n.toRadixString(16).padLeft(12, '0')}';

void main() {
  final space = SpaceId.parse(_id(0x101));
  final ch1 = ChannelId.parse(_id(0x201));
  final ch2 = ChannelId.parse(_id(0x202));
  final t1 = ThreadId.parse(_id(0x301));
  final t2 = ThreadId.parse(_id(0x302));
  final otherDevice = _id(0xd2);

  late LocalDatabase db;
  late ({SyncEngine engine, AuthSession auth}) idle;
  late SidebarWriter writer;

  setUp(() {
    db = openInMemoryForTests();
    idle = idleEngine(db);
    writer = SidebarWriter(idle.engine, db);
  });
  tearDown(() async {
    await idle.engine.dispose();
    await idle.auth.dispose();
    await db.close();
  });

  ApiClient client(HttpClientAdapter adapter) => ApiClient(
    dio: Dio(BaseOptions(baseUrl: 'https://chat.example.com'))
      ..httpClientAdapter = adapter,
  );

  Future<OutboxResponse> run(OutboxExecutors executors, OutboxEntry e) =>
      executors.lookup(e.kind)!.send(e, ApiCallContext(idempotencyKey: e.id));

  test('orderChannels writes the local row at once, then the outbox', () async {
    await writer.orderChannels(space, [ch2, ch1], collapsed: true);
    final row = (await db.structureDao.watchUserSpaceStates().first).single;
    expect(row.channelOrder, [ch2, ch1]);
    expect(row.collapsed, isTrue);
    final entry = (await db.outboxDao.allEntries()).single;
    expect(entry.kind, SidebarOps.putMySidebarSpace);
    expect(jsonDecode(entry.payload), {
      'space_id': space.value,
      'collapsed': true,
      'channel_order': [ch2.value, ch1.value],
    });
  });

  test('orderThreads writes the local row at once, then the outbox in the lane of the channel', () async {
    await writer.orderThreads(ch1, [t2, t1]);
    final row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.channelId, ch1);
    expect(row.threadOrder, [t2, t1]);
    final entry = (await db.outboxDao.allEntries()).single;
    expect(entry.kind, SidebarOps.putMySidebarChannel);
    expect(jsonDecode(entry.payload), {
      'channel_id': ch1.value,
      'thread_order': [t2.value, t1.value],
    });
    final executors = OutboxExecutors();
    SidebarOps.register(executors, client(_Adapter({})), db);
    expect(executors.laneOf(entry), 'sidebar-channel:${ch1.value}');
  });

  test(
    'the space executor sends channel_order and stores the answer',
    () async {
      final adapter = _Adapter({
        'PUT /me/sidebar/spaces/${space.value}': {
          'space_id': space.value,
          'collapsed': false,
          'channel_order': [ch2.value, ch1.value],
          'version': 4,
          'updated_by_device_id': otherDevice,
        },
      });
      final executors = OutboxExecutors();
      SidebarOps.register(executors, client(adapter), db);
      await writer.orderChannels(space, [ch2, ch1], collapsed: false);
      final entry = (await db.outboxDao.allEntries()).single;
      final response = await run(executors, entry);
      expect(response.status, 200);
      expect(adapter.seen.single.$2, {
        'collapsed': false,
        'channel_order': [ch2.value, ch1.value],
      });
      final row = (await db.structureDao.watchUserSpaceStates().first).single;
      expect(row.version, const ResourceVersion(4));
      expect(row.channelOrder, [ch2, ch1]);
    },
  );

  test('the channel executor stores the answer by version unless a later write waits', () async {
    Map<String, Object?> state(List<ThreadId> order, int version) => {
      'channel_id': ch1.value,
      'thread_order': [for (final t in order) t.value],
      'version': version,
      'updated_by_device_id': otherDevice,
    };
    final routes = {
      'PUT /me/sidebar/channels/${ch1.value}': state([t2, t1], 3),
    };
    final adapter = _Adapter(routes);
    final executors = OutboxExecutors();
    SidebarOps.register(executors, client(adapter), db);

    await writer.orderThreads(ch1, [t2, t1]);
    final first = (await db.outboxDao.allEntries()).single;
    expect((await run(executors, first)).status, 200);
    expect(adapter.seen.single.$1, 'PUT /me/sidebar/channels/${ch1.value}');
    expect(adapter.seen.single.$2, {
      'thread_order': [t2.value, t1.value],
    });
    var row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.version, const ResourceVersion(3));
    await db.outboxDao.delete(first.id);

    // A second write and a third that waits behind it: the answer of the second is not
    // stored, the row keeps the newer local order.
    await writer.orderThreads(ch1, [t1]);
    await writer.orderThreads(ch1, [t1, t2]);
    routes['PUT /me/sidebar/channels/${ch1.value}'] = state([t1], 4);
    final pending = [
      for (final e in await db.outboxDao.allEntries())
        if (e.id != first.id) e,
    ];
    await run(executors, pending.first);
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.threadOrder, [t1, t2]);
    expect(row.version, const ResourceVersion(3));
  });

  test(
    'a later write the server refused does not hold back the answer',
    () async {
      // The copy of the rule counted a failed entry as waiting, so the row kept the refused
      // local order (AUD-PKG-P02-client-b, #1278).
      final routes = {
        'PUT /me/sidebar/channels/${ch1.value}': {
          'channel_id': ch1.value,
          'thread_order': [t1.value],
          'version': 4,
          'updated_by_device_id': otherDevice,
        },
      };
      final executors = OutboxExecutors();
      SidebarOps.register(executors, client(_Adapter(routes)), db);
      await writer.orderThreads(ch1, [t1]);
      await writer.orderThreads(ch1, [t1, t2]);
      final entries = await db.outboxDao.allEntries();
      await db.outboxDao.markState(entries.last.id, OutboxState.failed);
      await run(executors, entries.first);
      final row = (await db.structureDao.watchUserChannelStates().first).single;
      expect(row.threadOrder, [t1]);
      expect(row.version, const ResourceVersion(4));
    },
  );

  group('a write the server refuses for good puts the row back (#1278)', () {
    const problem = {
      'type': 'about:blank',
      'title': 'Refused',
      'code': 'validation_failed',
    };

    Future<Object?> sendFailing(
      OutboxExecutors executors,
      OutboxEntry e,
    ) async {
      try {
        await run(executors, e);
        return null;
      } on DioException catch (error) {
        return error.response?.statusCode;
      }
    }

    for (final status in [400, 404]) {
      test('a space write refused with $status takes the server row of '
          'getMySidebar', () async {
        await db.structureDao.upsertUserSpaceStateIfNewer(
          UserSpaceState(
            spaceId: space,
            collapsed: false,
            sortKey: 'a1',
            version: const ResourceVersion(4),
          ),
        );
        final executors = OutboxExecutors();
        SidebarOps.register(
          executors,
          client(
            _StatusAdapter({
              'PUT /me/sidebar/spaces/${space.value}': (
                status,
                {...problem, 'status': status},
              ),
              'GET /me/sidebar': (
                200,
                {
                  'items': [
                    {
                      'space_id': space.value,
                      'collapsed': false,
                      'sort_key': 'a1',
                      'version': 4,
                    },
                  ],
                },
              ),
            }),
          ),
          db,
        );
        await writer.orderChannels(space, [ch2, ch1], collapsed: false);
        var row = (await db.structureDao.watchUserSpaceStates().first).single;
        expect(row.channelOrder, [ch2, ch1]);
        expect(row.version, const ResourceVersion(4), reason: 'no raise');
        final entry = (await db.outboxDao.allEntries()).single;
        expect(await sendFailing(executors, entry), status);
        row = (await db.structureDao.watchUserSpaceStates().first).single;
        expect(
          (row.channelOrder, row.sortKey, row.version.value),
          (null, 'a1', 4),
        );
      });

      test('a channel write refused with $status goes back to the default '
          'when the server lists no row', () async {
        final executors = OutboxExecutors();
        SidebarOps.register(
          executors,
          client(
            _StatusAdapter({
              'PUT /me/sidebar/channels/${ch1.value}': (
                status,
                {...problem, 'status': status},
              ),
              'GET /me/sidebar': (
                200,
                {'items': <Object?>[], 'channels': <Object?>[]},
              ),
            }),
          ),
          db,
        );
        await writer.setPinned(ch1, pinned: true);
        expect(
          (await db.structureDao.watchUserChannelStates().first).single.pinned,
          isTrue,
        );
        final entry = (await db.outboxDao.allEntries()).single;
        expect(await sendFailing(executors, entry), status);
        expect(await db.structureDao.watchUserChannelStates().first, isEmpty);
      });
    }

    test('a refused channel write keeps the row while a later write of the '
        'channel waits', () async {
      final executors = OutboxExecutors();
      SidebarOps.register(
        executors,
        client(
          _StatusAdapter({
            'PUT /me/sidebar/channels/${ch1.value}': (
              400,
              {...problem, 'status': 400},
            ),
            'GET /me/sidebar': (200, {'items': <Object?>[]}),
          }),
        ),
        db,
      );
      await writer.orderThreads(ch1, [t2, t1]);
      await writer.setHidden(ch1, hidden: true);
      final first = (await db.outboxDao.allEntries()).first;
      expect(await sendFailing(executors, first), 400);
      final row = (await db.structureDao.watchUserChannelStates().first).single;
      expect(row.threadOrder, [t2, t1]);
      expect(row.hidden, isTrue);
    });
  });

  test('setHidden archives and restores the channel at once, then sends only '
      'hidden; the answer brings hidden_at (PROJ-ARCHIVE)', () async {
    final routes = {
      'PUT /me/sidebar/channels/${ch1.value}': <String, Object?>{
        'channel_id': ch1.value,
        'thread_order': [t1.value],
        'hidden_at': '2026-11-08T09:30:00.000Z',
        'version': 5,
        'updated_by_device_id': otherDevice,
      },
    };
    final adapter = _Adapter(routes);
    final executors = OutboxExecutors();
    SidebarOps.register(executors, client(adapter), db);

    await writer.setHidden(ch1, hidden: true);
    var row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.hidden, isTrue, reason: 'the local row changes at once');
    final entry = (await db.outboxDao.allEntries()).single;
    expect(entry.kind, SidebarOps.putMySidebarChannel);
    expect(jsonDecode(entry.payload), {
      'channel_id': ch1.value,
      'hidden': true,
    });
    expect(executors.laneOf(entry), 'sidebar-channel:${ch1.value}');

    expect((await run(executors, entry)).status, 200);
    expect(adapter.seen.single.$2, {'hidden': true});
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.hiddenAt, DateTime.utc(2026, 11, 8, 9, 30));
    expect(row.threadOrder, [t1]);
    expect(row.version, const ResourceVersion(5));
    await db.outboxDao.delete(entry.id);

    await writer.setHidden(ch1, hidden: false);
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.hidden, isFalse);
    expect(row.threadOrder, [t1], reason: 'the order stays');
    expect(jsonDecode((await db.outboxDao.allEntries()).single.payload), {
      'channel_id': ch1.value,
      'hidden': false,
    });
  });

  test('setPinned and togglePinnedThread change the row at once, then send '
      'only pinned or pinned_threads; the answer brings both '
      '(FEAT-PIN-CHANNELS)', () async {
    final routes = {
      'PUT /me/sidebar/channels/${ch1.value}': <String, Object?>{
        'channel_id': ch1.value,
        'thread_order': [t1.value],
        'pinned_at': '2026-11-22T09:30:00.000Z',
        'pinned_threads': [t2.value],
        'version': 5,
        'updated_by_device_id': otherDevice,
      },
    };
    final adapter = _Adapter(routes);
    final executors = OutboxExecutors();
    SidebarOps.register(executors, client(adapter), db);

    await writer.setPinned(ch1, pinned: true);
    var row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.pinned, isTrue, reason: 'the local row changes at once');
    final entry = (await db.outboxDao.allEntries()).single;
    expect(entry.kind, SidebarOps.putMySidebarChannel);
    expect(jsonDecode(entry.payload), {
      'channel_id': ch1.value,
      'pinned': true,
    });
    expect(executors.laneOf(entry), 'sidebar-channel:${ch1.value}');
    expect((await run(executors, entry)).status, 200);
    expect(adapter.seen.single.$2, {'pinned': true});
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.pinnedAt, DateTime.utc(2026, 11, 22, 9, 30));
    expect(row.pinnedThreads, [t2]);
    expect(row.version, const ResourceVersion(5));
    await db.outboxDao.delete(entry.id);

    // Pinning a post appends it to the pinned posts; pinning it again unpins it.
    await writer.togglePinnedThread(ch1, t1);
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.pinnedThreads, [t2, t1]);
    expect(row.pinned, isTrue, reason: 'the channel pin stays');
    var sent = await db.outboxDao.allEntries();
    expect(jsonDecode(sent.single.payload), {
      'channel_id': ch1.value,
      'pinned_threads': [t2.value, t1.value],
    });
    await db.outboxDao.delete(sent.single.id);
    await writer.togglePinnedThread(ch1, t2);
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.pinnedThreads, [t1]);
    sent = await db.outboxDao.allEntries();
    expect(jsonDecode(sent.single.payload), {
      'channel_id': ch1.value,
      'pinned_threads': [t1.value],
    });
    await db.outboxDao.delete(sent.single.id);

    await writer.setPinned(ch1, pinned: false);
    row = (await db.structureDao.watchUserChannelStates().first).single;
    expect(row.pinned, isFalse);
    expect(row.pinnedThreads, [t1], reason: 'the pinned posts stay');
    expect(jsonDecode((await db.outboxDao.allEntries()).single.payload), {
      'channel_id': ch1.value,
      'pinned': false,
    });
  });
}
