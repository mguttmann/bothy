// SPDX-License-Identifier: Apache-2.0

// CA-20: what the owner does with an account (28 17.8, 21.4): make it active, remove it, and on
// the Mac alone sign it in again or add one. The host of the link stands there before it opens,
// and the one-time code leaves the field when it is sent and nowhere else appears.

import 'package:api_client/api_client.dart';
import 'package:client/app/router.dart';
import 'package:client/cloud/cloud_account_tasks.dart';
import 'package:client/cloud/cloud_bar.dart';
import 'package:client/cloud/cloud_page.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart' show RecordingBrowser;
import '../support/structure.dart' show uuid;
import '../support/widgets.dart';
import 'support.dart';

/// An example, not a code of any provider.
const String example = 'example-code#1';

void main() {
  late MemoryCloud cloud;
  late RecordingBrowser browser;

  setUp(() {
    browser = RecordingBrowser();
    cloud = MemoryCloud()
      ..accountList = [
        account(accountA, 'Account A', localLogin: CloudLocalLogin.active),
        account(accountB, 'Account B', localLogin: CloudLocalLogin.available),
      ];
  });

  Future<void> pump(WidgetTester tester, {String platform = 'macos'}) async {
    tester.view
      ..physicalSize = const Size(1000, 1400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      ProviderScope(
        overrides: cloudOverrides(cloud, platform: platform, browser: browser),
        child: hostScreen(
          const Scaffold(
            body: CloudPage(
              location: CloudLocation(CloudSection.accounts),
              notFound: Text('not found'),
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Finder key(String key) => find.byKey(ValueKey(key));
  Finder of(String accountId, String what) => find.descendant(
    of: key('cloud.account.$accountId'),
    matching: key('cloud.account.$what'),
  );
  Future<void> tap(WidgetTester tester, Finder what) async {
    await tester.ensureVisible(what);
    await tester.tap(what);
    await tester.pumpAndSettle();
  }

  /// The next read while a task is open.
  Future<void> poll(WidgetTester tester) async {
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();
  }

  Future<void> toLink(WidgetTester tester, String link) async {
    cloud.moveTask(
      (b) => b
        ..state = CloudAccountTaskState.link
        ..answerReady = false
        ..link = link
        ..linkExpiresAt = cloudNow.add(const Duration(minutes: 9)),
    );
    await poll(tester);
  }

  String shown(WidgetTester tester) => [
    for (final w in tester.widgetList<Text>(find.byType(Text))) w.data ?? '',
    for (final w in tester.widgetList<EditableText>(find.byType(EditableText)))
      w.controller.text,
  ].join('\n');

  for (final platform in ['macos', 'windows', 'ios', 'android']) {
    // CA-T137
    testWidgets('$platform: what is offered', (tester) async {
      await pump(tester, platform: platform);
      final mac = platform == 'macos';
      final onMac = mac ? findsOneWidget : findsNothing;
      expect(of(accountA, 'activate'), findsNothing);
      expect(of(accountB, 'activate'), findsOneWidget);
      expect(of(accountA, 'remove'), findsNothing, reason: 'it is active');
      expect(of(accountB, 'remove'), findsOneWidget);
      expect(of(accountA, 'signIn'), onMac);
      expect(key('cloud.accounts.add'), onMac);
      expect(
        find.text(en.cloudSignInOnMac),
        mac ? findsNothing : findsOneWidget,
      );
    });

    testWidgets('$platform: a sign-in under way', (tester) async {
      cloud.taskList = [
        accountTask(
          1,
          CloudAccountTaskKind.signIn,
          CloudAccountTaskState.link,
          accountId: accountA,
          link: 'https://login.example.com/start?x=1',
        ),
      ];
      await pump(tester, platform: platform);
      if (platform == 'macos') {
        expect(key('cloud.task.code'), findsOneWidget);
        expect(find.text(en.cloudTaskOnMac), findsNothing);
      } else {
        expect(find.text(en.cloudTaskOnMac), findsOneWidget);
        expect(key('cloud.task.open'), findsNothing);
        expect(key('cloud.task.code'), findsNothing);
        expect(shown(tester), isNot(contains('login.example.com')));
      }
    });
  }

  testWidgets('make active: from the wish to done', (tester) async {
    await pump(tester, platform: 'ios');
    await tap(tester, of(accountB, 'activate'));
    expect(cloud.asked, [en.stepUpPurposeCloudActivate('Account B')]);
    expect(cloud.taskList.single.accountId, accountB);
    expect(find.text(en.cloudTaskWaiting), findsOneWidget);
    expect(of(accountB, 'activate'), findsNothing);
    cloud
      ..moveTask((b) => b..state = CloudAccountTaskState.done)
      ..accountList = [
        account(accountA, 'Account A', localLogin: CloudLocalLogin.available),
        account(accountB, 'Account B', localLogin: CloudLocalLogin.active),
      ];
    await poll(tester);
    expect(find.textContaining('Done: '), findsOneWidget);
    expect(of(accountA, 'activate'), findsOneWidget);
    // Now nothing is under way: the page is back at its usual pause.
    final reads = cloud.reads['tasks']!;
    await poll(tester);
    expect(cloud.reads['tasks'], reads);
    // The next visit does not tell old news.
    await tester.pumpWidget(const SizedBox());
    await pump(tester);
    expect(find.textContaining('Done: '), findsNothing);
  });

  testWidgets('remove asks first', (tester) async {
    await pump(tester);
    await tap(tester, of(accountB, 'remove'));
    expect(find.text(en.cloudRemoveBody), findsOneWidget);
    await tap(tester, key('cloud.remove.cancel'));
    expect(cloud.asked, isEmpty);
    await tap(tester, of(accountB, 'remove'));
    await tap(tester, key('cloud.remove.confirm'));
    expect(cloud.asked, [en.stepUpPurposeCloudRemove('Account B')]);
    expect(cloud.taskList.single.kind, CloudAccountTaskKind.remove);
  });

  // CA-T137
  testWidgets('an account that is or becomes active is not removed', (
    tester,
  ) async {
    cloud.taskList = [
      accountTask(
        3,
        CloudAccountTaskKind.activate,
        CloudAccountTaskState.waiting,
        accountId: accountB,
      ),
    ];
    await pump(tester);
    expect(of(accountB, 'remove'), findsNothing);

    // It becomes active, or is about to, while the question stands there.
    final activation = cloud.taskList;
    for (final byTask in [true, false]) {
      cloud
        ..taskList = []
        ..accountList = [
          account(accountA, 'Account A', localLogin: CloudLocalLogin.active),
          account(accountB, 'Account B', localLogin: CloudLocalLogin.available),
        ];
      await tester.pumpWidget(const SizedBox());
      await pump(tester);
      await tap(tester, of(accountB, 'remove'));
      if (byTask) {
        cloud.taskList = activation;
      } else {
        cloud.accountList = [
          account(accountA, 'Account A', localLogin: CloudLocalLogin.available),
          account(accountB, 'Account B', localLogin: CloudLocalLogin.active),
        ];
      }
      await tap(tester, key('cloud.remove.confirm'));
      expect(cloud.asked, isEmpty);
      expect(
        find.descendant(
          of: key('cloud.account.$accountB'),
          matching: find.text(en.cloudTaskAccountActive),
        ),
        findsOneWidget,
      );
    }
  });

  testWidgets('a new wish takes the old failure away', (tester) async {
    await pump(tester);
    cloud.failure = offline();
    await tap(
      tester,
      find.descendant(
        of: key('cloud.account.$accountB'),
        matching: key('cloud.account.pause'),
      ),
    );
    final offlineHere = find.descendant(
      of: key('cloud.account.$accountB'),
      matching: find.text(en.newProjectErrOffline),
    );
    expect(offlineHere, findsOneWidget);
    cloud
      ..failure = null
      ..refused = refusal(404, 'not_found');
    await tap(tester, of(accountB, 'activate'));
    expect(offlineHere, findsNothing);
    expect(find.text(en.problemNotFound), findsOneWidget);

    // Also when the app itself refuses, after the question of a removal.
    cloud.failure = offline();
    await tap(
      tester,
      find.descendant(
        of: key('cloud.account.$accountB'),
        matching: key('cloud.account.pause'),
      ),
    );
    expect(offlineHere, findsOneWidget);
    cloud.failure = null;
    await tap(tester, of(accountB, 'remove'));
    cloud.accountList = [
      account(accountA, 'Account A', localLogin: CloudLocalLogin.available),
      account(accountB, 'Account B', localLogin: CloudLocalLogin.active),
    ];
    await tap(tester, key('cloud.remove.confirm'));
    expect(offlineHere, findsNothing);
    expect(find.text(en.cloudTaskAccountActive), findsOneWidget);
  });

  testWidgets('a refused wish says why at its account', (tester) async {
    cloud.refused = refusal(404, 'not_found');
    await pump(tester);
    await tap(tester, of(accountB, 'activate'));
    expect(
      find.descendant(
        of: key('cloud.account.$accountB'),
        matching: find.text(en.problemNotFound),
      ),
      findsOneWidget,
    );
    expect(cloud.taskList, isEmpty);
  });

  testWidgets('add an account: a name without the sign @', (tester) async {
    await pump(tester);
    await tap(tester, key('cloud.accounts.add'));
    DsButton start() => tester.widget(key('cloud.add.start'));
    expect(start().onPressed, isNull);
    await tester.enterText(key('cloud.add.name'), 'alex@example.com');
    await tester.pump();
    expect(find.text(en.cloudAddNameRefused), findsOneWidget);
    expect(start().onPressed, isNull);
    // The service takes no space (28 20.9, `label_form`).
    await tester.enterText(key('cloud.add.name'), 'Account C');
    await tester.pump();
    expect(start().onPressed, isNull);
    await tester.enterText(key('cloud.add.name'), ' Account-C ');
    await tester.pump();
    await tap(tester, key('cloud.add.start'));
    expect(cloud.asked, [en.stepUpPurposeCloudAdd('Account-C')]);
    expect(cloud.taskList.single.label, 'Account-C');
    expect(find.text(en.cloudTaskAdd(dsIsolate('Account-C'))), findsOneWidget);
  });

  // CA-T138
  testWidgets('a new account stands once, also when the service names it', (
    tester,
  ) async {
    await pump(tester);
    cloud.taskList = [
      accountTask(
        2,
        CloudAccountTaskKind.add,
        CloudAccountTaskState.refused,
        accountId: accountB,
        label: 'Account B',
        code: 'expired',
      ),
      accountTask(
        1,
        CloudAccountTaskKind.add,
        CloudAccountTaskState.refused,
        label: 'Account B',
        code: 'replaced',
      ),
    ];
    await tester.pumpWidget(const SizedBox());
    await pump(tester);
    expect(find.text(en.cloudTaskAdd(dsIsolate('Account B'))), findsOneWidget);
    expect(find.textContaining(en.cloudTaskExpired), findsOneWidget);
  });

  // CA-T138
  testWidgets('sign in again: host, link, code, wrong code, lost code, done', (
    tester,
  ) async {
    await pump(tester);
    await tap(tester, of(accountA, 'signIn'));
    expect(cloud.asked, [en.stepUpPurposeCloudSignIn('Account A')]);

    const first = 'https://claude.ai@login.example.com/start?x=1';
    await toLink(tester, first);
    // The host the browser goes to, not what the address pretends.
    expect(
      find.text(en.cloudTaskLink(dsIsolate('login.example.com'))),
      findsOneWidget,
    );
    expect(browser.opened, isEmpty);
    await tap(tester, key('cloud.task.open'));
    expect(browser.opened, [Uri.parse(first)]);

    DsButton send() => tester.widget(key('cloud.task.send'));
    EditableText field() => tester.widget(find.byType(EditableText));
    expect(send().onPressed, isNull);
    expect(field().obscureText, isTrue);
    expect(field().enableSuggestions, isFalse);
    expect(field().autocorrect, isFalse);
    await tester.enterText(key('cloud.task.code'), '$example\n');
    await tester.pump();
    await tap(tester, key('cloud.task.send'));
    expect(cloud.codes, [example]);
    expect(find.text(en.cloudTaskCodeWaits), findsOneWidget);
    expect(shown(tester), isNot(contains(example)));

    // The server restarted before the service took it.
    cloud.moveTask((b) => b..answerReady = false);
    await poll(tester);
    expect(find.text(en.cloudTaskCodeLost), findsOneWidget);
    expect(field().controller.text, isEmpty);
    await tester.enterText(key('cloud.task.code'), example);
    await tester.pump();
    await tap(tester, key('cloud.task.send'));
    expect(cloud.codes, [example, example]);

    cloud.moveTask(
      (b) => b
        ..state = CloudAccountTaskState.checking
        ..answerReady = false
        ..link = null
        ..linkExpiresAt = null,
    );
    await poll(tester);
    expect(find.text(en.cloudTaskChecking), findsOneWidget);
    expect(find.byType(EditableText), findsNothing);

    await toLink(tester, 'https://login.example.com/start?x=2');
    expect(find.text(en.cloudTaskCodeWrong), findsOneWidget);
    expect(field().controller.text, isEmpty);

    cloud.moveTask(
      (b) => b
        ..state = CloudAccountTaskState.done
        ..link = null,
    );
    await poll(tester);
    expect(find.textContaining('Done: '), findsOneWidget);
    expect(shown(tester), isNot(contains(example)));
  });

  testWidgets('the link names its service, and a host in punycode as it is', (
    tester,
  ) async {
    CloudAccountTask link(int n) => accountTask(
      1,
      CloudAccountTaskKind.signIn,
      CloudAccountTaskState.link,
      accountId: accountA,
      link: 'https://xn--lgin-5qa.example.com/start',
      serviceId: uuid(0x900 + n),
    );
    cloud
      ..serviceList = [
        (
          id: uuid(0x901),
          name: 'Seat service',
          lastSeen: null,
          hasKey: true,
          keyExpiresAt: null,
        ),
      ]
      ..taskList = [link(1)];
    await pump(tester);
    expect(
      find.text(en.cloudTaskLink(dsIsolate('xn--lgin-5qa.example.com'))),
      findsOneWidget,
    );
    final known = find.text(en.cloudTaskFrom(dsIsolate('Seat service')));
    expect(known, findsOneWidget);
    // The name is read once, not with every read of the page.
    await poll(tester);
    expect(cloud.reads['services'], 1);

    cloud.taskList = [link(2)];
    await poll(tester);
    expect(known, findsNothing);
    expect(find.text(en.cloudTaskFromUnknown), findsOneWidget);
  });

  testWidgets('a code that is refused is gone from the field too', (
    tester,
  ) async {
    await pump(tester);
    await tap(tester, of(accountA, 'signIn'));
    await toLink(tester, 'https://login.example.com/start');
    for (final (error, text) in [
      (refusal(400, 'validation_failed'), en.cloudTaskCodeRefused),
      (refusal(409, 'conflict', reason: 'no_link'), en.cloudTaskLinkOver),
      (offline(), en.newProjectErrOffline),
    ]) {
      cloud.refused = error;
      await tester.enterText(key('cloud.task.code'), example);
      await tester.pump();
      await tap(tester, key('cloud.task.send'));
      expect(find.text(text), findsOneWidget);
      expect(shown(tester), isNot(contains(example)));
    }
    // Nothing that is no code leaves the device.
    cloud.refused = null;
    await tester.enterText(key('cloud.task.code'), 'caf\u00e9');
    await tester.pump();
    await tap(tester, key('cloud.task.send'));
    expect(find.text(en.cloudTaskCodeRefused), findsOneWidget);
    expect(cloud.codes, isEmpty);
  });

  testWidgets('a code that arrived is not called lost before the next read', (
    tester,
  ) async {
    await pump(tester);
    await tap(tester, of(accountA, 'signIn'));
    await toLink(tester, 'https://login.example.com/start');
    await tester.enterText(key('cloud.task.code'), example);
    await tester.pump();
    cloud.failure = offline();
    await tap(tester, key('cloud.task.send'));
    expect(cloud.codes, [example]);
    expect(find.text(en.cloudTaskCodeLost), findsNothing);
    expect(find.text(en.cloudTaskCodeWaits), findsOneWidget);
    expect(key('cloud.task.code'), findsNothing);
    // Read again: now the page knows.
    cloud
      ..failure = null
      ..moveTask((b) => b..answerReady = false);
    await tap(tester, find.text(en.cloudRefresh));
    expect(find.text(en.cloudTaskCodeLost), findsOneWidget);
    expect(key('cloud.task.code'), findsOneWidget);
  });

  testWidgets('leaving the page forgets a code that was not sent', (
    tester,
  ) async {
    cloud.taskList = [
      accountTask(
        1,
        CloudAccountTaskKind.signIn,
        CloudAccountTaskState.link,
        accountId: accountA,
        link: 'https://login.example.com/start',
      ),
    ];
    await pump(tester);
    await tester.enterText(key('cloud.task.code'), example);
    final typed = tester
        .widget<EditableText>(find.byType(EditableText))
        .controller;
    await tester.pumpWidget(const SizedBox());
    expect(typed.text, isEmpty);
    await pump(tester);
    expect(shown(tester), isNot(contains(example)));
  });

  testWidgets('a link that is over or no https is not offered', (tester) async {
    for (final (link, until) in [
      ('https://login.example.com/start', ago(1)),
      ('http://login.example.com/start', null),
    ]) {
      cloud.taskList = [
        accountTask(
          1,
          CloudAccountTaskKind.signIn,
          CloudAccountTaskState.link,
          accountId: accountA,
          link: link,
          until: until,
        ),
      ];
      await tester.pumpWidget(const SizedBox());
      await pump(tester);
      expect(find.text(en.cloudTaskLinkOver), findsOneWidget);
      expect(key('cloud.task.open'), findsNothing);
      expect(key('cloud.task.code'), findsNothing);
      expect(of(accountA, 'signIn'), findsOneWidget, reason: 'start again');
    }
  });

  // CA-T138
  testWidgets('every refusal has a sentence', (tester) async {
    for (final (code, text) in [
      ('replaced', en.cloudTaskReplaced),
      ('expired', en.cloudTaskExpired),
      ('too_many_answers', en.cloudTaskTooMany),
      ('activation_unavailable', en.cloudTaskActivationUnavailable),
      ('account_active', en.cloudTaskAccountActive),
      ('active_unknown', en.cloudTaskActiveUnknown),
      ('account_excluded', en.cloudTaskAccountExcluded),
      ('account_known', en.cloudTaskAccountKnown),
      ('other_account', en.cloudTaskOtherAccount),
      ('label_form', en.cloudTaskLabelForm),
      ('label_taken', en.cloudTaskLabelTaken),
      ('no_link', en.cloudTaskNoLink),
      ('failed', en.cloudTaskFailed),
      ('login_failed', en.cloudTaskOther('login_failed')),
    ]) {
      cloud.taskList = [
        accountTask(
          1,
          CloudAccountTaskKind.signIn,
          CloudAccountTaskState.refused,
          accountId: accountA,
          code: code,
        ),
      ];
      await tester.pumpWidget(const SizedBox());
      await pump(tester);
      expect(find.textContaining(text), findsOneWidget);
      expect(find.textContaining('Did not work: '), findsOneWidget);
    }
  });

  test('the newest task of each kind and account, and no old news', () {
    const activate = CloudAccountTaskKind.activate;
    const signIn = CloudAccountTaskKind.signIn;
    const waiting = CloudAccountTaskState.waiting;
    const refused = CloudAccountTaskState.refused;
    const done = CloudAccountTaskState.done;
    final tasks = [
      accountTask(1, activate, waiting, accountId: accountB),
      accountTask(2, activate, refused, accountId: accountA, code: 'replaced'),
      accountTask(3, signIn, done, accountId: accountA),
      accountTask(4, signIn, refused, accountId: accountA, code: 'expired'),
      accountTask(5, signIn, refused, accountId: accountB, updated: 24 * 60),
    ];
    List<String> ids(Set<String> seen) => [
      for (final t in cloudTasksShown(tasks, seen: seen, now: cloudNow)) t.id,
    ];
    expect(ids({}), [tasks[0].id]);
    expect(ids({tasks[2].id, tasks[4].id}), [
      tasks[0].id,
      tasks[2].id,
      tasks[4].id,
    ]);
  });

  // CA-T141
  testWidgets('a press in the panel of the menu bar runs here, once and not '
      'when it is old', (tester) async {
    Future<void> wish(DateTime at, {bool signIn = false}) async {
      final c = ProviderScope.containerOf(
        tester.element(find.byType(CloudPage)),
      );
      c.read(cloudWishProvider.notifier).set((
        accountId: accountB,
        signIn: signIn,
        at: at,
      ));
      await tester.pumpAndSettle();
      expect(c.read(cloudWishProvider), isNull);
    }

    await pump(tester);
    await wish(ago(2));
    expect(cloud.asked, isEmpty);
    await wish(cloudNow);
    expect(cloud.asked, [en.stepUpPurposeCloudActivate('Account B')]);
    await wish(cloudNow, signIn: true);
    expect(cloud.asked.last, en.stepUpPurposeCloudSignIn('Account B'));
    await poll(tester);
    expect(cloud.asked, hasLength(2));

    // Signing in is for the Mac alone, whatever asks for it.
    await tester.pumpWidget(const SizedBox());
    await pump(tester, platform: 'windows');
    await wish(cloudNow, signIn: true);
    expect(cloud.asked, hasLength(2));
  });
}
