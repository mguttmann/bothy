// SPDX-License-Identifier: Apache-2.0

/// What the area Cloud concludes from the data of the server, as pure functions
/// (docs/spec/28-cloud-agents.md 21): whether something needs the owner, and when a usage
/// reading still says something.
library;

import 'package:api_client/api_client.dart';

import 'cloud_api.dart';
import 'cloud_states.dart';

/// The used percent of [window] of a reading at [readAt], or null when there is no current
/// reading. The window counts as read until it was reset, and never longer than [length]: after
/// that the number says nothing about now, and it is never shown as 0.
///
/// Example: `cloudUsedPercent(usage.fiveHour, usage.readAt, cloudFiveHours, now)`.
int? cloudUsedPercent(
  CloudUsageWindow? window,
  DateTime? readAt,
  Duration length,
  DateTime now,
) {
  if (window == null || readAt == null) return null;
  final reset = window.resetsAt;
  if (reset != null && !reset.isAfter(now)) return null;
  if (now.difference(readAt) >= length) return null;
  return window.usedPercent;
}

/// The length of the short usage window.
const Duration cloudFiveHours = Duration(hours: 5);

/// The length of the long usage window.
const Duration cloudSevenDays = Duration(days: 7);

/// What needs the owner, for the overview.
final class CloudNeeds {
  /// Creates the result.
  const CloudNeeds({
    required this.sessions,
    required this.logins,
    required this.alerts,
    required this.waitingForStarts,
  });

  /// The cloud sessions in a state in which the owner has to act, open ones first, then the
  /// longest waiting one.
  final List<CloudSession> sessions;

  /// The accounts whose login has expired or expires soon, the next one first.
  final List<CloudAccountInfo> logins;

  /// What the services report, without what [sessions] and [logins] already say.
  final List<CloudAlert> alerts;

  /// How many orders wait only because the owner paused the starts.
  final int waitingForStarts;

  /// How many things need the owner; the paused starts are one, however many orders wait.
  int get count =>
      sessions.length +
      logins.length +
      alerts.length +
      (waitingForStarts > 0 ? 1 : 0);
}

/// Whether [session] needs the owner: its state has the actor `owner` and the owner has not
/// decided yet. One in `starts_paused` does so only while the starts are paused; after that the
/// service moves it on.
///
/// Other sessions of the same chat say nothing about it: one run orders many agents in one chat,
/// so a newer one is no second try (docs/decisions.d/CA-19.md D-CA-19-4).
bool cloudNeedsOwner(CloudSession session, {required bool startsPaused}) =>
    cloudStateOf(session).actor == CloudActor.owner &&
    (startsPaused || session.state != CloudSessionState.startsPaused);

/// What needs the owner at [now].
///
/// [sessions] has at least every session with the actor `owner`, in any order and with
/// repetitions; [cloudNeedsOwner] decides. The ones in `starts_paused` count together. An account
/// is left out while a session already says that its login has expired, and so is an alert about a
/// login that is named.
CloudNeeds cloudNeeds({
  required CloudSettings settings,
  required List<CloudAccountInfo> accounts,
  required Iterable<CloudSession> sessions,
  required Iterable<CloudServiceState> services,
  required DateTime now,
  required Duration loginWarning,
}) {
  final byId = {for (final s in sessions) s.id: s};
  var paused = 0;
  final own = <CloudSession>[];
  for (final s in byId.values) {
    if (!cloudNeedsOwner(s, startsPaused: settings.startsPaused)) continue;
    if (s.state == CloudSessionState.startsPaused) {
      paused++;
    } else {
      own.add(s);
    }
  }
  own.sort((a, b) {
    final open = cloudSessionOpen(a);
    if (open != cloudSessionOpen(b)) return open ? -1 : 1;
    return a.stateSince.compareTo(b.stateSince);
  });
  final named = {
    for (final s in own)
      if (s.state == CloudSessionState.loginExpired) s.accountId,
  };
  final logins = [
    for (final a in accounts)
      if (!named.contains(a.id) &&
          (a.loginExpiresAt?.isBefore(now.add(loginWarning)) ?? false))
        a,
  ]..sort((a, b) => a.loginExpiresAt!.compareTo(b.loginExpiresAt!));
  final over = {
    ...named,
    for (final a in logins)
      if (!a.loginExpiresAt!.isAfter(now)) a.id,
  };
  named.addAll([for (final a in logins) a.id]);
  // Two services may say the same.
  final said = <(String, String?)>{};
  return CloudNeeds(
    sessions: own,
    logins: logins,
    alerts: [
      for (final s in services)
        for (final a in s.alerts)
          if (cloudAlertNeedsOwner(a) &&
              !(a.code == cloudAlertLogin && named.contains(a.accountId)) &&
              !(a.code == cloudAlertUnusable && over.contains(a.accountId)) &&
              said.add((a.code, a.accountId)))
            a,
    ],
    waitingForStarts: paused,
  );
}

/// The alert of a service about a login that ends soon.
const String cloudAlertLogin = 'login_expires_soon';

/// The alert of a service about a login that no longer works.
const String cloudAlertUnusable = 'login_unusable';

/// Whether the owner can do something about [alert] (28 20.9). The service goes on by itself after
/// the others; one that this app does not know counts.
bool cloudAlertNeedsOwner(CloudAlert alert) =>
    !const {'usage_unreadable', 'limit_unclear'}.contains(alert.code);

/// Whether [service] should have reported again by [now]: its last report is older than its own
/// interval and [grace]. Without an interval nobody can tell.
bool cloudServiceSilent(
  CloudServiceState service,
  DateTime now,
  Duration grace,
) {
  final seconds = service.reportIntervalSeconds;
  return seconds != null &&
      now.difference(service.reportedAt) > Duration(seconds: seconds) + grace;
}

/// The time of the newest report among [accounts] and [sessions], or null before the first.
DateTime? cloudNewestReport(
  Iterable<CloudAccountInfo> accounts,
  Iterable<CloudSession> sessions,
) {
  DateTime? newest;
  for (final at in [
    for (final a in accounts) a.reportedAt,
    for (final s in sessions) s.reportedAt,
  ]) {
    if (newest == null || at.isAfter(newest)) newest = at;
  }
  return newest;
}
