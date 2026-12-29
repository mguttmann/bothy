// SPDX-License-Identifier: Apache-2.0

// The area Cloud in tests: a server in memory and the page over it. Every name is invented.

import 'dart:async';

import 'dart:io';

import 'package:api_client/api_client.dart';
import 'package:client/app/providers/ports.dart';
import 'package:client/app/router.dart';
import 'package:client/cloud/cloud_api.dart';
import 'package:client/cloud/cloud_bar_view.dart';
import 'package:client/cloud/cloud_page.dart';
import 'package:client/cloud/cloud_states.dart';
import 'package:client/cloud/providers.dart';
import 'package:client/settings/settings_providers.dart';
import 'package:design_system/design_system.dart' show dsDefaultAccent;
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:l10n/l10n.dart';

import '../support/fakes.dart';
import '../support/structure.dart' show uuid;

/// The time of the tests.
final DateTime cloudNow = DateTime.utc(2026, 10, 17, 9);

/// [cloudNow] minus [minutes].
DateTime ago(int minutes) => cloudNow.subtract(Duration(minutes: minutes));

/// The accounts, chats and sessions of the tests.
final String accountA = uuid(0xa1);
final String accountB = uuid(0xa2);
final String chatA = uuid(0x301);
final String chatB = uuid(0x302);

/// The message in doubt of a session in `message_unclear`.
const String messageId = '0123456789abcdef0123456789abcdef';

CloudAccountInfo account(
  String id,
  String label, {
  int? five,
  int? seven,
  DateTime? fiveResets,
  DateTime? loginExpiresAt,
  bool cloudEnabled = true,
  CloudLocalLogin localLogin = CloudLocalLogin.none,
  bool next = false,
  bool paused = false,
}) => (
  id: id,
  label: label,
  cloudEnabled: cloudEnabled,
  localLogin: localLogin,
  next: next,
  paused: paused,
  usage: five == null && seven == null
      ? null
      : CloudUsage((b) {
          b.readAt = ago(4);
          if (five != null) {
            b.fiveHour
              ..usedPercent = five
              ..resetsAt = fiveResets ?? cloudNow.add(const Duration(hours: 2));
          }
          if (seven != null) {
            b.sevenDay
              ..usedPercent = seven
              ..resetsAt = cloudNow.add(const Duration(days: 3));
          }
        }),
  loginExpiresAt: loginExpiresAt,
  reportedAt: ago(1),
);

CloudSession session(
  int n,
  CloudSessionState state, {
  String? thread,
  String? accountId,
  String? branch,
  String? url,
  int since = 5,
  int? created,
  CloudActor? actor,
  bool stopAsked = false,
  bool? sendAgain,
  bool dismissed = false,
  String? pullRequest,
}) => CloudSession(
  (b) => b
    ..id = uuid(0xc00 + n)
    ..state = state
    ..runState = cloudStates[state]?.runState ?? CloudRunState.running
    ..actor = actor ?? cloudStates[state]?.actor ?? CloudActor.nobody
    ..stateSince = ago(since)
    ..threadId = thread
    ..accountId = accountId
    ..branch = branch
    ..url = url
    ..stopRequestedAt = stopAsked ? ago(0) : null
    ..unclearMessageId = state == CloudSessionState.messageUnclear
        ? messageId
        : null
    ..sendAgain = sendAgain
    ..dismissedAt = dismissed ? ago(0) : null
    ..pullRequestUrl = pullRequest
    ..createdAt = ago(created ?? since)
    ..reportedAt = ago(1),
);

/// The next account task of the tests: [n] makes the ID.
CloudAccountTask accountTask(
  int n,
  CloudAccountTaskKind kind,
  CloudAccountTaskState state, {
  String? accountId,
  String? label,
  String? code,
  String? link,
  DateTime? until,
  String? serviceId,
  bool answerReady = false,
  int updated = 1,
}) => CloudAccountTask(
  (b) => b
    ..id = uuid(0xf00 + n)
    ..kind = kind
    ..accountId = accountId
    ..label = label
    ..state = state
    ..code = code
    ..serviceId = serviceId
    ..link = link
    ..linkExpiresAt = link == null
        ? null
        : until ?? cloudNow.add(const Duration(minutes: 9))
    ..answerReady = answerReady
    ..createdAt = ago(updated)
    ..expiresAt = cloudNow.add(const Duration(minutes: 30))
    ..updatedAt = ago(updated),
);

/// What a service says about itself.
CloudServiceState serviceState({
  int n = 1,
  String? version = '1.4.0',
  int? interval = 60,
  int reported = 1,
  List<(String, String?)> alerts = const [],
}) => CloudServiceState(
  (b) => b
    ..id = uuid(0x900 + n)
    ..version = version
    ..reportIntervalSeconds = interval
    ..reportedAt = ago(reported)
    ..alerts.addAll([
      for (final (code, account) in alerts)
        CloudAlert(
          (b) => b
            ..code = code
            ..accountId = account
            ..since = ago(20),
        ),
    ]),
);

CloudSettings wishes({
  bool paused = false,
  CloudPlaceValue place = CloudPlaceValue.local,
  int version = 1,
  int? maxSessions,
  int perAccount = 15,
}) => CloudSettings(
  (b) => b
    ..startsPaused = paused
    ..defaultPlace = place
    ..maxSessions = maxSessions
    ..maxSessionsPerAccount = perAccount
    ..version = version
    ..updatedAt = ago(60),
);

/// A refusal as the client reports it.
DioException refusal(int status, String code, {String? reason}) => DioException(
  requestOptions: RequestOptions(path: '/cloud'),
  error: ApiProblem(status: status, code: code, reason: reason),
  type: DioExceptionType.badResponse,
);

/// No answer from the server.
DioException offline() => DioException(
  requestOptions: RequestOptions(path: '/cloud'),
  type: DioExceptionType.connectionError,
);

/// A server in memory with the rules the pages rely on: filters, pages, `If-Match`.
class MemoryCloud implements CloudPort {
  CloudSettings current = wishes();
  List<CloudAccountInfo> accountList = [];
  List<CloudSession> sessionList = [];
  List<CloudLogEntry> logList = [];
  List<CloudUsageHour> hours = [];
  List<CloudServiceInfo> serviceList = [];
  List<CloudServiceState> stateList = [];
  List<CloudAccountTask> taskList = [];

  /// The wishes and codes that arrived, with the text of the confirmation.
  final List<String> asked = [];
  final List<String> codes = [];

  /// Thrown by the next wish about an account or code.
  Object? refused;
  final Map<String, CloudPlaceSetting> placeMap = {};

  /// The items per page.
  int pageSize = 50;

  /// Thrown by every read while set.
  Object? failure;

  /// Holds back the accounts and their pause while set; [failure] counts from when it opens.
  Completer<void>? gate;

  /// Runs before the next `putSettings` checks the version.
  void Function()? beforePut;

  /// How often a page was read, by operation.
  final Map<String, int> reads = {};

  void _read(String name) {
    reads[name] = (reads[name] ?? 0) + 1;
    final error = failure;
    if (error != null) throw error;
  }

  CloudPageOf<T> _page<T>(List<T> all, String? cursor) {
    final from = int.parse(cursor ?? '0');
    final to = from + pageSize;
    return (
      items: all.skip(from).take(pageSize).toList(),
      next: to < all.length ? '$to' : null,
    );
  }

  @override
  Future<CloudSettings> settings() async {
    _read('settings');
    return current;
  }

  @override
  Future<CloudSettings> putSettings(CloudSettingsPut next, int version) async {
    beforePut?.call();
    beforePut = null;
    if (version != current.version) throw refusal(412, 'version_conflict');
    return current = CloudSettings(
      (b) => b
        ..startsPaused = next.startsPaused
        ..defaultPlace = next.defaultPlace
        ..maxSessions = next.maxSessions
        ..maxSessionsPerAccount = next.maxSessionsPerAccount ?? 15
        ..maxOrdersPerRun = next.maxOrdersPerRun
        ..maxOrdersPerDay = next.maxOrdersPerDay
        ..version = version + 1
        ..updatedAt = cloudNow,
    );
  }

  @override
  Future<List<CloudAccountInfo>> accounts() async {
    await gate?.future;
    _read('accounts');
    return accountList;
  }

  @override
  Future<void> pauseAccount(String id, {required bool paused}) async {
    await gate?.future;
    if (failure case final failure?) throw failure;
    accountList = [
      for (final a in accountList)
        a.id != id
            ? a
            : (
                id: a.id,
                label: a.label,
                cloudEnabled: a.cloudEnabled,
                localLogin: a.localLogin,
                next: a.next,
                paused: paused,
                usage: a.usage,
                loginExpiresAt: a.loginExpiresAt,
                reportedAt: a.reportedAt,
              ),
    ];
  }

  @override
  Future<List<CloudUsageHour>> usage(
    String accountId, {
    required DateTime from,
    required DateTime to,
  }) async => hours;

  @override
  Future<CloudPageOf<CloudSession>> sessions({
    String? cursor,
    bool? open,
    CloudActor? actor,
  }) async {
    _read('sessions');
    return _page([
      for (final s in sessionList)
        if ((open == null ||
                open ==
                    (s.runState == CloudRunState.queued ||
                        s.runState == CloudRunState.running)) &&
            (actor == null || s.actor == actor))
          s,
    ], cursor);
  }

  @override
  Future<CloudSession> session(String id) async {
    _read('session');
    return sessionList.firstWhere(
      (s) => s.id == id,
      orElse: () => throw refusal(404, 'not_found'),
    );
  }

  void _change(String id, void Function(CloudSessionBuilder b) change) =>
      sessionList = [
        for (final s in sessionList) s.id == id ? s.rebuild(change) : s,
      ];

  @override
  Future<void> stopSession(String id) async =>
      _change(id, (b) => b..stopRequestedAt = cloudNow);

  @override
  Future<void> answerSession(
    String id, {
    required String messageId,
    required bool sendAgain,
  }) async {
    final now = sessionList.firstWhere((s) => s.id == id);
    if (now.unclearMessageId != messageId) {
      throw refusal(409, 'conflict', reason: 'message_not_unclear');
    }
    _change(id, (b) => b..sendAgain = sendAgain);
  }

  void _dismiss(CloudSession seen) {
    final now = sessionList.firstWhere((s) => s.id == seen.id);
    if (cloudSessionOpen(now)) {
      throw refusal(409, 'conflict', reason: 'session_open');
    }
    if (now.stateSince != seen.stateSince) {
      throw refusal(409, 'conflict', reason: 'state_changed');
    }
    _change(
      seen.id,
      (b) => b
        ..dismissedAt = cloudNow
        ..actor = CloudActor.nobody,
    );
  }

  @override
  Future<void> dismissSession(CloudSession session) async => _dismiss(session);

  @override
  Future<int> dismissSessions(List<CloudSession> sessions) async {
    if (failure case final failure?) throw failure;
    var left = 0;
    for (final s in sessions) {
      try {
        _dismiss(s);
      } on DioException {
        left++;
      }
    }
    return left;
  }

  @override
  Future<List<CloudAccountTask>> accountTasks() async {
    _read('tasks');
    return taskList;
  }

  @override
  Future<void> startAccountTask(
    CloudAccountTaskKind kind, {
    String? accountId,
    String? label,
    required String purpose,
  }) async {
    final error = refused;
    refused = null;
    if (error != null) throw error;
    asked.add(purpose);
    taskList = [
      accountTask(
        taskList.length + 1,
        kind,
        CloudAccountTaskState.waiting,
        accountId: accountId,
        label: label,
      ),
      ...taskList,
    ];
  }

  /// Changes the newest task, as the service does.
  void moveTask(void Function(CloudAccountTaskBuilder b) change) =>
      taskList = [taskList.first.rebuild(change), ...taskList.skip(1)];

  @override
  Future<void> answerAccountTask(
    String taskId,
    String code, {
    required String purpose,
  }) async {
    final error = refused;
    refused = null;
    if (error != null) throw error;
    codes.add(code);
    moveTask((b) => b..answerReady = true);
  }

  @override
  Future<List<CloudServiceState>> serviceStates() async {
    _read('serviceStates');
    return stateList;
  }

  @override
  Future<CloudPageOf<CloudLogEntry>> log({
    String? cursor,
    String? subjectId,
  }) async {
    _read('log');
    return _page([
      for (final e in logList)
        if (subjectId == null || subjectId == e.subjectId) e,
    ], cursor);
  }

  @override
  Future<({CloudPlaceValue defaultPlace, List<CloudPlaceSetting> items})>
  places() async {
    _read('places');
    return (defaultPlace: current.defaultPlace, items: [...placeMap.values]);
  }

  @override
  Future<CloudPlace> place(CloudPlaceTarget target, String id) async {
    _read('place');
    final own = placeMap[id];
    return CloudPlace(
      (b) => b
        ..channelId = target == CloudPlaceTarget.channel ? id : null
        ..threadId = target == CloudPlaceTarget.thread ? id : null
        ..place = own == null
            ? CloudPlaceChoice.inherit
            : CloudPlaceChoice.valueOf(own.place.name)
        ..reason = own?.reason
        ..effective = own?.place ?? current.defaultPlace
        ..source_ = own == null
            ? CloudPlaceSource.default_
            : CloudPlaceSource.valueOf(target.name),
    );
  }

  @override
  Future<CloudPlace> setPlace(
    CloudPlaceTarget target,
    String id,
    CloudPlacePut next,
  ) async {
    if (failure case final error?) throw error;
    if (next.place == CloudPlaceChoice.inherit) {
      placeMap.remove(id);
    } else {
      placeMap[id] = CloudPlaceSetting(
        (b) => b
          ..channelId = target == CloudPlaceTarget.channel ? id : null
          ..threadId = target == CloudPlaceTarget.thread ? id : null
          ..place = CloudPlaceValue.valueOf(next.place.name)
          ..reason = next.reason
          ..updatedAt = cloudNow,
      );
    }
    return place(target, id);
  }

  @override
  Future<List<CloudServiceInfo>> services() async {
    _read('services');
    return serviceList;
  }
}

CloudLogEntry logEntry(
  int n,
  CloudLogAction action,
  CloudLogSubject subject,
  String code, {
  String? subjectId,
  int minutes = 1,
}) => CloudLogEntry(
  (b) => b
    ..id = uuid(0xe00 + n)
    ..occurredAt = ago(minutes)
    ..action = action
    ..subject = subject
    ..subjectId = subjectId
    ..code = code,
);

/// The overrides of a signed-in owner whose server is [cloud].
List<Override> cloudOverrides(
  CloudPort cloud, {
  bool available = true,
  String platform = 'macos',
  RecordingBrowser? browser,
}) => [
  appPortsProvider.overrideWithValue(
    testPorts(
      dataRoot: Directory.systemTemp,
      clock: TestClock(cloudNow),
      platform: platform,
      browser: browser,
    ),
  ),
  personTimeZoneProvider.overrideWithValue('UTC'),
  cloudPortProvider.overrideWithValue(cloud),
  cloudAvailableProvider.overrideWith((ref) async => available),
  cloudChatTitleProvider(chatA).overrideWith((ref) async => 'Release notes'),
  cloudChatTitleProvider(chatB).overrideWith((ref) async => 'Printer setup'),
];

/// The page at [path] over [cloud].
Widget cloudScene(
  CloudPort cloud, {
  String path = cloudPath,
  bool phone = false,
}) => ProviderScope(
  overrides: cloudOverrides(cloud, platform: phone ? 'ios' : 'macos'),
  child: CloudPage(
    location: parseLocation(Uri.parse(path)) as CloudLocation,
    notFound: const Text('not found'),
    phone: phone,
  ),
);

/// A server with something of everything: one session that needs the owner, two that work, one
/// that waits, two accounts, one without a reading, and a sign-in that waits for its code.
MemoryCloud busyCloud() => MemoryCloud()
  ..accountList = [
    account(
      accountA,
      'Account A',
      five: 42,
      seven: 81,
      loginExpiresAt: cloudNow.add(const Duration(days: 40)),
      localLogin: CloudLocalLogin.active,
    ),
    account(
      accountB,
      'Account B',
      seven: 17,
      localLogin: CloudLocalLogin.available,
      next: true,
    ),
  ]
  ..taskList = [
    accountTask(
      1,
      CloudAccountTaskKind.signIn,
      CloudAccountTaskState.link,
      accountId: accountA,
      link: 'https://login.example.com/start',
    ),
  ]
  ..sessionList = [
    session(
      1,
      CloudSessionState.working,
      thread: chatA,
      accountId: accountA,
      branch: 'feat/release-notes',
      url: 'https://claude.ai/code/session_example',
      pullRequest: 'https://git.example.com/pulls/1',
      since: 12,
      created: 90,
    ),
    session(
      2,
      CloudSessionState.messageUnclear,
      thread: chatB,
      accountId: accountB,
      since: 31,
    ),
    session(3, CloudSessionState.waitingAccount, thread: chatB, since: 3),
    session(4, CloudSessionState.finished, thread: chatA, since: 600),
  ]
  ..logList = [
    logEntry(
      1,
      CloudLogAction.started,
      CloudLogSubject.session,
      'session_launched',
      subjectId: uuid(0xc01),
      minutes: 90,
    ),
    logEntry(
      2,
      CloudLogAction.changed,
      CloudLogSubject.account,
      'account_switched',
      subjectId: accountA,
      minutes: 200,
    ),
  ]
  ..serviceList = [
    (
      id: uuid(0x901),
      name: 'Cloud service',
      lastSeen: ago(3),
      hasKey: true,
      keyExpiresAt: cloudNow.add(const Duration(days: 60)),
    ),
  ]
  ..stateList = [serviceState()]
  ..hours = [
    for (var i = 160; i > 0; i--)
      if (i < 60 || i > 80)
        CloudUsageHour(
          (b) => b
            ..hour = cloudNow.subtract(Duration(hours: i))
            ..fiveHourPercent = (160 - i) % 5 * 20
            ..sevenDayPercent = (160 - i) ~/ 2,
        ),
  ];

/// The view of the menu bar with three accounts and [more]; with [failure] nothing was read yet.
CloudBarView cloudBarScene({
  bool dark = false,
  String language = 'en',
  String? failure,
  int more = 0,
}) {
  final l = lookupAppLocalizations(Locale(language));
  CloudUsageHour hour(int ago, int percent) => CloudUsageHour(
    (b) => b
      ..hour = cloudNow.subtract(Duration(hours: ago))
      ..sevenDayPercent = percent,
  );
  final sessions = [session(1, CloudSessionState.working, thread: chatA)];
  return cloudBarView(
    l: l,
    format: L10nFormat(Locale(language)),
    timeZone: 'UTC',
    now: cloudNow,
    look: (
      dark: dark,
      reducedMotion: true,
      accent: dsDefaultAccent,
      locale: language,
    ),
    data: failure != null
        ? null
        : (
            settings: wishes(),
            accounts: [
              account(
                accountA,
                'Account A',
                five: 53,
                seven: 30,
                localLogin: CloudLocalLogin.active,
                loginExpiresAt: cloudNow.add(const Duration(days: 40)),
              ),
              account(
                accountB,
                'Account B',
                five: 100,
                seven: 91,
                localLogin: CloudLocalLogin.available,
                next: true,
                loginExpiresAt: cloudNow.add(const Duration(days: 5)),
              ),
              account(uuid(0xa3), 'Account C', cloudEnabled: false),
              for (var i = 0; i < more; i++)
                account(
                  uuid(0xb0 + i),
                  'Account ${String.fromCharCode(0x44 + i)}',
                  five: 60 - i * 7,
                  seven: 20 + i * 9,
                ),
            ],
            open: sessions,
            all: sessions,
            services: const [],
          ),
    usage: {
      accountA: [
        for (var i = 0; i < 168; i++) hour(i, (30 - i ~/ 4).clamp(0, 100)),
      ],
      accountB: [
        for (var i = 0; i < 168; i++)
          if (i < 60 || i > 75) hour(i, 91 - i ~/ 2),
      ],
      for (var n = 0; n < more; n++)
        uuid(0xb0 + n): [
          for (var i = 0; i < 168; i++)
            hour(i, (20 + n * 9 - i ~/ 8).clamp(0, 100)),
        ],
    },
    nearPercent: 80,
    readingOld: const Duration(minutes: 10),
    loginWarning: const Duration(days: 7),
    failure: failure,
    mac: true,
  );
}
