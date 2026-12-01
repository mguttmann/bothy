// SPDX-License-Identifier: Apache-2.0

import 'dart:async';
import 'dart:typed_data';

import 'package:api_client/api_client.dart';
import 'package:console/console.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart' show AppConfig;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fakes.dart';

void main() {
  late FakeServer server;
  late List<ApiProblem> unauthorized;
  late ApiClient client;

  setUp(() {
    server = FakeServer();
    server.routes['POST /api/v1/auth/logout'] = (_) => const Answer(204);
    server.routes['DELETE /api/v1/console/session/view-as'] = (_) =>
        const Answer(204);
    unauthorized = [];
    client = createConsoleApiClient(
      origin: Uri.parse('https://chat.example.com'),
      adapter: server,
      onUnauthorized: unauthorized.add,
    );
  });

  test(
    'state-changing requests carry X-Console-Request: 1, reads do not',
    () async {
      await client.getDiscoveryApi().getDiscovery();
      await client.getAuthApi().logout();
      await client.getAuthApi().endViewAs();
      expect(
        server.seen.first.headers.containsKey('x-console-request'),
        isFalse,
      );
      expect(
        server
            .to('POST', '/api/v1/auth/logout')
            .single
            .headers['x-console-request'],
        '1',
      );
      expect(
        server
            .to('DELETE', '/api/v1/console/session/view-as')
            .single
            .headers['x-console-request'],
        '1',
      );
    },
  );

  test('no request carries Authorization or DPoP, not even when a caller sets them', () async {
    await client.getDiscoveryApi().getDiscovery(
      headers: {'Authorization': 'DPoP abc', 'DPoP': 'proof'},
    );
    await client.getAuthApi().logout(
      headers: {'authorization': 'Bearer x', 'dpop': 'y'},
    );
    for (final r in server.seen) {
      expect(r.headers.containsKey('authorization'), isFalse, reason: r.path);
      expect(r.headers.containsKey('dpop'), isFalse, reason: r.path);
    }
  });

  test('the client talks to the origin it is served from', () async {
    await client.getDiscoveryApi().getDiscovery();
    expect(server.seen.single.path, '/api/v1/instance/discovery');
  });

  test('a 401 reports its problem', () async {
    server.routes['GET /api/v1/console/session'] = (_) =>
        const Answer(401, {'code': 'session_revoked', 'status': 401});
    await expectLater(
      client.getAuthApi().getConsoleSession(),
      throwsA(isA<DioException>()),
    );
    expect(unauthorized.single.code, 'session_revoked');
  });

  testWidgets('a 401 during a session leads to E7', (tester) async {
    final b = TestBrowser();
    var revoked = false;
    b.server.routes['GET /api/v1/console/session'] = (_) => revoked
        ? const Answer(401, {'code': 'unauthenticated', 'status': 401})
        : Answer(200, consoleSession(stepUp: true));
    await tester.pumpWidget(
      ConsoleApp(
        environment: b.environment,
        initialLocation: Uri.parse('/live'),
        locale: const Locale('en'),
      ),
    );
    await tester.pumpAndSettle();
    revoked = true;
    unawaited(
      ConsoleApp.controllerOf(tester.element(find.byType(Navigator).first))
          .refreshSession(),
    );
    await tester.pumpAndSettle();
    expect(find.text('You are logged out.'), findsOneWidget);
    expect(find.text('Reason: Please sign in'), findsOneWidget);
  });

  // Issue 1546: a request whose server never answers ends; the streamed audit export keeps no
  // deadline, because the browser adds both timeouts to one cap on the whole request.
  test('every request carries the timeouts but a streamed answer', () async {
    final seen = <RequestOptions>[];
    final timed = createConsoleApiClient(
      origin: Uri.parse('https://chat.example.com'),
      adapter: _OptionsAdapter(seen, server),
      onUnauthorized: unauthorized.add,
      connectTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(minutes: 2),
    );
    await timed.getDiscoveryApi().getDiscovery();
    await timed.dio.get<ResponseBody>(
      '/instance/discovery',
      options: Options(responseType: ResponseType.stream),
    );
    expect(seen[0].connectTimeout, const Duration(seconds: 30));
    expect(seen[0].receiveTimeout, const Duration(minutes: 2));
    expect(seen[1].connectTimeout, isNull);
    expect(seen[1].receiveTimeout, isNull);
  });

  test('the console passes client.http_connect_timeout and '
      'client.http_receive_timeout', () {
    final c = ConsoleController(
      TestBrowser().environment,
      config: AppConfig.defaults().withOverrides(const {
        'client.http_connect_timeout': '5s',
        'client.http_receive_timeout': '7s',
      }),
    );
    addTearDown(c.dispose);
    expect(c.api.dio.options.connectTimeout, const Duration(seconds: 5));
    expect(c.api.dio.options.receiveTimeout, const Duration(seconds: 7));
  });
}

/// Records the options of every request and answers through [server].
class _OptionsAdapter implements HttpClientAdapter {
  _OptionsAdapter(this.seen, this.server);

  final List<RequestOptions> seen;
  final FakeServer server;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) {
    seen.add(options);
    return server.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}
