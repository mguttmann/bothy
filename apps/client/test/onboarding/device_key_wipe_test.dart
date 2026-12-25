// SPDX-License-Identifier: Apache-2.0

// A device key that cannot be deleted or cannot be used right now (docs/decisions.d/
// FIX-WIN-KEY-WIPE.md): the wipe ends all the same, no later sign-in offers a key of an
// earlier registration (the server takes a thumbprint once for good, 409 `/public_jwk`), and
// on Windows a TPM that is not ready after the boot ends no session.
//
// As device_key_lost_test.dart: the real plugin client, key store, controller, auth session
// and engine against the fake server over HTTP; only the key storage is in memory.

import 'dart:async';
import 'dart:io';

import 'package:client/app/account_wiper.dart';
import 'package:client/onboarding/onboarding_controller.dart';
import 'package:client/platform/device_key_signer.dart';
import 'package:device_key/device_key.dart' as dk;
import 'package:device_key/testing.dart' show FakeHostKey;
import 'package:fake_server/testing.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/device_key_host.dart';
import '../support/fake_instance.dart';

void main() {
  // flutter_test answers every HttpClient request with 400; these tests talk to the fake.
  HttpOverrides? saved;
  late FakeInstance f;
  late ProviderContainer c;
  late PluginKeys plugin;

  Future<void> startWindows() async {
    plugin = PluginKeys(stepUpKey: false);
    f = await FakeInstance.start(
      platform: 'windows',
      deviceKeys: plugin.store,
      deviceKeyScopes: const DeviceKeyScopes(appId: 'com.example.chat'),
      deviceKeyRetry: const Duration(milliseconds: 50),
    );
    c = appContainer(f);
  }

  Future<void> startPhone() async {
    plugin = PluginKeys();
    f = await FakeInstance.start(platform: 'ios', deviceKeys: plugin.store);
    c = appContainer(f);
  }

  setUp(() {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
  });

  tearDown(() async {
    final open = c.read(onboardingControllerProvider).services;
    c.dispose();
    await open?.close();
    await f.stop();
    HttpOverrides.global = saved;
  });

  OnboardingState state() => c.read(onboardingControllerProvider);
  OnboardingController control() =>
      c.read(onboardingControllerProvider.notifier);
  String secretKey(String name) =>
      'instance/${f.server.world.instanceId}/$name';
  String scope() =>
      f.secure.values[secretKey(DeviceKeyScopes.keyName)] ??
      f.server.world.instanceId;
  bool sessionStored() =>
      f.secure.values.keys.any((k) => k.endsWith('/refresh_token'));

  Future<void> logIn() => control().loginWithPassword(
    WorldSeed.alexLogin,
    WorldSeed.password,
    WorldSeed.totp,
  );

  Future<String> signIn() async {
    await connected(c, f);
    await logIn();
    expect(state().step, OnboardingStep.signedIn);
    return state().services!.auth.session!.deviceId.value;
  }

  Future<void> quit() async {
    final closing = state().services?.close();
    c.dispose();
    await closing;
  }

  Future<void> startAgain() async {
    c = appContainer(f);
    c.read(onboardingControllerProvider);
    await eventually(
      'the first screen',
      () => !state().starting && !state().busy,
      timeout: const Duration(seconds: 10),
    );
  }

  /// The person logs in again after E7 and gets a device of its own.
  Future<void> expectNewDevice(String old) async {
    await control().loginAgain();
    expect(state().step, OnboardingStep.login);
    await logIn();
    expect(state().step, OnboardingStep.signedIn, reason: '409 on an old key');
    final device = state().services!.auth.session!.deviceId.value;
    final devices = f.server.world.devices;
    expect(device, isNot(old));
    expect(devices[device]!.jkt, isNot(devices[old]!.jkt));
  }

  group('a key the storage does not delete', () {
    test(
      'is not offered to the server again: the next login has a fresh key',
      () async {
        await startWindows();
        final old = await signIn();
        plugin.host.deleteError = dk.DeviceKeyError.internal;

        await control().logout();
        expect(state().step, OnboardingStep.signedOut);
        expect(state().wipeIncomplete, isTrue);
        expect(sessionStored(), isFalse);

        await expectNewDevice(old);
      },
    );

    test('is not offered again after a restart either', () async {
      await startWindows();
      final old = await signIn();
      plugin.host.deleteError = dk.DeviceKeyError.internal;
      await control().logout();
      await quit();

      await startAgain();
      expect(state().step, OnboardingStep.login);
      await logIn();
      expect(state().step, OnboardingStep.signedIn);
      expect(state().services!.auth.session!.deviceId.value, isNot(old));
    });

    test('does not keep the wipe unfinished for good', () async {
      await startWindows();
      await signIn();
      plugin.host.deleteError = dk.DeviceKeyError.internal;
      await control().logout();
      for (var start = 0; start < 5; start++) {
        await quit();
        await startAgain();
      }
      expect(f.secure.values['app/unfinished_wipe'], isNull);
    });

    test('is deleted at a later start, and the new session stays', () async {
      await startWindows();
      await signIn();
      final left = scope();
      plugin.host.deleteError = dk.DeviceKeyError.internal;
      await control().logout();
      await control().loginAgain();
      await logIn();
      final device = state().services!.auth.session!.deviceId.value;
      expect(scope(), isNot(left));
      expect(plugin.host.has(left, dk.KeyPurpose.dpop), isTrue);
      await quit();

      plugin.host.deleteError = null;
      await startAgain();
      await eventually(
        'the session',
        () => state().services?.auth.session != null,
      );

      expect(plugin.host.has(left, dk.KeyPurpose.dpop), isFalse);
      expect(f.secure.values['app/unfinished_wipe'], isNull);
      expect(state().step, OnboardingStep.signedIn);
      expect(state().services!.auth.session!.deviceId.value, device);
    });

    test('names the failed step in the diagnostic log', () async {
      await startWindows();
      await signIn();
      plugin.host.deleteError = dk.DeviceKeyError.internal;
      await control().logout();
      final entries = await f.ports.diagnostics.entries();
      expect(
        entries.map((e) => e.code),
        contains('wipe incomplete (device_keys): WipeIncomplete'),
      );
    });

    test('of an app before the fix: the entry of its unfinished wipe and the '
        'leftover key do not stop the next login', () async {
      await startWindows();
      final old = await signIn();
      // The state the earlier build left at every start: a scope without a random part, the
      // key of the revoked device in it, recorded as this device's key, and the wipe entry.
      final id = f.server.world.instanceId;
      final legacy = 'com.example.chat/$id';
      final jkt = f.server.world.devices[old]!.jkt;
      final key = plugin.host.take(scope(), dk.KeyPurpose.dpop)!;
      await quit();
      plugin.host.put(legacy, dk.KeyPurpose.dpop, key);
      f.secure.values.removeWhere((k, _) => k.startsWith('instance/'));
      f.secure.values[secretKey(DeviceKeyScopes.keyName)] = legacy;
      f.secure.values[secretKey(RegisteredDeviceKeys.keyName)] =
          '{"dpop":"$jkt"}';
      f.secure.values['app/unfinished_wipe'] =
          '{"instance_id":"$id","key_scope":"$legacy"}';
      f.server.world.revokeDevice(old);
      plugin.host.deleteError = dk.DeviceKeyError.internal;

      await startAgain();
      expect(state().step, OnboardingStep.login);
      await logIn();
      expect(state().step, OnboardingStep.signedIn);
      expect(state().services!.auth.session!.deviceId.value, isNot(old));
    });
  });

  test('iOS and Android: a key left behind without a session is replaced, and '
      'while it cannot be deleted no login offers it', () async {
    await startPhone();
    final id = f.server.world.instanceId;
    final left = await plugin.host.client.ensure(id, dk.KeyPurpose.dpop);
    plugin.host.deleteError = dk.DeviceKeyError.internal;
    c.read(onboardingControllerProvider);
    await control().connect(f.server.baseUri.toString());
    expect(state().step, OnboardingStep.server);
    expect(state().serverStatus, ServerStatus.keychainUnavailable);

    plugin.host.deleteError = null;
    await signIn();
    final device = state().services!.auth.session!.deviceId.value;
    expect(f.server.world.devices[device]!.jkt, isNot(left.thumbprint));
  });

  /// Ends the session as `auth.session_max_age` does: the device stays (AUD-PKG-R2).
  Future<void> expireSession() async {
    for (final s in f.server.world.sessions.values) {
      s.expired = true;
    }
    try {
      await state().services!.auth.refresh.refreshNow();
    } on Object {
      // The refused refresh ends the session.
    }
    await eventually('E7', () => state().step == OnboardingStep.signedOut);
    expect(state().cause, SignOutCause.sessionExpired);
  }

  test(
    'Windows: an expired session keeps its device, with its key scope',
    () async {
      await startWindows();
      final device = await signIn();
      await expireSession();

      await control().loginAgain();
      await logIn();
      expect(state().step, OnboardingStep.signedIn);
      expect(state().services!.auth.session!.deviceId.value, device);
    },
  );

  for (final (name, start) in [
    ('Windows', startWindows),
    ('iOS', startPhone),
  ]) {
    test('$name: a kept device that was revoked meanwhile is refused once, and '
        'the next try registers a new one', () async {
      await start();
      final device = await signIn();
      await expireSession();
      f.server.world.revokeDevice(device);

      await control().loginAgain();
      await logIn();
      expect(state().step, OnboardingStep.login);
      expect(state().notice, LoginNotice.failed);
      await logIn();
      expect(state().step, OnboardingStep.signedIn);
      expect(state().services!.auth.session!.deviceId.value, isNot(device));
    });
  }

  test(
    '"Back" while the new keys are created leaves a login that works',
    () async {
      await startWindows();
      final old = await signIn();
      await expireSession();
      f.server.world.revokeDevice(old);
      await control().loginAgain();
      final before = state().services;
      final record = secretKey(RegisteredDeviceKeys.keyName);
      final kept = f.secure.values[record];
      final refused = logIn();
      // The new keys are recorded; the database and the other services still open.
      while (f.secure.values[record] == kept) {
        await Future<void>.delayed(Duration.zero);
      }
      expect(state().services, same(before));
      control().backToLogin();
      await refused;

      await logIn();
      expect(state().step, OnboardingStep.signedIn);
      expect(state().services!.auth.session!.deviceId.value, isNot(old));
    },
  );

  test('"Change" while the new keys are created leads to the other server '
      'only', () async {
    await startWindows();
    final other = await FakeInstance.start();
    addTearDown(other.stop);
    final old = await signIn();
    await expireSession();
    f.server.world.revokeDevice(old);
    await control().loginAgain();
    final storage = Completer<void>();
    f.secure.heldDeletes[secretKey(RegisteredDeviceKeys.keyName)] =
        storage.future;
    final refused = logIn();
    await eventually('the refusal', () => state().services!.ending.value);
    final changed = control().changeServer().then(
      (_) => control().connect(other.server.baseUri.toString()),
    );
    // Without an order between the two the other server would be open by now.
    await Future.any([
      changed,
      Future<void>.delayed(const Duration(seconds: 2)),
    ]);
    storage.complete();
    await Future.wait([refused, changed]);

    expect(state().step, OnboardingStep.login);
    expect(state().services!.instance.address, other.server.baseUri);
    await logIn();
    expect(state().step, OnboardingStep.signedIn);
    expect(other.server.requestsOf('loginWithPassword'), isNotEmpty);
  });

  test('a record of the device that cannot be deleted ends on E1 with its '
      'text, not in a busy screen', () async {
    await startWindows();
    final old = await signIn();
    await expireSession();
    f.server.world.revokeDevice(old);
    await control().loginAgain();
    f.secure.refusedDeletes.add(secretKey(RegisteredDeviceKeys.keyName));
    await logIn();
    expect(state().busy, isFalse);
    expect(state().step, OnboardingStep.server);
    expect(state().serverStatus, ServerStatus.keychainUnavailable);

    f.secure.refusedDeletes.clear();
    await control().connect(f.server.baseUri.toString());
    await logIn();
    await logIn();
    expect(state().step, OnboardingStep.signedIn);
  });

  group('Windows: a key that cannot be used right now', () {
    late String device;
    late FakeHostKey key;

    /// The boot of a TPM that answers with another identity: the marker is there, the key is
    /// not found ([other] false), or an older key lies under the same name.
    Future<void> bootWithout({required bool other}) async {
      await startWindows();
      device = await signIn();
      await quit();
      key = plugin.host.take(scope(), dk.KeyPurpose.dpop)!;
      if (other) {
        plugin.host.replace(scope(), dk.KeyPurpose.dpop);
      } else {
        plugin.host.loseKeepingMarker(scope(), dk.KeyPurpose.dpop);
      }
      await startAgain();
    }

    void expectWaiting() {
      expect(state().step, OnboardingStep.server);
      expect(state().serverStatus, ServerStatus.deviceKeyUnusable);
      expect(sessionStored(), isTrue);
      expect(f.instanceFolder.existsSync(), isTrue);
    }

    for (final other in [false, true]) {
      test('${other ? 'another key' : 'no key'} after the boot ends nothing, '
          'and the app goes on by itself once the key is back', () async {
        await bootWithout(other: other);
        expectWaiting();
        // Several looks that fail change nothing.
        await Future<void>.delayed(const Duration(milliseconds: 200));
        expectWaiting();
        expect(plugin.host.calls, isNot(contains('deleteKeys')));

        plugin.host.put(scope(), dk.KeyPurpose.dpop, key);

        await eventually(
          'the main view',
          () => state().step == OnboardingStep.signedIn,
        );
        expect(state().services!.auth.session!.deviceId.value, device);
      });
    }

    test('a provider that does not open ends nothing either', () async {
      await startWindows();
      await signIn();
      await quit();
      plugin.host.failWith(
        scope(),
        dk.KeyPurpose.dpop,
        dk.DeviceKeyError.notAvailable,
      );
      await startAgain();
      expectWaiting();
      plugin.host.failWith(scope(), dk.KeyPurpose.dpop, null);
      await eventually(
        'the main view',
        () => state().step == OnboardingStep.signedIn,
      );
    });

    test(
      'the person can log in again instead of waiting, as a new device',
      () async {
        await bootWithout(other: false);
        await control().giveUpDeviceKeys();
        expect(state().step, OnboardingStep.signedOut);
        expect(state().cause, SignOutCause.deviceKeyLost);
        expect(sessionStored(), isFalse);
        await expectNewDevice(device);
        // The old key comes back with the old TPM identity: nothing uses it.
        expect(f.server.violations, isEmpty);
      },
    );

    // A TPM that was cleared never brings its keys back.
    for (final (name, lose, deletable) in [
      (
        'whose key is gone',
        (String s) => plugin.host.loseKeepingMarker(s, dk.KeyPurpose.dpop),
        true,
      ),
      (
        'with an older key under the name',
        (String s) => plugin.host.replace(s, dk.KeyPurpose.dpop),
        true,
      ),
      (
        'whose key the store neither opens nor deletes',
        (String s) {
          plugin.host.failWith(
            s,
            dk.KeyPurpose.dpop,
            dk.DeviceKeyError.internal,
          );
          plugin.host.deleteError = dk.DeviceKeyError.internal;
        },
        false,
      ),
    ]) {
      test('a cleared TPM $name: after any number of starts "Log in again" '
          'wipes everything and registers a fresh key', () async {
        await startWindows();
        device = await signIn();
        final old = scope();
        await quit();
        lose(old);
        for (var start = 0; start < 3; start++) {
          await startAgain();
          expectWaiting();
          if (start < 2) await quit();
        }

        await control().giveUpDeviceKeys();

        expect(state().step, OnboardingStep.signedOut);
        expect(state().cause, SignOutCause.deviceKeyLost);
        expect(state().wipeIncomplete, !deletable);
        expect(f.instanceFolder.existsSync(), isFalse);
        expect(
          f.secure.values.keys.where((k) => k.startsWith('instance/')),
          isEmpty,
        );
        if (deletable) {
          expect(plugin.host.has(old, dk.KeyPurpose.dpop), isFalse);
          expect(f.secure.values['app/unfinished_wipe'], isNull);
        }
        await expectNewDevice(device);
        final fresh = state().services!.auth.session!.deviceId.value;
        expect(scope(), isNot(old));

        // The new session survives the later starts, and the wipe comes to its end.
        for (var start = 0; start < UnfinishedWipe.maxKeyTries; start++) {
          await quit();
          await startAgain();
          await eventually(
            'the session',
            () => state().services?.auth.session != null,
          );
        }
        expect(state().step, OnboardingStep.signedIn);
        expect(state().services!.auth.session!.deviceId.value, fresh);
        expect(f.secure.values['app/unfinished_wipe'], isNull);
      });
    }

    test('a TPM that is cleared again and again needs only a new login each '
        'time', () async {
      await startWindows();
      device = await signIn();
      final scopes = {scope()};
      for (var clear = 0; clear < 3; clear++) {
        await quit();
        plugin.host.loseKeepingMarker(scope(), dk.KeyPurpose.dpop);
        await startAgain();
        expectWaiting();
        await control().giveUpDeviceKeys();
        expect(state().wipeIncomplete, isFalse);
        await expectNewDevice(device);
        device = state().services!.auth.session!.deviceId.value;
        expect(scopes.add(scope()), isTrue);
      }
    });

    test(
      'a lost key while the app runs closes the session without deleting it',
      () async {
        await startWindows();
        device = await signIn();
        key = plugin.host.take(scope(), dk.KeyPurpose.dpop)!;
        plugin.host.loseKeepingMarker(scope(), dk.KeyPurpose.dpop);
        try {
          await state().services!.auth.api.getMeApi().getMe();
        } on Object {
          // The proof could not be signed.
        }
        await eventually(
          'E1',
          () => state().serverStatus == ServerStatus.deviceKeyUnusable,
        );
        expectWaiting();
        plugin.host.put(scope(), dk.KeyPurpose.dpop, key);
        await eventually(
          'the main view',
          () => state().step == OnboardingStep.signedIn,
        );
        expect(state().services!.auth.session!.deviceId.value, device);
      },
    );
  });
}
