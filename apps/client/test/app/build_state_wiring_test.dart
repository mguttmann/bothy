// SPDX-License-Identifier: Apache-2.0

// The build state on the wire (V3-88, #1685): every API request of the app carries the
// `User-Agent` of 06 section 2 with the version and commit of the build, and the device entry the
// app registers names the same version (`app_version`).

import 'dart:io';

import 'package:client/app/branding.dart';
import 'package:client/onboarding/onboarding_controller.dart';
import 'package:fake_server/testing.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sync_engine/sync_engine.dart';

import '../support/fake_instance.dart';
import '../support/fakes.dart';

void main() {
  // flutter_test answers every HttpClient request with 400; this test talks to the fake.
  HttpOverrides? saved;
  late FakeInstance f;
  late ProviderContainer c;

  setUp(() {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
  });

  tearDown(() async {
    c.dispose();
    await f.stop();
    HttpOverrides.global = saved;
  });

  test('the requests and the device entry carry the build state', () async {
    final branding = BuildBranding(
      appName: 'Team Chat',
      urlScheme: testBranding.urlScheme,
      bundleId: testBranding.bundleId,
      defaultServer: testBranding.defaultServer,
      appVersion: '1.4.0',
      buildCommit: '0123456789abcdef0123456789abcdef01234567',
    );
    f = await FakeInstance.start(branding: branding);
    c = appContainer(f);
    final control = await connected(c, f);
    await control.loginWithPassword(
      WorldSeed.alexLogin,
      WorldSeed.password,
      WorldSeed.totp,
    );
    await eventually(
      'live',
      () =>
          c.read(onboardingControllerProvider).services?.engine.state.phase ==
          ConnectionPhase.live,
    );

    final api = [
      for (final r in f.server.requests)
        if (r.path.startsWith('/api/v1/')) r,
    ];
    expect(api.map((r) => r.operationId), contains('getDiscovery'));
    expect(api.length, greaterThan(2));
    for (final r in api) {
      expect(
        r.headers['user-agent'],
        'Team-Chat/1.4.0+0123456789ab (macos)',
        reason: r.operationId,
      );
    }
    expect(
      f.server.world.devices.values.map((d) => d.appVersion),
      contains('1.4.0+0123456789ab'),
    );
  });
}
