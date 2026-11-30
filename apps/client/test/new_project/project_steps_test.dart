// SPDX-License-Identifier: Apache-2.0

// The step component shared by "New project" and "Add forums for existing folders" (01 6.9,
// 01 6.10): one step order, one server call per step, one readiness rule, one sleep.

import 'dart:async';

import 'package:client/app/api_failure.dart';
import 'package:client/new_project/new_project_flow.dart';
import 'package:client/new_project/project_steps.dart';
import 'package:client/new_project/project_sync_flow.dart';
import 'package:domain/domain.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

final _space = SpaceId.parse('0192f4a0-7b1c-72d4-8bae-000000000001');
final _forum = ChannelId.parse('0192f4a0-7b1c-72d4-8bae-000000000002');
final _spaceRunner = PrincipalId.parse('0192f4a0-7b1c-72d4-8bae-000000000003');
final _otherRunner = PrincipalId.parse('0192f4a0-7b1c-72d4-8bae-000000000004');

/// A port that records the server steps in order.
final class _Port implements NewProjectPort, ProjectFolderSource {
  final List<String> calls = [];
  final List<String> keys = [];
  BindingReadiness? answer = const BindingReadiness(ready: true);

  @override
  Future<RunnerFolders> folders(PrincipalId runner) async =>
      const RunnerFolders(names: ['site'], reported: true);

  @override
  Future<ChannelId> createForum(
    SpaceId space,
    String name, {
    required String idempotencyKey,
  }) async {
    calls.add('createForum');
    keys.add(idempotencyKey);
    return _forum;
  }

  @override
  Future<void> assignRunner(ChannelId forum, PrincipalId agent) async =>
      calls.add('assignRunner');

  @override
  Future<void> bind(
    ChannelId forum, {
    required String workspaceRef,
    required String provision,
    String? repositoryUrl,
  }) async => calls.add('bind $provision');

  @override
  Future<void> grantUpload(
    ChannelId forum,
    PrincipalId runner, {
    required String idempotencyKey,
  }) async {
    calls.add('grantUpload');
    keys.add(idempotencyKey);
  }

  @override
  Future<BindingReadiness?> readiness(ChannelId forum) async {
    calls.add('readiness');
    return answer;
  }

  @override
  Future<void> saveIdea(ChannelId forum, String idea) async {}

  @override
  Future<String> postIdea(ChannelId forum, String idea) async {
    calls.add('postIdea');
    return 'entry';
  }
}

String _call(NewProjectStep s) => switch (s) {
  NewProjectStep.createForum => 'createForum',
  NewProjectStep.assignRunner => 'assignRunner',
  NewProjectStep.bindProject => 'bind',
  NewProjectStep.grantUpload => 'grantUpload',
  NewProjectStep.prepareFolder => 'readiness',
  NewProjectStep.postIdea => 'postIdea',
};

void main() {
  test(
    'the step order, with the runner step and the idea step only when asked',
    () {
      expect(ProjectSteps.sequence(assignRunner: false, idea: false), [
        NewProjectStep.createForum,
        NewProjectStep.bindProject,
        NewProjectStep.grantUpload,
        NewProjectStep.prepareFolder,
      ]);
      expect(ProjectSteps.sequence(assignRunner: true, idea: true), [
        NewProjectStep.createForum,
        NewProjectStep.assignRunner,
        NewProjectStep.bindProject,
        NewProjectStep.grantUpload,
        NewProjectStep.prepareFolder,
        NewProjectStep.postIdea,
      ]);
    },
  );

  test('both callers run the server steps in the shared order', () async {
    var n = 0;
    final port = _Port();
    final created = NewProjectFlow(
      port: port,
      space: _space,
      spaceRunner: _spaceRunner,
      pollInterval: const Duration(seconds: 1),
      wait: const Duration(seconds: 5),
      nameMaxChars: 64,
      now: () => DateTime.utc(2026, 11, 30),
      newKey: () => 'key-${++n}',
      sleep: (_) async {},
    )..runner = _otherRunner;
    created
      ..mode = NewProjectMode.existing
      ..name = 'site'
      ..folder = 'site';
    await created.run();
    final order = ProjectSteps.sequence(assignRunner: true, idea: false);
    expect(created.steps, order);
    expect(port.calls.map((c) => c.split(' ').first), order.map(_call));

    final syncPort = _Port();
    final synced = ProjectSyncFlow(
      port: syncPort,
      source: syncPort,
      space: _space,
      spaceRunner: _spaceRunner,
      pollInterval: const Duration(seconds: 1),
      wait: const Duration(seconds: 5),
      now: () => DateTime.utc(2026, 11, 30),
      newKey: () => 'key-${++n}',
      sleep: (_) async {},
    )..runner = _otherRunner;
    await synced.load();
    await synced.run();
    expect(syncPort.calls.map((c) => c.split(' ').first), order.map(_call));
    expect(syncPort.calls, contains('bind none'));
    created.dispose();
    synced.dispose();
  });

  test(
    'the forum key is one per name, the grant key one per project',
    () async {
      var n = 0;
      final port = _Port();
      final steps = ProjectSteps(
        port: port,
        space: _space,
        newKey: () => 'key-${++n}',
      );
      Future<void> run(NewProjectStep s, String name) => steps.perform(
        s,
        name: name,
        runner: _spaceRunner,
        workspaceRef: name,
        provision: 'init',
      );
      await run(NewProjectStep.createForum, 'site');
      await run(NewProjectStep.createForum, 'site');
      await run(NewProjectStep.createForum, 'blog');
      await run(NewProjectStep.grantUpload, 'blog');
      await run(NewProjectStep.grantUpload, 'blog');
      expect(port.keys, ['key-1', 'key-1', 'key-2', 'key-3', 'key-3']);
      expect(steps.forum, _forum);
      expect(
        () => run(NewProjectStep.postIdea, 'blog'),
        throwsA(isA<StateError>()),
      );
    },
  );

  test('one readiness read: ready, still provisioning, or a reason', () async {
    final port = _Port();
    final steps = ProjectSteps(port: port, space: _space, newKey: () => 'k');
    await steps.perform(
      NewProjectStep.createForum,
      name: 'site',
      runner: null,
      workspaceRef: 'site',
      provision: 'none',
    );
    expect(await steps.ready(), isTrue);
    port.answer = null;
    expect(await steps.ready(), isFalse);
    port.answer = const BindingReadiness(ready: false, reason: 'provisioning');
    expect(await steps.ready(), isFalse);
    port.answer = const BindingReadiness(ready: false, reason: 'folder_taken');
    await expectLater(
      steps.ready(),
      throwsA(
        isA<ApiFailure>()
            .having((f) => f.kind, 'kind', ApiFailureKind.notReady)
            .having((f) => f.code, 'code', 'folder_taken'),
      ),
    );
  });

  test('close ends a running wait', () async {
    final sleep = StepSleep();
    final done = Completer<void>();
    unawaited(sleep.sleep(const Duration(hours: 1)).then(done.complete));
    sleep.close();
    await done.future.timeout(const Duration(seconds: 1));
    expect(done.isCompleted, isTrue);
  });

  test(
    'every step and row state has its own screen reader word (issue 1251)',
    () {
      for (final locale in const [Locale('en'), Locale('de')]) {
        final l = lookupAppLocalizations(locale);
        final other = l.newProjectStepStateOf('x', 'not-a-state');
        final steps = {
          for (final s in NewProjectStepState.values)
            l.newProjectStepStateOf('x', s.name),
        };
        expect(steps, hasLength(NewProjectStepState.values.length));
        expect(steps, isNot(contains(other)));
        final rowOther = l.projectSyncRowStateOf('x', 'not-a-state');
        final rows = {
          for (final s in ProjectSyncRowState.values)
            l.projectSyncRowStateOf('x', s.name),
        };
        expect(rows, hasLength(ProjectSyncRowState.values.length));
        expect(rows, isNot(contains(rowOther)));
      }
    },
  );
}
