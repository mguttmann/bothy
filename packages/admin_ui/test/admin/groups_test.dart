// SPDX-License-Identifier: Apache-2.0

// Groups (brief M4-26 Tests): create, rename, delete, members with expiry; every change asks
// once and then for the step-up (05: group.create, group.update, group.delete,
// group.member.add, group.member.remove).

import 'package:admin_ui/admin_ui.dart';
import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support.dart';

void main() {
  late GlobalKey<NavigatorState> navigator;
  late FakeAdminRepository repository;
  late List<String> opened;
  late int back;

  setUp(() {
    navigator = GlobalKey<NavigatorState>();
    repository = FakeAdminRepository(
      prompt: StepUpDialogPrompt(() => navigator.currentContext),
    );
    opened = [];
    back = 0;
  });

  Future<void> tap(WidgetTester tester, String key) async {
    await tester.ensureVisible(find.byKey(ValueKey(key)));
    await tester.tap(find.byKey(ValueKey(key)));
    await tester.pumpAndSettle();
  }

  Future<void> stepUp(WidgetTester tester, String purpose) async {
    expect(find.byKey(const ValueKey('stepUp.dialog')), findsOneWidget);
    expect(find.text(purpose), findsOneWidget);
    await tap(tester, 'stepUp.continue');
    repository.stepUpFresh = false;
  }

  Future<void> detail(WidgetTester tester) => pumpInApp(
    tester,
    GroupDetail(
      repository: repository,
      groupId: 'support',
      timeZone: 'Europe/Berlin',
      clock: testClock,
      onBack: () => back++,
    ),
    navigatorKey: navigator,
  );

  testWidgets('create a group asks once, then step-up, and opens it', (
    tester,
  ) async {
    await pumpInApp(
      tester,
      GroupsList(repository: repository, onOpen: opened.add),
      navigatorKey: navigator,
    );
    expect(find.text('1 member'), findsOneWidget);

    await tap(tester, 'groups.create');
    expect(
      find.text('A new group without members is created.'),
      findsOneWidget,
    );
    await tester.enterText(
      find.byKey(const ValueKey('groupName.name')),
      'Research',
    );
    await tester.pump();
    await tap(tester, 'confirm.submit');
    await stepUp(tester, 'Create the group Research');

    expect(repository.calls, ['createGroup Research']);
    expect(find.byKey(const ValueKey('group.research')), findsOneWidget);
    expect(opened, ['research']);
  });

  testWidgets('rename and delete a group', (tester) async {
    await detail(tester);

    await tap(tester, 'group.rename');
    await tester.enterText(
      find.byKey(const ValueKey('groupName.name')),
      'Help desk',
    );
    await tester.pump();
    await tap(tester, 'confirm.submit');
    await stepUp(tester, 'Rename the group Support');
    expect(find.text('Help desk'), findsWidgets);

    await tap(tester, 'group.delete');
    expect(
      find.textContaining('The members keep their accounts'),
      findsOneWidget,
    );
    await tap(tester, 'confirm.submit');
    await stepUp(tester, 'Delete the group Help desk');
    expect(repository.groupsById, isEmpty);
    expect(back, 1);
  });

  testWidgets('members with an expiry: add and remove', (tester) async {
    await detail(tester);

    expect(find.byKey(const ValueKey('member.robin.expires')), findsOneWidget);

    await tap(tester, 'group.addMember');
    await tap(tester, 'member.person');
    await tester.tap(find.text('Sam').last);
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const ValueKey('member.until')),
      '2026-02-30',
    );
    await tester.pump();
    expect(find.text('Enter a date as YYYY-MM-DD.'), findsOneWidget);
    await tester.enterText(
      find.byKey(const ValueKey('member.until')),
      '2026-12-31',
    );
    await tester.pump();
    await tap(tester, 'confirm.submit');
    await stepUp(tester, 'Add Sam (@sam) to Support');
    // 07 2.1: the membership holds through the typed day in the person's time zone
    // (Europe/Berlin), so it ends at the start of 1 January there.
    expect(
      repository.calls.last,
      'addMember support sam 2026-12-31T23:00:00.000Z',
    );
    expect(
      tester
          .widget<Text>(find.byKey(const ValueKey('member.sam.expires')))
          .data,
      'Until Dec 31, 2026',
    );
    expect(find.byKey(const ValueKey('member.sam.expires')), findsOneWidget);
    expect(find.text('Sam was added to Support.'), findsOneWidget);

    await tap(tester, 'member.robin.remove');
    expect(find.text('Remove Robin from Support?'), findsOneWidget);
    await tap(tester, 'confirm.submit');
    await stepUp(tester, 'Remove Robin from Support');
    expect(find.byKey(const ValueKey('member.robin')), findsNothing);
  });

  testWidgets('add member offers people beyond the first page', (tester) async {
    repository.pageSize = 1;
    await detail(tester);

    await tap(tester, 'group.addMember');
    await tap(tester, 'member.person');
    expect(find.text('Sam'), findsWidgets);
    expect(find.text('Alex'), findsWidgets);
  });

  test('parseDay reads YYYY-MM-DD only', () {
    expect(parseDay('2026-12-31'), DateTime.utc(2026, 12, 31));
    expect(parseDay('2026-02-30'), isNull);
    expect(parseDay('31.12.2026'), isNull);
  });

  group('a group from a login provider (08 3.4)', () {
    setUp(() {
      repository.providersById['entra'] = const IdentityProviderEntry(
        id: 'entra',
        kind: ProviderKind.oidc,
        name: 'Entra',
        config: {'groups_claim': 'groups'},
        enabled: true,
        allowProvisioning: false,
      );
      repository.providersById['proxy'] = const IdentityProviderEntry(
        id: 'proxy',
        kind: ProviderKind.trustedHeader,
        name: 'Proxy',
        config: {},
        enabled: true,
        allowProvisioning: false,
      );
    });

    Future<void> openCreate(WidgetTester tester) async {
      await pumpInApp(
        tester,
        GroupsList(repository: repository, onOpen: opened.add),
        navigatorKey: navigator,
      );
      await tap(tester, 'groups.create');
      await tester.enterText(
        find.byKey(const ValueKey('groupName.name')),
        'Finance',
      );
      await tester.pump();
    }

    testWidgets('create sends the provider and the claim value', (
      tester,
    ) async {
      await openCreate(tester);
      await tap(tester, 'groupName.source.provider');
      // Only OpenID Connect providers carry a group claim.
      await tap(tester, 'groupName.provider');
      expect(
        find.byKey(const ValueKey('groupName.provider.entra')),
        findsWidgets,
      );
      expect(
        find.byKey(const ValueKey('groupName.provider.proxy')),
        findsNothing,
      );
      await tester.tap(
        find.byKey(const ValueKey('groupName.provider.entra')).last,
      );
      await tester.pumpAndSettle();
      expect(
        tester
            .widget<FilledButton>(find.byKey(const ValueKey('confirm.submit')))
            .onPressed,
        isNull,
        reason: 'a group from a provider needs its claim value',
      );
      await tester.enterText(
        find.byKey(const ValueKey('groupName.claim')),
        'a1b2-finance',
      );
      await tester.pump();
      await tap(tester, 'confirm.submit');
      await stepUp(tester, 'Create the group Finance');

      expect(repository.calls, ['createGroup Finance entra a1b2-finance']);
      expect(opened, ['finance']);
      expect(repository.groupsById['finance']!.fromProvider, isTrue);
    });

    testWidgets('a local group stays the default', (tester) async {
      await openCreate(tester);
      expect(find.byKey(const ValueKey('groupName.claim')), findsNothing);
      await tap(tester, 'confirm.submit');
      await stepUp(tester, 'Create the group Finance');
      expect(repository.calls, ['createGroup Finance']);
    });

    testWidgets('without readable providers there is no source choice', (
      tester,
    ) async {
      repository.refuse['identityProviders'] = const ApiProblem(
        status: 403,
        code: 'forbidden',
      );
      await openCreate(tester);
      expect(find.byKey(const ValueKey('groupName.source')), findsNothing);
    });
  });

  group('the grants of a group (07 9.5)', () {
    setUp(() {
      repository.grantList.add(
        AdminGrant(
          id: 'g-support',
          subjectKind: AdminSubjectKind.group,
          subjectId: 'support',
          targetKind: AdminTargetKind.space,
          targetId: 'marketing',
          level: AccessLevel.trigger,
          capabilities: const [AccessCapability.upload],
          reason: 'Support cover',
          grantedAt: DateTime.utc(2026, 10),
        ),
      );
    });

    testWidgets('show with the target and revoke with a reason', (
      tester,
    ) async {
      await detail(tester);
      final row = find.byKey(const ValueKey('subjectGrant.g-support'));
      expect(
        find.descendant(of: row, matching: find.text('Space Marketing')),
        findsOneWidget,
      );
      expect(
        find.descendant(
          of: row,
          matching: find.text('Trigger agents, Upload files'),
        ),
        findsOneWidget,
      );

      await tap(tester, 'subjectGrant.g-support.revoke');
      await tester.enterText(
        find.byKey(const ValueKey('revokeGrant.reason')),
        'Project over',
      );
      await tester.pump();
      await tap(tester, 'confirm.submit');
      await stepUp(tester, 'Revoke the access grant for Support');

      expect(repository.calls, ['revokeGrant g-support Project over']);
      expect(repository.grantList, isEmpty);
      expect(find.byKey(const ValueKey('subjectGrants.empty')), findsOneWidget);
    });

    testWidgets('the delete dialog names the grants that end', (tester) async {
      await detail(tester);
      await tap(tester, 'group.delete');
      expect(
        find.textContaining(
          'These access grants end with it:\nSpace Marketing: Trigger agents, '
          'Upload files',
        ),
        findsOneWidget,
      );
    });
  });

  testWidgets('a past expiry is refused and a day can be picked', (
    tester,
  ) async {
    await detail(tester);
    await tap(tester, 'group.addMember');
    await tap(tester, 'member.person');
    await tester.tap(find.text('Sam').last);
    await tester.pumpAndSettle();

    // testClock is 2026-10-17 09:00 UTC: the day before is in the past, the day itself holds.
    await tester.enterText(
      find.byKey(const ValueKey('member.until')),
      '2026-10-16',
    );
    await tester.pump();
    expect(find.text('Pick today or a later day.'), findsOneWidget);
    expect(
      tester
          .widget<FilledButton>(find.byKey(const ValueKey('confirm.submit')))
          .onPressed,
      isNull,
    );
    await tester.enterText(
      find.byKey(const ValueKey('member.until')),
      '2026-10-17',
    );
    await tester.pump();
    expect(find.text('Pick today or a later day.'), findsNothing);

    await tap(tester, 'member.until.pick');
    expect(find.byType(DatePickerDialog), findsOneWidget);
    await tester.tap(find.text('20'));
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<TextField>(find.byKey(const ValueKey('member.until')))
          .controller!
          .text,
      '2026-10-20',
    );
  });
}
