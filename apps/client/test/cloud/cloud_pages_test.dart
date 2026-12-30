// SPDX-License-Identifier: Apache-2.0

// CA-19, CA-20: the pages of the area Cloud on the desktop and on the phone (28 21): the
// overview says at one glance whether something needs the owner, a missing percentage is never
// 0, and the settings keep the entries when somebody else was faster.

import 'package:api_client/api_client.dart';
import 'package:client/app/router.dart';
import 'package:client/cloud/cloud_facts.dart' show cloudAlertLogin;
import 'package:client/cloud/cloud_page.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fakes.dart' show RecordingBrowser;
import '../support/structure.dart' show uuid;
import '../support/widgets.dart';
import 'support.dart';

final Map<bool, String> forms = {false: 'desktop', true: 'phone'};

/// The time zone of the scenes is UTC; the format writes a no-break space before AM and PM.
String clock(String time) => 'Today, ${time.replaceFirst(' ', '\u00a0')}';

void main() {
  late RecordingBrowser browser;
  late GoRouter router;

  setUp(() => browser = RecordingBrowser());

  Future<void> pump(
    WidgetTester tester,
    MemoryCloud cloud,
    String path, {
    bool phone = false,
    bool available = true,
    Locale locale = const Locale('en'),
  }) async {
    tester.view
      ..physicalSize = phone ? const Size(390, 844) : const Size(1000, 900)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    router = GoRouter(
      initialLocation: path,
      routes: [
        GoRoute(
          path: '/:rest(.*)',
          builder: (context, state) => switch (parseLocation(state.uri)) {
            final CloudLocation at => Scaffold(
              body: CloudPage(
                // A page of the phone is a page of its own.
                key: phone ? ValueKey(state.uri) : null,
                location: at,
                notFound: const Text('not found'),
                phone: phone,
              ),
            ),
            _ => Text('elsewhere ${state.uri}'),
          },
        ),
      ],
    );
    addTearDown(router.dispose);
    await tester.pumpWidget(
      ProviderScope(
        overrides: cloudOverrides(
          cloud,
          available: available,
          platform: phone ? 'ios' : 'macos',
          browser: browser,
        ),
        child: hostRouter(
          router,
          locale: locale,
          density: phone ? DsDensityMode.touch : DsDensityMode.comfortable,
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  String at() => router.routeInformationProvider.value.uri.toString();

  Future<void> tap(WidgetTester tester, String key) async {
    final target = find.byKey(ValueKey(key));
    await tester.ensureVisible(target);
    await tester.pumpAndSettle();
    await tester.tap(target);
    await tester.pumpAndSettle();
  }

  Finder inKey(String key, Finder what) =>
      find.descendant(of: find.byKey(ValueKey(key)), matching: what);

  for (final MapEntry(key: phone, value: form) in forms.entries) {
    group(form, () {
      testWidgets('the overview names what needs the owner first', (
        tester,
      ) async {
        await pump(tester, busyCloud(), '/cloud', phone: phone);
        expect(
          inKey('cloud.verdict', find.text(en.cloudNeedsYouCount(1))),
          findsOneWidget,
        );
        expect(
          inKey(
            'cloud.verdict',
            find.text(en.cloudNewestReport(clock('8:59 AM'))),
          ),
          findsOneWidget,
        );
        final needy = 'cloud.overview.session.${uuid(0xc02)}';
        expect(
          inKey(needy, find.text(dsIsolate('Printer setup'))),
          findsOneWidget,
        );
        expect(
          inKey(needy, find.text(en.cloudStateMessageUnclear)),
          findsOneWidget,
        );
        expect(inKey(needy, find.text(en.cloudTurnOwner)), findsOneWidget);
        expect(
          inKey(needy, find.textContaining(en.cloudSince(clock('8:29 AM')))),
          findsOneWidget,
        );
        // Above everything that runs by itself.
        expect(
          tester.getTopLeft(find.byKey(ValueKey(needy))).dy,
          lessThan(tester.getTopLeft(find.text(en.cloudRunningCount(1))).dy),
        );
        expect(find.text(en.cloudWaitingCount(1)), findsOneWidget);
        expect(find.byKey(const ValueKey('cloud.paused')), findsNothing);
        await tap(tester, needy);
        expect(at(), '/cloud/sessions/${uuid(0xc02)}');
      });

      // CA-T134
      testWidgets('"send again?" is answered in the overview', (tester) async {
        final cloud = busyCloud();
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(find.byKey(const ValueKey('cloud.session.stop')), findsNothing);
        await tap(tester, 'cloud.session.sendAgain');
        expect(cloud.sessionList[1].sendAgain, isTrue);
        expect(at(), '/cloud');
        expect(find.text(en.cloudNothingNeedsYou), findsOneWidget);
        expect(find.text(en.cloudAnswerSend), findsOneWidget);
        expect(
          find.byKey(const ValueKey('cloud.session.sendNot')),
          findsNothing,
        );
      });

      testWidgets('an answer that comes too late says so', (tester) async {
        final cloud = busyCloud();
        final id = uuid(0xc02);
        await pump(tester, cloud, '/cloud/sessions/$id', phone: phone);
        // The service went on since the page was read.
        cloud.sessionList = [session(2, CloudSessionState.working)];
        await tap(tester, 'cloud.session.sendNot');
        expect(find.text(en.cloudAnswerLate), findsOneWidget);
        expect(find.text(en.cloudStateWorking), findsOneWidget);
      });

      testWidgets(
        'too late in the overview: the sentence stays, the card goes',
        (tester) async {
          final cloud = MemoryCloud()
            ..sessionList = [
              session(1, CloudSessionState.messageUnclear),
              session(2, CloudSessionState.messageUnclear),
            ];
          await pump(tester, cloud, '/cloud', phone: phone);
          cloud.sessionList = [
            session(1, CloudSessionState.working),
            session(2, CloudSessionState.messageUnclear),
          ];
          await tester.tap(
            find.descendant(
              of: find.byKey(ValueKey('cloud.overview.session.${uuid(0xc01)}')),
              matching: find.byKey(const ValueKey('cloud.session.sendAgain')),
            ),
          );
          await tester.pumpAndSettle();
          expect(find.text(en.cloudAnswerLate), findsOneWidget);
          // The next answer takes the sentence away.
          await tap(tester, 'cloud.session.sendAgain');
          expect(find.text(en.cloudAnswerLate), findsNothing);
        },
      );

      testWidgets(
        'an open session can be stopped, also again, an ended one not',
        (tester) async {
          final cloud = busyCloud();
          await pump(
            tester,
            cloud,
            '/cloud/sessions/${uuid(0xc01)}',
            phone: phone,
          );
          await tap(tester, 'cloud.session.stop');
          expect(cloud.sessionList.first.stopRequestedAt, isNotNull);
          expect(find.text(en.cloudStopAsked), findsOneWidget);
          // The server renews the wish, for work that began after the first one.
          expect(
            find.byKey(const ValueKey('cloud.session.stop')),
            findsOneWidget,
          );
          cloud.sessionList = [session(1, CloudSessionState.finished)];
          router.go('/cloud');
          await tester.pumpAndSettle();
          router.go('/cloud/sessions/${uuid(0xc01)}');
          await tester.pumpAndSettle();
          expect(find.text(en.cloudStateFinished), findsOneWidget);
          expect(
            find.byKey(const ValueKey('cloud.session.stop')),
            findsNothing,
          );
        },
      );

      testWidgets('an ended session is marked as done, here and on its page', (
        tester,
      ) async {
        final cloud = MemoryCloud()
          ..sessionList = [
            session(1, CloudSessionState.launchFailed, thread: chatA),
          ];
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(
          find.byKey(const ValueKey('cloud.overview.doneAll')),
          findsNothing,
        );
        // It moved on since the page was read: the owner has to look again.
        final seen = cloud.sessionList;
        cloud.sessionList = [
          session(1, CloudSessionState.outOfTime, thread: chatA, since: 1),
        ];
        await tap(tester, 'cloud.session.done');
        expect(seen.single.dismissedAt, isNull);
        expect(cloud.sessionList.single.dismissedAt, isNull);
        expect(find.text(en.cloudDoneLate), findsOneWidget);
        expect(find.text(en.cloudStateOutOfTime), findsOneWidget);
        await tap(tester, 'cloud.session.done');
        expect(cloud.sessionList.single.dismissedAt, isNotNull);
        expect(find.text(en.cloudNothingNeedsYou), findsOneWidget);
        expect(find.text(en.cloudDoneLate), findsNothing);

        // A newer end under the same name takes the mark away, and an old press does not count.
        for (final since in [1, 0]) {
          cloud.sessionList = [
            session(
              1,
              CloudSessionState.outOfTime,
              thread: chatA,
              since: since,
            ),
          ];
          if (since == 1) {
            router.go('/cloud/accounts');
            await tester.pumpAndSettle();
            router.go('/cloud');
            await tester.pumpAndSettle();
          } else {
            await tap(tester, 'cloud.session.done');
            expect(cloud.sessionList.single.dismissedAt, isNull);
            expect(find.text(en.cloudDoneLate), findsOneWidget);
          }
          expect(find.text(en.cloudStateOutOfTime), findsOneWidget);
          expect(
            find.byKey(const ValueKey('cloud.session.done')),
            findsOneWidget,
          );
        }

        cloud.sessionList = [
          session(2, CloudSessionState.launchFailed, thread: chatA),
        ];
        router.go('/cloud/sessions/${uuid(0xc02)}');
        await tester.pumpAndSettle();
        expect(find.text(en.cloudTurnOwner), findsOneWidget);
        await tap(tester, 'cloud.session.done');
        expect(find.text(en.cloudTurnOwner), findsNothing);
        expect(find.text(en.cloudStateLaunchFailed), findsOneWidget);
        expect(find.byKey(const ValueKey('cloud.session.done')), findsNothing);
      });

      // CA-T136
      testWidgets('all ended ones together, only as the page shows them', (
        tester,
      ) async {
        final cloud = MemoryCloud()
          ..sessionList = [
            session(1, CloudSessionState.launchFailed, thread: chatA),
            session(2, CloudSessionState.outOfTime, thread: chatB),
            session(3, CloudSessionState.loginExpired, thread: chatB),
          ];
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(find.text(en.cloudNeedsYouCount(3)), findsOneWidget);
        // One changes and one more ends before the press.
        cloud.sessionList = [
          cloud.sessionList[0],
          session(2, CloudSessionState.resultRefused, since: 1),
          cloud.sessionList[2],
          session(4, CloudSessionState.launchFailed, since: 0),
        ];
        expect(find.text(en.cloudDoneAll(2)), findsOneWidget);
        await tap(tester, 'cloud.overview.doneAll');
        expect(
          [for (final s in cloud.sessionList) s.dismissedAt != null],
          [true, false, false, false],
        );
        expect(find.text(en.cloudDoneSome(1)), findsOneWidget);
        expect(find.text(en.cloudNeedsYouCount(3)), findsOneWidget);
      });

      // CA-T140
      testWidgets('an alert of a service and the next account', (tester) async {
        final cloud = busyCloud()
          ..sessionList = []
          ..accountList = [
            account(accountA, 'Account A', localLogin: CloudLocalLogin.active),
            account(accountB, 'Account B', next: true),
          ]
          ..stateList = [
            serviceState(
              reported: 30,
              alerts: [('login_failed', accountB), (cloudAlertLogin, accountA)],
            ),
          ];
        await pump(tester, cloud, '/cloud', phone: phone);
        final failed = en.cloudAlertAccount(
          dsIsolate('Account B'),
          'login_failed',
        );
        final login = en.cloudAccountLoginExpires(dsIsolate('Account A'));
        expect(find.text(en.cloudNeedsYouCount(2)), findsOneWidget);
        expect(find.text(failed), findsOneWidget);
        expect(find.text(login), findsOneWidget);
        expect(
          inKey('cloud.overview.account.$accountB', find.text(en.cloudBarNext)),
          findsOneWidget,
        );
        expect(find.text(en.cloudBarNext), findsOneWidget);
        await tap(tester, 'cloud.overview.alert.0');
        expect(at(), '/cloud/monitoring');
        expect(find.textContaining(failed), findsOneWidget);
        expect(find.textContaining(login), findsOneWidget);
        expect(find.text(en.cloudServiceSilent), findsOneWidget);
      });

      // CA-T140
      testWidgets('every alert has a sentence; the ones that ask nothing of '
          'the owner stand only in the monitoring', (tester) async {
        final b = dsIsolate('Account B');
        for (final (code, about, text) in [
          (cloudAlertLogin, accountB, en.cloudAccountLoginExpires(b)),
          ('login_unusable', accountB, en.cloudAlertLoginUnusable(b)),
          ('logins_locked', null, en.cloudAlertLoginsLocked),
          ('usage_unreadable', accountB, en.cloudAlertUsageUnreadable(b)),
          ('limit_unclear', accountB, en.cloudAlertLimitUnclear(b)),
          ('paid_usage_on', accountB, en.cloudAlertPaidUsage(b)),
          ('environment_missing', accountB, en.cloudAlertNoEnvironment(b)),
        ]) {
          final cloud = busyCloud()
            ..sessionList = []
            ..accountList = [account(accountB, 'Account B')]
            ..stateList = [
              serviceState(alerts: [(code, about)]),
            ];
          await tester.pumpWidget(const SizedBox());
          await pump(tester, cloud, '/cloud', phone: phone);
          final asks = !{'usage_unreadable', 'limit_unclear'}.contains(code);
          expect(find.text(text), asks ? findsOneWidget : findsNothing);
          expect(
            find.text(
              asks ? en.cloudNeedsYouCount(1) : en.cloudNothingNeedsYou,
            ),
            findsOneWidget,
          );
          router.go('/cloud/monitoring');
          await tester.pumpAndSettle();
          expect(find.textContaining(text), findsOneWidget);
        }
      });

      // CA-T140
      testWidgets('the pull request opens in the browser, only as https', (
        tester,
      ) async {
        const button = ValueKey('cloud.session.pullRequest');
        final path = '/cloud/sessions/${uuid(0xc01)}';
        final cloud = MemoryCloud()
          ..sessionList = [
            session(
              1,
              CloudSessionState.finished,
              pullRequest: 'https://git.example.com/pulls/1',
            ),
          ];
        await pump(tester, cloud, path, phone: phone);
        await tap(tester, button.value);
        expect(browser.opened, [Uri.parse('https://git.example.com/pulls/1')]);
        cloud.sessionList = [
          session(
            1,
            CloudSessionState.finished,
            pullRequest: 'http://git.example.com/pulls/1',
          ),
        ];
        await pump(tester, cloud, '/cloud', phone: phone);
        await pump(tester, cloud, path, phone: phone);
        expect(find.byKey(button), findsNothing);
      });

      testWidgets('a login that ends is renewed on the Mac, says the phone', (
        tester,
      ) async {
        final cloud = MemoryCloud()
          ..accountList = [
            account(accountA, 'Account A', loginExpiresAt: ago(1)),
          ];
        final matcher = phone ? findsOneWidget : findsNothing;
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(
          find.text(en.cloudAccountLoginExpired(dsIsolate('Account A'))),
          findsOneWidget,
        );
        expect(find.text(en.cloudLoginOnMac), matcher);
        router.go('/cloud/accounts');
        await tester.pumpAndSettle();
        expect(find.text(en.cloudSignInOnMac), matcher);
        cloud
          ..accountList = []
          ..sessionList = [session(1, CloudSessionState.loginExpired)];
        router.go('/cloud/sessions/${uuid(0xc01)}');
        await tester.pumpAndSettle();
        expect(find.text(en.cloudLoginOnMac), matcher);
      });

      testWidgets('nothing needs the owner', (tester) async {
        final cloud = busyCloud()
          ..sessionList = [
            session(1, CloudSessionState.working, thread: chatA),
          ];
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(find.text(en.cloudNothingNeedsYou), findsOneWidget);
        expect(find.text(en.cloudTurnOwner), findsNothing);
      });

      testWidgets('paused starts show the banner, and Resume keeps the rest', (
        tester,
      ) async {
        final cloud = MemoryCloud()
          ..current = wishes(
            paused: true,
            place: CloudPlaceValue.cloud,
            maxSessions: 4,
          )
          ..sessionList = [
            session(1, CloudSessionState.startsPaused, thread: chatA),
            session(2, CloudSessionState.startsPaused, thread: chatB),
          ];
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(find.text(en.cloudNeedsYouCount(1)), findsOneWidget);
        expect(find.text(en.cloudPausedWaiting(2)), findsOneWidget);
        // Somebody changes the settings in between: the switch alone is written again.
        cloud.beforePut = () =>
            cloud.current = cloud.current.rebuild((b) => b..version = 7);
        await tester.tap(find.bySemanticsLabel(en.cloudResumeStarts));
        await tester.pumpAndSettle();
        expect(cloud.current.startsPaused, isFalse);
        expect(cloud.current.defaultPlace, CloudPlaceValue.cloud);
        expect(cloud.current.maxSessions, 4);
        expect(find.byKey(const ValueKey('cloud.paused')), findsNothing);
        expect(find.text(en.cloudNothingNeedsYou), findsOneWidget);
      });

      testWidgets('before the first report it says so', (tester) async {
        await pump(tester, MemoryCloud(), '/cloud', phone: phone);
        expect(find.text(en.cloudNotReported), findsOneWidget);
        expect(find.text(en.cloudNoneOpen), findsOneWidget);
      });

      testWidgets('the sections are one tap away', (tester) async {
        for (final section in CloudSection.values.skip(1)) {
          await pump(tester, busyCloud(), '/cloud', phone: phone);
          await tap(tester, 'cloud.section.${section.name}');
          expect(at(), '/cloud/${section.name}');
          expect(
            find.byKey(ValueKey('cloud.page.${section.name}')),
            findsOneWidget,
          );
          expect(find.byKey(const ValueKey('cloud.failure')), findsNothing);
        }
      });

      testWidgets('the page of a session: state, branch, history and links', (
        tester,
      ) async {
        await pump(
          tester,
          busyCloud(),
          '/cloud/sessions/${uuid(0xc01)}',
          phone: phone,
        );
        expect(find.text(dsIsolate('Release notes')), findsOneWidget);
        expect(find.text(en.cloudStateWorking), findsOneWidget);
        expect(find.textContaining('Account A'), findsOneWidget);
        expect(find.textContaining('feat/release-notes'), findsOneWidget);
        expect(find.textContaining('session_launched'), findsOneWidget);
        // The entry about the account belongs to the log alone.
        expect(find.textContaining('account_switched'), findsNothing);
        await tap(tester, 'cloud.session.claude');
        expect(browser.opened, [
          Uri.parse('https://claude.ai/code/session_example'),
        ]);
        await tap(tester, 'cloud.session.chat');
        expect(at(), '/t/$chatA');
      });

      testWidgets('a session that is gone is not found', (tester) async {
        await pump(
          tester,
          busyCloud(),
          '/cloud/sessions/${uuid(0xcff)}',
          phone: phone,
        );
        expect(find.text('not found'), findsOneWidget);
      });

      testWidgets('the overview: a login that ends within 7 days needs you', (
        tester,
      ) async {
        final cloud = MemoryCloud()
          ..accountList = [
            account(
              accountA,
              'Account A',
              cloudEnabled: false,
              localLogin: CloudLocalLogin.active,
              loginExpiresAt: cloudNow.add(const Duration(days: 6)),
            ),
            account(
              accountB,
              'Account B',
              loginExpiresAt: cloudNow.add(const Duration(days: 8)),
            ),
          ];
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(
          inKey('cloud.verdict', find.text(en.cloudNeedsYouCount(1))),
          findsOneWidget,
        );
        final login = 'cloud.overview.login.$accountA';
        expect(
          inKey(
            login,
            find.text(en.cloudAccountLoginExpires(dsIsolate('Account A'))),
          ),
          findsOneWidget,
        );
        expect(
          find.byKey(ValueKey('cloud.overview.login.$accountB')),
          findsNothing,
        );
        await tap(tester, login);
        expect(at(), '/cloud/accounts');
      });

      testWidgets('the overview: an open session that needs you is open', (
        tester,
      ) async {
        final cloud = MemoryCloud()
          ..sessionList = [session(1, CloudSessionState.messageUnclear)];
        await pump(tester, cloud, '/cloud', phone: phone);
        expect(find.text(en.cloudNoneOpen), findsNothing);
        await pump(tester, MemoryCloud(), '/cloud', phone: phone);
        expect(find.text(en.cloudNoneOpen), findsOneWidget);
      });

      // CA-T128
      testWidgets('accounts: a missing reading is never 0', (tester) async {
        final cloud = busyCloud()
          ..accountList = [
            account(
              accountA,
              'Account A',
              five: 100,
              seven: 81,
              fiveResets: ago(1),
            ),
            account(accountB, 'Account B', loginExpiresAt: ago(60)),
          ];
        await pump(tester, cloud, '/cloud/accounts', phone: phone);
        final a = 'cloud.account.$accountA';
        final b = 'cloud.account.$accountB';
        // Reset since the reading: the old number says nothing about now.
        expect(inKey(a, find.text('5 hours: no reading')), findsOneWidget);
        expect(inKey(a, find.text('7 days: 81%')), findsOneWidget);
        expect(
          inKey(a, find.text(en.cloudResets('Oct 20, 2026, 9:00\u00a0AM'))),
          findsOneWidget,
        );
        expect(inKey(b, find.text('5 hours: no reading')), findsOneWidget);
        expect(inKey(b, find.text('7 days: no reading')), findsOneWidget);
        expect(find.textContaining('0%'), findsNothing);
        expect(
          inKey(b, find.text(en.cloudLoginExpired(clock('8:00 AM')))),
          findsOneWidget,
        );
      });

      testWidgets('accounts: one tile says cloud and the computers apart', (
        tester,
      ) async {
        final cloud = busyCloud()
          ..accountList = [
            account(
              accountA,
              'Account A',
              localLogin: CloudLocalLogin.active,
              paused: true,
            ),
            account(
              accountB,
              'Account B',
              cloudEnabled: false,
              localLogin: CloudLocalLogin.available,
            ),
          ];
        await pump(tester, cloud, '/cloud/accounts', phone: phone);
        final a = 'cloud.account.$accountA';
        final b = 'cloud.account.$accountB';
        expect(inKey(a, find.text(en.cloudActiveLocal)), findsOneWidget);
        expect(inKey(a, find.text(en.cloudPaused)), findsOneWidget);
        expect(inKey(a, find.byType(Switch)), findsOneWidget);
        expect(inKey(b, find.text(en.cloudActiveLocal)), findsNothing);
        expect(inKey(b, find.text(en.cloudLocalAvailable)), findsOneWidget);
        expect(inKey(b, find.text(en.cloudUseCloud)), findsNothing);
        expect(inKey(b, find.text(en.cloudLocalOnly)), findsOneWidget);
        expect(inKey(a, find.text(en.cloudLocalOnly)), findsNothing);
        // The pause is about cloud sessions alone.
        expect(inKey(b, find.byType(Switch)), findsNothing);
      });

      testWidgets('accounts: pause and the chart', (tester) async {
        final cloud = busyCloud();
        await pump(tester, cloud, '/cloud/accounts', phone: phone);
        final card = find.byKey(ValueKey('cloud.account.$accountB'));
        Finder part(String key) =>
            find.descendant(of: card, matching: find.byKey(ValueKey(key)));
        await tester.ensureVisible(part('cloud.account.pause'));
        await tester.tap(part('cloud.account.pause'));
        await tester.pumpAndSettle();
        expect(cloud.accountList.last.paused, isTrue);
        expect(cloud.accountList.first.paused, isFalse);
        expect(
          find.descendant(of: card, matching: find.text(en.cloudPaused)),
          findsOneWidget,
        );
        await tester.ensureVisible(part('cloud.account.chart'));
        await tester.tap(part('cloud.account.chart'));
        await tester.pumpAndSettle();
        expect(part('cloud.chart'), findsOneWidget);
        expect(
          tester.getSemantics(part('cloud.chart')).label,
          contains('5 hours: highest 80%'),
        );
      });

      testWidgets('settings: the limits save with their version', (
        tester,
      ) async {
        final cloud = busyCloud()..current = wishes(maxSessions: 4);
        await pump(tester, cloud, '/cloud/settings', phone: phone);
        Finder limit(String name) => find.byKey(ValueKey('cloud.limit.$name'));
        DsButton save() =>
            tester.widget(find.byKey(const ValueKey('cloud.settings.save')));
        expect(save().onPressed, isNull);
        await tester.enterText(limit('perDay'), '0');
        await tester.pump();
        expect(find.text(en.cloudSetInvalid('1', '10,000')), findsOneWidget);
        expect(save().onPressed, isNull);
        await tester.enterText(limit('perDay'), '20');
        await tester.enterText(limit('sessions'), '');
        await tester.pump();
        await tap(tester, 'cloud.default.cloud');
        await tap(tester, 'cloud.settings.save');
        expect(cloud.current.maxOrdersPerDay, 20);
        expect(cloud.current.maxSessions, isNull);
        // An empty limit per account is 15 again.
        await tester.enterText(limit('perAccount'), '');
        await tester.pump();
        await tap(tester, 'cloud.settings.save');
        expect(find.widgetWithText(TextField, '15'), findsOneWidget);
        expect(cloud.current.defaultPlace, CloudPlaceValue.cloud);
        expect(find.text(en.cloudSetSaved), findsOneWidget);
      });

      // CA-T129
      testWidgets('settings: a conflict keeps the entries for a second save', (
        tester,
      ) async {
        final cloud = busyCloud();
        await pump(tester, cloud, '/cloud/settings', phone: phone);
        await tester.enterText(
          find.byKey(const ValueKey('cloud.limit.perRun')),
          '3',
        );
        await tester.pump();
        cloud.beforePut = () =>
            cloud.current = wishes(version: 5, paused: true, maxSessions: 9);
        await tap(tester, 'cloud.settings.save');
        expect(find.text(en.cloudSetConflict), findsOneWidget);
        expect(cloud.current.version, 5);
        expect(find.text('3'), findsOneWidget);
        await tap(tester, 'cloud.settings.save');
        expect(cloud.current.version, 6);
        expect(cloud.current.maxOrdersPerRun, 3);
        // The pause somebody else set stays.
        expect(cloud.current.startsPaused, isTrue);
      });

      testWidgets('settings: the pause applies at once and keeps the entries', (
        tester,
      ) async {
        final cloud = busyCloud();
        await pump(tester, cloud, '/cloud/settings', phone: phone);
        await tester.enterText(
          find.byKey(const ValueKey('cloud.limit.perRun')),
          '3',
        );
        await tester.pump();
        await tap(tester, 'cloud.settings.pause');
        expect(cloud.current.startsPaused, isTrue);
        expect(cloud.current.maxOrdersPerRun, isNull);
        await tap(tester, 'cloud.settings.save');
        expect(
          find.byKey(const ValueKey('cloud.settings.failure')),
          findsNothing,
        );
        expect(cloud.current.maxOrdersPerRun, 3);
        expect(cloud.current.startsPaused, isTrue);
      });

      testWidgets('monitoring shows only what the server has', (tester) async {
        final cloud = busyCloud()
          ..sessionList = [
            session(1, CloudSessionState.launchFailed, thread: chatA),
            session(2, CloudSessionState.finished, thread: chatB),
          ];
        await pump(tester, cloud, '/cloud/monitoring', phone: phone);
        expect(find.text(dsIsolate('Cloud service')), findsOneWidget);
        expect(
          find.text(en.cloudServiceSeen(clock('8:57 AM'))),
          findsOneWidget,
        );
        expect(
          find.text(en.cloudServiceReported(clock('8:59 AM'))),
          findsOneWidget,
        );
        expect(find.text(en.cloudServiceVersion('1.4.0')), findsOneWidget);
        expect(find.text(en.cloudServiceSilent), findsNothing);
        expect(find.byKey(ValueKey('cloud.failed.${uuid(0xc01)}')), findsOne);
        expect(
          find.byKey(ValueKey('cloud.failed.${uuid(0xc02)}')),
          findsNothing,
        );
        cloud.serviceList = [];
        await pump(tester, cloud, '/cloud', phone: phone);
        await pump(tester, cloud, '/cloud/monitoring', phone: phone);
        expect(find.text(en.cloudServiceNone), findsOneWidget);
      });

      testWidgets('a person the area is not for reads nothing', (tester) async {
        final cloud = busyCloud();
        await pump(tester, cloud, '/cloud', phone: phone, available: false);
        expect(find.text('not found'), findsOneWidget);
        expect(cloud.reads, isEmpty);
      });
    });
  }

  testWidgets('sessions: filters and further pages', (tester) async {
    final cloud = busyCloud()..pageSize = 3;
    await pump(tester, cloud, '/cloud/sessions');
    Finder row(int n) =>
        find.byKey(ValueKey('cloud.session.${uuid(0xc00 + n)}'));
    expect(row(3), findsOneWidget);
    expect(row(4), findsNothing);
    await tap(tester, 'cloud.more');
    expect(row(4), findsOneWidget);
    expect(find.byKey(const ValueKey('cloud.more')), findsNothing);
    await tap(tester, 'cloud.filter.ended');
    expect(row(4), findsOneWidget);
    expect(row(1), findsNothing);
    await tap(tester, 'cloud.filter.needsYou');
    expect(row(2), findsOneWidget);
    expect(row(1), findsNothing);
    // An answered question needs nobody, here as in the overview.
    cloud.sessionList = [
      session(1, CloudSessionState.messageUnclear, sendAgain: true),
      session(2, CloudSessionState.startsPaused),
      for (var i = 3; i < 9; i++) session(i, CloudSessionState.launchFailed),
    ];
    await tap(tester, 'cloud.filter.all');
    await tap(tester, 'cloud.filter.needsYou');
    expect(row(1), findsNothing);
    expect(row(2), findsNothing);
    for (var i = 3; i < 9; i++) {
      expect(row(i), findsOneWidget);
    }
  });

  testWidgets('German: the overview and a session in plain words', (
    tester,
  ) async {
    await pump(
      tester,
      busyCloud(),
      '/cloud',
      phone: true,
      locale: const Locale('de'),
    );
    expect(find.text('1 Sache braucht dich'), findsOneWidget);
    expect(find.text('7 Tage: 81\u00a0%'), findsOneWidget);
    expect(find.text('5 Stunden: keine Messung'), findsOneWidget);
  });

  for (final (platform, phone) in [('macOS', false), ('phone', true)]) {
    testWidgets('$platform: the switch of the accounts in the menu bar', (
      tester,
    ) async {
      await pump(tester, busyCloud(), '/cloud/settings', phone: phone);
      expect(
        find.text(en.cloudSetMenuBar),
        phone ? findsNothing : findsOneWidget,
      );
      expect(find.text(en.cloudSetNotificationArea), findsNothing);
    });
  }
}
