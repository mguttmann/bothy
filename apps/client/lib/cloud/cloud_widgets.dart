// SPDX-License-Identifier: Apache-2.0

/// The parts the pages of the area Cloud share (docs/spec/28-cloud-agents.md 21): times, cards,
/// headings, the row of a cloud session and the usage of an account.
library;

import 'dart:async';

import 'package:api_client/api_client.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/app_platform.dart';
import '../app/providers/ports.dart';
import '../settings/settings_providers.dart' show personTimeZoneProvider;
import 'cloud_api.dart';
import 'cloud_facts.dart';
import 'cloud_states.dart';
import 'providers.dart';

/// The times of a page: the clock of the app and the time zone of the person.
final class CloudTimes {
  /// Creates the times.
  const CloudTimes(this._format, this.now, this._timeZone);

  /// The times of [context].
  factory CloudTimes.of(BuildContext context, WidgetRef ref) => CloudTimes(
    dsFormat(context),
    ref.watch(appPortsProvider).clock.now(),
    ref.watch(personTimeZoneProvider),
  );

  final L10nFormat _format;

  /// The current time.
  final DateTime now;

  final String _timeZone;

  /// Day and clock time of [at], for example `Today, 14:05`.
  String when(DateTime at) =>
      '${_format.relativeDay(at, now: now, timeZone: _timeZone)}, '
      '${_format.time(at, timeZone: _timeZone)}';
}

/// A heading inside a page.
class CloudHeading extends StatelessWidget {
  /// Creates the heading.
  const CloudHeading(this.text, {super.key});

  /// The text.
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: DsSpace.s16, bottom: DsSpace.s8),
    child: Semantics(
      header: true,
      child: Text(
        text,
        style: dsTextStyle(DsType.heading)
            .copyWith(color: context.dsColors.textPrimary),
      ),
    ),
  );
}

/// A quiet line of text.
class CloudNote extends StatelessWidget {
  /// Creates the line.
  const CloudNote(this.text, {super.key, this.color});

  /// The text.
  final String text;

  /// The color, or null for the secondary text color.
  final Color? color;

  @override
  Widget build(BuildContext context) => Text(
    text,
    style: dsTextStyle(DsType.bodySm)
        .copyWith(color: color ?? context.dsColors.textSecondary),
  );
}

/// A bordered block; with [onTap] the whole block opens something, except [actions] at its end.
class CloudCard extends StatelessWidget {
  /// Creates the block.
  const CloudCard({super.key, required this.child, this.onTap, this.actions});

  /// The content.
  final Widget child;

  /// Opens the target, or null.
  final VoidCallback? onTap;

  /// Buttons below [child], or null.
  final Widget? actions;

  @override
  Widget build(BuildContext context) {
    final actions = this.actions;
    final body = Container(
      width: double.infinity,
      padding: const EdgeInsets.all(DsSpace.s12),
      child: child,
    );
    return Container(
      margin: const EdgeInsets.only(bottom: DsSpace.s8),
      decoration: BoxDecoration(
        border: Border.all(
          color: context.dsColors.borderDefault,
          width: DsBorderWidth.hairline,
        ),
        borderRadius: BorderRadius.circular(DsRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          if (onTap == null)
            body
          else
            MergeSemantics(
              child: DsTappable(onTap: onTap, radius: DsRadius.md, child: body),
            ),
          if (actions != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(
                DsSpace.s12,
                0,
                DsSpace.s12,
                DsSpace.s12,
              ),
              child: actions,
            ),
        ],
      ),
    );
  }
}

/// The badge "You are needed".
class CloudTurnBadge extends StatelessWidget {
  /// Creates the badge.
  const CloudTurnBadge({super.key});

  @override
  Widget build(BuildContext context) => DsBadge(
    text: AppLocalizations.of(context).cloudTurnOwner,
    glyph: DsIcons.runWaiting,
    background: context.dsColors.attentionSubtle,
    foreground: context.dsColors.attentionFg,
  );
}

/// The short name of [state].
String cloudRunStateLabel(AppLocalizations l, CloudRunState state) =>
    switch (state) {
      CloudRunState.queued => l.cloudRunQueued,
      CloudRunState.running => l.cloudRunRunning,
      CloudRunState.completed => l.cloudRunCompleted,
      CloudRunState.failed => l.cloudRunFailed,
      CloudRunState.cancelled => l.cloudRunCancelled,
      _ => l.cloudRunUnknown,
    };

/// The short state of a session with its icon.
class CloudRunStateMark extends StatelessWidget {
  /// Creates the mark.
  const CloudRunStateMark(this.state, {super.key});

  /// The run state.
  final CloudRunState state;

  @override
  Widget build(BuildContext context) {
    final run = switch (state) {
      CloudRunState.queued => DsRunState.queued,
      CloudRunState.running => DsRunState.running,
      CloudRunState.completed => DsRunState.completed,
      CloudRunState.failed => DsRunState.failed,
      CloudRunState.cancelled => DsRunState.cancelled,
      _ => DsRunState.unknown,
    };
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        DsIcon(
          dsRunStateGlyph(run),
          size: DsIconSizeRole.sm,
          color: dsRunStateColor(context, run),
          decorative: true,
        ),
        const SizedBox(width: DsSpace.s4),
        CloudNote(cloudRunStateLabel(AppLocalizations.of(context), state)),
      ],
    );
  }
}

/// The title of the chat a session works for.
class CloudChatTitle extends ConsumerWidget {
  /// Creates the title.
  const CloudChatTitle({super.key, required this.threadId, this.style});

  /// The chat, or null when the session names none.
  final String? threadId;

  /// The style, or null for the strong body text.
  final TextStyle? style;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final id = threadId;
    final String text;
    if (id == null) {
      text = l.cloudThreadNone;
    } else {
      final title = ref.watch(cloudChatTitleProvider(id));
      final known = title.value;
      text = known == null
          ? (title.isLoading ? '' : l.cloudThreadUnknown)
          : known.trim().isEmpty
          ? l.sidebarNewChat
          : dsIsolate(known);
    }
    return Text(
      text,
      style:
          style ??
          dsTextStyle(DsType.bodyStrong)
              .copyWith(color: context.dsColors.textPrimary),
    );
  }
}

/// One cloud session in a list: its chat, the sentence of its state, since when and on which
/// account.
class CloudSessionCard extends StatelessWidget {
  /// Creates the card.
  const CloudSessionCard({
    super.key,
    required this.session,
    required this.accounts,
    required this.times,
    required this.onOpen,
    this.actions,
  });

  /// The session.
  final CloudSession session;

  /// The accounts, for the name.
  final List<CloudAccountInfo> accounts;

  /// The times of the page.
  final CloudTimes times;

  /// Opens the page of the session.
  final VoidCallback onOpen;

  /// What the owner can decide right here, or null.
  final Widget? actions;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final info = cloudStateOf(session);
    return CloudCard(
      onTap: onOpen,
      actions: actions,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: DsSpace.s8,
            runSpacing: DsSpace.s4,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              CloudChatTitle(threadId: session.threadId),
              if (info.actor == CloudActor.owner)
                const CloudTurnBadge()
              else
                CloudRunStateMark(info.runState),
            ],
          ),
          const SizedBox(height: DsSpace.s4),
          Text(
            info.sentence(l),
            style: dsTextStyle(DsType.body)
                .copyWith(color: context.dsColors.textPrimary),
          ),
          if (session.state == CloudSessionState.loginExpired)
            const CloudLoginOnMac(),
          const SizedBox(height: DsSpace.s4),
          CloudNote(
            [
              l.cloudSince(times.when(session.stateSince)),
              if (session.accountId case final id?)
                cloudAccountName(l, accounts, id),
            ].join(' · '),
          ),
        ],
      ),
    );
  }
}

/// The name of account [id], or that it is no longer reported.
String cloudAccountName(
  AppLocalizations l,
  List<CloudAccountInfo> accounts,
  String id,
) {
  for (final a in accounts) {
    if (a.id == id) return dsIsolate(a.label);
  }
  return l.cloudAccountUnknown;
}

/// The two usage windows of [account]: name, percent and reset, or "no reading".
class CloudUsageBars extends StatelessWidget {
  /// Creates the bars.
  const CloudUsageBars({super.key, required this.account, required this.times});

  /// The account.
  final CloudAccountInfo account;

  /// The times of the page.
  final CloudTimes times;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final usage = account.usage;
    Widget window(String name, CloudUsageWindow? window, Duration length) {
      final percent = cloudUsedPercent(
        window,
        usage?.readAt,
        length,
        times.now,
      );
      final colors = context.dsColors;
      final reset = percent == null ? null : window?.resetsAt;
      return MergeSemantics(
        child: Padding(
          padding: const EdgeInsets.only(top: DsSpace.s8),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Wrap(
                spacing: DsSpace.s12,
                alignment: WrapAlignment.spaceBetween,
                children: [
                  Text(
                    l.cloudWindowOf(
                      name,
                      percent == null
                          ? l.cloudNoReading
                          : dsFormat(context).percent(percent),
                    ),
                    style: dsTextStyle(DsType.label).copyWith(
                      color: percent == null
                          ? colors.textSecondary
                          : colors.textPrimary,
                    ),
                  ),
                  if (reset != null)
                    CloudNote(l.cloudResets(times.when(reset))),
                ],
              ),
              if (percent != null)
                Padding(
                  padding: const EdgeInsets.only(top: DsSpace.s4),
                  child: ExcludeSemantics(
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(DsRadius.pill),
                      child: LinearProgressIndicator(
                        value: percent / 100,
                        minHeight: DsSpace.s6,
                        color: percent >= 100
                            ? colors.warningFg
                            : context.dsAccent.accentBg,
                        backgroundColor: colors.surfaceSunken,
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        window(l.cloudWindowFive, usage?.fiveHour, cloudFiveHours),
        window(l.cloudWindowSeven, usage?.sevenDay, cloudSevenDays),
      ],
    );
  }
}

/// The text about the login of an account that expires at [at]; [warn] tells whether it is
/// expired or close to it.
({String text, bool warn}) cloudLoginText(
  AppLocalizations l,
  CloudTimes times,
  DateTime? at,
  Duration warning,
) {
  if (at == null) return (text: l.cloudLoginUnknown, warn: false);
  return (
    text: at.isAfter(times.now)
        ? l.cloudLoginExpires(times.when(at))
        : l.cloudLoginExpired(times.when(at)),
    warn: at.isBefore(times.now.add(warning)),
  );
}

/// On every device but the Mac, where a login is not renewed: that this happens on the Mac (28
/// 21.4). Nothing on the Mac.
class CloudLoginOnMac extends ConsumerWidget {
  /// Creates the line.
  const CloudLoginOnMac({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      ref.watch(appPortsProvider).platform == AppPlatform.macos
      ? const SizedBox.shrink()
      : CloudNote(AppLocalizations.of(context).cloudLoginOnMac);
}

/// The sentence of [alert] of a service: the server has only a code (28 17.9, 20.9), so one that
/// this app does not know is named as it is.
String cloudAlertText(
  AppLocalizations l,
  CloudAlert alert,
  List<CloudAccountInfo> accounts,
) {
  String? account;
  for (final a in accounts) {
    if (a.id == alert.accountId) account = dsIsolate(a.label);
  }
  return switch ((alert.code, account)) {
    ('logins_locked', _) => l.cloudAlertLoginsLocked,
    (final code, null) => l.cloudAlert(code),
    (cloudAlertLogin, final a?) => l.cloudAccountLoginExpires(a),
    (cloudAlertUnusable, final a?) => l.cloudAlertLoginUnusable(a),
    ('usage_unreadable', final a?) => l.cloudAlertUsageUnreadable(a),
    ('limit_unclear', final a?) => l.cloudAlertLimitUnclear(a),
    ('paid_usage_on', final a?) => l.cloudAlertPaidUsage(a),
    ('environment_missing', final a?) => l.cloudAlertNoEnvironment(a),
    (final code, final a?) => l.cloudAlertAccount(a, code),
  };
}

/// "Show more" under a list of which the server has another page.
class CloudMoreButton extends StatelessWidget {
  /// Creates the button.
  const CloudMoreButton({super.key, required this.onMore});

  /// Reads one more page.
  final Future<void> Function() onMore;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.centerLeft,
    child: DsButton(
      key: const ValueKey('cloud.more'),
      label: AppLocalizations.of(context).cloudShowMore,
      onPressed: () => unawaited(onMore()),
    ),
  );
}
