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
import '../app/app_platform.dart';
import '../app/providers/ports.dart';
import 'cloud_account_tasks.dart';
import 'cloud_api.dart';
import 'cloud_bar.dart' show cloudWishProvider;
import 'cloud_facts.dart';
import 'cloud_overview.dart' show CloudAccountHead;
import 'cloud_polled.dart';
import 'cloud_usage_chart.dart';
import 'cloud_widgets.dart';

typedef _Data = ({
  List<CloudAccountInfo> accounts,
  List<CloudAccountTask> tasks,

  /// Tells this read from every other one.
  Object read,
});

/// The accounts over [port].
class CloudAccountsView extends StatelessWidget {
  /// Creates the list.
  const CloudAccountsView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  Future<_Data> _load() async {
    final accounts = port.accounts();
    final tasks = port.accountTasks();
    await Future.wait<void>([accounts, tasks]);
    return (accounts: await accounts, tasks: await tasks, read: Object());
  }

  @override
  Widget build(BuildContext context) => CloudPolled<_Data>(
    load: _load,
    quick: (data) => data.tasks.any(cloudTaskOpen),
    builder: (context, data, refresh) =>
        _AccountsBody(port: port, data: data, refresh: refresh),
  );
}

class _AccountsBody extends ConsumerStatefulWidget {
  const _AccountsBody({
    required this.port,
    required this.data,
    required this.refresh,
  });

  final CloudPort port;
  final _Data data;
  final Future<void> Function() refresh;

  @override
  ConsumerState<_AccountsBody> createState() => _AccountsBodyState();
}

class _AccountsBodyState extends ConsumerState<_AccountsBody> {
  /// The tasks that were open while this page showed them.
  final Set<String> _seen = {};
  bool _busy = false;
  int _starts = 0;

  /// Why the last wish failed, and the account it was about; null for a new one.
  ({String? accountId, String text})? _failure;

  @override
  void initState() {
    super.initState();
    _see();
  }

  @override
  void didUpdateWidget(_AccountsBody old) {
    super.didUpdateWidget(old);
    _see();
  }

  void _see() => _seen.addAll([
    for (final t in widget.data.tasks)
      if (cloudTaskOpen(t)) t.id,
  ]);

  Future<void> _start(
    CloudAccountTaskKind kind, {
    CloudAccountInfo? account,
    String? label,
  }) async {
    if (_busy) return;
    final l = AppLocalizations.of(context);
    final name = account?.label ?? label!;
    setState(() {
      _busy = true;
      _starts++;
      _failure = null;
    });
    String? failure;
    try {
      await widget.port.startAccountTask(
        kind,
        accountId: account?.id,
        label: label,
        purpose: switch (kind) {
          CloudAccountTaskKind.activate => l.stepUpPurposeCloudActivate(name),
          CloudAccountTaskKind.remove => l.stepUpPurposeCloudRemove(name),
          CloudAccountTaskKind.signIn => l.stepUpPurposeCloudSignIn(name),
          _ => l.stepUpPurposeCloudAdd(name),
        },
      );
    } on Object catch (e) {
      failure = apiFailureText(l, apiFailureOrInternal(e));
    }
    await widget.refresh();
    if (!mounted) return;
    setState(() {
      _busy = false;
      _failure = failure == null
          ? null
          : (accountId: account?.id, text: failure);
    });
  }

  /// Does what the owner pressed in the panel of the menu bar a moment ago (28 18.9).
  void _takeWish() {
    if (!mounted) return;
    final wish = ref.read(cloudWishProvider.notifier).take();
    final now = ref.read(appPortsProvider).clock.now();
    if (wish == null || now.difference(wish.at) > _wishAge) return;
    final mac = ref.read(appPortsProvider).platform == AppPlatform.macos;
    if (wish.signIn && !mac) return;
    for (final a in widget.data.accounts) {
      if (a.id != wish.accountId) continue;
      unawaited(
        _start(
          wish.signIn
              ? CloudAccountTaskKind.signIn
              : CloudAccountTaskKind.activate,
          account: a,
        ),
      );
    }
  }

  Future<void> _remove(CloudAccountInfo account) async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (context) {
        final l = AppLocalizations.of(context);
        return AlertDialog(
          title: Text(l.cloudRemoveTitle(dsIsolate(account.label))),
          content: Text(l.cloudRemoveBody),
          actions: [
            DsButton(
              key: const ValueKey('cloud.remove.cancel'),
              label: l.cloudCancel,
              onPressed: () => Navigator.of(context).pop(false),
            ),
            DsButton(
              key: const ValueKey('cloud.remove.confirm'),
              label: l.cloudRemove,
              style: DsButtonStyle.danger,
              onPressed: () => Navigator.of(context).pop(true),
            ),
          ],
        );
      },
    );
    if (!(sure ?? false) || !mounted || _busy) return;
    // The question may have stood there for long, so the server is asked again.
    final l = AppLocalizations.of(context);
    setState(() {
      _busy = true;
      _starts++;
      _failure = null;
    });
    String? text;
    try {
      final accounts = widget.port.accounts();
      final tasks = widget.port.accountTasks();
      await Future.wait<void>([accounts, tasks]);
      final open = await tasks;
      if ((await accounts).any(
        (a) => a.id == account.id && _becomesActive(a, open),
      )) {
        text = l.cloudTaskAccountActive;
      }
    } on Object catch (e) {
      text = apiFailureText(l, apiFailureOrInternal(e));
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      if (text != null) _failure = (accountId: account.id, text: text);
    });
    if (text == null) {
      await _start(CloudAccountTaskKind.remove, account: account);
    } else {
      await widget.refresh();
    }
  }

  Future<void> _add() async {
    final label = await showDialog<String>(
      context: context,
      builder: (_) => const _AddDialog(),
    );
    if (label != null && mounted) {
      await _start(CloudAccountTaskKind.add, label: label);
    }
  }

  @override
  Widget build(BuildContext context) {
    final _AccountsBody(:port, :data, :refresh) = widget;
    final l = AppLocalizations.of(context);
    final ports = ref.watch(appPortsProvider);
    final mac = ports.platform == AppPlatform.macos;
    if (ref.watch(cloudWishProvider) != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _takeWish());
    }
    final tasks = cloudTasksShown(
      data.tasks,
      seen: _seen,
      now: ports.clock.now(),
    );
    final failure = _failure;
    Widget task(CloudAccountTask t) => CloudTaskView(
      key: ValueKey(t.id),
      port: port,
      task: t,
      read: data.read,
      refresh: refresh,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (!mac)
          Padding(
            padding: const EdgeInsets.only(bottom: DsSpace.s12),
            child: CloudNote(l.cloudSignInOnMac),
          ),
        if (data.accounts.isEmpty) CloudNote(l.cloudNoAccounts),
        for (final a in data.accounts)
          _AccountCard(
            key: ValueKey('cloud.account.${a.id}'),
            port: port,
            account: a,
            refresh: refresh,
            tasks: [
              for (final t in tasks)
                if (t.accountId == a.id && t.kind != CloudAccountTaskKind.add)
                  task(t),
            ],
            taskFailure: failure?.accountId == a.id ? failure?.text : null,
            onActivate:
                a.localLogin != CloudLocalLogin.available ||
                    _underWay(tasks, CloudAccountTaskKind.activate, a)
                ? null
                : () => unawaited(
                    _start(CloudAccountTaskKind.activate, account: a),
                  ),
            onSignIn: mac
                ? () =>
                      unawaited(_start(CloudAccountTaskKind.signIn, account: a))
                : null,
            // The active one is switched away from first, so the computers keep a login.
            onRemove:
                _becomesActive(a, data.tasks) ||
                    _underWay(tasks, CloudAccountTaskKind.remove, a)
                ? null
                : () => unawaited(_remove(a)),
            busy: _busy,
            starts: _starts,
          ),
        for (final t in tasks)
          if (t.kind == CloudAccountTaskKind.add) task(t),
        if (failure != null && failure.accountId == null)
          Semantics(
            liveRegion: true,
            child: CloudNote(failure.text, color: context.dsColors.dangerFg),
          ),
        if (mac)
          Padding(
            padding: const EdgeInsets.only(top: DsSpace.s12),
            child: Align(
              alignment: Alignment.centerLeft,
              child: DsButton(
                key: const ValueKey('cloud.accounts.add'),
                label: l.cloudAdd,
                onPressed: _busy ? null : () => unawaited(_add()),
              ),
            ),
          ),
      ],
    );
  }

  /// Whether [account] is active on the computers of the owner or about to be.
  static bool _becomesActive(
    CloudAccountInfo account,
    List<CloudAccountTask> tasks,
  ) =>
      account.localLogin == CloudLocalLogin.active ||
      _underWay(tasks, CloudAccountTaskKind.activate, account);

  static bool _underWay(
    List<CloudAccountTask> tasks,
    CloudAccountTaskKind kind,
    CloudAccountInfo account,
  ) => tasks.any(
    (t) => t.kind == kind && t.accountId == account.id && cloudTaskOpen(t),
  );
}

/// How long a press in the panel of the menu bar counts: a page that could not load must not ask
/// for a confirmation nobody expects any more.
const Duration _wishAge = Duration(minutes: 1);

/// Asks for the name of a new account; completes with it, or with null.
class _AddDialog extends StatefulWidget {
  const _AddDialog();

  @override
  State<_AddDialog> createState() => _AddDialogState();
}

class _AddDialogState extends State<_AddDialog> {
  /// `CloudAccountAdd.label` takes this many characters (openapi.yaml).
  static const int _max = 64;

  final TextEditingController _name = TextEditingController();

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  /// What the service takes as a name (28 20.9, `label_form`).
  static final RegExp _form = RegExp(r'^[A-Za-z0-9._-]+$');

  bool get _valid => _form.hasMatch(_name.text.trim());

  void _done() {
    if (_valid) Navigator.of(context).pop(_name.text.trim());
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l.cloudAdd),
      scrollable: true,
      content: TextField(
        key: const ValueKey('cloud.add.name'),
        controller: _name,
        autofocus: true,
        maxLength: _max,
        decoration: InputDecoration(
          labelText: l.cloudAddName,
          helperText: l.cloudAddNameHint,
          helperMaxLines: 3,
          errorText: _valid || _name.text.trim().isEmpty
              ? null
              : l.cloudAddNameRefused,
          errorMaxLines: 3,
        ),
        onChanged: (_) => setState(() {}),
        onSubmitted: (_) => _done(),
      ),
      actions: [
        DsButton(
          key: const ValueKey('cloud.add.cancel'),
          label: l.cloudCancel,
          onPressed: () => Navigator.of(context).pop(),
        ),
        DsButton(
          key: const ValueKey('cloud.add.start'),
          label: l.cloudAddStart,
          style: DsButtonStyle.primary,
          onPressed: _valid ? _done : null,
        ),
      ],
    );
  }
}

class _AccountCard extends ConsumerStatefulWidget {
  const _AccountCard({
    super.key,
    required this.port,
    required this.account,
    required this.refresh,
    required this.tasks,
    required this.taskFailure,
    required this.onActivate,
    required this.onSignIn,
    required this.onRemove,
    required this.busy,
    required this.starts,
  });

  final CloudPort port;
  final CloudAccountInfo account;
  final Future<void> Function() refresh;

  /// What is under way for the account.
  final List<Widget> tasks;

  /// Why the last wish about it failed, or null.
  final String? taskFailure;

  /// The wishes that fit the account and this device; null for the others.
  final VoidCallback? onActivate;
  final VoidCallback? onSignIn;
  final VoidCallback? onRemove;

  /// Whether a wish is being sent.
  final bool busy;

  /// Counts the wishes that began.
  final int starts;

  @override
  ConsumerState<_AccountCard> createState() => _AccountCardState();
}

class _AccountCardState extends ConsumerState<_AccountCard> {
  bool _chart = false;

  /// The value the owner chose while its write runs, or null.
  bool? _pending;
  String? _failure;

  @override
  void didUpdateWidget(_AccountCard old) {
    super.didUpdateWidget(old);
    // A new wish about an account starts: what failed before is old.
    if (widget.starts != old.starts) _failure = null;
  }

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
    final failure = _failure ?? widget.taskFailure;
    Widget wish(String key, String label, VoidCallback onPressed) => DsButton(
      key: ValueKey('cloud.account.$key'),
      label: label,
      onPressed: widget.busy ? null : onPressed,
    );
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
          Wrap(
            spacing: DsSpace.s8,
            runSpacing: DsSpace.s8,
            children: [
              if (widget.onActivate case final onActivate?)
                wish('activate', l.cloudActivate, onActivate),
              if (widget.onSignIn case final onSignIn?)
                wish('signIn', l.cloudSignIn, onSignIn),
              if (widget.onRemove case final onRemove?)
                wish('remove', l.cloudRemove, onRemove),
              DsButton(
                key: const ValueKey('cloud.account.chart'),
                label: _chart ? l.cloudChartHide : l.cloudChartShow,
                onPressed: () => setState(() => _chart = !_chart),
              ),
            ],
          ),
          ...widget.tasks,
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
