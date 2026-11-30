// SPDX-License-Identifier: Apache-2.0

/// The steps of one project, shared by the dialog "New project" ([NewProjectFlow], 01 6.9) and
/// "Add forums for existing folders" (`ProjectSyncFlow`, 01 6.10): the step order, the server
/// call of each step with its idempotency keys, one read of the readiness, and the sleep
/// between readiness reads that a closed dialog cancels.
library;

import 'dart:async';

import 'package:domain/domain.dart';

import '../app/api_failure.dart';
import 'new_project_flow.dart';

/// The server side of one project: the forum and the keys it already has, so a repeated step
/// creates nothing twice (D-M4-43-8).
///
/// Example:
/// ```dart
/// final project = ProjectSteps(port: port, space: space.id, newKey: ids.next);
/// for (final step in ProjectSteps.sequence(assignRunner: false, idea: false)) {
///   if (step == NewProjectStep.prepareFolder) break;
///   await project.perform(step, name: 'website', runner: runner,
///       workspaceRef: 'website', provision: 'none');
/// }
/// ```
final class ProjectSteps {
  /// Creates the steps of a project in [space]; [newKey] makes an `Idempotency-Key`.
  ProjectSteps({
    required this._port,
    required this.space,
    required this._newKey,
  });

  final NewProjectPort _port;
  final String Function() _newKey;
  String? _key;
  String? _keyName;
  String? _grantKey;

  /// The space.
  final SpaceId space;

  /// The steps in order (01 6.9 item 3): [NewProjectStep.assignRunner] only with
  /// [assignRunner] (the runner is not the space's default operator), [NewProjectStep.postIdea]
  /// only with [idea].
  static List<NewProjectStep> sequence({
    required bool assignRunner,
    required bool idea,
  }) => [
    NewProjectStep.createForum,
    if (assignRunner) NewProjectStep.assignRunner,
    NewProjectStep.bindProject,
    NewProjectStep.grantUpload,
    NewProjectStep.prepareFolder,
    if (idea) NewProjectStep.postIdea,
  ];

  /// The created forum, or null before.
  ChannelId? get forum => _forum;
  ChannelId? _forum;

  /// Runs the server call of [step] ([NewProjectStep.createForum], `assignRunner`,
  /// `bindProject` or `grantUpload`); throws [ApiFailure]. The forum key is one per
  /// [name], so a retry of the same request is answered from the server's record and a changed
  /// name is a new request; the grant key is one per project.
  Future<void> perform(
    NewProjectStep step, {
    required String name,
    required PrincipalId? runner,
    required String workspaceRef,
    required String provision,
    String? repositoryUrl,
  }) async {
    switch (step) {
      case NewProjectStep.createForum:
        if (_key == null || _keyName != name) {
          _key = _newKey();
          _keyName = name;
        }
        _forum = await _port.createForum(space, name, idempotencyKey: _key!);
      case NewProjectStep.assignRunner:
        await _port.assignRunner(_forum!, runner!);
      case NewProjectStep.bindProject:
        await _port.bind(
          _forum!,
          workspaceRef: workspaceRef,
          provision: provision,
          repositoryUrl: repositoryUrl,
        );
      case NewProjectStep.grantUpload:
        await _port.grantUpload(
          _forum!,
          runner!,
          idempotencyKey: _grantKey ??= _newKey(),
        );
      case NewProjectStep.prepareFolder || NewProjectStep.postIdea:
        throw StateError('$step is not a server step of ProjectSteps');
    }
  }

  /// Reads the readiness once (09 18.12): true when the runner reported the project ready,
  /// false while there is no binding, no reason or `provisioning`; throws
  /// [ApiFailure.notReady] with any other reason.
  Future<bool> ready() async {
    final r = await _port.readiness(_forum!);
    if (r != null && r.ready) return true;
    final reason = r?.reason;
    if (reason != null && reason != 'provisioning') {
      throw ApiFailure.notReady(reason);
    }
    return false;
  }
}

/// The wait between readiness reads: [sleep] waits on a timer that [close] cancels, so a
/// closed dialog leaves no timer behind; a given sleep (tests pass a fake) replaces the timer.
final class StepSleep {
  /// Creates the wait; [given] replaces the timer.
  StepSleep([this._given]);

  final Future<void> Function(Duration)? _given;
  Timer? _timer;
  Completer<void>? _wake;

  /// Waits [d].
  Future<void> sleep(Duration d) {
    final given = _given;
    if (given != null) return given(d);
    final wake = _wake = Completer<void>();
    _timer = Timer(d, () {
      if (!wake.isCompleted) wake.complete();
    });
    return wake.future;
  }

  /// Cancels the timer and ends a running wait.
  void close() {
    _timer?.cancel();
    final wake = _wake;
    if (wake != null && !wake.isCompleted) wake.complete();
  }
}
