// SPDX-License-Identifier: Apache-2.0

// The quiet hours of D9 (brief M4-33 Tests; 13 3.4; D-M3-17-4): the weekday mask with bit 0
// on Monday, a window across midnight, "All day" stored as 00:00 to 00:00, the time zone that
// defaults to the person's, the summary, and the writes of a new, an edited and a deleted
// rule through the outbox.

import 'dart:convert';
import 'dart:typed_data';

import 'package:api_client/api_client.dart' show ApiClient;
import 'package:client/notifications_settings/providers.dart';
import 'package:client/notifications_settings/quiet_hours_editor.dart';
import 'package:client/sync/notify_ops.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import '../support/column_host.dart';
import '../support/widgets.dart';

/// Answers every request with [body] as JSON and status 200.
class JsonAdapter implements HttpClientAdapter {
  JsonAdapter(this.body);

  final Map<String, Object?> body;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async => ResponseBody.fromString(
    jsonEncode(body),
    200,
    headers: {
      Headers.contentTypeHeader: [Headers.jsonContentType],
    },
  );

  @override
  void close({bool force = false}) {}
}

/// Answers each request by method and path from [routes] (status and JSON body); an
/// unknown route is a 404.
class RouteAdapter implements HttpClientAdapter {
  RouteAdapter(this.routes);

  final Map<String, (int, Object?)> routes;

  /// The requests seen, as `METHOD path`.
  final List<String> seen = [];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    final key = '${options.method} ${options.uri.path}';
    seen.add(key);
    // A route with the query string wins over the route of the path alone.
    final withQuery = options.uri.query.isEmpty
        ? null
        : routes['$key?${options.uri.query}'];
    final (status, body) = withQuery ?? routes[key] ?? (404, null);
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

ApiClient routed(RouteAdapter adapter) => ApiClient(
  dio: Dio(BaseOptions(baseUrl: 'https://chat.example.com'))
    ..httpClientAdapter = adapter,
);

QuietHours rule({
  int weekdays = 0x1f,
  String start = '19:00',
  String end = '07:00',
  String? zone,
  bool enabled = true,
}) => QuietHours(
  id: QuietHoursId.parse('0192f4a0-7b1c-7c3e-88ef-5d4efd8f4f24'),
  weekdays: weekdays,
  startLocal: start,
  endLocal: end,
  timeZone: zone,
  enabled: enabled,
  version: const ResourceVersion(3),
);

void main() {
  final l = lookupAppLocalizations(const Locale('en'));

  group('the pure rules', () {
    test('bit 0 is Monday, bit 6 Sunday', () {
      expect(weekdayBit(DateTime.monday), 1);
      expect(weekdayBit(DateTime.sunday), 64);
      expect(weekdayBit(DateTime.saturday) | weekdayBit(DateTime.sunday), 0x60);
    });

    test('the summary names runs of days, the range and "All day"', () {
      expect(quietHoursSummary(l, rule()), 'Mon-Fri 19:00 to 07:00');
      expect(
        quietHoursSummary(
          l,
          rule(weekdays: 0x60, start: '00:00', end: '00:00'),
        ),
        'Sat, Sun All day',
      );
      expect(
        quietHoursSummary(l, rule(weekdays: 0x15, zone: 'Asia/Tokyo')),
        'Mon, Wed, Fri 19:00 to 07:00 (Asia/Tokyo)',
      );
      expect(
        quietHoursSummary(l, rule(enabled: false)),
        'Mon-Fri 19:00 to 07:00 (off)',
      );
    });

    test('only HH:MM from 00:00 to 23:59 is a time', () {
      expect(isLocalTime('07:30'), isTrue);
      expect(isLocalTime('23:59'), isTrue);
      expect(isLocalTime('7:30'), isFalse);
      expect(isLocalTime('24:00'), isFalse);
      expect(isAllDay(rule(start: '00:00', end: '00:00')), isTrue);
      expect(isAllDay(rule(start: '08:00', end: '08:00')), isFalse);
    });
  });

  group('the editor', () {
    Future<QuietHoursEdit?> edit(
      WidgetTester tester,
      Future<void> Function() steps, {
      QuietHours? existing,
    }) async {
      QuietHoursEdit? result;
      desktopWindow(tester);
      await tester.pumpWidget(
        hostScreen(
          Builder(
            builder: (context) => TextButton(
              onPressed: () async => result = await showQuietHoursEditor(
                context,
                rule: existing,
                personZone: 'Europe/Berlin',
                timeZones: () => const ['Asia/Tokyo', 'Europe/Berlin'],
              ),
              child: const Text('open'),
            ),
          ),
        ),
      );
      await tester.tap(find.text('open'));
      await tester.pumpAndSettle();
      await steps();
      await tester.tap(find.byKey(const ValueKey('quiet.save')));
      await tester.pumpAndSettle();
      return result;
    }

    testWidgets('a new rule: Mon-Fri across midnight in the person\'s zone', (
      tester,
    ) async {
      final result = await edit(tester, () async {
        expect(find.text('Mine (Europe/Berlin)'), findsWidgets);
      });
      final saved = (result! as QuietHoursSave).rule;
      expect(saved.id, newRulePlaceholder);
      expect(saved.weekdays, 0x1f);
      expect((saved.startLocal, saved.endLocal), ('19:00', '07:00'));
      expect(saved.timeZone, isNull, reason: 'NULL follows users.time_zone');
      expect(saved.enabled, isTrue);
    });

    testWidgets('weekend all day stores 00:00 to 00:00 on bits 5 and 6', (
      tester,
    ) async {
      final result = await edit(tester, () async {
        for (var i = 0; i < 5; i++) {
          await tester.tap(find.byKey(ValueKey('quiet.day.$i')));
        }
        await tester.tap(find.byKey(const ValueKey('quiet.day.5')));
        await tester.tap(find.byKey(const ValueKey('quiet.day.6')));
        await tester.tap(find.byKey(const ValueKey('quiet.allDay')));
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('quiet.start')), findsNothing);
      });
      final saved = (result! as QuietHoursSave).rule;
      expect(saved.weekdays, 0x60);
      expect((saved.startLocal, saved.endLocal), ('00:00', '00:00'));
    });

    testWidgets('a wrong time and no day are refused', (tester) async {
      QuietHoursEdit? result;
      result = await edit(tester, () async {
        await tester.enterText(find.byKey(const ValueKey('quiet.start')), '7');
        for (var i = 0; i < 5; i++) {
          await tester.tap(find.byKey(ValueKey('quiet.day.$i')));
        }
        await tester.pumpAndSettle();
      });
      expect(result, isNull, reason: 'the editor stays open');
      expect(find.text(l.quietHoursTimeInvalid), findsOneWidget);
      expect(find.byKey(const ValueKey('quiet.noDays')), findsOneWidget);
    });

    testWidgets('an existing rule keeps its ID and its own zone', (
      tester,
    ) async {
      final existing = rule(zone: 'Asia/Tokyo');
      final result = await edit(existing: existing, tester, () async {
        await tester.enterText(
          find.byKey(const ValueKey('quiet.end')),
          '06:30',
        );
      });
      final saved = (result! as QuietHoursSave).rule;
      expect(saved.id, existing.id);
      expect(saved.timeZone, 'Asia/Tokyo');
      expect(saved.endLocal, '06:30');
    });
  });

  group('the writes', () {
    late ColumnHost host;
    var n = 0;

    NotifyWriter writer() => NotifyWriter(
      host.engine,
      host.db,
      () =>
          '0192f4a0-7b1c-7000-8000-${(++n).toRadixString(16).padLeft(12, '0')}',
    );

    testWidgets('add, edit before it is sent, then delete', (tester) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      final id = (await tester.runAsync(() => w.addQuietHours(rule())))!;
      var stored = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(stored.single.id, id, reason: 'shown at once under its local ID');

      await tester.runAsync(
        () => w.putQuietHours(
          QuietHours(
            id: id,
            weekdays: 0x1f,
            startLocal: '20:00',
            endLocal: '07:00',
            enabled: true,
            version: const ResourceVersion(1),
          ),
        ),
      );
      var entries = (await tester.runAsync(host.db.outboxDao.allEntries))!;
      expect(entries.map((e) => e.kind), [
        NotifyOps.createQuietHoursRule,
        NotifyOps.putQuietHoursRule,
      ]);
      expect(entries.first.id, id.value);
      // The edit waits for the create and gets the server's ID from it.
      expect(entries.last.dependsOn, id.value);
      expect(jsonDecode(entries.last.payload)['rule_id'], isNull);
      stored = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(stored.single.startLocal, '20:00');

      // The create was never sent: deleting drops it and its edit from the outbox.
      await tester.runAsync(() => w.deleteQuietHours(id));
      entries = (await tester.runAsync(host.db.outboxDao.allEntries))!;
      expect([
        for (final e in entries)
          if (e.state != OutboxState.failed && e.state != OutboxState.confirmed)
            e.kind,
      ], isEmpty);
      expect(await tester.runAsync(host.db.personalDao.quietHours), isEmpty);
      await host.dispose(tester);
    });

    testWidgets('a stored rule is put and deleted by its ID', (tester) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      final existing = rule();
      await tester.runAsync(
        () => host.db.personalDao.upsertQuietHoursIfNewer(existing),
      );
      await tester.runAsync(() => w.putQuietHours(rule(enabled: false)));
      await tester.runAsync(() => w.deleteQuietHours(existing.id));
      final entries = (await tester.runAsync(host.db.outboxDao.allEntries))!;
      expect(
        [for (final e in entries) jsonDecode(e.payload)['rule_id']],
        [existing.id.value, existing.id.value],
      );
      expect(entries.map((e) => e.kind), [
        NotifyOps.putQuietHoursRule,
        NotifyOps.deleteQuietHoursRule,
      ]);
      await host.dispose(tester);
    });

    testWidgets(
      'a level write runs while a quiet hours write of the same person waits',
      (tester) async {
        host = await ColumnHost.open(tester);
        final w = writer();
        const channel = '0192f4a0-7b1c-72d4-8bae-7661d2b2f203';
        final existing = rule();
        await tester.runAsync(
          () => host.db.personalDao.upsertQuietHoursIfNewer(existing),
        );
        await tester.runAsync(
          () => w.setLevel(
            NotificationTargetKind.channel,
            channel,
            NotificationLevel.mute,
          ),
        );
        await tester.runAsync(() => w.putQuietHours(rule(enabled: false)));
        final entries = (await tester.runAsync(host.db.outboxDao.allEntries))!;
        expect(entries.map((e) => e.kind), [
          NotifyOps.putNotificationPreference,
          NotifyOps.putQuietHoursRule,
        ]);
        final executors = OutboxExecutors();
        NotifyOps.register(
          executors,
          ApiClient(
            dio: Dio(BaseOptions(baseUrl: 'https://chat.example.com'))
              ..httpClientAdapter = JsonAdapter({
                'target_kind': 'channel',
                'target_id': channel,
                'level': 'mute',
                'version': 7,
              }),
          ),
          host.db,
        );
        final response = await tester.runAsync(
          () => executors
              .lookup(NotifyOps.putNotificationPreference)!
              .send(
                entries.first,
                ApiCallContext(idempotencyKey: entries.first.id),
              ),
        );
        expect(response!.status, 200);
        final stored = (await tester.runAsync(
          host.db.personalDao.notificationPreferences,
        ))!;
        expect(stored.single.version, const ResourceVersion(7));
        await host.dispose(tester);
      },
    );

    testWidgets('the executors call the API and store the answers', (
      tester,
    ) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      const channel = '0192f4a0-7b1c-72d4-8bae-7661d2b2f203';
      const serverId = '0192f4a0-7b1c-7c3e-88ef-5d4efd8f4f99';
      final ruleJson = {
        'id': serverId,
        'weekdays': 31,
        'start_local': '19:00',
        'end_local': '07:00',
        'enabled': true,
        'version': 1,
      };
      final adapter = RouteAdapter({
        'DELETE /me/notification-preferences/channel/$channel': (204, null),
        'POST /me/quiet-hours': (201, ruleJson),
        'PUT /me/quiet-hours/$serverId': (200, {...ruleJson, 'version': 2}),
        'DELETE /me/quiet-hours/$serverId': (204, null),
      });
      final executors = OutboxExecutors();
      NotifyOps.register(executors, routed(adapter), host.db);
      Future<OutboxResponse> send(String kind, Map<String, Object?> payload) =>
          tester
              .runAsync(() async {
                await host.engine.outbox.enqueue(
                  OutboxRequest(kind: kind, payload: payload),
                );
                final e = (await host.db.outboxDao.allEntries()).last;
                return executors
                    .lookup(kind)!
                    .send(e, ApiCallContext(idempotencyKey: e.id));
              })
              .then((r) => r!);

      final del = await send(NotifyOps.deleteNotificationPreference, {
        'target_kind': 'channel',
        'target_id': channel,
      });
      expect(del.status, 204);

      final local = (await tester.runAsync(() => w.addQuietHours(rule())))!;
      final createEntry = (await tester.runAsync(
        () => host.db.outboxDao.byId(local.value),
      ))!;
      final created = (await tester.runAsync(
        () => executors
            .lookup(NotifyOps.createQuietHoursRule)!
            .send(createEntry, ApiCallContext(idempotencyKey: createEntry.id)),
      ))!;
      expect(created.result, {'rule_id': serverId});
      var stored = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(
        stored.single.id.value,
        serverId,
        reason: 'the local row gave way',
      );

      final fields = {
        'weekdays': 31,
        'start_local': '19:00',
        'end_local': '07:00',
        'enabled': true,
      };
      final put = await send(NotifyOps.putQuietHoursRule, {
        'rule_id': serverId,
        ...fields,
      });
      expect(put.status, 200);
      stored = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(stored.single.version, const ResourceVersion(2));
      final gone = await send(NotifyOps.deleteQuietHoursRule, {
        'rule_id': serverId,
      });
      expect(gone.status, 204);
      expect(adapter.seen, [
        'DELETE /me/notification-preferences/channel/$channel',
        'POST /me/quiet-hours',
        'PUT /me/quiet-hours/$serverId',
        'DELETE /me/quiet-hours/$serverId',
      ]);
      await host.dispose(tester);
    });

    // A final refusal left the local row on a value the server does not know, and its raised
    // version made the server's row look older (AUD-PKG-P02-client-b, #1278).
    const refusal = (
      400,
      {
        'type': 'about:blank',
        'title': 'Validation failed',
        'status': 400,
        'code': 'validation_failed',
      },
    );

    Future<Object?> sendFailing(
      WidgetTester tester,
      OutboxExecutors executors,
      OutboxEntry e,
    ) => tester.runAsync<Object?>(() async {
      try {
        await executors
            .lookup(e.kind)!
            .send(e, ApiCallContext(idempotencyKey: e.id));
        return null;
      } on DioException catch (error) {
        return error;
      }
    });

    testWidgets('a refused quiet hours write brings back the rules the server '
        'stores', (tester) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      final existing = rule();
      await tester.runAsync(
        () => host.db.personalDao.upsertQuietHoursIfNewer(existing),
      );
      await tester.runAsync(() => w.putQuietHours(rule(enabled: false)));
      await tester.runAsync(() => w.addQuietHours(rule(weekdays: 0x60)));
      final adapter = RouteAdapter({
        'PUT /me/quiet-hours/${existing.id.value}': refusal,
        'POST /me/quiet-hours': refusal,
        'GET /me/quiet-hours': (
          200,
          {
            'items': [
              {
                'id': existing.id.value,
                'weekdays': 0x1f,
                'start_local': '19:00',
                'end_local': '07:00',
                'enabled': true,
                'version': 3,
              },
            ],
          },
        ),
      });
      final executors = OutboxExecutors();
      NotifyOps.register(executors, routed(adapter), host.db);
      final entries = (await tester.runAsync(host.db.outboxDao.allEntries))!;
      for (final e in entries) {
        expect(await sendFailing(tester, executors, e), isA<DioException>());
      }
      final rules = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(rules.single.id, existing.id);
      expect(rules.single.enabled, isTrue);
      expect(rules.single.version, const ResourceVersion(3));
      await host.dispose(tester);
    });

    testWidgets('a refused level write brings back the level the server '
        'stores', (tester) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      const channel = '0192f4a0-7b1c-72d4-8bae-7661d2b2f203';
      const kept = '0192f4a0-7b1c-72d4-8bae-7661d2b2f204';
      await tester.runAsync(() async {
        await host.db.personalDao.upsertNotificationPreferenceIfNewer(
          const NotificationPreference(
            targetKind: NotificationTargetKind.channel,
            targetId: channel,
            level: NotificationLevel.mentions,
            version: ResourceVersion(3),
          ),
        );
      });
      await tester.runAsync(
        () => w.setLevel(
          NotificationTargetKind.channel,
          channel,
          NotificationLevel.mute,
        ),
      );
      await tester.runAsync(
        () => w.setLevel(
          NotificationTargetKind.channel,
          kept,
          NotificationLevel.all,
        ),
      );
      final adapter = RouteAdapter({
        'PUT /me/notification-preferences/channel/$channel': refusal,
        'GET /me/notification-preferences': (
          200,
          {
            'items': [
              {
                'target_kind': 'channel',
                'target_id': channel,
                'level': 'mentions',
                'version': 3,
              },
            ],
          },
        ),
      });
      final executors = OutboxExecutors();
      NotifyOps.register(executors, routed(adapter), host.db);
      final entries = (await tester.runAsync(host.db.outboxDao.allEntries))!;
      expect(
        await sendFailing(tester, executors, entries.first),
        isA<DioException>(),
      );
      final prefs = (await tester.runAsync(
        host.db.personalDao.notificationPreferences,
      ))!;
      // The refused target shows the server's level; the other target keeps its waiting write.
      expect(
        {for (final p in prefs) p.targetId: (p.level, p.version.value)},
        {
          channel: (NotificationLevel.mentions, 3),
          // A local write keeps the version; a new row starts at 0 (#1278).
          kept: (NotificationLevel.all, 0),
        },
      );
      await host.dispose(tester);
    });

    testWidgets('refresh stores every page and drops what the server lost', (
      tester,
    ) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      const listed = '0192f4a0-7b1c-72d4-8bae-7661d2b2f203';
      const lost = '0192f4a0-7b1c-72d4-8bae-7661d2b2f204';
      const busy = '0192f4a0-7b1c-72d4-8bae-7661d2b2f205';
      const second = '0192f4a0-7b1c-72d4-8bae-7661d2b2f206';
      const ruleId = '0192f4a0-7b1c-7c3e-88ef-5d4efd8f4f99';
      NotificationPreference pref(String id, NotificationLevel level) =>
          NotificationPreference(
            targetKind: NotificationTargetKind.channel,
            targetId: id,
            level: level,
            version: const ResourceVersion(1),
          );
      await tester.runAsync(() async {
        await host.db.personalDao.upsertNotificationPreferenceIfNewer(
          pref(lost, NotificationLevel.mute),
        );
        await host.db.personalDao.upsertQuietHoursIfNewer(rule());
      });
      // A write of `busy` waits: its local row stays although the server lists none.
      await tester.runAsync(
        () => w.setLevel(
          NotificationTargetKind.channel,
          busy,
          NotificationLevel.all,
        ),
      );
      final adapter = RouteAdapter({
        'GET /me/notification-preferences': (
          200,
          {
            'items': [
              {
                'target_kind': 'channel',
                'target_id': listed,
                'level': 'mentions',
                'version': 4,
              },
            ],
            'next_cursor': 'page2',
          },
        ),
        // The second and last page (06 6): refresh follows next_cursor, so its row is listed.
        'GET /me/notification-preferences?cursor=page2': (
          200,
          {
            'items': [
              {
                'target_kind': 'thread',
                'target_id': second,
                'level': 'mute',
                'version': 2,
              },
            ],
          },
        ),
        'GET /me/quiet-hours': (
          200,
          {
            'items': [
              {
                'id': ruleId,
                'weekdays': 96,
                'start_local': '00:00',
                'end_local': '00:00',
                'enabled': true,
                'version': 2,
              },
            ],
          },
        ),
      });
      await tester.runAsync(() => w.refresh(routed(adapter)));
      final prefs = (await tester.runAsync(
        host.db.personalDao.notificationPreferences,
      ))!;
      expect(
        {for (final p in prefs) p.targetId: p.level},
        {
          listed: NotificationLevel.mentions,
          second: NotificationLevel.mute,
          busy: NotificationLevel.all,
        },
      );
      final rules = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(rules.single.id.value, ruleId);
      await host.dispose(tester);
    });

    const channelId = '0192f4a0-7b1c-72d4-8bae-7661d2b2f203';
    const serverLevel = NotificationPreference(
      targetKind: NotificationTargetKind.channel,
      targetId: channelId,
      level: NotificationLevel.mentions,
      version: ResourceVersion(3),
    );
    final serverLevels = (
      200,
      {
        'items': [
          {
            'target_kind': 'channel',
            'target_id': channelId,
            'level': 'mentions',
            'version': 3,
          },
        ],
      },
    );

    testWidgets('a refused inherit brings back the level the server stores '
        '(#1278)', (tester) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      await tester.runAsync(
        () => host.db.personalDao.upsertNotificationPreferenceIfNewer(
          serverLevel,
        ),
      );
      await tester.runAsync(
        () => w.inherit(NotificationTargetKind.channel, channelId),
      );
      expect(
        await tester.runAsync(host.db.personalDao.notificationPreferences),
        isEmpty,
      );
      final executors = OutboxExecutors();
      NotifyOps.register(
        executors,
        routed(
          RouteAdapter({
            'DELETE /me/notification-preferences/channel/$channelId': refusal,
            'GET /me/notification-preferences': serverLevels,
          }),
        ),
        host.db,
      );
      final entry = (await tester.runAsync(host.db.outboxDao.allEntries))!
          .single;
      expect(entry.kind, NotifyOps.deleteNotificationPreference);
      expect(await sendFailing(tester, executors, entry), isA<DioException>());
      final prefs = (await tester.runAsync(
        host.db.personalDao.notificationPreferences,
      ))!;
      expect(
        (prefs.single.level, prefs.single.version.value),
        (NotificationLevel.mentions, 3),
      );
      await host.dispose(tester);
    });

    testWidgets('a refused quiet hours delete brings back the rule the server '
        'stores (#1278)', (tester) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      final existing = rule();
      await tester.runAsync(
        () => host.db.personalDao.upsertQuietHoursIfNewer(existing),
      );
      await tester.runAsync(() => w.deleteQuietHours(existing.id));
      expect(await tester.runAsync(host.db.personalDao.quietHours), isEmpty);
      final executors = OutboxExecutors();
      NotifyOps.register(
        executors,
        routed(
          RouteAdapter({
            'DELETE /me/quiet-hours/${existing.id.value}': refusal,
            'GET /me/quiet-hours': (
              200,
              {
                'items': [
                  {
                    'id': existing.id.value,
                    'weekdays': 0x1f,
                    'start_local': '19:00',
                    'end_local': '07:00',
                    'enabled': true,
                    'version': 3,
                  },
                ],
              },
            ),
          }),
        ),
        host.db,
      );
      final entry = (await tester.runAsync(host.db.outboxDao.allEntries))!
          .single;
      expect(entry.kind, NotifyOps.deleteQuietHoursRule);
      expect(await sendFailing(tester, executors, entry), isA<DioException>());
      final rules = (await tester.runAsync(host.db.personalDao.quietHours))!;
      expect(rules.single.id, existing.id);
      await host.dispose(tester);
    });

    testWidgets('after a refused level write whose restore failed, refresh '
        'brings back the server row of the same version (#1278)', (
      tester,
    ) async {
      host = await ColumnHost.open(tester);
      final w = writer();
      await tester.runAsync(
        () => host.db.personalDao.upsertNotificationPreferenceIfNewer(
          serverLevel,
        ),
      );
      await tester.runAsync(
        () => w.setLevel(
          NotificationTargetKind.channel,
          channelId,
          NotificationLevel.mute,
        ),
      );
      var prefs = (await tester.runAsync(
        host.db.personalDao.notificationPreferences,
      ))!;
      expect(
        (prefs.single.level, prefs.single.version.value),
        (NotificationLevel.mute, 3),
        reason: 'the local write keeps the version',
      );
      // Refused, and offline for the restore: the entry stays failed.
      final executors = OutboxExecutors();
      NotifyOps.register(
        executors,
        routed(
          RouteAdapter({
            'PUT /me/notification-preferences/channel/$channelId': refusal,
          }),
        ),
        host.db,
      );
      final entry = (await tester.runAsync(host.db.outboxDao.allEntries))!
          .single;
      expect(await sendFailing(tester, executors, entry), isA<DioException>());
      await tester.runAsync(
        () => host.db.outboxDao.markState(entry.id, OutboxState.failed),
      );
      prefs = (await tester.runAsync(
        host.db.personalDao.notificationPreferences,
      ))!;
      expect(prefs.single.level, NotificationLevel.mute);
      await tester.runAsync(
        () => w.refresh(
          routed(
            RouteAdapter({
              'GET /me/notification-preferences': serverLevels,
              'GET /me/quiet-hours': (200, {'items': <Object?>[]}),
            }),
          ),
        ),
      );
      prefs = (await tester.runAsync(
        host.db.personalDao.notificationPreferences,
      ))!;
      expect(
        (prefs.single.level, prefs.single.version.value),
        (NotificationLevel.mentions, 3),
      );
      await host.dispose(tester);
    });
  });

  test('the defaults of 13 17 apply where a key is absent', () {
    final none = NotifySettings.resolve(const {});
    expect(none.personalDefault, isNull);
    expect(none.previewMode, 'full');
    expect(none.inputBreaksQuietHours, isFalse);
    expect(none.adminEnabled, isTrue);
    final set = NotifySettings.resolve(const {
      'notify.default_level': 'all',
      'notify.preview_mode': 'none',
      'notify.input_needed_breaks_quiet_hours': true,
      'notify.admin_enabled': false,
    });
    expect(set.personalDefault, NotificationLevel.all);
    expect(set.previewMode, 'none');
    expect(set.inputBreaksQuietHours, isTrue);
    expect(set.adminEnabled, isFalse);
  });
}
