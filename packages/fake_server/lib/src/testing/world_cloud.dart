// SPDX-License-Identifier: Apache-2.0

part of 'world.dart';

/// The state of the cloud agents (28 16, 17) behind `rest/cloud_handlers.dart`. The fake has no
/// report operation: a test puts in what the local services would have reported.
///
/// Example:
/// ```dart
/// final account = world.cloud.addAccount(label: 'Account A', fiveHour: 42);
/// world.cloud.addSession(state: 'working', runState: 'running', accountId: account);
/// ```
final class FakeCloud {
  /// Creates the state of [_world].
  FakeCloud(this._world);

  final FakeWorld _world;

  /// Whether the server knows the operations; false plays a server before stage CA.
  bool offered = true;

  /// The API `CloudSettings`.
  late final JsonMap settings = {
    'starts_paused': false,
    'default_place': 'local',
    'max_sessions_per_account': 15,
    'version': 1,
    'updated_at': _world.stamp(),
  };

  /// The accounts (API `CloudAccount`) by ID.
  final Map<String, JsonMap> accounts = {};

  /// The hours of an account (API `CloudUsageHour`) by account ID.
  final Map<String, List<JsonMap>> usage = {};

  /// The cloud sessions (API `CloudSession`) by ID, oldest first.
  final Map<String, JsonMap> sessions = {};

  /// The log (API `CloudLogEntry`), oldest first.
  final List<JsonMap> log = [];

  /// The own switches (API `CloudPlaceSetting`) by channel or thread ID.
  final Map<String, JsonMap> places = {};

  /// The apps with the scope `cloud:report` (API `App`) by ID.
  final Map<String, JsonMap> services = {};

  /// The access keys (API `ApiToken`) of [services] by app ID, newest first.
  final Map<String, List<JsonMap>> serviceTokens = {};

  /// Adds an account; without [fiveHour] and [sevenDay] it has no reading. Returns its ID.
  String addAccount({
    required String label,
    bool cloudEnabled = true,
    String localLogin = 'none',
    bool paused = false,
    int? fiveHour,
    int? sevenDay,
    DateTime? readAt,
    DateTime? fiveHourResetsAt,
    DateTime? sevenDayResetsAt,
    DateTime? loginExpiresAt,
  }) {
    final id = _world.nextId();
    JsonMap? window(int? percent, DateTime? resets) => percent == null
        ? null
        : {
            'used_percent': percent,
            if (resets != null) 'resets_at': _world.stamp(resets),
          };
    accounts[id] = {
      'id': id,
      'label': label,
      'cloud_enabled': cloudEnabled,
      'local_login': localLogin,
      'paused': paused,
      if (fiveHour != null || sevenDay != null || readAt != null)
        'usage': {
          'read_at': _world.stamp(readAt),
          'five_hour': ?window(fiveHour, fiveHourResetsAt),
          'seven_day': ?window(sevenDay, sevenDayResetsAt),
        },
      if (loginExpiresAt != null)
        'login_expires_at': _world.stamp(loginExpiresAt),
      'reported_at': _world.stamp(),
    };
    return id;
  }

  /// Adds a cloud session in [state] with the [runState] and [actor] of 28 10; returns its ID.
  String addSession({
    required String state,
    required String runState,
    String actor = 'nobody',
    String? threadId,
    String? accountId,
    String? branch,
    String? sessionRef,
    String? unclearMessageId,
    DateTime? since,
    DateTime? createdAt,
  }) {
    final id = _world.nextId();
    sessions[id] = {
      'id': id,
      'state': state,
      'run_state': runState,
      'actor': actor,
      'state_since': _world.stamp(since),
      'thread_id': ?threadId,
      'account_id': ?accountId,
      'branch': ?branch,
      'session_ref': ?sessionRef,
      'unclear_message_id': ?unclearMessageId,
      if (sessionRef != null) 'url': 'https://claude.ai/code/$sessionRef',
      'created_at': _world.stamp(createdAt ?? since),
      'reported_at': _world.stamp(),
    };
    return id;
  }

  /// Adds a log entry.
  void addLog({
    required String action,
    required String subject,
    required String code,
    String? subjectId,
    DateTime? at,
  }) => log.add({
    'id': _world.nextId(),
    'occurred_at': _world.stamp(at),
    'action': action,
    'subject': subject,
    'subject_id': ?subjectId,
    'code': code,
  });

  /// Adds an app that may report, with one access key last used at [lastSeen]; returns its ID.
  String addService({
    required String name,
    DateTime? lastSeen,
    DateTime? keyExpiresAt,
  }) {
    final id = _world.nextId();
    services[id] = {
      'id': id,
      'slug': 'service-${services.length + 1}',
      'display_name': name,
      'manifest': {
        'schema_version': 1,
        'slug': 'service-${services.length + 1}',
        'name': name,
        'description': 'Reports cloud agents.',
        'publisher': 'Example Ltd',
        'version': '1.0.0',
        'min_api_version': '0.1',
        'scopes': {
          'required': ['cloud:report'],
          'optional': <Object?>[],
        },
      },
      'manifest_version': '1.0.0',
      'installation': {
        'id': _world.nextId(),
        'granted_scopes': ['cloud:report'],
        'event_subscriptions': <Object?>[],
        'state': 'active',
        'installed_at': _world.stamp(),
      },
    };
    serviceTokens[id] = [
      {
        'id': _world.nextId(),
        'principal_id': id,
        'name': 'Key',
        'token_prefix': 'bothy_app_EXAMPL',
        'scopes': ['cloud:report'],
        if (keyExpiresAt != null) 'expires_at': _world.stamp(keyExpiresAt),
        'created_at': _world.stamp(),
        if (lastSeen != null) 'last_used_at': _world.stamp(lastSeen),
      },
    ];
    return id;
  }
}
