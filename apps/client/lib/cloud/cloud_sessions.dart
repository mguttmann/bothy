// SPDX-License-Identifier: Apache-2.0

/// The cloud sessions of the area Cloud (docs/spec/28-cloud-agents.md 18.3): the list with its
/// filters and the page of one session.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide ConsumerState;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart' show apiFailureOf;
import '../app/providers/ports.dart';
import '../app/router.dart';
import '../forum/post_list_header.dart' show FilterChipButton;
import 'cloud_api.dart';
import 'cloud_facts.dart' show cloudNeedsOwner;
import 'cloud_log.dart' show CloudLogRow;
import 'cloud_polled.dart';
import 'cloud_session_actions.dart';
import 'cloud_states.dart';
import 'cloud_widgets.dart';

enum _Filter { all, open, needsYou, ended }

typedef _Data = ({
  List<CloudSession> sessions,
  List<CloudAccountInfo> accounts,
  bool more,
});

/// The list of the cloud sessions, newest first.
class CloudSessionsView extends ConsumerStatefulWidget {
  /// Creates the list.
  const CloudSessionsView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  @override
  ConsumerState<CloudSessionsView> createState() => _CloudSessionsViewState();
}

class _CloudSessionsViewState extends ConsumerState<CloudSessionsView> {
  _Filter _filter = _Filter.all;
  int _pages = 1;

  Future<_Data> _load() async {
    final accounts = widget.port.accounts();
    if (_filter == _Filter.needsYou) {
      // The rule of the overview, which also knows what the owner already decided.
      final settings = widget.port.settings();
      final needy = cloudAllPages(
        (c) => widget.port.sessions(cursor: c, actor: CloudActor.owner),
      );
      await Future.wait<void>([accounts, settings, needy]);
      final startsPaused = (await settings).startsPaused;
      return (
        sessions: [
          for (final s in await needy)
            if (cloudNeedsOwner(s, startsPaused: startsPaused)) s,
        ],
        accounts: await accounts,
        more: false,
      );
    }
    final sessions = cloudPages(
      _pages,
      (cursor) => widget.port.sessions(
        cursor: cursor,
        open: switch (_filter) {
          _Filter.open => true,
          _Filter.ended => false,
          _ => null,
        },
      ),
    );
    await Future.wait<void>([accounts, sessions]);
    final (:items, :next) = await sessions;
    return (sessions: items, accounts: await accounts, more: next != null);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final times = CloudTimes.of(context, ref);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.only(bottom: DsSpace.s12),
          child: Wrap(
            spacing: DsSpace.s8,
            runSpacing: DsSpace.s8,
            children: [
              for (final (filter, label) in [
                (_Filter.all, l.cloudFilterAll),
                (_Filter.open, l.cloudFilterOpen),
                (_Filter.needsYou, l.cloudFilterNeedsYou),
                (_Filter.ended, l.cloudFilterEnded),
              ])
                FilterChipButton(
                  key: ValueKey('cloud.filter.${filter.name}'),
                  label: label,
                  selected: filter == _filter,
                  onTap: () => setState(() {
                    _filter = filter;
                    _pages = 1;
                  }),
                ),
            ],
          ),
        ),
        CloudPolled<_Data>(
          // Another filter is another list: it starts empty instead of showing the old one.
          key: ValueKey('cloud.sessions.${_filter.name}'),
          load: _load,
          builder: (context, data, refresh) => Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (data.sessions.isEmpty) CloudNote(l.cloudNoSessions),
              for (final s in data.sessions)
                CloudSessionCard(
                  key: ValueKey('cloud.session.${s.id}'),
                  session: s,
                  accounts: data.accounts,
                  times: times,
                  onOpen: () => context.go(
                    CloudLocation(CloudSection.sessions, s.id).path,
                  ),
                ),
              if (data.more)
                CloudMoreButton(
                  onMore: () {
                    _pages++;
                    return refresh();
                  },
                ),
            ],
          ),
        ),
      ],
    );
  }
}

/// How many pages of the log the page of a session searches for its entries; the server has no
/// filter for them.
const int _historyPages = 3;

typedef _Detail = ({
  CloudSession session,
  List<CloudAccountInfo> accounts,
  List<CloudLogEntry> log,
  bool older,
});

/// The page of one cloud session: chat, account, state, history, branch and the link to
/// claude.ai.
class CloudSessionView extends ConsumerStatefulWidget {
  /// Creates the page of [sessionId].
  const CloudSessionView({
    super.key,
    required this.port,
    required this.sessionId,
    required this.notFound,
  });

  /// The server.
  final CloudPort port;

  /// The session.
  final String sessionId;

  /// "Not found or no access" (01 6.7).
  final Widget notFound;

  @override
  ConsumerState<CloudSessionView> createState() => _CloudSessionViewState();
}

class _CloudSessionViewState extends ConsumerState<CloudSessionView> {
  /// Null inside the option when the server has no such session (or no longer).
  Future<({_Detail? detail})> _load() async {
    final CloudSession session;
    try {
      session = await widget.port.session(widget.sessionId);
    } on Object catch (e) {
      if (apiFailureOf(e)?.code == 'not_found') return (detail: null);
      rethrow;
    }
    final accounts = widget.port.accounts();
    final log = cloudPages(
      _historyPages,
      (cursor) => widget.port.log(cursor: cursor),
    );
    await Future.wait<void>([accounts, log]);
    final (:items, :next) = await log;
    return (
      detail: (
        session: session,
        accounts: await accounts,
        log: [
          for (final e in items)
            if (e.subjectId == session.id) e,
        ],
        // The entries read reach back before the session: nothing older can be missing.
        older:
            next != null && !items.last.occurredAt.isBefore(session.createdAt),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => CloudPolled<({_Detail? detail})>(
    load: _load,
    builder: (context, data, refresh) => switch (data.detail) {
      null => widget.notFound,
      final detail => _body(context, detail, refresh),
    },
  );

  Widget _body(
    BuildContext context,
    _Detail data,
    Future<void> Function() refresh,
  ) {
    final l = AppLocalizations.of(context);
    final times = CloudTimes.of(context, ref);
    final session = data.session;
    final info = cloudStateOf(session);
    final url = cloudBrowserUrl(session.url);
    final thread = session.threadId;
    return Column(
      key: const ValueKey('cloud.session.page'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: CloudChatTitle(
            threadId: thread,
            style: dsTextStyle(DsType.title)
                .copyWith(color: context.dsColors.textPrimary),
          ),
        ),
        const SizedBox(height: DsSpace.s8),
        Wrap(
          spacing: DsSpace.s8,
          runSpacing: DsSpace.s4,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            CloudRunStateMark(info.runState),
            if (info.actor == CloudActor.owner) const CloudTurnBadge(),
          ],
        ),
        const SizedBox(height: DsSpace.s8),
        Text(
          info.sentence(l),
          key: const ValueKey('cloud.session.sentence'),
          style: dsTextStyle(DsType.body)
              .copyWith(color: context.dsColors.textPrimary),
        ),
        if (session.state == CloudSessionState.loginExpired)
          const CloudLoginOnMac(),
        CloudNote(l.cloudSince(times.when(session.stateSince))),
        const SizedBox(height: DsSpace.s12),
        CloudSessionActions(
          port: widget.port,
          session: session,
          refresh: refresh,
          withStop: true,
        ),
        const SizedBox(height: DsSpace.s8),
        Wrap(
          spacing: DsSpace.s8,
          runSpacing: DsSpace.s8,
          children: [
            if (thread != null)
              DsButton(
                key: const ValueKey('cloud.session.chat'),
                label: l.cloudOpenChat,
                onPressed: () => context.go('/t/$thread'),
              ),
            if (url != null)
              DsButton(
                key: const ValueKey('cloud.session.claude'),
                label: l.cloudOpenClaude,
                onPressed: () =>
                    unawaited(ref.read(appPortsProvider).browser.open(url)),
              ),
          ],
        ),
        const SizedBox(height: DsSpace.s12),
        CloudField(
          l.cloudFieldAccount,
          session.accountId == null
              ? l.cloudNoneYet
              : cloudAccountName(l, data.accounts, session.accountId!),
        ),
        CloudField(
          l.cloudFieldBranch,
          session.branch ?? l.cloudNoneYet,
          code: session.branch != null,
        ),
        CloudField(l.cloudFieldFirstReport, times.when(session.createdAt)),
        CloudField(l.cloudFieldLastReport, times.when(session.reportedAt)),
        if (data.log.isNotEmpty || data.older) ...[
          CloudHeading(l.cloudHistoryTitle),
          for (final e in data.log) CloudLogRow(entry: e, times: times),
          if (data.older) CloudNote(l.cloudHistoryOlder),
        ],
      ],
    );
  }
}

/// A named value; [code] shows an identifier in the code font.
class CloudField extends StatelessWidget {
  /// Creates the field.
  const CloudField(this.label, this.value, {super.key, this.code = false});

  /// The name.
  final String label;

  /// The value.
  final String value;

  /// Whether the value is an identifier.
  final bool code;

  @override
  Widget build(BuildContext context) {
    final style = dsTextStyle(code ? DsType.code : DsType.body)
        .copyWith(color: context.dsColors.textPrimary);
    return Padding(
      padding: const EdgeInsets.only(bottom: DsSpace.s8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CloudNote(label),
          Text(value, style: style),
        ],
      ),
    );
  }
}

/// [url] when it is an `https` address the system browser may open, else null.
Uri? cloudBrowserUrl(String? url) {
  final parsed = url == null ? null : Uri.tryParse(url);
  return parsed != null && parsed.isScheme('https') && parsed.host.isNotEmpty
      ? parsed
      : null;
}
