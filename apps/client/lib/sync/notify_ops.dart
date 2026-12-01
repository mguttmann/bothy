// SPDX-License-Identifier: Apache-2.0

/// The writes of the notification settings through the outbox: the level of a space, channel
/// or thread and the quiet hours rules (13 3.1, 3.4; 04 14; brief M4-33 Design note 2).
library;

import 'dart:convert';

import 'package:api_client/api_client.dart' as wire;
import 'package:api_client/api_client.dart' show ApiClient;
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import 'op_payload.dart';
import 'optimistic_write.dart';

/// The outbox operations of the notification settings and their payloads.
///
/// | Kind | Payload | Lane |
/// |---|---|---|
/// | `putNotificationPreference` | `target_kind`, `target_id`, `level`, optional `muted_until` | `notify:<kind>:<id>` |
/// | `deleteNotificationPreference` | `target_kind`, `target_id` | `notify:<kind>:<id>` |
/// | `createQuietHoursRule` | `local_id`, `weekdays`, `start_local`, `end_local`, optional `time_zone`, `enabled` | `quiet_hours` |
/// | `putQuietHoursRule` | `rule_id` (null while its create waits), the fields of the rule | `quiet_hours` |
/// | `deleteQuietHoursRule` | `rule_id` (null while its create waits) | `quiet_hours` |
///
/// Writes of one target run in order (the last one wins, 04 14), different targets in
/// parallel. The quiet hours share one lane, because the server runs the writes of one person
/// one after the other and each sends the whole list (13 3.4, D-M3-18-7). A new rule is shown
/// at once under a local ID, the ID of its outbox entry; its create returns the server's ID as
/// `rule_id`, which the outbox fills into the edits and the delete that wait for it
/// (D-M4-15-6). The `Idempotency-Key` is the entry's ID (06 7).
///
/// Example: `NotifyOps.register(executors, api, db);`
abstract final class NotifyOps {
  /// `PUT /me/notification-preferences/{target_kind}/{target_id}`.
  static const String putNotificationPreference = 'putNotificationPreference';

  /// `DELETE /me/notification-preferences/{target_kind}/{target_id}`.
  static const String deleteNotificationPreference =
      'deleteNotificationPreference';

  /// `POST /me/quiet-hours`.
  static const String createQuietHoursRule = 'createQuietHoursRule';

  /// `PUT /me/quiet-hours/{rule_id}`.
  static const String putQuietHoursRule = 'putQuietHoursRule';

  /// `DELETE /me/quiet-hours/{rule_id}`.
  static const String deleteQuietHoursRule = 'deleteQuietHoursRule';

  /// The lane of the quiet hours rules.
  static const String quietHoursLane = 'quiet_hours';

  /// Registers the five executors on [registry]; they call [api] and store the server's
  /// answer in [db] by the version rule, unless a later write of the same target waits in
  /// the outbox (its answer follows, the row keeps the newer local state meanwhile). A write
  /// the server refuses for good puts the local rows back to the server's state first
  /// ([OptimisticWrite.orServerState]).
  static void register(
    OutboxExecutors registry,
    ApiClient api,
    LocalDatabase db,
  ) {
    final prefs = api.getPreferencesApi();
    registry
      ..register(putNotificationPreference, (e, ctx) async {
        final p = PutNotificationPreferencePayload.fromJson(
          decodePayload(e.payload),
        );
        final response = await OptimisticWrite.orServerState(
          () => prefs.putNotificationPreference(
            targetKind: p.target.kind.code,
            targetId: p.target.id,
            notificationPreferencePut: wire.NotificationPreferencePut(
              (b) => b
                ..level = wire.NotificationLevel.valueOf(p.level.code)
                ..mutedUntil = p.mutedUntil,
            ),
            extra: ctx.extra,
          ),
          () => _restorePreference(api, db, e, p.target),
        );
        final pref = response.data;
        if (pref != null &&
            !await OptimisticWrite.laterWriteWaits(
              db,
              e,
              _preferenceWrites,
              _targetOf,
            )) {
          final json = api.serializers.serializeWith(
            wire.NotificationPreference.serializer,
            pref,
          );
          if (json is Map) {
            await db.personalDao.upsertNotificationPreferenceIfNewer(
              preferenceFromJson(json.cast<String, Object?>()),
            );
          }
        }
        return OutboxResponse(status: response.statusCode, body: pref);
      }, lane: (e) => 'notify:${lanePart(e, _targetKey)}')
      ..register(deleteNotificationPreference, (e, ctx) async {
        final p = DeleteNotificationPreferencePayload.fromJson(
          decodePayload(e.payload),
        );
        final response = await OptimisticWrite.orServerState(
          () => prefs.deleteNotificationPreference(
            targetKind: p.target.kind.code,
            targetId: p.target.id,
            extra: ctx.extra,
          ),
          () => _restorePreference(api, db, e, p.target),
        );
        return OutboxResponse(status: response.statusCode);
      }, lane: (e) => 'notify:${lanePart(e, _targetKey)}')
      ..register(createQuietHoursRule, (e, ctx) async {
        final p = CreateQuietHoursRulePayload.fromJson(
          decodePayload(e.payload),
        );
        final response = await OptimisticWrite.orServerState(
          () => prefs.createQuietHoursRule(
            quietHoursRuleInput: p.fields.input(),
            idempotencyKey: ctx.idempotencyKey,
            extra: ctx.extra,
          ),
          () => _restoreRules(api, db, e),
        );
        final rule = response.data!;
        // The local row under the entry's ID gives way to the server's rule.
        await db.personalDao.deleteQuietHours(QuietHoursId.parse(p.localId));
        await _storeRule(api, db, rule);
        return OutboxResponse(
          status: response.statusCode,
          body: rule,
          result: {QuietHoursRuleIdPayload.ruleIdKey: rule.id},
        );
      }, lane: (_) => quietHoursLane)
      ..register(putQuietHoursRule, (e, ctx) async {
        final p = PutQuietHoursRulePayload.fromJson(decodePayload(e.payload));
        final response = await OptimisticWrite.orServerState(
          () => prefs.putQuietHoursRule(
            ruleId: p.requireRuleId(),
            quietHoursRuleInput: p.fields.input(),
            extra: ctx.extra,
          ),
          () => _restoreRules(api, db, e),
        );
        final rule = response.data;
        if (rule != null &&
            !await OptimisticWrite.laterWriteWaits(
              db,
              e,
              _ruleWrites,
              _ruleOf,
            )) {
          await _storeRule(api, db, rule);
        }
        return OutboxResponse(status: response.statusCode, body: rule);
      }, lane: (_) => quietHoursLane)
      ..register(deleteQuietHoursRule, (e, ctx) async {
        final p = QuietHoursRuleIdPayload.fromJson(decodePayload(e.payload));
        final response = await OptimisticWrite.orServerState(
          () => prefs.deleteQuietHoursRule(
            ruleId: p.requireRuleId(),
            extra: ctx.extra,
          ),
          () => _restoreRules(api, db, e),
        );
        return OutboxResponse(status: response.statusCode);
      }, lane: (_) => quietHoursLane);
  }

  /// Every level of the person: the pages of `listMyNotificationPreferences` followed by
  /// `next_cursor` until the last page (06 6).
  ///
  /// Throws the `DioException` of a failed request.
  static Future<List<wire.NotificationPreference>> allPreferences(
    ApiClient api,
  ) async {
    final prefs = api.getPreferencesApi();
    final out = <wire.NotificationPreference>[];
    String? cursor;
    do {
      final page = (await prefs.listMyNotificationPreferences(cursor: cursor))
          .data!;
      out.addAll(page.items);
      cursor = page.nextCursor;
    } while (cursor != null);
    return out;
  }

  /// Puts the local level of [target] of the refused [e] back to the server's, unless a later
  /// write of the target waits (its answer decides).
  static Future<void> _restorePreference(
    ApiClient api,
    LocalDatabase db,
    OutboxEntry e,
    NotificationTarget target,
  ) async {
    if (await OptimisticWrite.laterWriteWaits(
      db,
      e,
      _preferenceWrites,
      _targetOf,
    )) {
      return;
    }
    final items = await allPreferences(api);
    NotificationPreference? server;
    for (final pref in _preferences(api, items)) {
      if (pref.targetKind == target.kind && pref.targetId == target.id) {
        server = pref;
      }
    }
    // The row goes first: a row an older version of the app stored with a raised version
    // would otherwise stay over the server's.
    await db.transaction(() async {
      await db.personalDao.restoreNotificationPreference(
        target.kind,
        target.id,
        null,
      );
      await db.personalDao.restoreNotificationPreference(
        target.kind,
        target.id,
        server,
      );
    });
  }

  /// Puts the local quiet hours rules back to the server's list after the refused [e]; a rule
  /// whose create still waits in the outbox keeps its local row.
  static Future<void> _restoreRules(
    ApiClient api,
    LocalDatabase db,
    OutboxEntry e,
  ) async {
    final items =
        (await api.getPreferencesApi().listMyQuietHours()).data!.items;
    final waiting = {
      for (final other in await db.outboxDao.allEntries())
        if (other.id != e.id &&
            other.kind == createQuietHoursRule &&
            !other.state.isFinal)
          other.id,
    };
    await _replaceRules(db, _rules(api, items), keep: waiting);
  }

  /// Replaces the stored quiet hours rules with the server's [rules] in one transaction; the
  /// local rules of the IDs [keep] (creates that still wait) stay.
  static Future<void> _replaceRules(
    LocalDatabase db,
    List<QuietHours> rules, {
    Set<String> keep = const {},
  }) => db.transaction(() async {
    for (final local in await db.personalDao.quietHours()) {
      if (!keep.contains(local.id.value)) {
        await db.personalDao.deleteQuietHours(local.id);
      }
    }
    for (final rule in rules) {
      await db.personalDao.upsertQuietHoursIfNewer(rule);
    }
  });

  static List<NotificationPreference> _preferences(
    ApiClient api,
    Iterable<wire.NotificationPreference> items,
  ) => [
    for (final p in items)
      if (api.serializers.serializeWith(
            wire.NotificationPreference.serializer,
            p,
          )
          case final Map<Object?, Object?> json)
        preferenceFromJson(json.cast<String, Object?>()),
  ];

  static List<QuietHours> _rules(
    ApiClient api,
    Iterable<wire.QuietHoursRule> items,
  ) => [
    for (final r in items)
      if (api.serializers.serializeWith(wire.QuietHoursRule.serializer, r)
          case final Map<Object?, Object?> json)
        quietHoursFromJson(json.cast<String, Object?>()),
  ];

  static Future<void> _storeRule(
    ApiClient api,
    LocalDatabase db,
    wire.QuietHoursRule rule,
  ) async {
    for (final r in _rules(api, [rule])) {
      await db.personalDao.upsertQuietHoursIfNewer(r);
    }
  }

  static const Set<String> _preferenceWrites = {
    putNotificationPreference,
    deleteNotificationPreference,
  };

  static const Set<String> _ruleWrites = {
    putQuietHoursRule,
    deleteQuietHoursRule,
  };

  static String _targetKey(Map<String, Object?> json) =>
      NotificationTarget.fromJson(json).key;

  static String _targetOf(OutboxEntry e) =>
      _targetKey(decodePayload(e.payload));

  static String? _ruleOf(OutboxEntry e) =>
      QuietHoursRuleIdPayload.fromJson(decodePayload(e.payload)).ruleId;
}

/// The target of a level: the members `target_kind` and `target_id` of the payloads of
/// `putNotificationPreference` and `deleteNotificationPreference`.
final class NotificationTarget {
  /// Creates the target [kind] [id].
  const NotificationTarget(this.kind, this.id);

  /// Reads the target members of [json].
  factory NotificationTarget.fromJson(Map<String, Object?> json) =>
      NotificationTarget(
        NotificationTargetKind.fromCode(member<String>(json, 'target_kind')),
        member<String>(json, 'target_id'),
      );

  /// The kind of the target.
  final NotificationTargetKind kind;

  /// The ID of the target.
  final String id;

  /// The key of the target's lane and of its later writes: `<kind>:<id>`.
  String get key => '${kind.code}:$id';

  /// The target members.
  Map<String, Object?> toJson() => {'target_kind': kind.code, 'target_id': id};
}

/// The payload of `putNotificationPreference`: the [target], its [level] and [mutedUntil].
final class PutNotificationPreferencePayload extends OpPayload {
  /// Creates the payload.
  const PutNotificationPreferencePayload(
    this.target,
    this.level, {
    this.mutedUntil,
  });

  /// Reads the stored payload [json].
  factory PutNotificationPreferencePayload.fromJson(Map<String, Object?> json) {
    final until = optionalMember<String>(json, 'muted_until');
    return PutNotificationPreferencePayload(
      NotificationTarget.fromJson(json),
      NotificationLevel.fromCode(member<String>(json, 'level')),
      mutedUntil: until == null ? null : DateTime.parse(until),
    );
  }

  /// The target.
  final NotificationTarget target;

  /// The level.
  final NotificationLevel level;

  /// The end of a mute (UTC), or null.
  final DateTime? mutedUntil;

  @override
  String get kind => NotifyOps.putNotificationPreference;

  @override
  Map<String, Object?> toJson() => {
    ...target.toJson(),
    'level': level.code,
    'muted_until': ?mutedUntil?.toUtc().toIso8601String(),
  };
}

/// The payload of `deleteNotificationPreference`: the [target] that inherits again.
final class DeleteNotificationPreferencePayload extends OpPayload {
  /// Creates the payload.
  const DeleteNotificationPreferencePayload(this.target);

  /// Reads the stored payload [json].
  factory DeleteNotificationPreferencePayload.fromJson(
    Map<String, Object?> json,
  ) => DeleteNotificationPreferencePayload(NotificationTarget.fromJson(json));

  /// The target.
  final NotificationTarget target;

  @override
  String get kind => NotifyOps.deleteNotificationPreference;

  @override
  Map<String, Object?> toJson() => target.toJson();
}

/// The fields of a quiet hours rule in the payloads of its create and its edit.
final class QuietHoursFields {
  /// Creates the fields.
  const QuietHoursFields({
    required this.weekdays,
    required this.startLocal,
    required this.endLocal,
    required this.enabled,
    this.timeZone,
  });

  /// The fields of [rule].
  factory QuietHoursFields.of(QuietHours rule) => QuietHoursFields(
    weekdays: rule.weekdays,
    startLocal: rule.startLocal,
    endLocal: rule.endLocal,
    timeZone: rule.timeZone,
    enabled: rule.enabled,
  );

  /// Reads the fields of [json]; an absent `enabled` is true.
  factory QuietHoursFields.fromJson(Map<String, Object?> json) =>
      QuietHoursFields(
        weekdays: member<int>(json, 'weekdays'),
        startLocal: member<String>(json, 'start_local'),
        endLocal: member<String>(json, 'end_local'),
        timeZone: optionalMember<String>(json, 'time_zone'),
        enabled: json['enabled'] != false,
      );

  /// The weekday mask, bit 0 on Monday.
  final int weekdays;

  /// The start, `HH:MM`.
  final String startLocal;

  /// The end, `HH:MM`.
  final String endLocal;

  /// The time zone, or null for the person's.
  final String? timeZone;

  /// Whether the rule applies.
  final bool enabled;

  /// The fields as members of a payload.
  Map<String, Object?> toJson() => {
    'weekdays': weekdays,
    'start_local': startLocal,
    'end_local': endLocal,
    'time_zone': ?timeZone,
    'enabled': enabled,
  };

  /// The API body of the fields.
  wire.QuietHoursRuleInput input() => wire.QuietHoursRuleInput(
    (b) => b
      ..weekdays = weekdays
      ..startLocal = startLocal
      ..endLocal = endLocal
      ..timeZone = timeZone
      ..enabled = enabled,
  );

  /// The rule [id] at [version] with these fields.
  QuietHours rule(QuietHoursId id, ResourceVersion version) => QuietHours(
    id: id,
    weekdays: weekdays,
    startLocal: startLocal,
    endLocal: endLocal,
    timeZone: timeZone,
    enabled: enabled,
    version: version,
  );
}

/// The payload of `createQuietHoursRule`: the [localId] of the rule shown meanwhile (the
/// entry's ID) and its [fields].
final class CreateQuietHoursRulePayload extends OpPayload {
  /// Creates the payload.
  const CreateQuietHoursRulePayload(this.localId, this.fields);

  /// Reads the stored payload [json].
  factory CreateQuietHoursRulePayload.fromJson(Map<String, Object?> json) =>
      CreateQuietHoursRulePayload(
        member<String>(json, 'local_id'),
        QuietHoursFields.fromJson(json),
      );

  /// The local ID of the rule.
  final String localId;

  /// The fields.
  final QuietHoursFields fields;

  @override
  String get kind => NotifyOps.createQuietHoursRule;

  @override
  Map<String, Object?> toJson() => {'local_id': localId, ...fields.toJson()};
}

/// The payload of `deleteQuietHoursRule`: the [ruleId], null while the rule's create waits
/// (the outbox fills it from the create's result `rule_id`, D-M4-15-6).
base class QuietHoursRuleIdPayload extends OpPayload {
  /// Creates the payload.
  const QuietHoursRuleIdPayload(this.ruleId);

  /// Reads the stored payload [json].
  factory QuietHoursRuleIdPayload.fromJson(Map<String, Object?> json) =>
      QuietHoursRuleIdPayload(optionalMember<String>(json, ruleIdKey));

  /// The member the outbox fills from the result of the rule's create.
  static const String ruleIdKey = 'rule_id';

  /// The server's ID of the rule, or null while its create waits.
  final String? ruleId;

  /// The rule ID; throws a [StateError] while the outbox has not filled it.
  String requireRuleId() =>
      ruleId ?? (throw StateError('member $ruleIdKey is missing'));

  @override
  String get kind => NotifyOps.deleteQuietHoursRule;

  @override
  Map<String, Object?> toJson() => {ruleIdKey: ruleId};
}

/// The payload of `putQuietHoursRule`: the [ruleId] as for the delete and the new [fields].
final class PutQuietHoursRulePayload extends QuietHoursRuleIdPayload {
  /// Creates the payload.
  const PutQuietHoursRulePayload(super.ruleId, this.fields);

  /// Reads the stored payload [json].
  factory PutQuietHoursRulePayload.fromJson(Map<String, Object?> json) =>
      PutQuietHoursRulePayload(
        optionalMember<String>(json, QuietHoursRuleIdPayload.ruleIdKey),
        QuietHoursFields.fromJson(json),
      );

  /// The fields.
  final QuietHoursFields fields;

  @override
  String get kind => NotifyOps.putQuietHoursRule;

  @override
  Map<String, Object?> toJson() => {...super.toJson(), ...fields.toJson()};
}

/// Writes the notification settings: the local row changes at once, the write goes through
/// the outbox and reaches the person's other devices as `notification_pref.updated` or
/// `quiet_hours.updated` (04 14; brief M4-33 Design note 2).
///
/// Example:
/// ```dart
/// final writer = NotifyWriter(engine, db, ids.next);
/// await writer.setLevel(NotificationTargetKind.channel, general, NotificationLevel.mute);
/// await writer.inherit(NotificationTargetKind.channel, general);
/// ```
final class NotifyWriter {
  /// Creates the writer over the outbox of the engine and the local database; the third
  /// argument gives the local ID of a new quiet hours rule (a UUIDv7, also the ID of its
  /// entry).
  NotifyWriter(this._engine, this._db, this._newId);

  final SyncEngine _engine;
  final LocalDatabase _db;
  final String Function() _newId;

  Future<NotificationPreference?> _own(
    NotificationTargetKind kind,
    String id,
  ) async => (await _db.personalDao.notificationPreferences())
      .where((p) => p.targetKind == kind && p.targetId == id)
      .firstOrNull;

  /// Sets the own [level] of target [kind] [id], muted until [mutedUntil] when given (the row
  /// applies [level] again after it, 13 3.1). Nothing happens when the row holds exactly
  /// this already. The local row keeps its version ([OptimisticWrite]).
  Future<void> setLevel(
    NotificationTargetKind kind,
    String id,
    NotificationLevel level, {
    DateTime? mutedUntil,
  }) async {
    final stored = await _own(kind, id);
    final until = mutedUntil?.toUtc();
    if (stored != null &&
        stored.level == level &&
        stored.mutedUntil?.toUtc() == until) {
      return;
    }
    await OptimisticWrite.write(
      _engine,
      local: () => _db.personalDao.putNotificationPreferenceLocally(
        kind,
        id,
        level,
        mutedUntil: until,
      ),
      request: PutNotificationPreferencePayload(
        NotificationTarget(kind, id),
        level,
        mutedUntil: until,
      ).request(),
    );
  }

  /// Deletes the own level of target [kind] [id], so it inherits again (13 3.1); nothing
  /// happens without an own row.
  Future<void> inherit(NotificationTargetKind kind, String id) async {
    final stored = await _own(kind, id);
    if (stored == null) return;
    await OptimisticWrite.write(
      _engine,
      local: () =>
          _db.personalDao.restoreNotificationPreference(kind, id, null),
      request: DeleteNotificationPreferencePayload(NotificationTarget(kind, id))
          .request(),
    );
  }

  /// Adds the quiet hours [rule] (its ID and version are ignored): stored at once under a
  /// new local ID, sent as `createQuietHoursRule`. Returns the local ID.
  Future<QuietHoursId> addQuietHours(QuietHours rule) async {
    final id = QuietHoursId.parse(_newId());
    final fields = QuietHoursFields.of(rule);
    await OptimisticWrite.write(
      _engine,
      local: () => _db.personalDao.upsertQuietHoursIfNewer(
        fields.rule(id, const ResourceVersion(1)),
      ),
      request: CreateQuietHoursRulePayload(
        id.value,
        fields,
      ).request(id: id.value),
    );
    return id;
  }

  /// Replaces the stored rule of the same ID with [rule]; nothing happens when the rule is
  /// gone or unchanged. The local row keeps its version ([OptimisticWrite]).
  Future<void> putQuietHours(QuietHours rule) async {
    final stored = (await _db.personalDao.quietHours())
        .where((r) => r.id == rule.id)
        .firstOrNull;
    final fields = QuietHoursFields.of(rule);
    if (stored == null ||
        jsonEncode(QuietHoursFields.of(stored).toJson()) ==
            jsonEncode(fields.toJson())) {
      return;
    }
    final create = await _waitingCreate(rule.id);
    await OptimisticWrite.write(
      _engine,
      local: () => _db.personalDao.putQuietHoursLocally(
        fields.rule(rule.id, stored.version),
      ),
      request: PutQuietHoursRulePayload(
        create == null ? rule.id.value : null,
        fields,
      ).request(dependsOn: [?create]),
    );
  }

  /// Deletes the rule [id]: a create that was never sent is dropped from the outbox, else the
  /// delete goes out (after its create, when that still waits).
  Future<void> deleteQuietHours(QuietHoursId id) async {
    await _db.personalDao.deleteQuietHours(id);
    final create = await _db.outboxDao.byId(id.value);
    if (create != null &&
        create.kind == NotifyOps.createQuietHoursRule &&
        !create.state.isFinal &&
        create.attempts == 0) {
      await _engine.outbox.discard(create.id);
      return;
    }
    final waiting = await _waitingCreate(id);
    await _engine.outbox.enqueue(
      QuietHoursRuleIdPayload(waiting == null ? id.value : null)
          .request(dependsOn: [?waiting]),
    );
  }

  /// The ID of the create entry of the local rule [id] while it is not confirmed.
  Future<String?> _waitingCreate(QuietHoursId id) async {
    final entry = await _db.outboxDao.byId(id.value);
    return entry != null &&
            entry.kind == NotifyOps.createQuietHoursRule &&
            entry.state != OutboxState.confirmed
        ? entry.id
        : null;
  }

  /// Loads the person's levels and quiet hours from the server and stores them; a target or
  /// rule no write waits for takes the server's row (also one of the same version, which puts
  /// back a local write the server never took), and a local row the server no longer lists
  /// goes. The snapshot carries neither (04 6.3), so a device that signs in learns them here
  /// and from the events after it.
  ///
  /// Throws the `DioException` of a failed request; the stored rows stay.
  Future<void> refresh(ApiClient api) async {
    final prefs = api.getPreferencesApi();
    final levels = await NotifyOps.allPreferences(api);
    final rules = (await prefs.listMyQuietHours()).data!.items;
    final pending = [
      for (final e in await _db.outboxDao.allEntries())
        if (!e.state.isFinal) e,
    ];
    final busyTargets = {
      for (final e in pending)
        if (e.kind == NotifyOps.putNotificationPreference ||
            e.kind == NotifyOps.deleteNotificationPreference)
          NotifyOps._targetOf(e),
    };
    final quietBusy = pending.any(
      (e) =>
          e.kind == NotifyOps.createQuietHoursRule ||
          e.kind == NotifyOps.putQuietHoursRule ||
          e.kind == NotifyOps.deleteQuietHoursRule,
    );
    final listed = <String, NotificationPreference>{
      for (final pref in NotifyOps._preferences(api, levels))
        NotificationTarget(pref.targetKind, pref.targetId).key: pref,
    };
    for (final MapEntry(:key, value: pref) in listed.entries) {
      if (busyTargets.contains(key)) continue;
      await _db.personalDao.restoreNotificationPreference(
        pref.targetKind,
        pref.targetId,
        pref,
      );
    }
    for (final stored in await _db.personalDao.notificationPreferences()) {
      final key = NotificationTarget(stored.targetKind, stored.targetId).key;
      if (listed.containsKey(key) || busyTargets.contains(key)) continue;
      await _db.personalDao.restoreNotificationPreference(
        stored.targetKind,
        stored.targetId,
        null,
      );
    }
    // While a rule write waits the next `quiet_hours.updated` brings the list; nothing here.
    if (quietBusy) return;
    await NotifyOps._replaceRules(_db, NotifyOps._rules(api, rules));
  }
}
