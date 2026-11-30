// SPDX-License-Identifier: Apache-2.0

/// The banner of a project forum that is not ready (01 6.9 item 8; 09 18.12 and 18.16;
/// docs/decisions.d/F-PROJEKT-BEREIT.md): the cause from `ready_reason`, that the runner is
/// offline, and the action that fixes the cause. Desktop and phone show the same banner over
/// the post list and over a chat of the forum.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' as wire;
import 'package:auth/auth.dart' show stepUpPurposeExtra;
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import '../app/project_binding.dart';
import '../app/providers/person.dart' show isOwnerProvider;
import '../thread/providers.dart' show channelAccessProvider;
import 'providers.dart';

/// The ready reason the server derives for an operator that cannot serve a project (09 18.16).
const String reasonOperatorCannotServe = 'operator_cannot_serve_project';

/// The ready reason of a folder the runner did not create (09 18.12).
const String reasonWorkspaceExists = 'workspace_exists';

/// An active agent that can serve a project: the target of "Make NAME the runner".
@immutable
final class ReadinessRunner {
  /// Creates the entry.
  const ReadinessRunner({required this.id, required this.name});

  /// The agent.
  final PrincipalId id;

  /// Its display name.
  final String name;
}

/// What the banner shows of a project forum.
@immutable
final class ProjectReadinessView {
  /// Creates the view.
  const ProjectReadinessView({
    required this.ready,
    this.reason,
    this.runnerName,
    this.runnerOffline = false,
    this.fixRunner,
  });

  /// Whether the runner reported the project ready.
  final bool ready;

  /// `ready_reason`, or null.
  final String? reason;

  /// The display name of the forum's effective operator, or null without one.
  final String? runnerName;

  /// Whether that agent is offline.
  final bool runnerOffline;

  /// The only active agent that can serve a project, the target of "Make NAME the runner";
  /// null when there is none or more than one.
  final ReadinessRunner? fixRunner;
}

/// The server side of the banner; every method throws [ApiFailure] for an answer of the server
/// or the login layer.
abstract interface class ProjectReadinessPort {
  /// The readiness of the binding of [forum], or null when the forum has none or the reader
  /// may not read it (`getChannelBehavior` needs `manage`: `403` and `404` are null). Any other
  /// failure of the behaviour read throws; the reads of the operator and the runners only leave
  /// their part out.
  Future<ProjectReadinessView?> read(ChannelId forum);

  /// Makes [agent] the operator of [forum] (`setChannelOperator`) with the audit [reason]; the
  /// step-up prompt names [purpose].
  Future<void> setRunner(
    ChannelId forum,
    PrincipalId agent, {
    required String reason,
    required String purpose,
  });

  /// Binds [forum] to the folder [workspaceRef] and keeps the other values of its binding
  /// (`putProjectBinding`).
  Future<void> renameFolder(
    ChannelId forum,
    String workspaceRef, {
    required String reason,
    required String purpose,
  });
}

/// [ProjectReadinessPort] over the client of the signed-in session (DPoP, refresh and the
/// step-up interceptor apply).
final class ApiProjectReadinessPort implements ProjectReadinessPort {
  /// Creates the port.
  ApiProjectReadinessPort(this._api);

  final wire.ApiClient _api;

  @override
  Future<ProjectReadinessView?> read(ChannelId forum) async {
    final wire.ProjectBinding? binding;
    try {
      binding = (await _api.getChannelsApi().getChannelBehavior(
        channelId: forum.value,
      )).data?.projectBinding;
    } on Object catch (e) {
      final failure = apiFailureOf(e);
      if (failure == null) rethrow;
      if (failure.kind == ApiFailureKind.problem &&
          (failure.code == 'forbidden' || failure.code == 'not_found')) {
        return null;
      }
      throw failure;
    }
    if (binding == null) return null;
    if (binding.ready) return const ProjectReadinessView(ready: true);
    String? name;
    var offline = false;
    try {
      final channel = (await _api.getChannelsApi().getChannel(
        channelId: forum.value,
      )).data!.channel;
      final operator = channel.operator_.effectiveAgentId;
      if (operator != null) {
        final agent = (await _api.getAgentsApi().getAgent(agentId: operator))
            .data!;
        name = agent.displayName;
        offline = agent.presence.state == wire.AgentRuntimeState.offline;
      }
    } on Object {
      // Without the operator the banner still names the cause.
    }
    ReadinessRunner? fix;
    if (binding.readyReason == reasonOperatorCannotServe) {
      fix = await _onlyRunner();
    }
    return ProjectReadinessView(
      ready: false,
      reason: binding.readyReason,
      runnerName: name,
      runnerOffline: offline,
      fixRunner: fix,
    );
  }

  /// The only active agent that can serve a project, or null.
  Future<ReadinessRunner?> _onlyRunner() async {
    final found = <ReadinessRunner>[];
    try {
      String? cursor;
      do {
        final page = (await _api.getAgentsApi().listAgents(cursor: cursor))
            .data!;
        for (final a in page.items) {
          if (a.status == wire.AgentStatusEnum.active &&
              a.adapterKind == codeRunnerAdapterKind) {
            found.add(
              ReadinessRunner(id: PrincipalId.parse(a.id), name: a.displayName),
            );
          }
        }
        cursor = page.nextCursor;
      } while (cursor != null);
    } on Object {
      return null;
    }
    return found.length == 1 ? found.single : null;
  }

  @override
  Future<void> setRunner(
    ChannelId forum,
    PrincipalId agent, {
    required String reason,
    required String purpose,
  }) => _guard(() async {
    final channels = _api.getChannelsApi();
    final current = (await channels.getChannel(channelId: forum.value)).data!;
    await channels.setChannelOperator(
      channelId: forum.value,
      ifMatch: '"${current.channel.version}"',
      operatorSet: wire.OperatorSet(
        (b) => b
          ..mode = wire.OperatorMode.agent
          ..agentId = agent.value
          ..reason = reason,
      ),
      extra: {stepUpPurposeExtra: purpose},
    );
  });

  @override
  Future<void> renameFolder(
    ChannelId forum,
    String workspaceRef, {
    required String reason,
    required String purpose,
  }) => _guard(() async {
    final channels = _api.getChannelsApi();
    final current = (await channels.getChannelBehavior(channelId: forum.value))
        .data
        ?.projectBinding;
    if (current == null) {
      throw const ApiFailure.problem('not_found');
    }
    await channels.putProjectBinding(
      channelId: forum.value,
      ifMatch: '"${current.version}"',
      projectBindingPut: wire.ProjectBindingPut(
        (b) => b
          ..workspaceRef = workspaceRef
          ..provision = current.provision
          ..repositoryUrl = current.repositoryUrl
          ..defaultBranch = current.defaultBranch
          ..runnerConfig.replace(current.runnerConfig)
          ..reason = reason,
      ),
      extra: {stepUpPurposeExtra: purpose},
    );
  });

  static Future<T> _guard<T>(Future<T> Function() call) async {
    try {
      return await call();
    } on Object catch (e) {
      final failure = apiFailureOf(e);
      if (failure == null) rethrow;
      throw failure;
    }
  }
}

/// The sentence of the cause [reason] in the banner (09 18.12, 18.16).
String projectReasonText(AppLocalizations l, String? reason) =>
    switch (reason) {
      null || '' => l.projectReasonWaiting,
      reasonOperatorCannotServe => l.projectReasonOperatorCannotServe,
      'provisioning' => l.projectReasonProvisioning,
      final code => readyReasonText(l, code),
    };

/// The sentence of a failed owner action of the banner: a `conflict` of the folder has its own
/// sentence (the folder is bound to another forum), every other failure that of
/// [apiFailureText].
String projectActionFailureText(AppLocalizations l, ApiFailure failure) =>
    failure.kind == ApiFailureKind.problem && failure.code == 'conflict'
    ? l.newProjectErrFolderBound
    : apiFailureText(l, failure);

/// The banner of the project forum [forum] (F-PROJEKT-BEREIT): nothing for a reader without
/// `manage` (who cannot read the binding, so nothing is asked), while the readiness loads and
/// while the project is ready; otherwise the cause, an offline runner and, for an owner
/// (`isOwnerProvider`), the action that fixes the cause. A failed read shows as its own state.
/// Both show "Check again". The readiness comes from [projectReadinessProvider], one read for
/// all banners of the forum on screen.
class ProjectReadinessBanner extends ConsumerStatefulWidget {
  /// Creates the banner.
  const ProjectReadinessBanner({
    super.key,
    required this.forum,
    required this.forumName,
  });

  /// The forum.
  final ChannelId forum;

  /// Its name, for the step-up prompt.
  final String forumName;

  @override
  ConsumerState<ProjectReadinessBanner> createState() =>
      _ProjectReadinessBannerState();
}

class _ProjectReadinessBannerState
    extends ConsumerState<ProjectReadinessBanner> {
  bool _busy = false;
  ApiFailure? _failure;

  @override
  void didUpdateWidget(ProjectReadinessBanner old) {
    super.didUpdateWidget(old);
    if (old.forum != widget.forum) _failure = null;
  }

  void _checkAgain() =>
      ref.invalidate(projectReadinessProvider(widget.forum.value));

  /// Runs the owner action [fn]; any failure shows below the cause (an error that is no answer
  /// of the server as `internal_error`), and the readiness is read again.
  Future<void> _act(Future<void> Function(ProjectReadinessPort port) fn) async {
    final port = ref.read(projectReadinessPortProvider);
    if (port == null || _busy) return;
    setState(() {
      _busy = true;
      _failure = null;
    });
    ApiFailure? failure;
    try {
      await fn(port);
    } on Object catch (e) {
      failure = apiFailureOrInternal(e);
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      _failure = failure;
    });
    _checkAgain();
  }

  Future<void> _rename(AppLocalizations l) async {
    final name = await showDialog<String>(
      context: context,
      builder: (_) => const _FolderNameDialog(),
    );
    if (name == null || name.trim().isEmpty) return;
    await _act(
      (port) => port.renameFolder(
        widget.forum,
        name.trim(),
        reason: l.newProjectAuditReason,
        purpose: l.stepUpPurposeNewProject(widget.forumName),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    // The behaviour read needs `manage`; without it the server would refuse every read.
    final access = ref.watch(channelAccessProvider(widget.forum.value)).value;
    if (!(access?.capabilities.contains(Capability.manage) ?? false)) {
      return const SizedBox.shrink();
    }
    final readiness = ref.watch(projectReadinessProvider(widget.forum.value));
    final l = AppLocalizations.of(context);
    final error = readiness.error;
    if (error != null) {
      return _frame(
        context,
        l,
        title: l.projectReadinessFailed(
          apiFailureText(l, apiFailureOrInternal(error)),
        ),
        titleKey: const ValueKey('project.banner.readFailed'),
        checking: readiness.isLoading,
      );
    }
    final view = readiness.value;
    if (view == null || view.ready) return const SizedBox.shrink();
    // The actions are owner actions with step-up (05 channel.operator.set, channel.project.bind).
    final owner = ref.watch(isOwnerProvider).value ?? false;
    final colors = context.dsColors;
    final fix = view.fixRunner;
    final failure = _failure;
    return _frame(
      context,
      l,
      title: l.projectNotReady(projectReasonText(l, view.reason)),
      titleKey: const ValueKey('project.banner.reason'),
      checking: readiness.isLoading,
      details: [
        if (view.runnerOffline && view.runnerName != null)
          Text(
            l.projectRunnerOffline(view.runnerName!),
            key: const ValueKey('project.banner.offline'),
            style: dsTextStyle(DsType.bodySm),
          ),
        if (failure != null)
          Text(
            l.projectActionFailed(projectActionFailureText(l, failure)),
            key: const ValueKey('project.banner.failure'),
            style: dsTextStyle(DsType.bodySm).copyWith(color: colors.dangerFg),
          ),
      ],
      actions: [
        if (owner && view.reason == reasonOperatorCannotServe && fix != null)
          DsButton(
            key: const ValueKey('project.banner.setRunner'),
            label: l.projectActionSetRunner(fix.name),
            loading: _busy,
            onPressed: _busy
                ? null
                : () => unawaited(
                    _act(
                      (port) => port.setRunner(
                        widget.forum,
                        fix.id,
                        reason: l.newProjectAuditReason,
                        purpose: l.stepUpPurposeNewProject(widget.forumName),
                      ),
                    ),
                  ),
          ),
        if (owner && view.reason == reasonWorkspaceExists)
          DsButton(
            key: const ValueKey('project.banner.rename'),
            label: l.projectActionRenameFolder,
            loading: _busy,
            onPressed: _busy ? null : () => unawaited(_rename(l)),
          ),
      ],
    );
  }

  /// The warning frame with [title], [details], the [actions] and "Check again", disabled while
  /// an action runs or the readiness is read again ([checking]).
  Widget _frame(
    BuildContext context,
    AppLocalizations l, {
    required String title,
    required Key titleKey,
    required bool checking,
    List<Widget> details = const [],
    List<Widget> actions = const [],
  }) {
    final tone = dsToneColors(context, DsTone.warning);
    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: DsSpace.s8,
        vertical: DsSpace.s4,
      ),
      child: Semantics(
        container: true,
        liveRegion: true,
        child: Container(
          key: const ValueKey('project.banner'),
          padding: const EdgeInsets.all(DsSpace.s8),
          decoration: BoxDecoration(
            color: tone.subtle,
            border: Border.all(color: tone.border),
            borderRadius: BorderRadius.circular(DsRadius.sm),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                title,
                key: titleKey,
                style: dsTextStyle(DsType.bodyStrong).copyWith(color: tone.fg),
              ),
              ...details,
              const SizedBox(height: DsSpace.s4),
              Wrap(
                spacing: DsSpace.s8,
                runSpacing: DsSpace.s4,
                children: [
                  ...actions,
                  DsButton(
                    key: const ValueKey('project.banner.check'),
                    label: l.projectActionCheckAgain,
                    style: DsButtonStyle.ghost,
                    onPressed: _busy || checking ? null : _checkAgain,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Asks for a new folder name.
class _FolderNameDialog extends StatefulWidget {
  const _FolderNameDialog();

  @override
  State<_FolderNameDialog> createState() => _FolderNameDialogState();
}

class _FolderNameDialogState extends State<_FolderNameDialog> {
  final TextEditingController _name = TextEditingController();

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l.projectRenameFolderTitle),
      content: TextField(
        key: const ValueKey('project.rename.field'),
        controller: _name,
        autofocus: true,
        decoration: InputDecoration(labelText: l.projectRenameFolderTitle),
        onSubmitted: (v) => Navigator.of(context).pop(v),
      ),
      actions: [
        DsButton(
          label: l.newProjectCancel,
          onPressed: () => Navigator.of(context).pop(),
        ),
        DsButton(
          key: const ValueKey('project.rename.save'),
          label: l.projectRenameFolderSave,
          style: DsButtonStyle.primary,
          onPressed: () => Navigator.of(context).pop(_name.text),
        ),
      ],
    );
  }
}
