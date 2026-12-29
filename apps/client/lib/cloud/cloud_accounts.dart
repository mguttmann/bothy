// SPDX-License-Identifier: Apache-2.0

/// The accounts of the area Cloud (docs/spec/28-cloud-agents.md 17.1, 18.4): both usage windows,
/// the last 7 days as a chart, the login expiry, what it serves and the pause.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide ConsumerState;
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show AppConfigValues;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import '../app/providers/ports.dart';
import 'cloud_api.dart';
import 'cloud_facts.dart';
import 'cloud_overview.dart' show CloudAccountHead;
import 'cloud_polled.dart';
import 'cloud_usage_chart.dart';
import 'cloud_widgets.dart';

/// The accounts over [port].
class CloudAccountsView extends StatelessWidget {
  /// Creates the list.
  const CloudAccountsView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  @override
  Widget build(BuildContext context) => CloudPolled<List<CloudAccountInfo>>(
    load: port.accounts,
    builder: (context, accounts, refresh) => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (accounts.isEmpty)
          CloudNote(AppLocalizations.of(context).cloudNoAccounts),
        for (final a in accounts)
          _AccountCard(
            key: ValueKey('cloud.account.${a.id}'),
            port: port,
            account: a,
            refresh: refresh,
          ),
      ],
    ),
  );
}

class _AccountCard extends ConsumerStatefulWidget {
  const _AccountCard({
    super.key,
    required this.port,
    required this.account,
    required this.refresh,
  });

  final CloudPort port;
  final CloudAccountInfo account;
  final Future<void> Function() refresh;

  @override
  ConsumerState<_AccountCard> createState() => _AccountCardState();
}

class _AccountCardState extends ConsumerState<_AccountCard> {
  bool _chart = false;

  /// The value the owner chose while its write runs, or null.
  bool? _pending;
  String? _failure;

  Future<void> _pause(bool paused) async {
    final l = AppLocalizations.of(context);
    setState(() {
      _pending = paused;
      _failure = null;
    });
    String? failure;
    try {
      await widget.port.pauseAccount(widget.account.id, paused: paused);
    } on Object catch (e) {
      failure = apiFailureText(l, apiFailureOrInternal(e));
    }
    await widget.refresh();
    if (!mounted) return;
    setState(() {
      _pending = null;
      _failure = failure;
    });
  }

  Future<List<CloudUsageHour>> _usage() {
    final now = ref.read(appPortsProvider).clock.now();
    return widget.port.usage(
      widget.account.id,
      from: now.subtract(cloudSevenDays),
      to: now,
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final times = CloudTimes.of(context, ref);
    final account = widget.account;
    final login = cloudLoginText(
      l,
      times,
      account.loginExpiresAt,
      ref.watch(appConfigProvider).cloudLoginWarning,
    );
    final failure = _failure;
    return CloudCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CloudAccountHead(account: account),
          if (account.localLogin == CloudLocalLogin.available)
            CloudNote(l.cloudLocalAvailable),
          CloudUsageBars(account: account, times: times),
          const SizedBox(height: DsSpace.s8),
          if (account.usage case final usage?)
            CloudNote(l.cloudReadAt(times.when(usage.readAt))),
          CloudNote(login.text, color: login.warn ? colors.warningFg : null),
          if (login.warn) const CloudLoginOnMac(),
          // The pause is about cloud sessions alone.
          if (account.cloudEnabled)
            SwitchListTile(
              key: const ValueKey('cloud.account.pause'),
              contentPadding: EdgeInsets.zero,
              title: Text(l.cloudPauseAccount(dsIsolate(account.label))),
              subtitle: Text(l.cloudPauseAccountHint),
              value: _pending ?? account.paused,
              onChanged: _pending == null ? (v) => unawaited(_pause(v)) : null,
            ),
          if (failure != null) CloudNote(failure, color: colors.dangerFg),
          Align(
            alignment: Alignment.centerLeft,
            child: DsButton(
              key: const ValueKey('cloud.account.chart'),
              label: _chart ? l.cloudChartHide : l.cloudChartShow,
              onPressed: () => setState(() => _chart = !_chart),
            ),
          ),
          if (_chart)
            Padding(
              padding: const EdgeInsets.only(top: DsSpace.s12),
              child: CloudPolled<List<CloudUsageHour>>(
                load: _usage,
                builder: (context, hours, _) => CloudUsageChart(
                  hours: hours,
                  from: times.now.subtract(cloudSevenDays),
                  to: times.now,
                  times: times,
                ),
              ),
            ),
        ],
      ),
    );
  }
}
