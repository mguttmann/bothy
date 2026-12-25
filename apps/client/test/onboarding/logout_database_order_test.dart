// SPDX-License-Identifier: Apache-2.0

// The order at the end of an account (R-SY-14; docs/decisions.d/FIX-LOGOUT-DB-ORDER.md): the
// app lets go of the local database before the database closes. The delete of the device keys
// runs right after the close and is held here, so the test stands between the closed database
// and E7, where a provider that is built again found the closed database (red run of
// integration_test/logout_wipes_test.dart: "Can't re-open a database after closing it").

import 'dart:async';
import 'dart:io';

import 'package:auth/auth.dart' show DeviceKeySigner, DeviceKeys;
import 'package:client/app/account_wiper.dart' show SignOutCause;
import 'package:client/app/providers/session.dart';
import 'package:client/new_agent/new_agent_entry.dart';
import 'package:client/onboarding/onboarding_controller.dart';
import 'package:client/platform/device_key_signer.dart';
import 'package:client/running/providers.dart';
import 'package:client/sidebar/providers.dart';
import 'package:fake_server/testing.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart' show LocalDatabase;
import 'package:sync_engine/sync_engine.dart';

import '../support/fake_instance.dart';
import '../support/fakes.dart' show SwitchLifecycle;
import '../support/software_keys.dart';

/// Device keys whose delete waits for [release].
class _HeldKeys implements DeviceKeyStore {
  final SoftwareKeyStore inner = SoftwareKeyStore();
  final Completer<void> reached = Completer<void>();
  final Completer<void> release = Completer<void>();

  @override
  Future<DeviceKeys> ensure(String scope) => inner.ensure(scope);

  @override
  Future<DeviceKeySigner?> existing(String scope, {required bool stepUp}) =>
      inner.existing(scope, stepUp: stepUp);

  @override
  Future<void> delete(String scope) async {
    if (!reached.isCompleted) reached.complete();
    await release.future;
    await inner.delete(scope);
  }
}

void main() {
  // flutter_test answers every HttpClient request with 400; these tests talk to the fake.
  HttpOverrides? saved;
  late FakeInstance f;
  late ProviderContainer c;
  late _HeldKeys keys;
  late SwitchLifecycle lifecycle;

  setUp(() async {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
    keys = _HeldKeys();
    lifecycle = SwitchLifecycle();
    f = await FakeInstance.start(deviceKeys: keys, lifecycle: lifecycle);
    c = appContainer(f);
  });

  tearDown(() async {
    if (!keys.release.isCompleted) keys.release.complete();
    c.dispose();
    await f.stop();
    HttpOverrides.global = saved;
  });

  Future<OnboardingController> signedIn() async {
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
    return control;
  }

  test(
    'a provider that reads again after the close finds no database',
    () async {
      final control = await signedIn();
      c.listen(newAgentOfferProvider, (_, _) {});
      await c.read(newAgentOfferProvider.future);

      final logout = control.logout();
      await keys.reached.future;
      // The database is closed and E7 does not show yet.
      expect(
        c.read(onboardingControllerProvider).step,
        OnboardingStep.signedIn,
      );
      // The app returns to the foreground, which reads the offer again.
      lifecycle
        ..set(AppActivity.background)
        ..set(AppActivity.foreground);
      // An error of the closed database would reach the zone of the test here.
      await pumpEventQueue();
      expect(c.read(localDatabaseProvider), isNull);

      keys.release.complete();
      await logout;
      expect(c.read(onboardingControllerProvider).wipeIncomplete, isFalse);
      expect(await f.wiped(), isTrue);
    },
  );

  test('the dependents drop the database in the call that begins a close, as '
      'when the app quits', () async {
    await signedIn();
    c.listen(newAgentOfferProvider, (_, _) {});
    await c.read(newAgentOfferProvider.future);
    final services = c.read(signedInServicesProvider)!;
    LocalDatabase? seen = services.database;
    c.listen(localDatabaseProvider, (_, db) => seen = db);

    final closing = services.close();
    // No turn of the event loop and no frame lies between.
    expect(seen, isNull);
    expect(c.read(signedInServicesProvider), isNull);
    expect(c.read(syncEngineProvider), isNull);
    lifecycle
      ..set(AppActivity.background)
      ..set(AppActivity.foreground);
    await closing;
    await pumpEventQueue();
  });

  test('the dependents drop the database before the engine wipes it after a '
      'revocation', () async {
    await signedIn();
    c.listen(newAgentOfferProvider, (_, _) {});
    await c.read(newAgentOfferProvider.future);
    final engine = c.read(syncEngineProvider)!;
    final left = Completer<LocalDatabase?>();
    // Heard right after the engine heard it and began its own wipe (`4012`, which a logout
    // brings as well); the account ends in the app only after that wipe.
    final states = engine.states.listen((state) {
      if (state.phase == ConnectionPhase.signedOut && !left.isCompleted) {
        left.complete(c.read(localDatabaseProvider));
      }
    });
    addTearDown(states.cancel);

    final deviceId = c.read(signedInServicesProvider)!.auth.session!.deviceId;
    f.server.faults.revoke(deviceId: deviceId.value);
    expect(await left.future.timeout(const Duration(seconds: 10)), isNull);
    expect(c.read(onboardingControllerProvider).step, OnboardingStep.signedIn);
    lifecycle
      ..set(AppActivity.background)
      ..set(AppActivity.foreground);
    await pumpEventQueue();
    keys.release.complete();
    await eventually(
      'E7',
      () =>
          c.read(onboardingControllerProvider).step == OnboardingStep.signedOut,
    );
    expect(await f.wiped(), isTrue);
  });

  test('a logout whose answer is still open ends as a logout after the engine '
      'wiped the database', () async {
    final control = await signedIn();
    c.listen(newAgentOfferProvider, (_, _) {});
    await c.read(newAgentOfferProvider.future);
    keys.release.complete();

    // The server ends the session and closes the socket with `4012` before the app has the
    // answer of its logout.
    final engine = c.read(syncEngineProvider)!;
    f.server.faults.holdResponse('logout');
    final logout = control.logout();
    await eventually('the wipe of the engine', () => engine.catchUp.wiped);
    expect(c.read(localDatabaseProvider), isNull);
    expect(c.read(onboardingControllerProvider).step, OnboardingStep.signedIn);
    lifecycle
      ..set(AppActivity.background)
      ..set(AppActivity.foreground);
    await pumpEventQueue();

    f.server.faults.releaseResponses();
    await logout;
    final ended = c.read(onboardingControllerProvider);
    expect(ended.step, OnboardingStep.signedOut);
    expect(ended.cause, SignOutCause.loggedOut);
    expect(ended.wipeIncomplete, isFalse);
    expect(await f.wiped(), isTrue);
  });

  test('a paused provider does not hold the wipe', () async {
    final control = await signedIn();
    // riverpod pauses the providers of a screen under another one.
    final sub = c.listen(storedSpacesProvider, (_, _) {});
    await c.read(storedSpacesProvider.future);
    sub.pause();
    await pumpEventQueue();

    keys.release.complete();
    await control.logout().timeout(const Duration(seconds: 10));
    expect(await f.wiped(), isTrue);
  });

  test('a paused run document does not hold the wipe when nothing else watches '
      'the services', () async {
    final control = await signedIn();
    // The run store waits for its listeners as well; the busy state of the logout must not
    // cost the provider its place at the end of the services.
    final sub = c.listen(
      cardDocumentProvider(f.server.world.nextId()),
      (_, _) {},
    );
    await pumpEventQueue();
    sub.pause();
    await pumpEventQueue();

    keys.release.complete();
    await control.logout().timeout(const Duration(seconds: 10));
    expect(await f.wiped(), isTrue);
  });
}
