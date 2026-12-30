// SPDX-License-Identifier: Apache-2.0

// CA-25: what the menu bar and the notification area show (28 21.9): the level of the icon, the
// texts, the trend, the order of the accounts and the form for the panel's own engine.

import 'dart:convert';
import 'dart:ui' as ui;

import 'package:api_client/api_client.dart';
import 'package:client/cloud/cloud_api.dart';
import 'package:client/cloud/cloud_bar.dart';
import 'package:client/cloud/cloud_bar_icon.dart';
import 'package:client/cloud/cloud_bar_view.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import '../support/structure.dart' show uuid;
import 'support.dart';

final AppLocalizations en = lookupAppLocalizations(const Locale('en'));
final AppLocalizations de = lookupAppLocalizations(const Locale('de'));

CloudUsageHour hour(int hoursAgo, int percent) => CloudUsageHour(
  (b) => b
    ..hour = cloudNow.subtract(Duration(hours: hoursAgo))
    ..sevenDayPercent = percent,
);

void main() {
  CloudBarView viewOf(
    List<CloudAccountInfo> accounts, {
    List<CloudSession> sessions = const [],
    CloudSettings? settings,
    DateTime? now,
    AppLocalizations? l,
    Map<String, List<CloudUsageHour>> usage = const {},
    String? failure,
    List<(String, String?)> alerts = const [],
    bool mac = true,
    bool data = true,
  }) => cloudBarView(
    l: l ?? en,
    format: L10nFormat(Locale((l ?? en).localeName)),
    timeZone: 'UTC',
    now: now ?? cloudNow,
    look: (dark: false, reducedMotion: false, accent: 'loch', locale: 'en'),
    data: data
        ? (
            settings: settings ?? wishes(),
            accounts: accounts,
            open: sessions,
            all: sessions,
            services: [serviceState(alerts: alerts)],
          )
        : null,
    nearPercent: 80,
    readingOld: const Duration(minutes: 10),
    loginWarning: const Duration(days: 7),
    usage: usage,
    failure: failure,
    mac: mac,
  );

  CloudAccountInfo active({
    int? five = 53,
    int? seven = 8,
    DateTime? loginExpiresAt,
    String label = 'Account A',
  }) => account(
    accountA,
    label,
    five: five,
    seven: seven,
    localLogin: CloudLocalLogin.active,
    loginExpiresAt: loginExpiresAt,
  );

  group('the item', () {
    test('names the active account and both percentages', () {
      final v = viewOf([account(accountB, 'Account B', five: 9), active()]);
      expect(v.title, 'Account A 53% 8%');
      expect(v.iconText, '53');
      expect(v.level, CloudBarLevel.ok);
      expect(v.tooltip, 'Account A\n5 hours: 53%\n7 days: 8%');
    });

    // CA-T131
    test('a window without a current reading is "?", never 0', () {
      final v = viewOf([active(five: null)]);
      expect(v.title, 'Account A ? 8%');
      expect(v.iconText, isNull);
      expect(v.tooltip, contains(en.cloudNoReading));
      // The 5-hour window was reset since the reading.
      final later = viewOf([
        active(),
      ], now: cloudNow.add(const Duration(hours: 3)));
      expect(later.title, 'Account A ? 8%');
    });

    test('a long name is cut', () {
      final v = viewOf([active(label: 'An account with a very long name')]);
      expect(v.title, 'An account with a v… 53% 8%');
    });

    test('nothing read yet, and why a first read failed', () {
      final waiting = viewOf([], data: false);
      expect(waiting.level, CloudBarLevel.none);
      expect(waiting.loading, isTrue);
      expect(waiting.title, '?');
      final failed = viewOf([], data: false, failure: 'No connection.');
      expect(failed.loading, isFalse);
      expect(failed.tooltip, 'No connection.');
    });

    test('no account is active on the computers', () {
      final v = viewOf([account(accountB, 'Account B', five: 9, seven: 1)]);
      expect(v.level, CloudBarLevel.none);
      expect(v.tooltip, en.cloudBarNoActive);
    });
  });

  // CA-T131
  group('the level, the most urgent first:', () {
    test('near from 80 percent, limit from 100, in either window', () {
      expect(viewOf([active(five: 79)]).level, CloudBarLevel.ok);
      expect(viewOf([active(five: 80)]).level, CloudBarLevel.near);
      expect(viewOf([active(seven: 80)]).level, CloudBarLevel.near);
      expect(viewOf([active(five: 80, seven: 100)]).level, CloudBarLevel.limit);
    });

    test('an old reading goes before the limit', () {
      final now = cloudNow.add(const Duration(minutes: 6));
      final v = viewOf([active(five: 100)], now: now);
      expect(v.level, CloudBarLevel.old);
      expect(v.rows.single.readOld, isTrue);
      expect(v.tooltip, contains(v.rows.single.read!));
      expect(
        viewOf([
          active(five: 100),
        ], now: now.subtract(const Duration(minutes: 1))).level,
        CloudBarLevel.limit,
      );
    });

    test('no reading at all', () {
      expect(
        viewOf([active(five: null, seven: null)]).level,
        CloudBarLevel.none,
      );
    });

    test('something that needs the owner goes before everything', () {
      final v = viewOf(
        [
          active(
            five: 100,
            loginExpiresAt: cloudNow.add(const Duration(days: 5)),
          ),
        ],
        sessions: [
          session(1, CloudSessionState.messageUnclear, thread: chatA),
          session(2, CloudSessionState.messageUnclear, thread: chatB),
          session(3, CloudSessionState.startsPaused),
        ],
        settings: wishes(paused: true),
      );
      expect(v.level, CloudBarLevel.needs);
      expect(v.alerts, [
        en.cloudAccountLoginExpires('Account A'),
        en.cloudBarTimes(2, en.cloudStateMessageUnclear),
        en.cloudPausedWaiting(1),
      ]);
      expect(v.startsPaused, isTrue);
      expect(v.tooltip, contains(en.cloudNeedsYouCount(4)));
    });

    test('an alert of a service counts', () {
      final v = viewOf([active()], alerts: [('disk_full', null)]);
      expect(v.level, CloudBarLevel.needs);
      expect(v.alerts, [en.cloudAlert('disk_full')]);
      expect(v.tooltip, contains(en.cloudNeedsYouCount(1)));
      final quiet = viewOf(
        [active()],
        alerts: [('usage_unreadable', accountA)],
      );
      expect(quiet.level, CloudBarLevel.ok);
      expect(quiet.alerts, isEmpty);
    });
  });

  test('the active account first, then the fullest', () {
    final v = viewOf([
      account(uuid(0xa5), 'Account E'),
      account(uuid(0xa3), 'Account C', five: 20, seven: 90),
      account(uuid(0xa4), 'Account D', five: 20, seven: 10),
      account(accountB, 'Account B', five: 70, next: true),
      active(five: 1),
    ]);
    expect(v.rows.map((r) => r.name), [
      'Account A',
      'Account B',
      'Account C',
      'Account D',
      'Account E',
    ]);
    expect(v.rows.map((r) => r.next), [false, true, false, false, false]);
  });

  test('what can be done with an account, a new login only on the Mac', () {
    final soon = cloudNow.add(const Duration(days: 2));
    final accounts = [
      active(loginExpiresAt: soon),
      account(accountB, 'Account B', localLogin: CloudLocalLogin.available),
    ];
    for (final mac in [true, false]) {
      final view = CloudBarView.decode(viewOf(accounts, mac: mac).encode());
      expect(view.rows.map((r) => r.canActivate), [false, true]);
      expect(view.rows.map((r) => r.canSignIn), [mac, false]);
    }
  });

  test('a reset with the remaining time, in both languages', () {
    String nb(String s) => s.replaceAll('\u00a0', ' ');
    final row = viewOf([active()]).rows.single;
    expect(nb(row.five.reset!), 'new in 2 h (Today, 11:00 AM)');
    expect(nb(row.seven.reset!), startsWith('new in 3 days ('));
    final later = viewOf([
      active(),
    ], now: cloudNow.subtract(const Duration(hours: 5))).rows.single;
    expect(nb(later.seven.reset!), startsWith('new in 3 days 5 h ('));
    final german = viewOf([active()], l: de).rows.single;
    expect(nb(german.five.reset!), 'neu in 2 h (Heute, 11:00)');
    expect(nb(german.seven.reset!), startsWith('neu in 3 Tagen ('));
  });

  test('what else is to say about an account', () {
    final v = viewOf([
      account(
        accountB,
        'Account B',
        cloudEnabled: false,
        loginExpiresAt: ago(60),
      ),
      account(accountA, 'Account A', paused: true),
    ]);
    final a = v.rows.first;
    expect(a.states.single, (text: en.cloudPaused, warn: false));
    expect((a.canPause, a.paused), (true, true));
    final b = v.rows.last;
    expect(b.canPause, isFalse);
    expect(b.states.first.text, en.cloudLocalOnly);
    expect(b.states.last.warn, isTrue);
    expect(b.read, isNull);
  });

  group('the trend', () {
    test('against the reading closest to a day before', () {
      expect(cloudBarTrend([hour(0, 30), hour(23, 25), hour(50, 3)]), (
        points: 5,
        hours: 23,
      ));
      expect(cloudBarTrend([hour(0, 2), hour(24, 60)])!.points, -58);
    });

    test('nothing to compare with', () {
      expect(cloudBarTrend([]), isNull);
      expect(cloudBarTrend([hour(1, 4)]), isNull);
    });

    test('as text and as points of the last 7 days', () {
      CloudBarRow row(List<CloudUsageHour> hours) =>
          viewOf([active()], usage: {accountA: hours}).rows.single;
      final up = row([hour(0, 30), hour(24, 24), hour(200, 1)]);
      expect(up.trend, '+6% in 24 h');
      expect(up.points, [(144 / 168, 24), (1.0, 30)]);
      expect(row([hour(0, 9), hour(24, 9)]).trend, 'unchanged in 24 h');
      expect(row([]).trend, isNull);
    });
  });

  test('the view reaches the panel unchanged', () {
    final v = viewOf(
      [active(loginExpiresAt: ago(1)), account(accountB, 'Account "é"')],
      usage: {
        accountA: [hour(0, 30), hour(24, 24)],
      },
      failure: 'Not up to date.',
    );
    final back = CloudBarView.decode(v.encode());
    expect(back.encode(), v.encode());
    expect(jsonDecode(back.encode()), jsonDecode(v.encode()));
    expect(back.rows.last.name, 'Account "é"');
    expect(back.rows.first.points, v.rows.first.points);
  });

  test('every action reaches the main app, an unknown one does nothing', () {
    const actions = [
      CloudBarOpenCloud(),
      CloudBarRefresh(),
      CloudBarPauseStarts(paused: true),
      CloudBarPauseAccount('a', paused: false),
    ];
    for (final a in actions) {
      expect(CloudBarAction.decode(a.encode())!.encode(), a.encode());
    }
    expect(CloudBarAction.decode('{"do":"something_new"}'), isNull);
  });

  testWidgets('each level has an icon of its own, in the asked size', (
    tester,
  ) async {
    await tester.runAsync(() async {
      final seen = <String>{};
      for (final level in CloudBarLevel.values) {
        final png = await cloudBarIcon(level, size: 36);
        seen.add(base64Encode(png));
        final codec = await ui.instantiateImageCodec(png);
        final image = (await codec.getNextFrame()).image;
        expect((image.width, image.height), (36, 36));
      }
      expect(seen, hasLength(CloudBarLevel.values.length));
      // The number shows only where it can be trusted.
      final plain = await cloudBarIcon(CloudBarLevel.old, size: 32);
      expect(
        await cloudBarIcon(CloudBarLevel.old, size: 32, text: '53'),
        plain,
      );
      expect(
        await cloudBarIcon(CloudBarLevel.ok, size: 32, text: '53'),
        isNot(await cloudBarIcon(CloudBarLevel.ok, size: 32)),
      );
    });
  });
}
