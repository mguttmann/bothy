// SPDX-License-Identifier: Apache-2.0

// A refresh runs inside one background task of the platform, from before its request until its
// new refresh token is stored or the refresh failed (docs/decisions.d/FIX-ios-refresh-suspend.md):
// iOS must not suspend the app between the server's rotation and the write, or the next refresh
// presents the rotated token after `auth.refresh_reuse_grace` and the server revokes the session
// (08 7.4, RK-40).

import 'dart:async';

import 'package:auth/auth.dart';
import 'package:test/test.dart';

import 'support/fakes.dart';

void main() {
  late Harness h;

  setUp(() async {
    h = Harness(withBackgroundTasks: true);
    await h.signIn(access: 'A1', refresh: 'R1');
  });

  void refreshRoute() {
    h.server.routes['POST /auth/token/refresh'] = (_) => FakeReply(
      200,
      tokenBody(
        access: accessToken(
          'A2',
          h.clock.now().add(const Duration(minutes: 5)),
        ),
        refresh: 'R2',
        deviceId: h.deviceId,
      ),
    );
  }

  test('the request and the write of the new refresh token lie inside one '
      'background task', () async {
    refreshRoute();
    h.store.writeDelay = const Duration(milliseconds: 10);
    await h.session.refresh.refreshNow();
    expect(h.log, [
      'begin token refresh',
      'send /auth/token/refresh',
      'write refresh_token',
      'end token refresh',
    ]);
    expect(h.store.values.values, contains('R2'));
    expect(h.background!.running, 0);
  });

  test('callers that join a running refresh share its one task', () async {
    refreshRoute();
    await Future.wait([
      for (var i = 0; i < 3; i++) h.session.refresh.refreshNow(),
    ]);
    expect(h.log.where((l) => l.startsWith('begin')), hasLength(1));
    expect(h.server.to('/auth/token/refresh'), hasLength(1));
  });

  test(
    'a lost answer ends the task and keeps the stored refresh token',
    () async {
      h.server.routes['POST /auth/token/refresh'] = (_) => throw NetworkDown();
      await expectLater(
        h.session.refresh.refreshNow(),
        throwsA(isA<RefreshUnavailable>()),
      );
      expect(h.log.first, 'begin token refresh');
      expect(h.log.last, 'end token refresh');
      expect(h.background!.running, 0);
      expect(h.store.values.values, contains('R1'));
    },
  );

  test('a revoked session is cleared inside the task', () async {
    h.server.routes['POST /auth/token/refresh'] = (_) =>
        FakeReply.problem(401, 'session_revoked');
    await expectLater(
      h.session.refresh.refreshNow(),
      throwsA(isA<SessionEnded>()),
    );
    expect(h.log, [
      'begin token refresh',
      'send /auth/token/refresh',
      'delete refresh_token',
      'delete device_id',
      'end token refresh',
    ]);
    expect(h.background!.running, 0);
  });

  test('a session that ends while the task begins is not refreshed for its '
      'successor', () async {
    refreshRoute();
    final gate = h.background!.gate = Completer<void>();
    final refresh = h.session.refresh.refreshNow();
    await h.settle();
    await h.session.sessionRevoked();
    h.background!.gate = null;
    await h.signIn(access: 'A5', refresh: 'R5');
    gate.complete();
    await expectLater(refresh, throwsA(isA<SessionEnded>()));
    expect(h.server.to('/auth/token/refresh'), isEmpty);
    expect(h.store.values.values, contains('R5'));
  });
}
