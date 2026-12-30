// SPDX-License-Identifier: Apache-2.0

/// The log of the area Cloud (docs/spec/28-cloud-agents.md 17.3, 21.3): what the service started,
/// changed or stopped, newest first.
library;

import 'package:api_client/api_client.dart' hide ConsumerState;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../app/router.dart';
import 'cloud_api.dart';
import 'cloud_polled.dart';
import 'cloud_widgets.dart';

typedef _Data = ({
  CloudPageOf<CloudLogEntry> log,
  List<CloudAccountInfo> accounts,
});

/// The log over [port].
class CloudLogView extends ConsumerStatefulWidget {
  /// Creates the log.
  const CloudLogView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  @override
  ConsumerState<CloudLogView> createState() => _CloudLogViewState();
}

class _CloudLogViewState extends ConsumerState<CloudLogView> {
  int _pages = 1;

  Future<_Data> _load() async {
    final accounts = widget.port.accounts();
    final log = cloudPages(_pages, (c) => widget.port.log(cursor: c));
    await Future.wait<void>([accounts, log]);
    return (log: await log, accounts: await accounts);
  }

  @override
  Widget build(BuildContext context) => CloudPolled<_Data>(
    load: _load,
    builder: (context, data, refresh) {
      final l = AppLocalizations.of(context);
      final times = CloudTimes.of(context, ref);
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (data.log.items.isEmpty) CloudNote(l.cloudNoLog),
          for (final e in data.log.items)
            CloudLogRow(
              entry: e,
              times: times,
              account:
                  e.subject == CloudLogSubject.account && e.subjectId != null
                  ? cloudAccountName(l, data.accounts, e.subjectId!)
                  : null,
              onOpen:
                  e.subject == CloudLogSubject.session && e.subjectId != null
                  ? () => context.go(
                      CloudLocation(CloudSection.sessions, e.subjectId).path,
                    )
                  : null,
            ),
          if (data.log.next != null)
            CloudMoreButton(
              onMore: () {
                _pages++;
                return refresh();
              },
            ),
        ],
      );
    },
  );
}

/// One entry: what happened to what, when, and the code of the service.
class CloudLogRow extends StatelessWidget {
  /// Creates the row.
  const CloudLogRow({
    super.key,
    required this.entry,
    required this.times,
    this.account,
    this.onOpen,
  });

  /// The entry.
  final CloudLogEntry entry;

  /// The times of the page.
  final CloudTimes times;

  /// The name of the account the entry is about, or null.
  final String? account;

  /// Opens the session the entry is about, or null.
  final VoidCallback? onOpen;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final action = switch (entry.action) {
      CloudLogAction.started => l.cloudLogStarted,
      CloudLogAction.changed => l.cloudLogChanged,
      CloudLogAction.stopped => l.cloudLogStopped,
      _ => l.cloudLogOther,
    };
    final subject = switch (entry.subject) {
      CloudLogSubject.session => l.cloudLogSession,
      CloudLogSubject.account => l.cloudLogAccount,
      CloudLogSubject.service => l.cloudLogService,
      _ => l.cloudLogOther,
    };
    return CloudCard(
      key: ValueKey('cloud.log.${entry.id}'),
      onTap: onOpen,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l.cloudLogLine(action, account ?? subject),
            style: dsTextStyle(DsType.body)
                .copyWith(color: context.dsColors.textPrimary),
          ),
          CloudNote('${times.when(entry.occurredAt)} · ${entry.code}'),
        ],
      ),
    );
  }
}
