// SPDX-License-Identifier: Apache-2.0

// CA-19, CA-20: the area Cloud against the fake server (28 16, 17, 21), headless: an owner gets
// it, a person who is no owner sends no request, a server before stage CA hides it without an
// error, and the port reads and writes what the contract says.

import 'dart:io';

import 'package:api_client/api_client.dart'
    show
        CloudAccountTaskKind,
        CloudAccountTaskState,
        CloudActor,
        CloudLocalLogin,
        CloudPlace,
        CloudPlaceChoice,
        CloudPlacePut,
        CloudPlaceSource,
        CloudPlaceValue,
        CloudSessionState,
        CloudSettingsPut;
import 'package:auth/auth.dart' show StepUpCredentials, StepUpPrompt;
import 'package:client/app/api_failure.dart';
import 'package:client/app/router.dart';
import 'package:client/cloud/cloud_api.dart';
import 'package:client/cloud/cloud_bar.dart';
import 'package:client/cloud/cloud_page.dart';
import 'package:client/cloud/cloud_settings_page.dart';
import 'package:client/cloud/providers.dart';
import 'package:client/onboarding/onboarding_controller.dart';
import 'package:fake_server/testing.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_instance.dart';
import '../support/widgets.dart';
import 'support.dart' show messageId;

/// Confirms every step-up and keeps the purposes.
class _Prompt implements StepUpPrompt {
  final List<String> asked = [];

  @override
  Future<bool> ask(String purposeText) async {
    asked.add(purposeText);
    return true;
  }

  @override
  Future<StepUpCredentials?> askPassword(
    String purposeText, {
    bool rejected = false,
  }) async => null;
}

void main() {
  HttpOverrides? saved;
  late FakeInstance fake;
  late ProviderContainer c;

  setUp(() async {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
    fake = await FakeInstance.start();
    c = appContainer(fake);
  });

  tearDown(() async {
    c.dispose();
    expect(fake.server.violations, isEmpty);
    await fake.stop();
    HttpOverrides.global = saved;
  });

  Future<void> login(String name) async {
    final control = await connected(c, fake);
    await control.loginWithPassword(name, WorldSeed.password, WorldSeed.totp);
    expect(c.read(onboardingControllerProvider).step, OnboardingStep.signedIn);
  }

  Iterable<String> cloudRequests() => [
    for (final r in fake.server.requests)
      if (r.path.contains('/cloud')) r.operationId,
  ];

  test('an owner gets the area', () async {
    await login(WorldSeed.alexLogin);
    expect(await c.read(cloudAvailableProvider.future), isTrue);
  });

  test('the display in the menu bar is off until the owner turns it on, and '
      'the device keeps the choice (CA-25)', () async {
    fake.server.world.cloud.addAccount(
      label: 'Account A',
      fiveHour: 42,
      localLogin: 'active',
    );
    await login(WorldSeed.alexLogin);
    await c.read(cloudAvailableProvider.future);
    c.listen(cloudBarProvider, (_, _) {});
    expect(await c.read(cloudBarSettingProvider.future), isFalse);
    expect(c.read(cloudBarProvider), isNull);
    await c.read(cloudBarSettingProvider.notifier).set(true);
    await eventually(
      'the item',
      () => c.read(cloudBarProvider)?.view?.title == 'Account A 42% ?',
    );
    c.invalidate(cloudBarSettingProvider);
    expect(await c.read(cloudBarSettingProvider.future), isTrue);
  });

  // CA-T127
  test('a person who is no owner sends no request', () async {
    await login(WorldSeed.samLogin);
    expect(await c.read(cloudAvailableProvider.future), isFalse);
    expect(cloudRequests(), isEmpty);
  });

  // CA-T127
  test('a server before stage CA hides the area without an error', () async {
    fake.server.world.cloud.offered = false;
    await login(WorldSeed.alexLogin);
    expect(await c.read(cloudAvailableProvider.future), isFalse);
  });

  test('the port reads accounts, sessions, log and services', () async {
    final world = fake.server.world;
    final cloud = world.cloud;
    final a = cloud.addAccount(label: 'Account A', fiveHour: 42);
    final b = cloud.addAccount(
      label: 'Account B',
      cloudEnabled: false,
      localLogin: 'available',
    );
    final id = cloud.addSession(
      state: 'message_unclear',
      runState: 'running',
      actor: 'owner',
      threadId: fake.seed.releaseNotes,
      accountId: a,
      sessionRef: 'session_example',
    );
    cloud
      ..addSession(state: 'finished', runState: 'completed')
      ..addLog(action: 'started', subject: 'service', code: 'service_started')
      ..addService(name: 'Cloud service', lastSeen: DateTime.utc(2026, 10, 9));
    await login(WorldSeed.alexLogin);
    final port = c.read(cloudPortProvider)!;

    final accounts = await port.accounts();
    expect([for (final x in accounts) x.id], [a, b]);
    expect(accounts.first.cloudEnabled, isTrue);
    expect(accounts.first.localLogin, CloudLocalLogin.none);
    expect(accounts.last.cloudEnabled, isFalse);
    expect(accounts.last.localLogin, CloudLocalLogin.available);
    expect(accounts.first.usage!.fiveHour!.usedPercent, 42);
    expect(accounts.first.usage!.sevenDay, isNull);
    await port.pauseAccount(a, paused: true);
    expect((await port.accounts()).first.paused, isTrue);

    expect((await port.sessions()).items, hasLength(2));
    final needy = (await port.sessions(actor: CloudActor.owner)).items.single;
    expect(needy.id, id);
    expect(needy.state, CloudSessionState.messageUnclear);
    expect((await port.session(id)).url, contains('session_example'));
    expect((await port.log()).items.single.code, 'service_started');
    final service = (await port.services()).single;
    expect(service.name, 'Cloud service');
    expect(service.lastSeen, DateTime.utc(2026, 10, 9));
    expect(service.hasKey, isTrue);
    // The title of the chat, also when this device has not stored it.
    final title = cloudChatTitleProvider(fake.seed.releaseNotes);
    final open = c.listen(title, (_, _) {});
    addTearDown(open.close);
    expect(await c.read(title.future), 'Release notes');
  });

  test('a stop and an answer reach the server; a late answer is refused as '
      'too late', () async {
    final cloud = fake.server.world.cloud;
    String unclear() => cloud.addSession(
      state: 'message_unclear',
      runState: 'running',
      actor: 'owner',
      unclearMessageId: messageId,
    );
    final a = unclear();
    final b = unclear();
    await login(WorldSeed.alexLogin);
    final port = c.read(cloudPortProvider)!;
    expect((await port.settings()).maxSessionsPerAccount, 15);
    await port.stopSession(a);
    expect((await port.session(a)).stopRequestedAt, isNotNull);
    await port.answerSession(b, messageId: messageId, sendAgain: false);
    expect((await port.session(b)).sendAgain, isFalse);
    cloud.sessions[b]!['state'] = 'working';
    await expectLater(
      port.answerSession(b, messageId: messageId, sendAgain: true),
      throwsA(
        predicate((e) => apiFailureOf(e!)?.reason == 'message_not_unclear'),
      ),
    );
  });

  test(
    'ended sessions are marked as done in the state the owner saw',
    () async {
      final cloud = fake.server.world.cloud;
      String failed() => cloud.addSession(
        state: 'out_of_time',
        runState: 'failed',
        actor: 'owner',
      );
      final a = failed();
      final b = failed();
      await login(WorldSeed.alexLogin);
      final port = c.read(cloudPortProvider)!;
      final seen = (await port.sessions()).items;
      final later = seen.first.stateSince.add(const Duration(minutes: 1));
      void again(String id, DateTime changedAt) => cloud.reportSession(
        id,
        state: 'out_of_time',
        runState: 'failed',
        actor: 'owner',
        changedAt: changedAt,
      );
      again(b, later);
      await expectLater(
        port.dismissSession(seen.firstWhere((s) => s.id == b)),
        throwsA(predicate((e) => apiFailureOf(e!)?.reason == 'state_changed')),
      );
      expect(await port.dismissSessions(seen), 1);
      expect((await port.session(a)).dismissedAt, isNotNull);
      expect((await port.sessions(actor: CloudActor.owner)).items.single.id, b);
      await port.dismissSession(await port.session(b));
      expect((await port.sessions(actor: CloudActor.owner)).items, isEmpty);
      // The same report again keeps the mark, an older one is skipped, a newer end takes it away.
      again(b, later);
      again(b, later.subtract(const Duration(seconds: 1)));
      expect((await port.sessions(actor: CloudActor.owner)).items, isEmpty);
      final newer = later.add(const Duration(minutes: 1));
      again(b, newer);
      final back = (await port.sessions(actor: CloudActor.owner)).items.single;
      expect((back.id, back.dismissedAt, back.stateSince), (b, null, newer));
      // Work that goes on keeps the time it began.
      for (final at in [1, 2]) {
        cloud.reportSession(
          b,
          state: 'working',
          runState: 'running',
          changedAt: newer.add(Duration(minutes: at)),
        );
      }
      expect(
        (await port.session(b)).stateSince,
        newer.add(const Duration(minutes: 1)),
      );
    },
  );

  // CA-T139
  test('a sign-in with its confirmation, link and code; the log of one '
      'session and the alerts', () async {
    final prompt = _Prompt();
    c.dispose();
    await fake.stop();
    fake = await FakeInstance.start(stepUpPrompt: prompt);
    c = appContainer(fake);
    final world = fake.server.world;
    final cloud = world.cloud;
    final a = cloud.addAccount(label: 'Account A', next: true);
    final id = cloud.addSession(state: 'working', runState: 'running');
    cloud
      ..addLog(action: 'started', subject: 'service', code: 'service_started')
      ..addLog(
        action: 'started',
        subject: 'session',
        code: 'session_launched',
        subjectId: id,
      )
      ..reportService(
        cloud.addService(name: 'Cloud service'),
        version: '1.4.0',
        alerts: [('login_expires_soon', a)],
      );
    await login(WorldSeed.alexLogin);
    final port = c.read(cloudPortProvider)!;
    expect((await port.accounts()).single.next, isTrue);
    expect((await port.log(subjectId: id)).items.single.subjectId, id);
    final state = (await port.serviceStates()).single;
    expect(state.id, (await port.services()).single.id);
    expect(state.alerts.single.accountId, a);

    void forget() {
      for (final s in world.sessions.values) {
        s.stepUpAt = null;
      }
      prompt.asked.clear();
    }

    for (final (kind, account, label) in [
      (CloudAccountTaskKind.activate, a, null),
      (CloudAccountTaskKind.remove, a, null),
      (CloudAccountTaskKind.add, null, 'Account C'),
      (CloudAccountTaskKind.signIn, a, null),
    ]) {
      forget();
      await port.startAccountTask(
        kind,
        accountId: account,
        label: label,
        purpose: 'Purpose of $kind',
      );
      expect(prompt.asked, ['Purpose of $kind']);
      final task = (await port.accountTasks()).first;
      expect((task.kind, task.accountId, task.label), (kind, account, label));
    }
    final task = (await port.accountTasks()).first;
    forget();
    Future<void> answer() =>
        port.answerAccountTask(task.id, 'example-code', purpose: 'Code');
    Matcher fails(String reason) =>
        throwsA(predicate((e) => apiFailureOf(e!)?.reason == reason));
    await expectLater(answer(), fails('no_link'));
    cloud.accountTasks[task.id]!
      ..['state'] = 'link'
      ..['link'] = 'https://login.example.com/start';
    await answer();
    expect(prompt.asked, ['Code']);
    expect(cloud.answers, {task.id: 'example-code'});
    await expectLater(answer(), fails('answer_given'));
    final now = (await port.accountTasks()).first;
    expect(now.state, CloudAccountTaskState.link);
    expect(now.answerReady, isTrue);
  });

  test('places inherit, and the settings take one version once', () async {
    await login(WorldSeed.alexLogin);
    final port = c.read(cloudPortProvider)!;
    final channel = fake.seed.general;
    await port.setPlace(
      CloudPlaceTarget.channel,
      channel,
      CloudPlacePut((b) => b..place = CloudPlaceChoice.cloud),
    );
    final chat = await port.place(
      CloudPlaceTarget.thread,
      fake.seed.releaseNotes,
    );
    expect(chat.place, CloudPlaceChoice.inherit);
    expect(chat.effective, CloudPlaceValue.cloud);
    expect(chat.source_, CloudPlaceSource.channel);
    expect((await port.places()).items.single.channelId, channel);

    final before = await port.settings();
    final next = CloudSettingsPut(
      (b) => b
        ..startsPaused = false
        ..defaultPlace = CloudPlaceValue.cloud,
    );
    await port.putSettings(next, before.version);
    await expectLater(
      port.putSettings(next, before.version),
      throwsA(predicate(cloudVersionConflict)),
    );
    expect(await cloudPauseStarts(en, port, paused: true), isNull);
    expect((await port.settings()).startsPaused, isTrue);
    expect((await port.settings()).defaultPlace, CloudPlaceValue.cloud);
  });

  test('a refused reason and a deleted chat', () async {
    await login(WorldSeed.alexLogin);
    final port = c.read(cloudPortProvider)!;
    final chat = fake.seed.releaseNotes;
    Future<CloudPlace> put(String reason) => port.setPlace(
      CloudPlaceTarget.thread,
      chat,
      CloudPlacePut(
        (b) => b
          ..place = CloudPlaceChoice.local
          ..reason = reason,
      ),
    );
    Matcher fails(String code) =>
        throwsA(predicate((Object e) => apiFailureOf(e)?.code == code));
    await expectLater(put('two\nlines'), fails('validation_failed'));
    await expectLater(
      put('bothy_app_EXAMPLE0123456789'),
      fails('validation_failed'),
    );
    expect((await port.places()).items, isEmpty);
    await put('Needs the local network');
    expect((await port.places()).items.single.threadId, chat);
    fake.server.world.threads[chat]!['deleted_at'] = '2026-10-10T09:00:00.000Z';
    expect((await port.places()).items, isEmpty);
    await expectLater(put('Again'), fails('not_found'));
    await expectLater(
      port.place(CloudPlaceTarget.thread, chat),
      fails('not_found'),
    );
  });

  testWidgets('the overview shows what the server reported', (tester) async {
    fake.server.world.cloud.addSession(
      state: 'out_of_time',
      runState: 'failed',
      actor: 'owner',
      threadId: fake.seed.releaseNotes,
    );
    await tester.runAsync(() async {
      await login(WorldSeed.alexLogin);
      expect(await c.read(cloudAvailableProvider.future), isTrue);
    });
    desktopWindow(tester);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: c,
        child: hostScreen(
          const Scaffold(
            body: CloudPage(
              location: CloudLocation(CloudSection.overview),
              notFound: Text('not found'),
            ),
          ),
        ),
      ),
    );
    final verdict = find.text(en.cloudNeedsYouCount(1));
    for (var i = 0; i < 2000 && verdict.evaluate().isEmpty; i++) {
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 5)),
      );
      await tester.pump(const Duration(milliseconds: 5));
    }
    expect(verdict, findsOneWidget);
    expect(find.text(en.cloudStateOutOfTime), findsOneWidget);
    // The client's timers (in the fake clock) run out before the test ends.
    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(minutes: 5));
  });
}
