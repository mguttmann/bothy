// SPDX-License-Identifier: Apache-2.0

/// The idle bound of an upload part's body (`client.http_send_idle_timeout`,
/// docs/spec/15-client-architecture.md 22; AUD-PKG-R2-01/A3).
library;

import 'dart:async';
import 'dart:math';

import 'package:dio/dio.dart';

/// Sends the bytes of one upload part as a stream of chunks and ends the request when the
/// body did not move for [idle].
///
/// A send timeout of Dio bounds the whole body, which cuts a long upload on a slow line
/// (FIX-DPL/2); this bound counts only the time since the socket last took a chunk, so a part
/// that keeps moving, however slowly, is never cut, and a dead connection (the socket takes
/// nothing more) ends after [idle] with a `DioException` of type `sendTimeout`, which the
/// outbox retries like a lost connection and resumes from the confirmed parts. The wait for
/// the answer after the last byte is the client's receive timeout.
///
/// Example:
/// ```dart
/// final send = IdleBoundedSend(bytes, idle: config.httpSendIdleTimeout);
/// await send.run((body, cancel) => store.putUri<void>(url, data: body, cancelToken: cancel,
///     options: Options(headers: {Headers.contentLengthHeader: bytes.length})));
/// ```
final class IdleBoundedSend {
  /// Creates the send of [bytes] with the bound [idle].
  IdleBoundedSend(this._bytes, {required this.idle});

  final List<int> _bytes;

  /// The longest time the body may stand still.
  final Duration idle;

  /// The size of one chunk of the body: small enough that a slow line moves one within
  /// [idle], large enough to cost nothing on a fast one.
  static const int chunkBytes = 64 * 1024;

  final CancelToken _cancel = CancelToken();
  Timer? _timer;
  bool _stalled = false;

  /// Runs [send] with the chunked body and the cancel token of the bound; the request must
  /// set the content length to the length of the bytes.
  Future<T> run<T>(
    Future<T> Function(Stream<List<int>> body, CancelToken cancel) send,
  ) async {
    try {
      return await send(_body(), _cancel);
    } on DioException catch (e) {
      if (!_stalled || e.type != DioExceptionType.cancel) rethrow;
      throw DioException(
        requestOptions: e.requestOptions,
        type: DioExceptionType.sendTimeout,
        message: 'the body did not move for $idle',
      );
    } finally {
      _timer?.cancel();
    }
  }

  // The socket pauses the stream while it writes, so the generator waits at its `yield` until
  // the chunk before is on its way; each chunk taken restarts the bound.
  Stream<List<int>> _body() async* {
    _arm();
    for (var at = 0; at < _bytes.length; at += chunkBytes) {
      yield _bytes.sublist(at, min(at + chunkBytes, _bytes.length));
      _arm();
    }
    _timer?.cancel();
  }

  void _arm() {
    _timer?.cancel();
    _timer = Timer(idle, () {
      _stalled = true;
      _cancel.cancel('upload part did not move');
    });
  }
}
