// SPDX-License-Identifier: Apache-2.0

/// What the display of the accounts in the menu bar and the notification area shows
/// (docs/spec/28-cloud-agents.md 18.9; docs/decisions.d/CA-25.md): pure functions that turn the
/// data of the server into finished texts, and their form as a string for the panel, which runs
/// in an engine of its own.
library;

import 'dart:convert';

import 'package:api_client/api_client.dart'
    show CloudLocalLogin, CloudSession, CloudUsageHour, CloudUsageWindow;
import 'package:l10n/l10n.dart';

import 'cloud_api.dart';
import 'cloud_data.dart';
import 'cloud_facts.dart';
import 'cloud_states.dart';
import 'cloud_widgets.dart' show cloudAlertText;

/// How things stand, the most urgent first (D-CA-25-4).
enum CloudBarLevel {
  /// Something needs the owner.
  needs,

  /// No reading, or no account is active on the computers.
  none,

  /// The last reading is old.
  old,

  /// A window is used up.
  limit,

  /// A window is close to its limit.
  near,

  /// Fine.
  ok,
}

/// The look of the panel: the design settings of the main app.
typedef CloudBarLook = ({
  bool dark,
  bool reducedMotion,
  String accent,
  String locale,
});

/// One usage window of an account.
final class CloudBarWindow {
  /// Creates the window.
  const CloudBarWindow({
    this.percent,
    this.text,
    this.reset,
    required this.level,
  });

  /// The used share, or null without a current reading.
  final int? percent;

  /// [percent] as text, or null.
  final String? text;

  /// When it starts anew, with the remaining time, or null when that is not known.
  final String? reset;

  /// `none`, `limit`, `near` or `ok`.
  final CloudBarLevel level;

  Map<String, Object?> _json() => {
    'percent': percent,
    'text': text,
    'reset': reset,
    'level': level.name,
  };

  static CloudBarWindow _of(Object? json) {
    final m = json! as Map<String, Object?>;
    return CloudBarWindow(
      percent: m['percent'] as int?,
      text: m['text'] as String?,
      reset: m['reset'] as String?,
      level: CloudBarLevel.values.byName(m['level']! as String),
    );
  }
}

/// One account in the panel.
final class CloudBarRow {
  /// Creates the row.
  const CloudBarRow({
    required this.id,
    required this.name,
    required this.active,
    required this.next,
    required this.canActivate,
    required this.canSignIn,
    required this.five,
    required this.seven,
    required this.states,
    required this.canPause,
    required this.paused,
    this.trend,
    this.points = const [],
    this.read,
    this.readOld = false,
  });

  /// The ID of the account.
  final String id;

  /// Its name.
  final String name;

  /// Whether it is active on the computers of the owner.
  final bool active;

  /// Whether the account service takes it next.
  final bool next;

  /// Whether the owner can switch the computers to it.
  final bool canActivate;

  /// Whether its login ends and can be renewed here.
  final bool canSignIn;

  /// The window of 5 hours.
  final CloudBarWindow five;

  /// The window of 7 days.
  final CloudBarWindow seven;

  /// What else is to say: only local, paused, the login.
  final List<({String text, bool warn})> states;

  /// Whether it can be paused for the cloud.
  final bool canPause;

  /// Whether it is paused for the cloud.
  final bool paused;

  /// How the 7-day share moved, or null without readings.
  final String? trend;

  /// The 7-day share over the last 7 days: the position from 0 to 1 and the percent.
  final List<(double, int)> points;

  /// When it was read last, or null.
  final String? read;

  /// Whether that is long ago.
  final bool readOld;

  Map<String, Object?> _json() => {
    'id': id,
    'name': name,
    'active': active,
    'next': next,
    'can_activate': canActivate,
    'can_sign_in': canSignIn,
    'five': five._json(),
    'seven': seven._json(),
    'states': [
      for (final s in states) [s.text, s.warn],
    ],
    'can_pause': canPause,
    'paused': paused,
    'trend': trend,
    'points': [
      for (final (x, y) in points) [x, y],
    ],
    'read': read,
    'read_old': readOld,
  };

  static CloudBarRow _of(Object? json) {
    final m = json! as Map<String, Object?>;
    return CloudBarRow(
      id: m['id']! as String,
      name: m['name']! as String,
      active: m['active']! as bool,
      next: m['next']! as bool,
      canActivate: m['can_activate']! as bool,
      canSignIn: m['can_sign_in']! as bool,
      five: CloudBarWindow._of(m['five']),
      seven: CloudBarWindow._of(m['seven']),
      states: [
        for (final s in (m['states']! as List).cast<List<Object?>>())
          (text: s[0]! as String, warn: s[1]! as bool),
      ],
      canPause: m['can_pause']! as bool,
      paused: m['paused']! as bool,
      trend: m['trend'] as String?,
      points: [
        for (final p in (m['points']! as List).cast<List<Object?>>())
          ((p[0]! as num).toDouble(), p[1]! as int),
      ],
      read: m['read'] as String?,
      readOld: m['read_old']! as bool,
    );
  }
}

/// Everything the item and its panel show.
final class CloudBarView {
  /// Creates the view.
  const CloudBarView({
    required this.look,
    required this.level,
    required this.title,
    required this.tooltip,
    required this.alerts,
    required this.rows,
    required this.startsPaused,
    this.iconText,
    this.failure,
    this.loading = false,
  });

  /// Reads [encode].
  factory CloudBarView.decode(String text) {
    final m = jsonDecode(text) as Map<String, Object?>;
    final look = m['look']! as Map<String, Object?>;
    return CloudBarView(
      look: (
        dark: look['dark']! as bool,
        reducedMotion: look['reduced_motion']! as bool,
        accent: look['accent']! as String,
        locale: look['locale']! as String,
      ),
      level: CloudBarLevel.values.byName(m['level']! as String),
      title: m['title']! as String,
      tooltip: m['tooltip']! as String,
      iconText: m['icon_text'] as String?,
      alerts: (m['alerts']! as List).cast<String>(),
      rows: [for (final r in m['rows']! as List) CloudBarRow._of(r)],
      startsPaused: m['starts_paused']! as bool,
      failure: m['failure'] as String?,
      loading: m['loading']! as bool,
    );
  }

  /// The look of the panel.
  final CloudBarLook look;

  /// How things stand for the active account.
  final CloudBarLevel level;

  /// The text next to the icon on macOS.
  final String title;

  /// The text on hovering, also the name for screen readers.
  final String tooltip;

  /// The number inside the icon on Windows, or null.
  final String? iconText;

  /// What needs the owner, in plain words.
  final List<String> alerts;

  /// The accounts, the active one first.
  final List<CloudBarRow> rows;

  /// Whether the owner paused the starts.
  final bool startsPaused;

  /// Why the last read or action failed, or null.
  final String? failure;

  /// Whether the first read still runs.
  final bool loading;

  /// The view as a string for the panel.
  String encode() => jsonEncode({
    'look': {
      'dark': look.dark,
      'reduced_motion': look.reducedMotion,
      'accent': look.accent,
      'locale': look.locale,
    },
    'level': level.name,
    'title': title,
    'tooltip': tooltip,
    'icon_text': iconText,
    'alerts': alerts,
    'rows': [for (final r in rows) r._json()],
    'starts_paused': startsPaused,
    'failure': failure,
    'loading': loading,
  });
}

/// How the 7-day share of [hours] moved: the newest reading minus the one closest to a day
/// before it, and the hours between them; null with less than an hour of readings.
({int points, int hours})? cloudBarTrend(List<CloudUsageHour> hours) {
  final read = [
    for (final h in hours)
      if (h.sevenDayPercent case final p?) (at: h.hour, percent: p),
  ]..sort((a, b) => a.at.compareTo(b.at));
  if (read.length < 2) return null;
  final last = read.last;
  final target = last.at.subtract(const Duration(hours: 24));
  Duration off(({DateTime at, int percent}) p) => p.at.difference(target).abs();
  final base = read
      .take(read.length - 1)
      .reduce((a, b) => off(b) < off(a) ? b : a);
  return (
    points: last.percent - base.percent,
    hours: last.at.difference(base.at).inHours,
  );
}

/// The remaining time until a reset: `3 h 5 min`, from a day on `3 days 4 h`.
String cloudBarRemaining(
  AppLocalizations l,
  L10nFormat format,
  Duration left,
) => left < const Duration(days: 1)
    ? format.durationShort(left)
    : l.cloudBarDaysHours(left.inDays, left.inHours % 24);

/// Makes the view of [data] at [now].
///
/// [usage] has the hours of each account for the trend, as far as they were read; [mac] tells
/// whether this is the Mac, the only place for a sign-in (D-CA-20-7).
CloudBarView cloudBarView({
  required AppLocalizations l,
  required L10nFormat format,
  required String timeZone,
  required DateTime now,
  required CloudBarLook look,
  required CloudData? data,
  required int nearPercent,
  required Duration readingOld,
  required Duration loginWarning,
  Map<String, List<CloudUsageHour>> usage = const {},
  String? failure,
  bool mac = false,
}) {
  if (data == null) {
    return CloudBarView(
      look: look,
      level: CloudBarLevel.none,
      title: '?',
      tooltip: failure ?? l.cloudBarNoData,
      alerts: const [],
      rows: const [],
      startsPaused: false,
      failure: failure,
      loading: failure == null,
    );
  }
  String when(DateTime at) =>
      '${format.relativeDay(at, now: now, timeZone: timeZone)}, '
      '${format.time(at, timeZone: timeZone)}';

  CloudBarWindow window(
    CloudAccountInfo a,
    CloudUsageWindow? w,
    Duration length,
  ) {
    final percent = cloudUsedPercent(w, a.usage?.readAt, length, now);
    final reset = percent == null ? null : w?.resetsAt;
    return CloudBarWindow(
      percent: percent,
      text: percent == null ? null : format.percent(percent),
      reset: reset == null
          ? null
          : l.cloudBarReset(
              when(reset),
              cloudBarRemaining(l, format, reset.difference(now)),
            ),
      level: switch (percent) {
        null => CloudBarLevel.none,
        >= 100 => CloudBarLevel.limit,
        final p when p >= nearPercent => CloudBarLevel.near,
        _ => CloudBarLevel.ok,
      },
    );
  }

  CloudBarRow row(CloudAccountInfo a) {
    final hours = usage[a.id] ?? const <CloudUsageHour>[];
    final trend = cloudBarTrend(hours);
    final readAt = a.usage?.readAt;
    final from = now.subtract(cloudSevenDays);
    final login = a.loginExpiresAt;
    return CloudBarRow(
      id: a.id,
      name: a.label,
      active: a.localLogin == CloudLocalLogin.active,
      next: a.next,
      canActivate: a.localLogin == CloudLocalLogin.available,
      canSignIn: mac && (login?.isBefore(now.add(loginWarning)) ?? false),
      five: window(a, a.usage?.fiveHour, cloudFiveHours),
      seven: window(a, a.usage?.sevenDay, cloudSevenDays),
      states: [
        if (a.paused) (text: l.cloudPaused, warn: false),
        if (!a.cloudEnabled) (text: l.cloudLocalOnly, warn: false),
        if (login != null && login.isBefore(now.add(loginWarning)))
          (
            text: login.isAfter(now)
                ? l.cloudLoginExpires(when(login))
                : l.cloudLoginExpired(when(login)),
            warn: true,
          ),
      ],
      canPause: a.cloudEnabled,
      paused: a.paused,
      trend: trend == null
          ? null
          : trend.points == 0
          ? l.cloudBarTrendFlat(trend.hours)
          : l.cloudBarTrend(
              '${trend.points > 0 ? '+' : ''}${format.percent(trend.points)}',
              trend.hours,
            ),
      points: [
        for (final h in [...hours]..sort((a, b) => a.hour.compareTo(b.hour)))
          if (h.sevenDayPercent case final p?)
            if (!h.hour.isBefore(from))
              (h.hour.difference(from).inSeconds / cloudSevenDays.inSeconds, p),
      ],
      read: readAt == null ? null : l.cloudReadAt(when(readAt)),
      readOld: readAt != null && now.difference(readAt) >= readingOld,
    );
  }

  final rows = [for (final a in data.accounts) row(a)]
    ..sort((a, b) {
      if (a.active != b.active) return a.active ? -1 : 1;
      final five = (b.five.percent ?? -1).compareTo(a.five.percent ?? -1);
      if (five != 0) return five;
      final seven = (b.seven.percent ?? -1).compareTo(a.seven.percent ?? -1);
      return seven != 0 ? seven : a.name.compareTo(b.name);
    });
  final needs = cloudNeeds(
    settings: data.settings,
    accounts: data.accounts,
    sessions: data.all,
    now: now,
    loginWarning: loginWarning,
    services: data.services,
  );
  final alerts = [
    for (final a in needs.alerts) cloudAlertText(l, a, data.accounts),
    for (final a in needs.logins)
      a.loginExpiresAt!.isAfter(now)
          ? l.cloudAccountLoginExpires(a.label)
          : l.cloudAccountLoginExpired(a.label),
    for (final MapEntry(key: sentence, value: count) in _counted([
      for (final CloudSession s in needs.sessions) cloudStateOf(s).sentence(l),
    ]).entries)
      count == 1 ? sentence : l.cloudBarTimes(count, sentence),
    if (needs.waitingForStarts > 0)
      l.cloudPausedWaiting(needs.waitingForStarts),
  ];
  final active = rows.where((r) => r.active).firstOrNull;
  final level = alerts.isNotEmpty
      ? CloudBarLevel.needs
      : active == null
      ? CloudBarLevel.none
      : active.five.percent == null && active.seven.percent == null
      ? CloudBarLevel.none
      : active.readOld
      ? CloudBarLevel.old
      : [active.five.level, active.seven.level].contains(CloudBarLevel.limit)
      ? CloudBarLevel.limit
      : [active.five.level, active.seven.level].contains(CloudBarLevel.near)
      ? CloudBarLevel.near
      : CloudBarLevel.ok;
  return CloudBarView(
    look: look,
    level: level,
    title: active == null
        ? '?'
        : '${_short(active.name)} ${active.five.text ?? '?'} '
              '${active.seven.text ?? '?'}',
    tooltip: [
      if (active == null)
        l.cloudBarNoActive
      else ...[
        active.name,
        l.cloudWindowOf(
          l.cloudWindowFive,
          active.five.text ?? l.cloudNoReading,
        ),
        l.cloudWindowOf(
          l.cloudWindowSeven,
          active.seven.text ?? l.cloudNoReading,
        ),
        if (active.readOld) active.read!,
      ],
      if (alerts.isNotEmpty) l.cloudNeedsYouCount(needs.count),
    ].join('\n'),
    iconText: active?.five.percent?.toString(),
    alerts: alerts,
    rows: rows,
    startsPaused: data.settings.startsPaused,
    failure: failure,
  );
}

/// How often each text occurs, in the order of the first time.
Map<String, int> _counted(List<String> texts) {
  final out = <String, int>{};
  for (final t in texts) {
    out[t] = (out[t] ?? 0) + 1;
  }
  return out;
}

/// The name for the menu bar, where space is short.
String _short(String name) => name.runes.length <= 20
    ? name
    : '${String.fromCharCodes(name.runes.take(19))}…';
