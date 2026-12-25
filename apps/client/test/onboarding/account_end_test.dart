// SPDX-License-Identifier: Apache-2.0

// The end of an account when something goes wrong (docs/decisions.d/
// AUD-client-onboarding-01.md; R-SY-14): a wipe step that fails is logged and remembered, E7
// says that not everything was deleted and the next start deletes the rest; a logout against
// an instance that never answers ends within its limit. The real controller, auth session,
// local database and engine run against the fake server.

import 'dart:convert';
import 'dart:io';

import 'package:auth/auth.dart' show DeviceKeySigner, DeviceKeys;
import 'package:client/app/account_wiper.dart';
import 'package:client/app/providers/ports.dart';
import 'package:client/onboarding/onboarding_controller.dart';
import 'package:client/platform/device_key_signer.dart';
import 'package:client/platform/secure_store.dart';
import 'package:client/telemetry/client_metrics.dart';
import 'package:client/telemetry/telemetry_providers.dart';
import 'package:device_key/device_key.dart' as dk;
import 'package:fake_server/testing.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sync_engine/sync_engine.dart';

import '../support/fake_instance.dart';
import '../support/silent_listener.dart';
import '../support/software_keys.dart';

/// Device keys the platform refuses to delete while [refuse] is set, as a key store does
/// that is locked or busy.
class _StubbornKeys implements DeviceKeyStore {
  final SoftwareKeyStore inner = SoftwareKeyStore();
  bool refuse = false;

  @override
  Future<DeviceKeys> ensure(String scope) => inner.ensure(scope);

  @override
  Future<DeviceKeySigner?> existing(String scope, {required bool stepUp}) =>
      inner.existing(scope, stepUp: stepUp);

  @override
  Future<void> delete(String scope) async {
    if (refuse) throw const dk.DeviceKeyException(dk.DeviceKeyError.internal);
    await inner.delete(scope);
  }
}

void main() {
  // flutter_test answers every HttpClient request with 400; these tests talk to the fake.
  HttpOverrides? saved;
  late FakeInstance f;
  late ProviderContainer c;
  SilentListener? silent;

  setUp(() {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
  });

  tearDown(() async {
    c.dispose();
    await silent?.close();
    silent = null;
    await f.stop();
    HttpOverrides.global = saved;
  });

  OnboardingState state() => c.read(onboardingControllerProvider);

  Future<OnboardingController> signedIn() async {
    c = appContainer(f);
    final control = await connected(c, f);
    await control.loginWithPassword(
      WorldSeed.alexLogin,
      WorldSeed.password,
      WorldSeed.totp,
    );
    await eventually(
      'live',
      () => state().services?.engine.state.phase == ConnectionPhase.live,
    );
    return control;
  }

  group('a wipe step that fails', () {
    late _StubbornKeys keys;

    setUp(() async {
      keys = _StubbornKeys();
      f = await FakeInstance.start(deviceKeys: keys);
    });

    bool secretsLeft() =>
        f.secure.values.keys.any((k) => k.contains(f.server.world.instanceId));

    Future<UnfinishedWipe?> remembered() async {
      final json = await AppPreferences(f.secure).unfinishedWipe();
      return json == null ? null : UnfinishedWipe.fromJson(jsonDecode(json));
    }

    test('E7 says that not everything was deleted and the next start deletes '
        'the rest', () async {
      final control = await signedIn();
      keys.refuse = true;
      await control.logout();
      expect(state().step, OnboardingStep.signedOut);
      expect(state().cause, SignOutCause.loggedOut);
      expect(state().wipeIncomplete, isTrue);
      // Every other step ran: the files and the secrets are gone, the keys are left.
      expect(f.instanceFolder.existsSync(), isFalse);
      expect(secretsLeft(), isFalse);
      expect(keys.inner.scopes, {f.server.world.instanceId});
      expect((await remembered())?.instanceId, f.server.world.instanceId);
      expect((await remembered())?.keyScope, f.server.world.instanceId);
      final left = (await keys.inner.ensure(f.server.world.instanceId))
          .dpop
          .publicJwk;
      final deletes = keys.inner.deletes;

      // The app quits and starts again; the key store lets go now.
      c.dispose();
      keys.refuse = false;
      c = appContainer(f);
      c.read(onboardingControllerProvider);
      await eventually(
        'the entry is gone',
        () async => await remembered() == null,
      );
      await eventually('E2', () => state().step == OnboardingStep.login);
      expect(state().wipeIncomplete, isFalse);
      // The rest is deleted. The same start opens the instance again and makes new device
      // keys for it, so the key store is empty only for a moment and no poll may wait for
      // that: what holds from here on is that the delete ran and that the keys of the scope
      // are not the ones the wipe left.
      expect(keys.inner.deletes, deletes + 1);
      final now = (await keys.inner.ensure(f.server.world.instanceId))
          .dpop
          .publicJwk;
      expect(now, isNot(left));
    });

    test(
      '"Log in again" deletes the rest before it opens the instance',
      () async {
        final control = await signedIn();
        final before = (await keys.inner.ensure(f.server.world.instanceId))
            .dpop
            .publicJwk;
        keys.refuse = true;
        await control.logout();
        expect(state().wipeIncomplete, isTrue);
        keys.refuse = false;
        await control.loginAgain();
        expect(state().step, OnboardingStep.login);
        expect(await remembered(), isNull);
        // New device keys, not the ones the wipe left.
        final after = (await keys.inner.ensure(f.server.world.instanceId))
            .dpop
            .publicJwk;
        expect(after, isNot(before));
      },
    );

    test('a new session keeps what a later start must not delete', () async {
      final control = await signedIn();
      // The folder of the instance empties but does not go: the folder above is read-only.
      final above = f.instanceFolder.parent.path;
      await Process.run('chmod', ['555', above]);
      addTearDown(() => Process.run('chmod', ['755', above]));
      await control.logout();
      expect(await remembered(), isNotNull);
      // The rest stays undeletable; the person logs in again on top of it.
      await control.loginAgain();
      expect(await remembered(), isNotNull);
      await control.loginWithPassword(
        WorldSeed.alexLogin,
        WorldSeed.password,
        WorldSeed.totp,
      );
      expect(state().step, OnboardingStep.signedIn);
      await eventually(
        'the entry is gone',
        () async => await remembered() == null,
      );
      // The next start resumes this session instead of wiping it.
      final closing = state().services!.close();
      c.dispose();
      await closing;
      await Process.run('chmod', ['755', above]);
      c = appContainer(f);
      c.read(onboardingControllerProvider);
      await eventually(
        'the main view',
        () => state().step == OnboardingStep.signedIn,
      );
      expect(keys.inner.scopes, {f.server.world.instanceId});
    }, testOn: '!windows');

    test(
      'a key the store does not delete is not used for the next login',
      () async {
        final control = await signedIn();
        final old = await keys.inner.ensure(f.server.world.instanceId);
        keys.refuse = true;
        await control.logout();
        await control.loginAgain();
        // The store belongs to the app alone, so the new key would need the name of the old one.
        expect(state().step, OnboardingStep.server);
        expect(state().serverStatus, ServerStatus.keychainUnavailable);

        keys.refuse = false;
        await control.connect(f.server.baseUri.toString());
        await control.loginWithPassword(
          WorldSeed.alexLogin,
          WorldSeed.password,
          WorldSeed.totp,
        );
        expect(state().step, OnboardingStep.signedIn);
        final now = await keys.inner.ensure(f.server.world.instanceId);
        expect(now.dpop.thumbprint, isNot(old.dpop.thumbprint));
        expect(await remembered(), isNull);
      },
    );

    test('a complete wipe remembers nothing', () async {
      final control = await signedIn();
      await control.logout();
      expect(state().wipeIncomplete, isFalse);
      expect(await remembered(), isNull);
      expect(keys.inner.scopes, isEmpty);
    });
  });

  test('an expired session keeps the device: the next login is the same '
      'device (AUD-PKG-R2-owner-server)', () async {
    final keys = SoftwareKeyStore();
    f = await FakeInstance.start(deviceKeys: keys);
    final control = await signedIn();
    final instanceId = f.server.world.instanceId;
    final devicesBefore = f.server.world.devices.keys.toSet();
    final jwk = (await keys.ensure(instanceId)).dpop.publicJwk;
    for (final s in f.server.world.sessions.values) {
      s.expired = true;
    }
    try {
      await state().services!.auth.refresh.refreshNow();
    } on Object {
      // The refused refresh ends the session; the controller takes it from the event.
    }
    await eventually('E7', () => state().step == OnboardingStep.signedOut);
    expect(state().cause, SignOutCause.sessionExpired);
    // The data is gone, the device keys and the device ID stay.
    expect(f.instanceFolder.existsSync(), isFalse);
    expect(keys.scopes, {instanceId});
    expect(
      f.secure.values.keys.where(
        (k) => k.contains(instanceId) && k.endsWith('/device_id'),
      ),
      hasLength(1),
    );

    await control.loginAgain();
    await control.loginWithPassword(
      WorldSeed.alexLogin,
      WorldSeed.password,
      WorldSeed.totp,
    );
    expect(state().step, OnboardingStep.signedIn);
    expect(f.server.world.devices.keys.toSet(), devicesBefore);
    expect((await keys.ensure(instanceId)).dpop.publicJwk, jwk);
  });

  test('logout reaches the server while the metrics sender runs', () async {
    // The sender depends on this controller: reading it in the logout step threw a circular
    // dependency, which the step swallowed, and the server logout was never sent.
    f = await FakeInstance.start();
    c = ProviderContainer(
      overrides: [appPortsProvider.overrideWithValue(f.ports)],
    );
    final control = await connected(c, f);
    await control.loginWithPassword(
      WorldSeed.alexLogin,
      WorldSeed.password,
      WorldSeed.totp,
    );
    c.listen(appTelemetryProvider, (_, _) {});
    await eventually('metrics on', () => c.read(clientMetricsOnProvider));
    c.listen(metricsSenderProvider, (_, _) {});
    c.read(appMeasurementsProvider).metrics.record(ClientMetric.frames, 3);
    await control.logout();
    expect(state().step, OnboardingStep.signedOut);
    expect(f.server.requestsOf('logout'), hasLength(1));
  });

  test('logout ends on E7 with the local data deleted while the instance never '
      'answers', () async {
    f = await FakeInstance.start(
      serverLogoutLimit: const Duration(milliseconds: 300),
    );
    final control = await signedIn();
    silent = await SilentListener.replace(f.server);
    final watch = Stopwatch()..start();
    final running = control.logout();
    // AUD-PKG-Q15/A2: the "Log out" entries show that the logout runs meanwhile.
    expect(state().busy, isTrue);
    expect(state().step, OnboardingStep.signedIn);
    await running.timeout(
      const Duration(seconds: 30),
      onTimeout: () => fail('the logout waits for the instance'),
    );
    expect(watch.elapsed, greaterThanOrEqualTo(f.ports.serverLogoutLimit));
    expect(state().busy, isFalse);
    expect(state().step, OnboardingStep.signedOut);
    expect(state().cause, SignOutCause.loggedOut);
    expect(state().wipeIncomplete, isFalse);
    expect(await f.wiped(), isTrue);
  });
}
