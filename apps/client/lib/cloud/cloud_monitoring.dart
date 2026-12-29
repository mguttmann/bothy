// SPDX-License-Identifier: Apache-2.0

/// The monitoring of the area Cloud (docs/spec/28-cloud-agents.md 18.6): what the server knows
/// of the services, the readings, the expiry dates and the failed sessions, and nothing else.
library;

import 'package:api_client/api_client.dart';
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show AppConfigValues;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../app/providers/ports.dart';
import '../app/router.dart';
import 'cloud_api.dart';
import 'cloud_facts.dart' show cloudAlertNeedsOwner, cloudServiceSilent;
import 'cloud_polled.dart';
import 'cloud_states.dart';
import 'cloud_widgets.dart';

typedef _Data = ({
  List<CloudServiceInfo> services,
  Map<String, CloudServiceState> states,
  List<CloudAccountInfo> accounts,
  List<CloudSession> failed,
});

/// The monitoring over [port].
class CloudMonitoringView extends ConsumerWidget {
  /// Creates the view.
  const CloudMonitoringView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  Future<_Data> _load() async {
    final services = port.services();
    final states = port.serviceStates();
    final accounts = port.accounts();
    final sessions = port.sessions(open: false);
    await Future.wait<void>([services, states, accounts, sessions]);
    return (
      services: await services,
      states: {for (final s in await states) s.id: s},
      accounts: await accounts,
      failed: [
        for (final s in (await sessions).items)
          if (cloudStateOf(s).runState == CloudRunState.failed) s,
      ],
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) => CloudPolled<_Data>(
    load: _load,
    builder: (context, data, _) => _body(context, ref, data),
  );

  Widget _body(BuildContext context, WidgetRef ref, _Data data) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final times = CloudTimes.of(context, ref);
    final config = ref.watch(appConfigProvider);
    final warning = config.cloudLoginWarning;
    Widget named(String key, String name, List<Widget> lines) => CloudCard(
      key: ValueKey(key),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            dsIsolate(name),
            style: dsTextStyle(DsType.bodyStrong)
                .copyWith(color: colors.textPrimary),
          ),
          ...lines,
        ],
      ),
    );
    Widget service(int i, CloudServiceInfo s) {
      final expires = s.keyExpiresAt;
      final state = data.states[s.id];
      return named('cloud.service.$i', s.name, [
        CloudNote(
          s.lastSeen == null
              ? l.cloudServiceNeverSeen
              : l.cloudServiceSeen(times.when(s.lastSeen!)),
        ),
        if (state != null) ...[
          CloudNote(l.cloudServiceReported(times.when(state.reportedAt))),
          if (cloudServiceSilent(state, times.now, config.cloudReadingOld))
            CloudNote(l.cloudServiceSilent, color: colors.warningFg),
          if (state.version case final version?)
            CloudNote(l.cloudServiceVersion(version)),
          for (final a in state.alerts)
            CloudNote(
              [
                cloudAlertText(l, a, data.accounts),
                l.cloudSince(times.when(a.since)),
              ].join(' · '),
              color: cloudAlertNeedsOwner(a) ? colors.warningFg : null,
            ),
        ],
        if (!s.hasKey)
          CloudNote(l.cloudServiceNoKey, color: colors.warningFg)
        else if (expires != null)
          CloudNote(
            expires.isAfter(times.now)
                ? l.cloudServiceKeyExpires(times.when(expires))
                : l.cloudServiceKeyExpired(times.when(expires)),
            color: expires.isBefore(times.now.add(warning))
                ? colors.warningFg
                : null,
          ),
      ]);
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CloudHeading(l.cloudServicesTitle),
        if (data.services.isEmpty)
          CloudNote(l.cloudServiceNone, color: colors.warningFg),
        for (final (i, s) in data.services.indexed) service(i, s),
        CloudHeading(l.cloudErrorsTitle),
        if (data.failed.isEmpty) CloudNote(l.cloudErrorsNone),
        for (final s in data.failed)
          CloudSessionCard(
            key: ValueKey('cloud.failed.${s.id}'),
            session: s,
            accounts: data.accounts,
            times: times,
            onOpen: () =>
                context.go(CloudLocation(CloudSection.sessions, s.id).path),
          ),
        CloudHeading(l.cloudSectionAccounts),
        if (data.accounts.isEmpty) CloudNote(l.cloudNoAccounts),
        for (final a in data.accounts)
          named('cloud.monitored.${a.id}', a.label, [
            CloudNote(
              a.usage == null
                  ? l.cloudReadAt(l.cloudNoReading)
                  : l.cloudReadAt(times.when(a.usage!.readAt)),
            ),
            () {
              final login = cloudLoginText(l, times, a.loginExpiresAt, warning);
              return CloudNote(
                login.text,
                color: login.warn ? colors.warningFg : null,
              );
            }(),
          ]),
      ],
    );
  }
}
