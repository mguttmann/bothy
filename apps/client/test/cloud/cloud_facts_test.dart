// SPDX-License-Identifier: Apache-2.0

// CA-19, CA-20: what needs the owner, when a reading counts, and the pauses between two reads
// (28 21).

import 'package:api_client/api_client.dart';
import 'package:client/cloud/cloud_api.dart';
import 'package:client/cloud/cloud_data.dart';
import 'package:client/cloud/cloud_facts.dart';
import 'package:client/cloud/cloud_polled.dart';
import 'package:client/cloud/cloud_sessions.dart' show cloudBrowserUrl;
import 'package:client/cloud/cloud_usage_chart.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support.dart';

CloudNeeds needs({
  bool paused = false,
  List<CloudAccountInfo> accounts = const [],
  List<CloudSession> sessions = const [],
  List<CloudServiceState> services = const [],
}) => cloudNeeds(
  settings: wishes(paused: paused),
  accounts: accounts,
  sessions: sessions,
  services: services,
  now: cloudNow,
  loginWarning: const Duration(days: 7),
);

void main() {
  test('a service is silent only when it said how often it reports', () {
    const grace = Duration(minutes: 10);
    bool silent(CloudServiceState s) => cloudServiceSilent(s, cloudNow, grace);
    expect(silent(serviceState(reported: 11)), isFalse);
    expect(silent(serviceState(reported: 12)), isTrue);
    expect(silent(serviceState(reported: 900, interval: null)), isFalse);
  });

  group('what needs the owner', () {
    test('nothing while every session works on its own', () {
      expect(
        needs(
          sessions: [
            session(1, CloudSessionState.working),
            session(2, CloudSessionState.finished),
          ],
        ).count,
        0,
      );
    });

    test('a session the owner marked as done no longer', () {
      final done = session(1, CloudSessionState.launchFailed, dismissed: true);
      expect(needs(sessions: [done]).count, 0);
    });

    test('each alert once, without a login that is named already', () {
      final soon = cloudNow.add(const Duration(days: 2));
      final n = needs(
        accounts: [
          account(accountA, 'Account A', loginExpiresAt: soon),
          account(accountB, 'Account B'),
        ],
        services: [
          serviceState(
            alerts: [
              (cloudAlertLogin, accountA),
              (cloudAlertLogin, accountB),
              ('disk_full', null),
            ],
          ),
          serviceState(n: 2, alerts: [('disk_full', null)]),
        ],
      );
      expect(n.logins.single.id, accountA);
      expect(n.alerts.map((a) => (a.code, a.accountId)), [
        (cloudAlertLogin, accountB),
        ('disk_full', null),
      ]);
      expect(n.count, 3);
    });

    test('an alert that asks nothing of the owner does not count, nor one '
        'about a login that is said to be over', () {
      final n = needs(
        accounts: [
          account(accountA, 'Account A', loginExpiresAt: ago(1)),
          account(accountB, 'Account B'),
        ],
        services: [
          serviceState(
            alerts: [
              ('usage_unreadable', accountB),
              ('limit_unclear', accountB),
              ('login_unusable', accountA),
              ('login_unusable', accountB),
            ],
          ),
        ],
      );
      expect(n.count, 2);
      expect(n.alerts.map((a) => (a.code, a.accountId)), [
        ('login_unusable', accountB),
      ]);
    });

    test('open sessions first, then the longest waiting one, each once', () {
      final unclear = session(1, CloudSessionState.messageUnclear, since: 5);
      final expired = session(2, CloudSessionState.loginExpired, since: 9);
      final failed = session(3, CloudSessionState.launchFailed, since: 50);
      final n = needs(sessions: [failed, unclear, expired, unclear]);
      expect(n.sessions, [expired, unclear, failed]);
      expect(n.count, 3);
    });

    // CA-T135
    test('a failed session counts whatever else happens in its chat', () {
      final failed = session(
        1,
        CloudSessionState.resultRefused,
        thread: chatA,
        created: 120,
        since: 5,
      );
      final others = [
        // Ordered together with it, a minute later.
        session(
          2,
          CloudSessionState.working,
          thread: chatA,
          created: 119,
          since: 100,
        ),
        // Ordered after the failure: nobody can tell whether for the same work.
        session(3, CloudSessionState.finished, thread: chatA, since: 1),
      ];
      expect(needs(sessions: [failed, ...others]).sessions, [failed]);
    });

    test('the filter of the list follows the same rule', () {
      bool needed(CloudSession s, {bool paused = false}) =>
          cloudNeedsOwner(s, startsPaused: paused);
      final waiting = session(1, CloudSessionState.startsPaused);
      expect(needed(waiting, paused: true), isTrue);
      expect(needed(waiting), isFalse);
      expect(needed(session(2, CloudSessionState.launchFailed)), isTrue);
      expect(needed(session(3, CloudSessionState.finished)), isFalse);
      expect(
        needed(session(4, CloudSessionState.messageUnclear, sendAgain: true)),
        isFalse,
      );
    });

    // CA-T135
    test('nothing is missed behind the first page', () async {
      final cloud = MemoryCloud()
        ..pageSize = 3
        ..sessionList = [
          for (var i = 0; i < 9; i++)
            session(100 + i, CloudSessionState.finished, thread: chatA),
          for (var i = 0; i < 7; i++)
            session(i, CloudSessionState.outOfTime, thread: chatA, since: 500),
        ];
      final data = await loadCloudData(cloud);
      expect(needs(sessions: data.all).count, 7);
    });

    test('paused starts are one thing, and only while they are paused', () {
      final waiting = [
        session(1, CloudSessionState.startsPaused),
        session(2, CloudSessionState.startsPaused),
      ];
      final n = needs(paused: true, sessions: waiting);
      expect(n.waitingForStarts, 2);
      expect(n.sessions, isEmpty);
      expect(n.count, 1);
      expect(needs(sessions: waiting).count, 0);
      expect(needs(paused: true).count, 0);
    });

    test('a login that expired or expires soon, unless a session says it', () {
      final soon = account(
        accountA,
        'Account A',
        loginExpiresAt: cloudNow.add(const Duration(days: 6)),
      );
      final gone = account(accountB, 'Account B', loginExpiresAt: ago(5));
      final later = account(
        chatA,
        'Account C',
        loginExpiresAt: cloudNow.add(const Duration(days: 8)),
      );
      expect(needs(accounts: [soon, gone, later]).logins, [gone, soon]);
      final n = needs(
        accounts: [gone],
        sessions: [
          session(1, CloudSessionState.loginExpired, accountId: accountB),
        ],
      );
      expect(n.logins, isEmpty);
      expect(n.count, 1);
    });

    test('an unknown state counts when the server names the owner', () {
      expect(
        needs(
          sessions: [
            session(
              1,
              CloudSessionState.unknownDefaultOpenApi,
              actor: CloudActor.owner,
            ),
          ],
        ).count,
        1,
      );
    });
  });

  test(
    'a percentage counts until its reset and never longer than its window',
    () {
      CloudUsageWindow window(DateTime? resets) => CloudUsageWindow(
        (b) => b
          ..usedPercent = 42
          ..resetsAt = resets,
      );
      int? used(CloudUsageWindow? w, DateTime? readAt) =>
          cloudUsedPercent(w, readAt, cloudFiveHours, cloudNow);
      final later = cloudNow.add(const Duration(hours: 1));
      expect(used(window(later), ago(4)), 42);
      expect(used(window(null), ago(4)), 42);
      expect(used(null, ago(4)), isNull);
      expect(used(window(ago(1)), ago(4)), isNull);
      expect(used(window(null), ago(301)), isNull);
    },
  );

  test('the pause doubles per failure up to the longest one', () {
    Duration pause(int failures) => cloudPollPause(
      failures,
      const Duration(seconds: 30),
      const Duration(minutes: 5),
    );
    expect(pause(0), const Duration(seconds: 30));
    expect(pause(1), const Duration(minutes: 1));
    expect(pause(3), const Duration(minutes: 4));
    expect(pause(4), const Duration(minutes: 5));
    expect(pause(60), const Duration(minutes: 5));
  });

  test('the chart breaks its line where a reading misses', () {
    final runs = cloudUsageRuns([
      for (final h in [9, 8, 5, 4, 1])
        (at: cloudNow.subtract(Duration(hours: h)), percent: h),
    ]);
    expect(
      [for (final r in runs) r.map((p) => p.percent)],
      [
        [9, 8],
        [5, 4],
        [1],
      ],
    );
  });

  test('only an https address opens in the browser', () {
    expect(cloudBrowserUrl('https://claude.ai/code/session_x'), isNotNull);
    expect(cloudBrowserUrl('http://claude.ai/code/session_x'), isNull);
    expect(cloudBrowserUrl('file:///etc/hosts'), isNull);
    expect(cloudBrowserUrl(null), isNull);
  });
}
