// SPDX-License-Identifier: Apache-2.0

// The banner of a project forum that is not ready (01 6.9 item 8; 09 18.12 and 18.16;
// F-PROJEKT-BEREIT): the cause, an offline runner, the action for an owner, and nothing once
// the project is ready. The readiness is one provider per forum (#1258): no read without
// `manage`, a failed read as its own state with "Check again", one read for the banners of a
// forum on screen, and a failed action that is no answer of the server shown, not thrown.

import 'package:client/app/api_failure.dart';
import 'package:client/app/providers/person.dart';
import 'package:client/forum/project_readiness.dart';
import 'package:client/forum/providers.dart';
import 'package:client/thread/providers.dart' show channelAccessProvider;
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';
import 'package:local_store/local_store.dart' show AccessLevel, AccessView;

import '../support/widgets.dart';

final _forum = ChannelId.parse('0192f4a0-7b1c-72d4-8bae-000000000002');
final _runner = PrincipalId.parse('0192f4a0-7b1c-72d4-8bae-000000000003');

/// A port with scripted readiness that records the actions.
final class FakeReadiness implements ProjectReadinessPort {
  FakeReadiness(this.views, {this.actionError});

  /// The answers of [read] in order, a view or an error to throw; the last one repeats.
  final List<Object?> views;

  /// What [setRunner] throws, or null.
  final Object? actionError;
  final List<String> calls = [];

  @override
  Future<ProjectReadinessView?> read(ChannelId forum) async {
    calls.add('read');
    final next = views.length > 1 ? views.removeAt(0) : views.first;
    if (next is ProjectReadinessView?) return next;
    throw next;
  }

  @override
  Future<void> setRunner(
    ChannelId forum,
    PrincipalId agent, {
    required String reason,
    required String purpose,
  }) async {
    calls.add('setRunner ${agent.value}');
    final error = actionError;
    if (error != null) throw error;
  }

  @override
  Future<void> renameFolder(
    ChannelId forum,
    String workspaceRef, {
    required String reason,
    required String purpose,
  }) async => calls.add('renameFolder $workspaceRef');
}

/// The access of a person with or without `manage` in the forum.
AccessView _access({required bool manage}) => AccessView(
  level: AccessLevel.write,
  capabilities: [if (manage) Capability.manage],
);

/// Pumps [banners] banners of the forum (the post list and a chat show one each); [manage] is
/// the reader's capability in the forum.
Future<AppLocalizations> pumpBanner(
  WidgetTester tester,
  FakeReadiness port, {
  bool owner = true,
  bool manage = true,
  int banners = 1,
}) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        projectReadinessPortProvider.overrideWithValue(port),
        isOwnerProvider.overrideWith((ref) async => owner),
        channelAccessProvider(_forum.value)
            .overrideWith((ref) => Stream.value(_access(manage: manage))),
      ],
      child: hostScreen(
        Scaffold(
          body: Column(
            children: [
              for (var i = 0; i < banners; i++)
                ProjectReadinessBanner(
                  key: ValueKey('banner$i'),
                  forum: _forum,
                  forumName: 'Shop',
                ),
            ],
          ),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return AppLocalizations.delegate.load(const Locale('en'));
}

void main() {
  testWidgets(
    'project_not_ready without a reason names the cause and an offline runner',
    (tester) async {
      final port = FakeReadiness([
        const ProjectReadinessView(
          ready: false,
          runnerName: 'Claude Code',
          runnerOffline: true,
        ),
      ]);
      final l = await pumpBanner(tester, port);
      expect(
        find.text(l.projectNotReady(l.projectReasonWaiting)),
        findsOneWidget,
      );
      expect(find.text(l.projectRunnerOffline('Claude Code')), findsOneWidget);
      expect(
        find.byKey(const ValueKey('project.banner.setRunner')),
        findsNothing,
      );
      await tester.tap(find.byKey(const ValueKey('project.banner.check')));
      await tester.pumpAndSettle();
      expect(port.calls, ['read', 'read']);
    },
  );

  testWidgets(
    'a chat agent as operator: the owner makes the runner the operator and the banner goes',
    (tester) async {
      final port = FakeReadiness([
        ProjectReadinessView(
          ready: false,
          reason: reasonOperatorCannotServe,
          runnerName: 'Hermes',
          fixRunner: ReadinessRunner(id: _runner, name: 'Claude Code'),
        ),
        const ProjectReadinessView(ready: true),
      ]);
      final l = await pumpBanner(tester, port);
      expect(
        find.text(l.projectNotReady(l.projectReasonOperatorCannotServe)),
        findsOneWidget,
      );
      await tester.tap(find.text(l.projectActionSetRunner('Claude Code')));
      await tester.pumpAndSettle();
      expect(port.calls, ['read', 'setRunner ${_runner.value}', 'read']);
      expect(find.byKey(const ValueKey('project.banner')), findsNothing);
    },
  );

  testWidgets('a taken folder: the owner names another folder', (tester) async {
    final port = FakeReadiness([
      const ProjectReadinessView(ready: false, reason: reasonWorkspaceExists),
      const ProjectReadinessView(ready: false, reason: 'provisioning'),
    ]);
    final l = await pumpBanner(tester, port);
    await tester.tap(find.byKey(const ValueKey('project.banner.rename')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const ValueKey('project.rename.field')),
      'shop-2',
    );
    await tester.tap(find.byKey(const ValueKey('project.rename.save')));
    await tester.pumpAndSettle();
    expect(port.calls, ['read', 'renameFolder shop-2', 'read']);
    expect(
      find.text(l.projectNotReady(l.projectReasonProvisioning)),
      findsOneWidget,
    );
  });

  testWidgets(
    'a person who is not an owner sees the cause without the owner action',
    (tester) async {
      final port = FakeReadiness([
        ProjectReadinessView(
          ready: false,
          reason: reasonOperatorCannotServe,
          fixRunner: ReadinessRunner(id: _runner, name: 'Claude Code'),
        ),
      ]);
      await pumpBanner(tester, port, owner: false);
      expect(
        find.byKey(const ValueKey('project.banner.reason')),
        findsOneWidget,
      );
      expect(
        find.byKey(const ValueKey('project.banner.setRunner')),
        findsNothing,
      );
    },
  );

  testWidgets('a ready project and an unreadable binding show nothing', (
    tester,
  ) async {
    await pumpBanner(
      tester,
      FakeReadiness([const ProjectReadinessView(ready: true)]),
    );
    expect(find.byKey(const ValueKey('project.banner')), findsNothing);
    await pumpBanner(tester, FakeReadiness([null]));
    expect(find.byKey(const ValueKey('project.banner')), findsNothing);
  });

  testWidgets('a reader without manage is never asked about and sees nothing', (
    tester,
  ) async {
    final port = FakeReadiness([
      const ProjectReadinessView(ready: false, reason: reasonWorkspaceExists),
    ]);
    await pumpBanner(tester, port, manage: false);
    expect(port.calls, isEmpty);
    expect(find.byKey(const ValueKey('project.banner')), findsNothing);
  });

  testWidgets(
    'a failed read is its own state with Check again, not a ready project',
    (tester) async {
      final port = FakeReadiness([
        const ApiFailure.offline(),
        const ProjectReadinessView(ready: false, reason: 'provisioning'),
      ]);
      final l = await pumpBanner(tester, port);
      expect(
        find.text(l.projectReadinessFailed(l.newProjectErrOffline)),
        findsOneWidget,
      );
      expect(
        find.byKey(const ValueKey('project.banner.readFailed')),
        findsOneWidget,
      );
      // One read: Riverpod does not repeat a failed read by itself.
      expect(port.calls, ['read']);
      await tester.tap(find.byKey(const ValueKey('project.banner.check')));
      await tester.pumpAndSettle();
      expect(port.calls, ['read', 'read']);
      expect(
        find.text(l.projectNotReady(l.projectReasonProvisioning)),
        findsOneWidget,
      );
      expect(
        find.byKey(const ValueKey('project.banner.readFailed')),
        findsNothing,
      );
    },
  );

  testWidgets('the banners of a forum share one read, also across a remount', (
    tester,
  ) async {
    final port = FakeReadiness([
      const ProjectReadinessView(ready: false, reason: 'provisioning'),
    ]);
    await pumpBanner(tester, port, banners: 2);
    expect(find.byKey(const ValueKey('project.banner')), findsNWidgets(2));
    expect(port.calls, ['read']);
    // A chat switch: the chat's banner is replaced while the post list keeps its own.
    await pumpBanner(tester, port);
    expect(find.byKey(const ValueKey('project.banner')), findsOneWidget);
    expect(port.calls, ['read']);
  });

  testWidgets(
    'an action that fails with an error of no answer shows a sentence and reads again',
    (tester) async {
      final port = FakeReadiness([
        ProjectReadinessView(
          ready: false,
          reason: reasonOperatorCannotServe,
          fixRunner: ReadinessRunner(id: _runner, name: 'Claude Code'),
        ),
      ], actionError: StateError('defect'));
      final l = await pumpBanner(tester, port);
      await tester.tap(find.text(l.projectActionSetRunner('Claude Code')));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(
        find.text(l.projectActionFailed(problemText(l, 'internal_error'))),
        findsOneWidget,
      );
      expect(port.calls, ['read', 'setRunner ${_runner.value}', 'read']);
    },
  );
}
