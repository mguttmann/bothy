// SPDX-License-Identifier: Apache-2.0

import 'dart:async';
import 'dart:io' show Directory, Platform;

import 'package:flutter/scheduler.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';
import 'package:path_provider/path_provider.dart';

import 'app/app.dart';
import 'app/bootstrap.dart';
import 'app/providers/ports.dart';
import 'app/providers/retry.dart';
import 'cloud/cloud_bar_panel.dart';
import 'desktop/tray_panel.dart';
import 'platform/android_platform.dart';
import 'platform/ios_platform.dart' show IosPlatformApi;
import 'platform/notification_channels.dart';
import 'platform/windows_passkeys.dart' show WindowsPasskeys;
import 'telemetry/diagnostic_log.dart';
import 'telemetry/global_errors.dart';
import 'telemetry/measurements.dart';

/// Starts the app on macOS, Windows, iOS and Android with the ports of the platform
/// ([productionPorts]); the integration tests start it from
/// `integration_test/support/test_app.dart` instead.
///
/// The first line starts the cold start of `client.cold_start.duration` (brief M4-31); the
/// frame timings of the engine count `client.frames` from the first frame on. On Android the
/// app first reads the device's name and passkey support from the runner and registers the
/// notification channels in the device language, so they are in the system settings before
/// the first push (brief M5-03 Design note 4). On iOS it reads the device's name from the runner
/// as well, because the host name there is `localhost`.
///
/// Before anything else it opens the local diagnostic log in the app support folder and sets
/// the global error handlers, so every later failure leaves a content-free entry (15 16.1).
Future<void> main() async {
  appStartWatch.elapsed;
  WidgetsFlutterBinding.ensureInitialized();
  final diagnostics = await _openDiagnostics();
  installGlobalErrorHandlers(diagnostics);
  AndroidRunnerInfo? android;
  if (Platform.isAndroid) {
    final api = AndroidPlatformApi();
    android = await AndroidRunnerInfo.load(api);
    // A failed registration is retried at the next start; it never stops the app.
    unawaited(
      registerNotificationChannels(
        api,
        lookupAppLocalizations(
          resolveAppLocale(
            systemLocales: WidgetsBinding.instance.platformDispatcher.locales,
          ),
        ),
      ).then<void>(
        (_) {},
        onError: (Object e, StackTrace s) =>
            diagnostics.error('notifications', e, s, 'channel registration'),
      ),
    );
  }
  String? iosDeviceName;
  if (Platform.isIOS) {
    // The model of the device (08 5.1); without an answer the registration names the platform.
    try {
      iosDeviceName = await IosPlatformApi().deviceName();
    } on Object catch (e, s) {
      diagnostics.error('app', e, s, 'device name');
      iosDeviceName = null;
    }
  }
  // Windows Hello as the passkey port of the Windows app (V1-14); no answer means none.
  final windowsHello = Platform.isWindows && await WindowsPasskeys.available();
  final ports = productionPorts(
    android: android,
    iosDeviceName: iosDeviceName,
    windowsHello: windowsHello,
    diagnostics: diagnostics,
  );
  ports.measurements.attachFrameTimings(SchedulerBinding.instance);
  runApp(
    ProviderScope(
      retry: appProviderRetry,
      overrides: [appPortsProvider.overrideWithValue(ports)],
      child: const ClientApp(),
    ),
  );
}

/// Starts the panel with the accounts under the tray icon, in the second engine that the runners
/// of macOS and Windows open for it (28 21.9, D-CA-25-3). It has no ports, no session and no
/// plugins: everything it shows comes from the main app.
@pragma('vm:entry-point')
void trayPanelMain() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(CloudBarPanelApp(host: TrayPanelHost()));
}

/// The diagnostic log in `<app support>/diagnostics`; in memory when the folder is not known.
Future<DiagnosticLog> _openDiagnostics() async {
  try {
    final root = await getApplicationSupportDirectory();
    return FileDiagnosticLog(
      Directory('${root.path}${Platform.pathSeparator}diagnostics'),
    );
  } on Object {
    return MemoryDiagnosticLog();
  }
}
