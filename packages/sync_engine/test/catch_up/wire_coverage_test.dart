// SPDX-License-Identifier: Apache-2.0

// Holds the hand-written mappers of `wire.dart` against the schemas of `docs/api/openapi.yaml`
// (finding architecture-13, AUD-PKG-Q10): the app decodes a stored REST answer and an event
// payload with `wire.dart`, next to the generated models of `api_client`. A member the contract
// gains must either reach a mapper or be named below as one the app does not keep, so a new
// field cannot be forgotten silently in the hand-written path.
//
// How: each mapper decodes an instance built from its schema (every member present, nested
// objects too) through a map that records which members were read; every member a mapper did not
// read and that is not listed in [notRead] fails the test, and so does a listed one it reads.

import 'dart:collection';
import 'dart:io';

import 'package:domain/domain.dart';
import 'package:sync_engine/src/wire.dart';
import 'package:test/test.dart';
import 'package:yaml/yaml.dart';

/// Members of a schema the app does not keep, as JSON pointers below the schema, each with why.
const notRead = <String, Map<String, String>>{
  'Thread': {'/deleted_at': _deleted},
  'Channel': {'/deleted_at': _deleted},
  'Space': {'/deleted_at': _deleted},
  'User': {
    '/status': _personRow,
    '/is_owner':
        'the owner flag of the caller comes from the snapshot (is_owner)',
    '/locale': _personRow,
    '/time_zone': _personRow,
    '/created_at': _personRow,
  },
  'AgentPresence': {
    '/agent_id':
        'the caller passes the agent id; the snapshot keys presence by it',
  },
  'Agent': {
    '/status': _adminAgent,
    '/adapter_kind':
        'read from the generated model by forum readiness and new project',
    '/credential_holder_id': _adminAgent,
    '/billing_mode_changed_at': _adminAgent,
    '/presence/runtime_version': _adminAgent,
    '/presence/last_heartbeat_at': _adminAgent,
    '/presence/billing_modes_supported': _adminAgent,
    '/presence/reported_tool_class': _adminAgent,
    '/presence/billing_mode_matches': _adminAgent,
    '/presence/rate_limit': _adminAgent,
    '/presence/run_slots': _adminAgent,
    '/presence/hosts_agents': _adminAgent,
    '/presence/billing_evidence': _adminAgent,
    '/presence/warnings': _adminAgent,
    '/presence/degraded_reasons': _adminAgent,
    '/operator_config': _adminAgent,
    '/hosted_by': _adminAgent,
  },
  'RunSummary': {
    '/stall_warned_at':
        'the stall hint reads the generated model of the live run lists; the stored run '
        'does not keep it',
  },
  'InstanceInfo': {
    '/telemetry_dashboard_url': _adminInstance,
    '/grafana_embed_url': _adminInstance,
    '/stats_time_zone': _adminInstance,
    '/voice_transcription_mode':
        'the transcript view reads the generated model when it needs it',
  },
};

const _deleted =
    'a deleted item is never stored (04 8.3 item 3); appliers read it through deletedAtOf';
const _personRow = 'the principal row keeps only name, handle, kind and avatar';
const _adminAgent =
    'operator data of the administration, read from the generated model by admin_ui';
const _adminInstance =
    'read from the generated model by the administration and the console';

/// The mappers under test by schema name.
final mappers = <String, void Function(Json)>{
  'Message': messageFromJson,
  'Component': (j) => componentFromJson(j, MessageId.parse(_uuid)),
  'File': fileFromJson,
  'Thread': threadFromJson,
  'Channel': channelFromJson,
  'Space': spaceFromJson,
  'SpaceView': spaceViewFromJson,
  'ChannelView': channelViewFromJson,
  'PrincipalRef': principalFromJson,
  'User': userFromJson,
  'AgentPresence': presenceFromJson,
  'Agent': agentFromJson,
  'RunSummary': runFromJson,
  'RunWake': wakeFromJson,
  'Command': commandFromJson,
  'InstanceInfo': instanceFromJson,
  'ReadState': readStateFromJson,
  'Draft': draftFromJson,
  'UserSetting': settingFromJson,
  'SidebarState': sidebarFromJson,
  'SidebarChannelState': sidebarChannelFromJson,
  'NotificationPreference': preferenceFromJson,
  'QuietHoursRule': quietHoursFromJson,
  'Snapshot': snapshotFromJson,
};

const _uuid = '01890a5d-ac96-774b-bcce-b302099a8057';

void main() {
  final api = _Api.load();

  for (final MapEntry(key: name, value: decode) in mappers.entries) {
    test('every member of $name reaches wire.dart or is named as not kept', () {
      final read = <String>{};
      final instance = api.instance(name, '', read);
      decode(instance);
      final members = api.members(name);
      final listed = notRead[name] ?? const {};
      final missing = [
        for (final m in members)
          if (!read.contains(m) && !listed.containsKey(m)) m,
      ];
      final stale = [
        for (final m in listed.keys)
          if (read.contains(m) || !members.contains(m)) m,
      ];
      expect(missing, isEmpty, reason: 'members of $name no mapper reads');
      expect(
        stale,
        isEmpty,
        reason: 'entries of notRead[$name] that are read or gone',
      );
    });
  }
}

/// A JSON object that records the pointer of every member read from it.
final class _Recording extends MapBase<String, Object?> {
  _Recording(this._inner, this._at, this._read);

  final Map<String, Object?> _inner;
  final String _at;
  final Set<String> _read;

  @override
  Object? operator [](Object? key) {
    if (key is String) _read.add('$_at/$key');
    return _inner[key];
  }

  @override
  bool containsKey(Object? key) {
    if (key is String) _read.add('$_at/$key');
    return _inner.containsKey(key);
  }

  @override
  void operator []=(String key, Object? value) => _inner[key] = value;

  @override
  void clear() => _inner.clear();

  @override
  Iterable<String> get keys => _inner.keys;

  @override
  Object? remove(Object? key) => _inner.remove(key);
}

/// The schemas of `docs/api/openapi.yaml`.
final class _Api {
  _Api(this._schemas);

  static _Api load() {
    var dir = Directory.current;
    while (!File('${dir.path}/docs/api/openapi.yaml').existsSync()) {
      final up = dir.parent;
      if (up.path == dir.path) {
        throw StateError('docs/api/openapi.yaml not found');
      }
      dir = up;
    }
    final doc = loadYaml(
      File('${dir.path}/docs/api/openapi.yaml').readAsStringSync(),
    );
    return _Api(
      ((doc as YamlMap)['components'] as YamlMap)['schemas'] as YamlMap,
    );
  }

  final YamlMap _schemas;

  /// Nested objects are built and checked down to this depth (a member of the top object is 1).
  static const _depth = 2;

  YamlMap _schema(String name) => _schemas[name] as YamlMap;

  YamlMap _resolve(YamlMap s) {
    final ref = s[r'$ref'];
    return ref is String ? _schema(ref.split('/').last) : s;
  }

  /// The properties of [s], with those of its `allOf` parts.
  Map<String, YamlMap> _properties(YamlMap s) {
    s = _resolve(s);
    return {
      for (final part in (s['allOf'] as YamlList?) ?? YamlList())
        ..._properties(part as YamlMap),
      for (final MapEntry(:key, :value)
          in ((s['properties'] as YamlMap?) ?? YamlMap()).entries)
        key as String: value as YamlMap,
    };
  }

  /// The pointers of every member of schema [name] down to [_depth].
  Set<String> members(String name) => {..._members(_schema(name), '', 1)};

  Iterable<String> _members(YamlMap s, String at, int depth) sync* {
    for (final MapEntry(:key, :value) in _properties(s).entries) {
      yield '$at/$key';
      final v = _resolve(value);
      if (depth < _depth && _isObject(v)) {
        yield* _members(v, '$at/$key', depth + 1);
      }
    }
  }

  bool _isObject(YamlMap s) =>
      s['type'] == 'object' || s['properties'] != null || s['allOf'] != null;

  /// An instance of schema [name] with every member present, recording reads into [read].
  Map<String, Object?> instance(String name, String at, Set<String> read) =>
      _object(_schema(name), at, read, 1);

  Map<String, Object?> _object(
    YamlMap s,
    String at,
    Set<String> read,
    int depth,
  ) {
    final out = <String, Object?>{};
    for (final MapEntry(:key, :value) in _properties(s).entries) {
      out[key] = _value(value, '$at/$key', read, depth);
    }
    return _Recording(out, at, read);
  }

  Object? _value(YamlMap s, String at, Set<String> read, int depth) {
    s = _resolve(s);
    final oneOf = s['oneOf'];
    if (oneOf is YamlList) {
      return _value(oneOf.first as YamlMap, at, read, depth);
    }
    if (_isObject(s)) {
      if (depth > _depth + 3) return const <String, Object?>{};
      return depth < _depth
          ? _object(s, at, read, depth + 1)
          : _object(s, at, <String>{}, depth + 1);
    }
    final e = s['enum'];
    if (e is YamlList) return e.first;
    return switch (s['type']) {
      'string' => switch (s['format']) {
        'uuid' => _uuid,
        'date-time' => '2026-01-01T00:00:00Z',
        _ => 'x',
      },
      'integer' || 'number' => 1,
      'boolean' => true,
      'array' => const <Object?>[],
      _ => null,
    };
  }
}
