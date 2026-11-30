// SPDX-License-Identifier: Apache-2.0

// The global error handlers of main (15 16.1; client-shell-3, client-chat-11): an error of the
// framework and an uncaught error each leave one content-free entry, and the handlers set
// before still run (the console output, and Sentry, which wraps them once started).

import 'package:client/telemetry/diagnostic_log.dart';
import 'package:client/telemetry/global_errors.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('framework and uncaught errors are recorded and passed on', () async {
    final flutterBefore = FlutterError.onError;
    final dispatcher = PlatformDispatcher.instance;
    final uncaughtBefore = dispatcher.onError;
    final passedOn = <Object>[];
    try {
      FlutterError.onError = (d) => passedOn.add(d.exception);
      dispatcher.onError = (e, s) {
        passedOn.add(e);
        return true;
      };
      final log = MemoryDiagnosticLog();
      installGlobalErrorHandlers(log, dispatcher: dispatcher);

      final layout = StateError('overflow for Alex');
      FlutterError.onError!(
        FlutterErrorDetails(
          exception: layout,
          stack: StackTrace.fromString(
            '#0 build (package:client/thread/view.dart:42:7)',
          ),
        ),
      );
      final uncaught = ArgumentError('https://chat.example.com/x');
      final handled = dispatcher.onError!(
        uncaught,
        StackTrace.fromString('#0 send (package:client/sync/x.dart:7:1)'),
      );

      expect(handled, isTrue, reason: 'the earlier handler decides');
      expect(passedOn, [layout, uncaught]);
      final list = await log.entries();
      expect([for (final e in list) e.category], ['flutter', 'app']);
      expect(list[0].code, 'StateError');
      expect(list[0].location, 'package:client/thread/view.dart:42');
      expect(list[1].code, 'ArgumentError');
      expect(list[1].location, 'package:client/sync/x.dart:7');
      final text = list.join('\n');
      expect(text, isNot(contains('Alex')));
      expect(text, isNot(contains('example.com')));
    } finally {
      FlutterError.onError = flutterBefore;
      dispatcher.onError = uncaughtBefore;
    }
  });
}
