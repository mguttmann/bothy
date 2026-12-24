// SPDX-License-Identifier: Apache-2.0

// The end of the account on a phone with a thread open over the Spaces page (R-SY-14;
// docs/decisions.d/FIX-LOGOUT-DB-ORDER.md): riverpod pauses the providers of the covered page,
// and a paused listener held the close of the database, so the wipe never went on.

import 'dart:async';
import 'dart:io';

import 'package:client/app/app.dart';
import 'package:client/app/providers/session.dart';
import 'package:client/app/router.dart' show NewChatLocation;
import 'package:client/onboarding/onboarding_controller.dart';
import 'package:domain/domain.dart' show ChannelId;
import 'package:fake_server/testing.dart';
import 'package:flutter/material.dart' hide ConnectionState;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:sync_engine/sync_engine.dart';

import '../support/fake_instance.dart';

void main() {
  HttpOverrides? saved;
  late FakeInstance f;
  late ProviderContainer c;
  var disposed = false;

  setUp(() async {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
    f = await FakeInstance.start(platform: 'ios');
    c = appContainer(f);
    disposed = false;
  });

  tearDown(() async {
    if (!disposed) c.dispose();
    await f.stop();
    HttpOverrides.global = saved;
  });

  /// Lets real IO run and advances the clock of the test until [condition] holds.
  Future<void> until(
    WidgetTester tester,
    String what,
    bool Function() condition,
  ) async {
    for (var round = 0; round < 1000; round++) {
      if (condition()) return;
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 5)),
      );
      await tester.pump(const Duration(milliseconds: 5));
    }
    fail('$what did not happen');
  }

  /// Signs in, opens [path] over the Spaces page, runs [end] and expects the whole wipe.
  Future<void> endsUnder(
    WidgetTester tester,
    String path,
    void Function(String device) end,
  ) async {
    tester.view
      ..physicalSize = const Size(390, 844)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.runAsync(() async {
      final control = await connected(c, f);
      await control.loginWithPassword(
        WorldSeed.alexLogin,
        WorldSeed.password,
        WorldSeed.totp,
      );
      await eventually(
        'live',
        () => c.read(syncEngineProvider)?.state.phase == ConnectionPhase.live,
      );
    });
    await tester.pumpWidget(
      UncontrolledProviderScope(container: c, child: const ClientApp()),
    );
    final space = find.byKey(ValueKey('sidebar.space.${f.seed.space}'));
    await until(tester, 'the Spaces page', () => space.evaluate().isNotEmpty);
    GoRouter.of(tester.element(space)).go(path);
    await until(tester, 'the page is covered', () => space.evaluate().isEmpty);

    final device = await tester.runAsync(
      () => c.read(signedInServicesProvider)!.storedDeviceId(),
    );
    end(device!);
    await until(
      tester,
      'E7',
      () =>
          c.read(onboardingControllerProvider).step == OnboardingStep.signedOut,
    );
    expect(c.read(onboardingControllerProvider).wipeIncomplete, isFalse);
    expect(await tester.runAsync(f.wiped), isTrue);
    // Ends the app inside the test zone, where its timers live.
    await tester.pumpWidget(const SizedBox());
    c.dispose();
    disposed = true;
    await tester.pump(const Duration(minutes: 5));
  }

  testWidgets(
    'a revoked session is wiped while a thread covers the Spaces page',
    (tester) => endsUnder(
      tester,
      '/t/${f.seed.releaseNotes}',
      (device) => f.server.faults.revoke(deviceId: device),
    ),
  );

  testWidgets(
    'a revoked session is wiped while the new chat view is open',
    (tester) => endsUnder(
      tester,
      NewChatLocation.pathOf(ChannelId.parse(f.seed.support)),
      (device) => f.server.faults.revoke(deviceId: device),
    ),
  );

  testWidgets(
    'a logout on the page "Me" wipes',
    (tester) => endsUnder(
      tester,
      '/me',
      (_) => unawaited(c.read(onboardingControllerProvider.notifier).logout()),
    ),
  );
}
