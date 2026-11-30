// SPDX-License-Identifier: Apache-2.0

/// The open terminal sessions of a host on A8, with "End" for owners (docs/spec/01-product.md
/// 3.8 "owners end any session", 5.2 A8 "[Sessions (2)]"; 24 5; audit finding
/// fn-terminal-hosts-10).
library;

import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../common/admin_action.dart';
import '../common/confirm_change.dart';
import '../common/problem_banner.dart';
import '../data/admin_repository.dart';
import '../data/hosts_repository.dart';
import '../self/device_tile.dart' show activityText;
import '../self/self_feedback.dart';
import 'host_labels.dart';

/// The ARB select key of [state] for `hostTerminalSessionState`: the one mapping of the enum
/// to its words, so a renamed value cannot fall silently to `other`.
String terminalSessionStateKey(AdminTerminalSessionState state) =>
    switch (state) {
      AdminTerminalSessionState.opening => 'opening',
      AdminTerminalSessionState.active => 'active',
      AdminTerminalSessionState.detached => 'detached',
      AdminTerminalSessionState.unknown => 'other',
    };

/// The terminal sessions of [host] that are not closed (`listTerminalSessions`): per session
/// the person, the device, the profile, the start and the state, and "End", which asks for a
/// reason (required) and sends `closeTerminalSession`. The host page is shown to owners only,
/// and the server decides every close (15 1 principle 1); a refused list or close shows the
/// server's reason.
///
/// The device name comes from the person's devices (`devicesOf`); without an answer the row
/// names the device ID.
///
/// Keys: `host.sessions` (the count), `terminalSession.<id>` per row, `terminalSession.<id>.end`.
///
/// Example: `TerminalSessionsSection(repository: r, host: h, people: people)`.
class TerminalSessionsSection extends StatefulWidget {
  /// Creates the section.
  const TerminalSessionsSection({
    super.key,
    required this.repository,
    required this.host,
    required this.people,
    this.timeZone = 'UTC',
    this.clock = DateTime.now,
    this.onChanged,
  });

  /// The administration's calls.
  final AdminRepository repository;

  /// The host.
  final AdminHost host;

  /// The people, for the names.
  final List<AdminPerson> people;

  /// The time zone of the signed-in person.
  final String timeZone;

  /// The current time.
  final DateTime Function() clock;

  /// Runs after a session was ended.
  final VoidCallback? onChanged;

  @override
  State<TerminalSessionsSection> createState() =>
      _TerminalSessionsSectionState();
}

class _TerminalSessionsSectionState extends State<TerminalSessionsSection>
    with AdminActionState<TerminalSessionsSection> {
  List<AdminTerminalSession>? _sessions;
  ApiProblem? _problem;
  bool _failed = false;
  final Map<String, String> _deviceNames = {};
  final Set<String> _devicesRead = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(TerminalSessionsSection old) {
    super.didUpdateWidget(old);
    if (old.host.id != widget.host.id) {
      _sessions = null;
      _failed = false;
      _load();
    }
  }

  Future<void> _load() async {
    final hostId = widget.host.id;
    try {
      final sessions = await widget.repository.terminalSessions(hostId);
      if (!mounted || widget.host.id != hostId) return;
      setState(() {
        _sessions = sessions;
        _problem = null;
        _failed = false;
      });
      await _readDevices(sessions);
    } on Object catch (e) {
      if (mounted && widget.host.id == hostId) {
        setState(() {
          _failed = true;
          _problem = loadProblem(e);
        });
      }
    }
  }

  /// Reads the devices of each person once, for the device names; a refusal leaves the ID.
  Future<void> _readDevices(List<AdminTerminalSession> sessions) async {
    for (final userId in {for (final s in sessions) s.userId}) {
      if (!_devicesRead.add(userId)) continue;
      try {
        final devices = await widget.repository.devicesOf(userId);
        if (!mounted) return;
        setState(() {
          for (final d in devices) {
            _deviceNames[d.id] = d.name;
          }
        });
      } on Object {
        // The row names the device ID instead.
      }
    }
  }

  Future<void> _end(AdminTerminalSession s) async {
    final l = AppLocalizations.of(context);
    final person = personName(widget.people, s.userId);
    final reason = await ConfirmChange.show(
      context,
      title: l.hostTerminalSessionEndTitle(person),
      body: l.hostTerminalSessionEndBody,
      confirmLabel: l.hostTerminalSessionEnd,
      destructive: true,
      reasonRequired: true,
    );
    if (reason == null || !mounted) return;
    final done = await runChange('${s.id}.end', () async {
      await widget.repository.closeTerminalSession(s.id, reason: reason);
      return SelfNotice(l.hostTerminalSessionEnded(person));
    });
    if (!done) return;
    widget.onChanged?.call();
    if (mounted) await _load();
  }

  String _profile(String name) =>
      widget.host.profiles
          .where((p) => p.name == name)
          .firstOrNull
          ?.displayName ??
      name;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final body = dsTextStyle(DsType.body).copyWith(color: colors.textPrimary);
    final sessions = _sessions;
    if (_failed) return ProblemBanner(problem: _problem, onRetry: _load);
    if (sessions == null) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          l.hostSessionsCount(sessions.length),
          key: const ValueKey('host.sessions'),
          style: body,
        ),
        noticeBanner(),
        for (final s in sessions)
          Padding(
            key: ValueKey('terminalSession.${s.id}'),
            padding: const EdgeInsets.only(top: DsSpace.s8),
            child: Wrap(
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: DsSpace.s12,
              runSpacing: DsSpace.s4,
              children: [
                Text(
                  l.hostTerminalSessionRow(
                    personName(widget.people, s.userId),
                    _deviceNames[s.deviceId] ?? s.deviceId,
                    _profile(s.profile),
                    activityText(
                      context,
                      s.openedAt,
                      now: widget.clock(),
                      timeZone: widget.timeZone,
                    ),
                    l.hostTerminalSessionState(
                      terminalSessionStateKey(s.state),
                    ),
                  ),
                  style: body,
                ),
                if (!denied.contains('${s.id}.end'))
                  OutlinedButton(
                    key: ValueKey('terminalSession.${s.id}.end'),
                    onPressed: busy ? null : () => _end(s),
                    child: Text(l.hostTerminalSessionEnd),
                  ),
              ],
            ),
          ),
      ],
    );
  }
}
