// SPDX-License-Identifier: Apache-2.0

/// What the owner asked for about an account and how far it is (docs/spec/28-cloud-agents.md 17.8,
/// 21.4), with the sign-in on the Mac: the host of the link, the link and the one-time code.
///
/// The code is a secret. It stands in the field until it is sent or the page is left, and nowhere
/// else: it is not stored, not logged and in no message.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide ConsumerState;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import '../app/app_platform.dart';
import '../app/providers/ports.dart';
import 'cloud_api.dart';
import 'cloud_sessions.dart' show cloudBrowserUrl;
import 'cloud_widgets.dart';

/// Whether [task] is not over yet.
bool cloudTaskOpen(CloudAccountTask task) => switch (task.state) {
  CloudAccountTaskState.waiting ||
  CloudAccountTaskState.link ||
  CloudAccountTaskState.checking => true,
  _ => false,
};

/// How long a refused task stays on the page for somebody who did not see it end.
const Duration _refusedShown = Duration(days: 1);

/// The tasks of [tasks], newest first, that the page shows at [now]: of the ones that replace each
/// other (28 17.8) the newest, while it is open, for a day when it was refused, and when it ended
/// while the owner looked, so its ID is in [seen].
List<CloudAccountTask> cloudTasksShown(
  Iterable<CloudAccountTask> tasks, {
  required Set<String> seen,
  required DateTime now,
}) {
  final keys = <(CloudAccountTaskKind, String?)>{};
  return [
    for (final t in tasks)
      if (keys.add((
        t.kind,
        switch (t.kind) {
          CloudAccountTaskKind.remove ||
          CloudAccountTaskKind.signIn => t.accountId,
          // One at a time, whatever account it is about; an addition names it at the end.
          _ => null,
        },
      )))
        if (seen.contains(t.id) ||
            t.state != CloudAccountTaskState.done &&
                (cloudTaskOpen(t) ||
                    now.difference(t.updatedAt) < _refusedShown))
          t,
  ];
}

/// Why a task was refused and what the owner can do, for each [code] of 28 20.9; one that this app
/// does not know is named as it is.
String cloudRefusalText(AppLocalizations l, String code) => switch (code) {
  'replaced' => l.cloudTaskReplaced,
  'expired' => l.cloudTaskExpired,
  'too_many_answers' => l.cloudTaskTooMany,
  'activation_unavailable' => l.cloudTaskActivationUnavailable,
  'account_active' => l.cloudTaskAccountActive,
  'active_unknown' => l.cloudTaskActiveUnknown,
  'account_excluded' => l.cloudTaskAccountExcluded,
  'account_known' => l.cloudTaskAccountKnown,
  'other_account' => l.cloudTaskOtherAccount,
  'label_form' => l.cloudTaskLabelForm,
  'label_taken' => l.cloudTaskLabelTaken,
  'no_link' => l.cloudTaskNoLink,
  'failed' => l.cloudTaskFailed,
  _ => l.cloudTaskOther(code),
};

/// One task with its state and, for a sign-in on the Mac, what the owner does next.
class CloudTaskView extends ConsumerStatefulWidget {
  /// Creates the view of [task].
  const CloudTaskView({
    super.key,
    required this.port,
    required this.task,
    required this.read,
    required this.refresh,
  });

  /// The server.
  final CloudPort port;

  /// The task.
  final CloudAccountTask task;

  /// The answer of the server that [task] is from: another object after each read that worked.
  final Object read;

  /// Reads the page again.
  final Future<void> Function() refresh;

  @override
  ConsumerState<CloudTaskView> createState() => _CloudTaskViewState();
}

class _CloudTaskViewState extends ConsumerState<CloudTaskView> {
  final TextEditingController _code = TextEditingController();
  bool _busy = false;
  String? _failure;

  /// The link whose code was sent from here.
  String? _sentFor;

  /// What the page had read when the server took that code. Until the next read the code waits.
  Object? _sentRead;

  /// The service that sent the link, with its name, null when it is not in the list any more; null
  /// before the names were read.
  ({String id, String? name})? _service;

  /// Counts the codes: a new field also forgets what "undo" would bring back.
  int _field = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_readService());
  }

  /// Reads the name of the service once; after a failure again with the next read of the page.
  Future<void> _readService() async {
    final CloudTaskView(:port, task: CloudAccountTask(:state, serviceId: id)) =
        widget;
    if (state != CloudAccountTaskState.link ||
        id == null ||
        id == _service?.id ||
        ref.read(appPortsProvider).platform != AppPlatform.macos) {
      return;
    }
    try {
      final services = await port.services();
      if (!mounted) return;
      setState(
        () => _service = (
          id: id,
          name: [
            for (final s in services)
              if (s.id == id) s.name,
          ].firstOrNull,
        ),
      );
    } on Object {
      // The link and its host stand there without it.
    }
  }

  @override
  void didUpdateWidget(CloudTaskView old) {
    super.didUpdateWidget(old);
    unawaited(_readService());
    if (old.task.state != widget.task.state ||
        old.task.link != widget.task.link) {
      _failure = null;
      _forget();
    }
  }

  @override
  void dispose() {
    _code
      ..clear()
      ..dispose();
    super.dispose();
  }

  void _forget() {
    _code.clear();
    _field++;
  }

  /// What the server takes as a code (openapi.yaml `CloudAccountTaskAnswer`).
  static final RegExp _form = RegExp(r'^[\x21-\x7e]{1,2048}$');

  Future<void> _send() async {
    final l = AppLocalizations.of(context);
    // A copied code may have a line break at its end or inside.
    final code = _code.text.replaceAll(RegExp(r'\s'), '');
    if (_busy || code.isEmpty) return;
    final CloudTaskView(:port, :task, :refresh) = widget;
    final valid = _form.hasMatch(code);
    setState(() {
      _forget();
      _busy = valid;
      _failure = valid ? null : l.cloudTaskCodeRefused;
    });
    if (!valid) return;
    String? failure;
    try {
      await port.answerAccountTask(
        task.id,
        code,
        purpose: l.stepUpPurposeCloudCode,
      );
      if (mounted) {
        _sentFor = task.link;
        _sentRead = widget.read;
      }
    } on Object catch (e) {
      final f = apiFailureOrInternal(e);
      failure = switch ((f.code, f.reason)) {
        ('validation_failed', _) => l.cloudTaskCodeRefused,
        (_, 'no_link') => l.cloudTaskLinkOver,
        // The page shows it after the next read.
        (_, 'answer_given') => null,
        _ => apiFailureText(l, f),
      };
    }
    await refresh();
    if (!mounted) return;
    setState(() {
      _busy = false;
      _failure = failure;
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final times = CloudTimes.of(context, ref);
    final task = widget.task;
    final mac = ref.watch(appPortsProvider).platform == AppPlatform.macos;
    final signsIn =
        task.kind == CloudAccountTaskKind.signIn ||
        task.kind == CloudAccountTaskKind.add;
    final failure = _failure;
    final codeWaits =
        task.answerReady ||
        _sentFor == task.link && identical(_sentRead, widget.read);
    final title = switch (task.kind) {
      CloudAccountTaskKind.activate => l.cloudActivate,
      CloudAccountTaskKind.remove => l.cloudRemove,
      CloudAccountTaskKind.signIn => l.cloudSignIn,
      CloudAccountTaskKind.add => l.cloudTaskAdd(dsIsolate(task.label ?? '')),
      _ => '',
    };
    final text = switch (task.state) {
      CloudAccountTaskState.waiting => l.cloudTaskWaiting,
      CloudAccountTaskState.link when !mac => l.cloudTaskOnMac,
      CloudAccountTaskState.link when codeWaits => l.cloudTaskCodeWaits,
      CloudAccountTaskState.link when _sentFor == task.link && !_busy =>
        l.cloudTaskCodeLost,
      CloudAccountTaskState.link when _sentFor != null && !_busy =>
        l.cloudTaskCodeWrong,
      CloudAccountTaskState.link => null,
      CloudAccountTaskState.checking => l.cloudTaskChecking,
      CloudAccountTaskState.done => l.cloudTaskDone(times.when(task.updatedAt)),
      CloudAccountTaskState.refused => [
        l.cloudTaskRefused(times.when(task.updatedAt)),
        if (task.code case final code?) cloudRefusalText(l, code),
      ].join('\n'),
      _ => l.cloudTaskUnknown,
    };
    return Container(
      key: ValueKey('cloud.task.${task.id}'),
      width: double.infinity,
      margin: const EdgeInsets.only(top: DsSpace.s12),
      padding: const EdgeInsets.all(DsSpace.s12),
      decoration: BoxDecoration(
        color: colors.surfaceSunken,
        borderRadius: BorderRadius.circular(DsRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: dsTextStyle(DsType.bodyStrong)
                .copyWith(color: colors.textPrimary),
          ),
          if (text != null)
            Semantics(
              liveRegion: true,
              child: CloudNote(
                text,
                color: task.state == CloudAccountTaskState.refused
                    ? colors.dangerFg
                    : colors.textPrimary,
              ),
            ),
          if (task.state == CloudAccountTaskState.link &&
              signsIn &&
              mac &&
              !codeWaits)
            ..._signIn(l, times),
          if (failure != null)
            Semantics(
              liveRegion: true,
              child: CloudNote(failure, color: colors.dangerFg),
            ),
        ],
      ),
    );
  }

  List<Widget> _signIn(AppLocalizations l, CloudTimes times) {
    final colors = context.dsColors;
    final url = cloudBrowserUrl(widget.task.link);
    final until = widget.task.linkExpiresAt;
    if (url == null || (until != null && !until.isAfter(times.now))) {
      return [CloudNote(l.cloudTaskLinkOver, color: colors.warningFg)];
    }
    final service = _service;
    return [
      CloudNote(
        l.cloudTaskLink(dsIsolate(url.host)),
        color: colors.textPrimary,
      ),
      if (service != null && service.id == widget.task.serviceId)
        switch (service.name) {
          final name? => CloudNote(l.cloudTaskFrom(dsIsolate(name))),
          null => CloudNote(l.cloudTaskFromUnknown, color: colors.warningFg),
        },
      if (until != null) CloudNote(l.cloudTaskLinkUntil(times.when(until))),
      const SizedBox(height: DsSpace.s8),
      DsButton(
        key: const ValueKey('cloud.task.open'),
        label: l.cloudTaskOpenLink,
        onPressed: () =>
            unawaited(ref.read(appPortsProvider).browser.open(url)),
      ),
      const SizedBox(height: DsSpace.s8),
      KeyedSubtree(
        key: ValueKey(_field),
        child: TextField(
          key: const ValueKey('cloud.task.code'),
          controller: _code,
          enabled: !_busy,
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          enableIMEPersonalizedLearning: false,
          decoration: InputDecoration(labelText: l.cloudTaskCode),
          onSubmitted: (_) => unawaited(_send()),
        ),
      ),
      const SizedBox(height: DsSpace.s8),
      ValueListenableBuilder(
        valueListenable: _code,
        builder: (context, value, _) => DsButton(
          key: const ValueKey('cloud.task.send'),
          label: l.cloudTaskSend,
          style: DsButtonStyle.primary,
          loading: _busy,
          onPressed: _busy || value.text.trim().isEmpty
              ? null
              : () => unawaited(_send()),
        ),
      ),
    ];
  }
}
