// SPDX-License-Identifier: Apache-2.0

/// The overview of the area Cloud (docs/spec/28-cloud-agents.md 18.2): its first line answers
/// whether anything needs the owner; below it what that is, the open sessions and the accounts.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide ConsumerState;
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show AppConfigValues;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import '../app/providers/ports.dart';
import '../app/router.dart';
import 'cloud_api.dart';
import 'cloud_data.dart';
import 'cloud_facts.dart';
import 'cloud_polled.dart';
import 'cloud_session_actions.dart';
import 'cloud_settings_page.dart' show cloudPauseStarts;
import 'cloud_states.dart';
import 'cloud_widgets.dart';

/// The overview over [port].
class CloudOverview extends ConsumerWidget {
  /// Creates the overview.
  const CloudOverview({super.key, required this.port});

  /// The server.
  final CloudPort port;

  @override
  Widget build(BuildContext context, WidgetRef ref) => CloudPolled<CloudData>(
    load: () => loadCloudData(port),
    builder: (context, data, refresh) =>
        _OverviewBody(port: port, data: data, refresh: refresh),
  );
}

class _OverviewBody extends ConsumerStatefulWidget {
  const _OverviewBody({
    required this.port,
    required this.data,
    required this.refresh,
  });

  final CloudPort port;
  final CloudData data;
  final Future<void> Function() refresh;

  @override
  ConsumerState<_OverviewBody> createState() => _OverviewBodyState();
}

class _OverviewBodyState extends ConsumerState<_OverviewBody> {
  /// The answer came too late; here, because the card that asked is gone then.
  String? _late;
  bool _settling = false;

  /// Marks exactly the [sessions] on the page as done.
  Future<void> _settle(List<CloudSession> sessions) async {
    final l = AppLocalizations.of(context);
    setState(() {
      _settling = true;
      _late = null;
    });
    String? text;
    try {
      final left = await widget.port.dismissSessions(sessions);
      if (left > 0) text = l.cloudDoneSome(left);
    } on Object catch (e) {
      text = apiFailureText(l, apiFailureOrInternal(e));
    }
    await widget.refresh();
    if (!mounted) return;
    setState(() {
      _settling = false;
      _late = text;
    });
  }

  @override
  Widget build(BuildContext context) {
    final _OverviewBody(:port, :data, :refresh) = widget;
    final late = _late;
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final times = CloudTimes.of(context, ref);
    final needs = cloudNeeds(
      settings: data.settings,
      accounts: data.accounts,
      sessions: data.all,
      now: times.now,
      loginWarning: ref.watch(appConfigProvider).cloudLoginWarning,
      services: data.services,
    );
    final ended = [
      for (final s in needs.sessions)
        if (cloudAsksForDone(s)) s,
    ];
    final count = needs.count;
    final newest = cloudNewestReport(data.accounts, data.all);
    void open(CloudSession s) =>
        context.go(CloudLocation(CloudSection.sessions, s.id).path);
    Widget session(CloudSession s) => CloudSessionCard(
      key: ValueKey('cloud.overview.session.${s.id}'),
      session: s,
      accounts: data.accounts,
      times: times,
      onOpen: () => open(s),
      actions: cloudAsksToSendAgain(s) || cloudAsksForDone(s)
          ? CloudSessionActions(
              port: port,
              session: s,
              refresh: refresh,
              onLate: (text) {
                if (mounted) setState(() => _late = text);
              },
            )
          : null,
    );
    final shown = {for (final s in needs.sessions) s.id};
    List<CloudSession> inState(CloudRunState state) => [
      for (final s in data.open)
        if (!shown.contains(s.id) && cloudStateOf(s).runState == state) s,
    ];
    final running = inState(CloudRunState.running);
    final waiting = inState(CloudRunState.queued);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          key: const ValueKey('cloud.verdict'),
          container: true,
          liveRegion: true,
          child: Container(
            padding: const EdgeInsets.all(DsSpace.s16),
            decoration: BoxDecoration(
              color: count == 0 ? colors.successSubtle : colors.attentionSubtle,
              borderRadius: BorderRadius.circular(DsRadius.md),
            ),
            child: Row(
              children: [
                DsIcon(
                  count == 0 ? DsIcons.runCompleted : DsIcons.runWaiting,
                  size: DsIconSizeRole.lg,
                  color: count == 0 ? colors.successFg : colors.attentionFg,
                  decorative: true,
                ),
                const SizedBox(width: DsSpace.s12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        count == 0
                            ? l.cloudNothingNeedsYou
                            : l.cloudNeedsYouCount(count),
                        style: dsTextStyle(DsType.title).copyWith(
                          color: count == 0
                              ? colors.successFg
                              : colors.attentionFg,
                        ),
                      ),
                      CloudNote(
                        newest == null
                            ? l.cloudNotReported
                            : l.cloudNewestReport(times.when(newest)),
                        color: colors.textPrimary,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: DsSpace.s8),
        if (late != null)
          Padding(
            padding: const EdgeInsets.only(bottom: DsSpace.s8),
            child: Semantics(
              liveRegion: true,
              child: CloudNote(late, color: colors.textPrimary),
            ),
          ),
        if (data.settings.startsPaused)
          Padding(
            key: const ValueKey('cloud.paused'),
            padding: const EdgeInsets.only(bottom: DsSpace.s8),
            child: _PausedBanner(
              port: port,
              waiting: needs.waitingForStarts,
              refresh: refresh,
            ),
          ),
        for (final s in needs.sessions) session(s),
        if (ended.length > 1)
          Padding(
            padding: const EdgeInsets.only(bottom: DsSpace.s12),
            child: Align(
              alignment: Alignment.centerLeft,
              child: DsButton(
                key: const ValueKey('cloud.overview.doneAll'),
                label: l.cloudDoneAll(ended.length),
                onPressed: _settling ? null : () => unawaited(_settle(ended)),
              ),
            ),
          ),
        for (final (i, a) in needs.alerts.indexed)
          CloudCard(
            key: ValueKey('cloud.overview.alert.$i'),
            onTap: () =>
                context.go(const CloudLocation(CloudSection.monitoring).path),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const CloudTurnBadge(),
                const SizedBox(height: DsSpace.s4),
                Text(
                  cloudAlertText(l, a, data.accounts),
                  style: dsTextStyle(DsType.body)
                      .copyWith(color: colors.textPrimary),
                ),
                const SizedBox(height: DsSpace.s4),
                CloudNote(l.cloudSince(times.when(a.since))),
                if (a.code == cloudAlertLogin || a.code == cloudAlertUnusable)
                  const CloudLoginOnMac(),
              ],
            ),
          ),
        for (final a in needs.logins)
          CloudCard(
            key: ValueKey('cloud.overview.login.${a.id}'),
            onTap: () =>
                context.go(const CloudLocation(CloudSection.accounts).path),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const CloudTurnBadge(),
                const SizedBox(height: DsSpace.s4),
                Text(
                  a.loginExpiresAt!.isAfter(times.now)
                      ? l.cloudAccountLoginExpires(dsIsolate(a.label))
                      : l.cloudAccountLoginExpired(dsIsolate(a.label)),
                  style: dsTextStyle(DsType.body)
                      .copyWith(color: colors.textPrimary),
                ),
                const SizedBox(height: DsSpace.s4),
                CloudNote(
                  cloudLoginText(
                    l,
                    times,
                    a.loginExpiresAt,
                    Duration.zero,
                  ).text,
                ),
                const CloudLoginOnMac(),
              ],
            ),
          ),
        if (data.open.isEmpty)
          Padding(
            padding: const EdgeInsets.only(top: DsSpace.s8),
            child: CloudNote(l.cloudNoneOpen),
          ),
        if (running.isNotEmpty) ...[
          CloudHeading(l.cloudRunningCount(running.length)),
          for (final s in running) session(s),
        ],
        if (waiting.isNotEmpty) ...[
          CloudHeading(l.cloudWaitingCount(waiting.length)),
          for (final s in waiting) session(s),
        ],
        if (data.accounts.isNotEmpty) CloudHeading(l.cloudSectionAccounts),
        for (final a in data.accounts)
          CloudCard(
            key: ValueKey('cloud.overview.account.${a.id}'),
            onTap: () =>
                context.go(const CloudLocation(CloudSection.accounts).path),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                CloudAccountHead(account: a),
                CloudUsageBars(account: a, times: times),
              ],
            ),
          ),
      ],
    );
  }
}

/// The name of an account with its marks: active on the computers of the owner, next, then cloud,
/// paused for the cloud, or local only.
class CloudAccountHead extends StatelessWidget {
  /// Creates the head.
  const CloudAccountHead({super.key, required this.account});

  /// The account.
  final CloudAccountInfo account;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    return Wrap(
      spacing: DsSpace.s8,
      runSpacing: DsSpace.s4,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(
          dsIsolate(account.label),
          style: dsTextStyle(DsType.bodyStrong)
              .copyWith(color: colors.textPrimary),
        ),
        if (account.localLogin == CloudLocalLogin.active)
          DsBadge(
            text: l.cloudActiveLocal,
            background: colors.infoSubtle,
            foreground: colors.infoFg,
          ),
        if (account.next)
          DsBadge(
            text: l.cloudBarNext,
            background: colors.surfaceSunken,
            foreground: colors.textPrimary,
          ),
        if (account.cloudEnabled && account.paused)
          DsBadge(
            text: l.cloudPaused,
            background: colors.warningSubtle,
            foreground: colors.warningFg,
          )
        else
          DsBadge(
            text: account.cloudEnabled ? l.cloudUseCloud : l.cloudLocalOnly,
            background: colors.surfaceSunken,
            foreground: colors.textSecondary,
          ),
      ],
    );
  }
}

/// The banner while the owner paused the starts, with "Resume starts".
class _PausedBanner extends StatefulWidget {
  const _PausedBanner({
    required this.port,
    required this.waiting,
    required this.refresh,
  });

  final CloudPort port;
  final int waiting;
  final Future<void> Function() refresh;

  @override
  State<_PausedBanner> createState() => _PausedBannerState();
}

class _PausedBannerState extends State<_PausedBanner> {
  bool _busy = false;
  String? _failure;

  Future<void> _resume() async {
    final l = AppLocalizations.of(context);
    setState(() {
      _busy = true;
      _failure = null;
    });
    final failure = await cloudPauseStarts(l, widget.port, paused: false);
    await widget.refresh();
    if (!mounted) return;
    setState(() {
      _busy = false;
      _failure = failure;
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final failure = _failure;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        DsBanner(
          tone: DsTone.warning,
          text: widget.waiting == 0
              ? l.cloudPausedBanner
              : l.cloudPausedWaiting(widget.waiting),
          actionLabel: _busy ? null : l.cloudResumeStarts,
          onAction: _busy ? null : () => unawaited(_resume()),
        ),
        if (failure != null)
          CloudNote(failure, color: context.dsColors.dangerFg),
      ],
    );
  }
}
