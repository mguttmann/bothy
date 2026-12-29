// SPDX-License-Identifier: Apache-2.0

/// What the area Cloud concludes from the data of the server, as pure functions
/// (docs/spec/28-cloud-agents.md 18): whether something needs the owner, and when a usage
/// reading still says something.
library;

import 'package:api_client/api_client.dart';

import 'cloud_api.dart';
import 'cloud_states.dart';

/// Whether the run of [session] is queued or running.
bool cloudSessionOpen(CloudSession session) =>
    switch (cloudStateOf(session).runState) {
      CloudRunState.queued || CloudRunState.running => true,
      _ => false,
    };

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
    required this.waitingForStarts,
  });

  /// The cloud sessions in a state in which the owner has to act, open ones first, then the
  /// longest waiting one.
  final List<CloudSession> sessions;

  /// The accounts whose login has expired or expires soon, the next one first.
  final List<CloudAccountInfo> logins;

  /// How many orders wait only because the owner paused the starts.
  final int waitingForStarts;

  /// How many things need the owner; the paused starts are one, however many orders wait.
  int get count =>
      sessions.length + logins.length + (waitingForStarts > 0 ? 1 : 0);
}

/// What needs the owner at [now].
///
/// [sessions] are the open sessions, the ones with the actor `owner` and the newest ones, in any
/// order and with repetitions. An ended session no longer counts once its thread has a newer
/// session: the owner ordered again. Sessions in `starts_paused` count together, and only while
/// the starts are paused; after that the service moves them on. An account is left out while a
/// session already says that its login has expired.
CloudNeeds cloudNeeds({
  required CloudSettings settings,
  required List<CloudAccountInfo> accounts,
  required Iterable<CloudSession> sessions,
  required DateTime now,
  required Duration loginWarning,
}) {
  final byId = {for (final s in sessions) s.id: s};
  final newest = <String, DateTime>{};
  for (final s in byId.values) {
    final thread = s.threadId;
    if (thread == null) continue;
    final at = newest[thread];
    if (at == null || s.createdAt.isAfter(at)) newest[thread] = s.createdAt;
  }
  var paused = 0;
  final own = <CloudSession>[];
  for (final s in byId.values) {
    if (cloudStateOf(s).actor != CloudActor.owner) continue;
    if (s.state == CloudSessionState.startsPaused) {
      if (settings.startsPaused) paused++;
      continue;
    }
    if (!cloudSessionOpen(s) &&
        s.threadId != null &&
        newest[s.threadId]!.isAfter(s.createdAt)) {
      continue;
    }
    own.add(s);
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
  return CloudNeeds(sessions: own, logins: logins, waitingForStarts: paused);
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
