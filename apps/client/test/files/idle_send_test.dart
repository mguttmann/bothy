// SPDX-License-Identifier: Apache-2.0

// The idle bound of an upload part (`client.http_send_idle_timeout`, AUD-PKG-Q15/A3): a dead
// connection ends the part and frees the lane `upload:<channel>`, a slow one that keeps moving
// is never cut, and the object store's client ends a silent answer. Real sockets: the bound
// rests on the socket taking the body chunk by chunk.

import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:client/files/idle_send.dart';
import 'package:client/files/upload_executor.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

/// A server on the loopback interface; [onClient] handles each accepted socket.
Future<ServerSocket> _server(void Function(Socket socket) onClient) async {
  final server = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
  final accepted = <Socket>[];
  server.listen((s) {
    accepted.add(s);
    onClient(s);
  });
  addTearDown(() async {
    for (final s in accepted) {
      s.destroy();
    }
    await server.close();
  });
  return server;
}

Future<void> _put(
  Dio store,
  ServerSocket server,
  List<int> bytes,
  Duration idle,
) => IdleBoundedSend(bytes, idle: idle).run(
  (body, cancel) => store.putUri<void>(
    Uri.parse('http://127.0.0.1:${server.port}/objectstore/f/1'),
    data: body,
    cancelToken: cancel,
    options: Options(headers: {Headers.contentLengthHeader: bytes.length}),
  ),
);

void main() {
  HttpOverrides? saved;
  setUp(() {
    saved = HttpOverrides.current;
    HttpOverrides.global = null;
  });
  tearDown(() => HttpOverrides.global = saved);

  Dio store() {
    final dio = UploadOps.objectStoreClient(
      connectTimeout: const Duration(seconds: 5),
      receiveTimeout: const Duration(seconds: 5),
    );
    addTearDown(() => dio.close(force: true));
    return dio;
  }

  test('a part whose connection takes nothing more ends with a send '
      'timeout', () async {
    // Accepts and never reads: the socket buffers fill and the body stops moving.
    final server = await _server((socket) => socket.listen(null).pause());
    final watch = Stopwatch()..start();
    await expectLater(
      _put(
        store(),
        server,
        Uint8List(64 * 1024 * 1024),
        const Duration(milliseconds: 300),
      ).timeout(const Duration(seconds: 20)),
      throwsA(
        isA<DioException>().having(
          (e) => e.type,
          'type',
          DioExceptionType.sendTimeout,
        ),
      ),
    );
    expect(watch.elapsed, lessThan(const Duration(seconds: 20)));
  });

  test('a slow part that keeps moving is not cut, however long it '
      'takes', () async {
    const size = 32 * 1024 * 1024;
    // Reads in short bursts with pauses below the bound, then answers.
    final server = await _server((socket) {
      var read = 0;
      late StreamSubscription<Uint8List> sub;
      sub = socket.listen((chunk) {
        read += chunk.length;
        sub.pause(Future<void>.delayed(const Duration(milliseconds: 150)));
        if (read >= size) {
          socket.write(
            'HTTP/1.1 200 OK\r\nETag: "e1"\r\nContent-Length: 0\r\n\r\n',
          );
          unawaited(socket.flush());
        }
      });
    });
    const idle = Duration(milliseconds: 400);
    final watch = Stopwatch()..start();
    await _put(
      store(),
      server,
      Uint8List(size),
      idle,
    ).timeout(const Duration(seconds: 60));
    // The part took well over the idle bound in total and was not cut. How far over depends
    // on the chunk size the platform's socket reads (about 1.1 s on Linux, more on macOS), so
    // the check asks for twice the bound, not a fixed time.
    expect(watch.elapsed, greaterThan(idle * 2));
  });

  test('the object store client ends an answer that never comes', () async {
    // Reads the whole body and never answers.
    final server = await _server((socket) => socket.listen((_) {}));
    final dio = UploadOps.objectStoreClient(
      connectTimeout: const Duration(seconds: 5),
      receiveTimeout: const Duration(milliseconds: 300),
    );
    addTearDown(() => dio.close(force: true));
    await expectLater(
      _put(
        dio,
        server,
        Uint8List(1024),
        const Duration(seconds: 5),
      ).timeout(const Duration(seconds: 20)),
      throwsA(
        isA<DioException>().having(
          (e) => e.type,
          'type',
          DioExceptionType.receiveTimeout,
        ),
      ),
    );
  });
}
