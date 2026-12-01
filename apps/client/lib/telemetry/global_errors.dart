// SPDX-License-Identifier: Apache-2.0

/// The global error handlers of the app (docs/spec/15-client-architecture.md 16.1): every error
/// that Flutter reports or that no code awaited leaves one content-free entry in the
/// diagnostic log, whether or not the build has a crash target.
library;

import 'package:flutter/foundation.dart';

import 'diagnostic_log.dart';

/// Sets `FlutterError.onError` and `PlatformDispatcher.onError` so that each records the error
/// in [log] (`flutter` for errors of the framework, `app` for uncaught ones) and then calls the
/// handler that was set before, so the console output stays. Sentry, once started
/// (`privacy.crash_reports`, 15 16), wraps these handlers and calls them after its own, so a
/// report and the entry both happen.
void installGlobalErrorHandlers(
  DiagnosticLog log, {
  PlatformDispatcher? dispatcher,
}) {
  final platform = dispatcher ?? PlatformDispatcher.instance;
  final flutterBefore = FlutterError.onError;
  FlutterError.onError = (details) {
    log.error('flutter', details.exception, details.stack);
    flutterBefore?.call(details);
  };
  final uncaughtBefore = platform.onError;
  platform.onError = (error, stack) {
    log.error('app', error, stack);
    return uncaughtBefore?.call(error, stack) ?? false;
  };
}
