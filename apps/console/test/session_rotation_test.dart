// SPDX-License-Identifier: Apache-2.0

// Issue 1545: every step-up of the console gives the session a new cookie value, and a request
// that was under way with the old value gets `401 unauthenticated` (the server sends no clearing
// cookie for an unknown value). The console reads its session once before it shows E7, so such
// requests do not log the person out.

import 'package:api_client/api_client.dart';
import 'package:console/console.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fakes.dart';

const _sessionPath = '/api/v1/console/session';

/// A signed-in console whose session ends counts in [ends].
Future<(ConsoleController, TestBrowser)> _signedIn(List<int> ends) async {
  final b = TestBrowser();
  b.server.routes['GET $_sessionPath'] = (_) =>
      Answer(200, consoleSession(stepUp: true));
  final c = ConsoleController(
    b.environment,
    onSessionEnd: () async => ends.add(1),
  );
  await c.start(Uri.parse('/live'));
  expect(c.state, isA<ConsoleSignedIn>());
  return (c, b);
}

/// Two requests at once with the cookie value before the step-up: both answer `401
/// unauthenticated` and fail for their callers.
Future<void> _twoStaleRequests(TestBrowser b, ApiClient api) async {
  for (final path in ['/api/v1/me', '/api/v1/users']) {
    b.server.routes['GET $path'] = (_) =>
        const Answer(401, {'code': 'unauthenticated', 'status': 401});
  }
  final results = await Future.wait([
    api.getMeApi().getMe().then<Object?>((r) => r, onError: (Object e) => e),
    api.getUsersApi().listUsers().then<Object?>(
      (r) => r,
      onError: (Object e) => e,
    ),
  ]);
  expect(results, everyElement(isA<DioException>()));
  await pumpEventQueue();
}

void main() {
  test('two requests with the value before a step-up keep the session when the '
      'session read holds', () async {
    final ends = <int>[];
    final (c, b) = await _signedIn(ends);
    final readsBefore = b.server.to('GET', _sessionPath).length;

    await _twoStaleRequests(b, c.api);

    expect(c.state, isA<ConsoleSignedIn>());
    expect(ends, isEmpty);
    // One read for both answers.
    expect(b.server.to('GET', _sessionPath), hasLength(readsBefore + 1));
  });

  test('the session read answers 401 as well: E7 with its code', () async {
    final ends = <int>[];
    final (c, b) = await _signedIn(ends);
    b.server.routes['GET $_sessionPath'] = (_) =>
        const Answer(401, {'code': 'unauthenticated', 'status': 401});

    await _twoStaleRequests(b, c.api);

    final state = c.state;
    expect(state, isA<ConsoleLoggedOut>());
    expect((state as ConsoleLoggedOut).reasonCode, 'unauthenticated');
    expect(ends, [1]);
  });

  test('a session read without an answer shows E7 as before', () async {
    final ends = <int>[];
    final (c, b) = await _signedIn(ends);
    b.server.routes['GET $_sessionPath'] = (_) =>
        const Answer(503, {'code': 'unavailable', 'status': 503});

    await _twoStaleRequests(b, c.api);

    final state = c.state;
    expect(state, isA<ConsoleLoggedOut>());
    expect((state as ConsoleLoggedOut).reasonCode, 'unauthenticated');
    expect(ends, [1]);
  });

  test('session_revoked still ends the session without a read', () async {
    final ends = <int>[];
    final (c, b) = await _signedIn(ends);
    final readsBefore = b.server.to('GET', _sessionPath).length;
    b.server.routes['GET /api/v1/me'] = (_) =>
        const Answer(401, {'code': 'session_revoked', 'status': 401});

    await expectLater(c.api.getMeApi().getMe(), throwsA(isA<DioException>()));
    await pumpEventQueue();

    final state = c.state;
    expect(state, isA<ConsoleLoggedOut>());
    expect((state as ConsoleLoggedOut).reasonCode, 'session_revoked');
    expect(b.server.to('GET', _sessionPath), hasLength(readsBefore));
  });
}
