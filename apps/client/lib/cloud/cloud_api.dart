// SPDX-License-Identifier: Apache-2.0

/// The REST side of the cloud agents in the apps (docs/spec/28-cloud-agents.md 16, 17): what an
/// owner reads and sets. There is no operation that adds, renews or removes an account; the server
/// has none.
library;

import 'package:api_client/api_client.dart';

/// One page of a list with the cursor of the next one, null on the last page.
typedef CloudPageOf<T> = ({List<T> items, String? next});

/// The first [pages] pages of a list, read with [read], and the cursor of the next one.
Future<CloudPageOf<T>> cloudPages<T>(
  int pages,
  Future<CloudPageOf<T>> Function(String? cursor) read,
) async {
  final items = <T>[];
  String? cursor;
  for (var i = 0; i < pages; i++) {
    final page = await read(cursor);
    items.addAll(page.items);
    cursor = page.next;
    if (cursor == null) break;
  }
  return (items: items, next: cursor);
}

/// Every page of [read], for a list whose end matters more than its length.
Future<List<T>> cloudAllPages<T>(
  Future<CloudPageOf<T>> Function(String? cursor) read,
) async {
  final items = <T>[];
  String? cursor;
  do {
    final page = await read(cursor);
    items.addAll(page.items);
    cursor = page.next;
  } while (cursor != null);
  return items;
}

/// One app that reports cloud agents: when it last used an access key and when that key expires.
typedef CloudServiceInfo = ({
  String name,

  /// Last use of an access key, some minutes coarse (`identity.last_active_granularity`), or
  /// null before the first use.
  DateTime? lastSeen,

  /// Whether a key exists that is not revoked.
  bool hasKey,

  /// When the key in use expires, or null when it never does or there is none.
  DateTime? keyExpiresAt,
});

/// An account as the pages show it: one account may serve cloud sessions and the computers of
/// the owner at the same time, so these are two facts.
typedef CloudAccountInfo = ({
  String id,
  String label,

  /// Whether it may take cloud sessions.
  bool cloudEnabled,
  CloudLocalLogin localLogin,

  /// Whether the owner paused it for new cloud sessions; the login of the computers stays.
  bool paused,
  CloudUsage? usage,
  DateTime? loginExpiresAt,
  DateTime reportedAt,
});

/// The one place that reads what an account is used for from the API.
CloudAccountInfo cloudAccountOf(CloudAccount a) => (
  id: a.id,
  label: a.label,
  cloudEnabled: a.cloudEnabled,
  localLogin: a.localLogin,
  paused: a.paused,
  usage: a.usage,
  loginExpiresAt: a.loginExpiresAt,
  reportedAt: a.reportedAt,
);

/// What a switch cloud or local belongs to.
enum CloudPlaceTarget {
  /// A channel, forums included.
  channel,

  /// A thread.
  thread,
}

/// The operations of the area Cloud. Every method throws the `DioException` of a refusal.
abstract interface class CloudPort {
  /// The wishes of the owner (`getCloudSettings`).
  Future<CloudSettings> settings();

  /// Stores [next] if the settings still have [version] (`putCloudSettings` with `If-Match`),
  /// else `412 version_conflict`.
  Future<CloudSettings> putSettings(CloudSettingsPut next, int version);

  /// The accounts (`listCloudAccounts`).
  Future<List<CloudAccountInfo>> accounts();

  /// Pauses or resumes [accountId] for new cloud sessions (`setCloudAccountPause`).
  Future<void> pauseAccount(String accountId, {required bool paused});

  /// The hours with a reading of [accountId] (`listCloudAccountUsage`).
  Future<List<CloudUsageHour>> usage(
    String accountId, {
    required DateTime from,
    required DateTime to,
  });

  /// One page of cloud sessions, newest first (`listCloudSessions`).
  Future<CloudPageOf<CloudSession>> sessions({
    String? cursor,
    bool? open,
    CloudActor? actor,
  });

  /// One cloud session (`getCloudSession`).
  Future<CloudSession> session(String id);

  /// Asks the service to stop the session [id] (`stopCloudSession`); a repetition is harmless.
  Future<void> stopSession(String id);

  /// Says whether the message [messageId] of the session [id] is sent again
  /// (`answerCloudSession`); `409 conflict` when the session no longer waits for it.
  Future<void> answerSession(
    String id, {
    required String messageId,
    required bool sendAgain,
  });

  /// One page of the log, newest first (`listCloudLog`).
  Future<CloudPageOf<CloudLogEntry>> log({String? cursor});

  /// The default place and every switch that is not inherited (`listCloudPlaces`, all pages).
  Future<({CloudPlaceValue defaultPlace, List<CloudPlaceSetting> items})>
  places();

  /// The switch of a channel or thread and the place that applies.
  Future<CloudPlace> place(CloudPlaceTarget target, String id);

  /// Sets the switch of a channel or thread.
  Future<CloudPlace> setPlace(
    CloudPlaceTarget target,
    String id,
    CloudPlacePut next,
  );

  /// The apps with the scope `cloud:report` and the use of their access keys (`listApps`,
  /// `listTokens`): the only sign of life of a service the server has.
  Future<List<CloudServiceInfo>> services();
}

/// [CloudPort] over the generated client of the signed-in session.
///
/// Example: `final cloud = ApiCloudPort(services.auth.api); await cloud.accounts();`
final class ApiCloudPort implements CloudPort {
  /// Creates the adapter over [_api].
  ApiCloudPort(this._api);

  final ApiClient _api;

  CloudApi get _cloud => _api.getCloudApi();

  @override
  Future<CloudSettings> settings() async =>
      (await _cloud.getCloudSettings()).data!;

  @override
  Future<CloudSettings> putSettings(CloudSettingsPut next, int version) async =>
      (await _cloud.putCloudSettings(
        ifMatch: '"$version"',
        cloudSettingsPut: next,
      )).data!;

  @override
  Future<List<CloudAccountInfo>> accounts() async => [
    for (final a in (await _cloud.listCloudAccounts()).data!.items)
      cloudAccountOf(a),
  ];

  @override
  Future<void> pauseAccount(String accountId, {required bool paused}) async {
    await _cloud.setCloudAccountPause(
      accountId: accountId,
      cloudAccountPausePut: CloudAccountPausePut((b) => b..paused = paused),
    );
  }

  @override
  Future<List<CloudUsageHour>> usage(
    String accountId, {
    required DateTime from,
    required DateTime to,
  }) async => (await _cloud.listCloudAccountUsage(
    accountId: accountId,
    from: from.toUtc(),
    to: to.toUtc(),
  )).data!.items.toList();

  @override
  Future<CloudPageOf<CloudSession>> sessions({
    String? cursor,
    bool? open,
    CloudActor? actor,
  }) async {
    final page = (await _cloud.listCloudSessions(
      cursor: cursor,
      open: open,
      actor: actor,
    )).data!;
    return (items: page.items.toList(), next: page.nextCursor);
  }

  @override
  Future<CloudSession> session(String id) async =>
      (await _cloud.getCloudSession(cloudSessionId: id)).data!;

  // Both name the wished state, so a repetition needs no key.
  @override
  Future<void> stopSession(String id) async {
    await _cloud.stopCloudSession(cloudSessionId: id);
  }

  @override
  Future<void> answerSession(
    String id, {
    required String messageId,
    required bool sendAgain,
  }) async {
    await _cloud.answerCloudSession(
      cloudSessionId: id,
      cloudSessionAnswer: CloudSessionAnswer(
        (b) => b
          ..messageId = messageId
          ..sendAgain = sendAgain,
      ),
    );
  }

  @override
  Future<CloudPageOf<CloudLogEntry>> log({String? cursor}) async {
    final page = (await _cloud.listCloudLog(cursor: cursor)).data!;
    return (items: page.items.toList(), next: page.nextCursor);
  }

  @override
  Future<({CloudPlaceValue defaultPlace, List<CloudPlaceSetting> items})>
  places() async {
    final items = <CloudPlaceSetting>[];
    String? cursor;
    while (true) {
      final page = (await _cloud.listCloudPlaces(cursor: cursor)).data!;
      items.addAll(page.items);
      cursor = page.nextCursor;
      if (cursor == null) {
        return (defaultPlace: page.defaultPlace, items: items);
      }
    }
  }

  @override
  Future<CloudPlace> place(CloudPlaceTarget target, String id) async =>
      switch (target) {
        CloudPlaceTarget.channel => await _cloud.getChannelCloudPlace(
          channelId: id,
        ),
        CloudPlaceTarget.thread => await _cloud.getThreadCloudPlace(
          threadId: id,
        ),
      }.data!;

  @override
  Future<CloudPlace> setPlace(
    CloudPlaceTarget target,
    String id,
    CloudPlacePut next,
  ) async => switch (target) {
    CloudPlaceTarget.channel => await _cloud.setChannelCloudPlace(
      channelId: id,
      cloudPlacePut: next,
    ),
    CloudPlaceTarget.thread => await _cloud.setThreadCloudPlace(
      threadId: id,
      cloudPlacePut: next,
    ),
  }.data!;

  @override
  Future<List<CloudServiceInfo>> services() async {
    final out = <CloudServiceInfo>[];
    String? cursor;
    do {
      final page = (await _api.getAppsApi().listApps(cursor: cursor)).data!;
      for (final app in page.items) {
        if (app.installation.grantedScopes.contains(
          AppScope.cloudColonReport,
        )) {
          out.add(_service(app.displayName, await _tokens(app.id)));
        }
      }
      cursor = page.nextCursor;
    } while (cursor != null);
    return out;
  }

  Future<List<ApiToken>> _tokens(String appId) async {
    final out = <ApiToken>[];
    String? cursor;
    do {
      final page = (await _api.getTokensApi().listTokens(
        principalId: appId,
        cursor: cursor,
      )).data!;
      out.addAll(page.items);
      cursor = page.nextCursor;
    } while (cursor != null);
    return out;
  }

  static CloudServiceInfo _service(String name, List<ApiToken> tokens) {
    // Before the first use of any key the newest one counts.
    int byUse(ApiToken a, ApiToken b) =>
        (b.lastUsedAt ?? b.createdAt).compareTo(a.lastUsedAt ?? a.createdAt);
    final used = [
      for (final t in tokens)
        if (t.lastUsedAt != null) t.lastUsedAt!,
    ]..sort();
    final valid = [
      for (final t in tokens)
        if (t.revokedAt == null) t,
    ]..sort(byUse);
    return (
      name: name,
      lastSeen: used.lastOrNull,
      hasKey: valid.isNotEmpty,
      keyExpiresAt: valid.firstOrNull?.expiresAt,
    );
  }
}
