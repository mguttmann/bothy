// SPDX-License-Identifier: Apache-2.0

/// The composition root of the desktop app (brief M4-18 Design note 1; docs/spec/
/// 15-client-architecture.md 4; docs/DECISIONS.md D-M4-18-1).
///
/// [AppPorts] is everything the app takes from the outside world; [productionPorts] builds the
/// ports of a real desktop build and the integration test entry builds its own. Per server
/// address [InstanceServices.open] builds the device keys, the secret store, the encrypted
/// local database, the auth session and the sync engine, and [AccountWiper] removes them again.
library;

import 'dart:async';
import 'dart:developer' as developer;
import 'dart:io' as io;
import 'dart:io' show Directory, Platform;
import 'dart:math';

import 'package:admin_ui/admin_ui.dart';
import 'package:api_client/api_client.dart' hide File, InstanceInfo;
import 'package:auth/auth.dart';
import 'package:device_key/device_key.dart' as dk;
import 'package:dio/dio.dart' show Interceptor;
import 'package:domain/domain.dart' hide InstanceInfo;
import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';
import 'package:local_store/local_store.dart';
import 'package:path_provider/path_provider.dart';
import 'package:sync_engine/sync_engine.dart';

import '../composer/draft_sync.dart';
import '../desktop/start_at_login.dart';
import '../desktop/tray.dart';
import '../desktop/tray_panel.dart';
import '../desktop/window_behavior.dart';
import '../files/file_cache.dart';
import '../files/file_ports.dart';
import '../files/phone_files.dart';
import '../files/upload_executor.dart';
import '../lock/app_lock_controller.dart' show SinceBoot;
import '../lock/app_lock_port.dart';
import '../notifications/notification_presenter.dart';
import '../platform/android_platform.dart';
import '../platform/app_lifecycle.dart';
import '../platform/browser_launcher.dart';
import '../platform/browser_session.dart';
import '../platform/device_key_signer.dart';
import '../platform/frame_ticker.dart';
import '../platform/ios_platform.dart';
import '../platform/loopback_redirect.dart';
import '../platform/network_status.dart';
import '../platform/push_android.dart';
import '../platform/push_apple.dart';
import '../platform/secure_store.dart';
import '../platform/terminal_guard.dart';
import '../platform/windows_passkeys.dart';
import '../share/share_android.dart';
import '../share/share_apple.dart';
import '../sync/agent_ops.dart';
import '../sync/message_ops_app.dart';
import '../sync/notify_ops.dart';
import '../sync/search_index_feed.dart';
import '../sync/sidebar_ops.dart';
import '../sync/thread_ops.dart';
import '../sync/wake_ops.dart';
import '../telemetry/client_metrics.dart';
import '../telemetry/crash_reports.dart';
import '../telemetry/diagnostic_log.dart';
import '../telemetry/measurements.dart';
import '../voice/transcript_view.dart';
import 'account_wiper.dart';
import 'app_platform.dart';
import 'branding.dart';
import 'deep_links.dart';
import 'discovery.dart';
import 'form_factor.dart';
import 'update/update_path.dart';
import 'update/version_watch.dart';

export 'app_platform.dart';

/// Opens the local database of an instance; the production value is `openLocalStore`.
typedef DatabaseOpener = Future<LocalDatabase> Function(
  io.File file,
  DatabaseKeySource keys,
);

/// Gives files and folders the strongest protection class of the platform: on iOS
/// `NSFileProtectionComplete` (15 6.3); a no-op elsewhere.
typedef FileProtector = Future<void> Function(List<String> paths);

/// The outside world of the app. Riverpod hands it out through `appPortsProvider`, and tests
/// override it (15 4: "Tests replace providers").
final class AppPorts {
  /// Creates the ports.
  AppPorts({
    required this.branding,
    required this.platform,
    required this.deviceName,
    required this.secureBackend,
    required this.deviceKeys,
    this.deviceKeyScopes = const DeviceKeyScopes(),
    required this.discovery,
    required this.dataRoot,
    required this.browser,
    required this.redirects,
    required this.transport,
    required this.lifecycle,
    required this.network,
    required this.ticker,
    required this.deepLinks,
    AppConfig? config,
    this.passkeys,
    this.passkeyDomain,
    this.passkeysOfOrigin,
    this.protectFiles = _noProtection,
    this.backgroundTasks = const NoBackgroundTasks(),
    this.clock = const SystemClock(),
    this.openDatabase = _openEncrypted,
    this.serverLogoutLimit = defaultServerLogoutLimit,
    this.deviceKeyRetry = defaultDeviceKeyRetry,
    this.allowPlainHttpForTests = false,
    GlobalKey<NavigatorState>? navigatorKey,
    this._stepUpPrompt,
    AppMeasurements? measurements,
    CrashReports? crashReports,
    FilePorts? files,
    this.notifications = const NoNotificationPresenter(),
    this.window = const NoDesktopWindow(),
    this.tray = const NoTray(),
    this.trayPanel = const NoTrayPanel(),
    this.startAtLogin = _noStartAtLogin,
    this.push,
    this.appLock = const NoAppLockPort(),
    this.sinceBoot = _noSinceBoot,
    TerminalPlatformGuard? terminalGuard,
    this.appleShare,
    this.androidShare,
    this.updateLauncher = const NoUpdateLauncher(),
    DiagnosticLog? diagnostics,
  }) : diagnostics = diagnostics ?? MemoryDiagnosticLog(),
       terminalGuard = terminalGuard ?? NoTerminalGuard(),
       config = config ?? AppConfig.defaults(),
       files = files ?? FilePorts(),
       navigatorKey = navigatorKey ?? GlobalKey<NavigatorState>(),
       measurements = measurements ?? AppMeasurements(ClientMetrics()),
       crashReports =
           crashReports ??
           CrashReports(
             dsn: branding.crashDsn,
             release: 'client@${branding.appVersion}',
             environment: branding.crashEnvironment,
           );

  /// The build branding.
  final BuildBranding branding;

  /// The platform of this build; its name is the `DevicePlatform` of the registration.
  final AppPlatform platform;

  /// The layout of this build: the columns of the desktop or the navigation stack of the
  /// phone, decided by [platform] (docs/decisions.d/M5-02.md D-M5-02-3).
  FormFactor get formFactor => FormFactor.ofPlatform(platform);

  /// How this device names itself in the registration (08 5.1).
  final String deviceName;

  /// The secure storage of the platform.
  final SecureBackend secureBackend;

  /// The device keys.
  final DeviceKeyStore deviceKeys;

  /// The scope of an instance's device keys (docs/decisions.d/FIX-app-logout.md FIX-AL/4).
  final DeviceKeyScopes deviceKeyScopes;

  /// `getDiscovery` for E1.
  final DiscoveryClient discovery;

  /// The folder under which every instance gets its own folder.
  final Future<Directory> Function() dataRoot;

  /// The system browser of the OIDC login.
  final BrowserLauncher browser;

  /// A fresh loopback receiver per OIDC attempt.
  final RedirectReceiver Function() redirects;

  /// The WebSocket transport of the gateway.
  final GatewayTransport transport;

  /// Foreground and background.
  final AppLifecycle lifecycle;

  /// The network hint of the engine.
  final NetworkStatus network;

  /// The frame pacing of the run documents.
  final FrameTicker ticker;

  /// Deep links from outside.
  final DeepLinkSource deepLinks;

  /// The client values of D-W-115 (and `auth.device_pending_ttl`, D-W-116).
  final AppConfig config;

  /// WebAuthn of the platform, or null where the build has none (docs/DECISIONS.md
  /// D-M4-18-9); E2 and E3 offer passkeys only with it.
  final PasskeyAuthenticator? passkeys;

  /// The public domain of a phone build, or null where passkeys need none: the system offers
  /// passkeys only for that relying party, on iOS for the associated domain and the hosts
  /// below it (15 8; D-M5-02-5), on Android for the App Links host itself (D-M5-03-3).
  final String? passkeyDomain;

  /// The passkeys of a build that needs no domain but the instance's origin (the Windows app
  /// over Windows Hello, V1-14), or null; when set, [passkeysFor] takes it before [passkeys].
  final PasskeyAuthenticator Function(Uri origin)? passkeysOfOrigin;

  /// Protects the database file and its companions before the first open (15 6.3).
  final FileProtector protectFiles;

  static Future<void> _noProtection(List<String> paths) async {}

  /// Keeps the app running during each refresh of a session: a background task on iOS, which
  /// suspends an app in the background, the no-op elsewhere
  /// (docs/decisions.d/FIX-ios-refresh-suspend.md).
  final BackgroundTasks backgroundTasks;

  /// The passkeys for [instance]: [passkeys], unless the build names a domain that cannot
  /// serve the instance's host (D-M5-02-5, D-M5-03-3).
  PasskeyAuthenticator? passkeysFor(InstanceInfo instance) {
    final ofOrigin = passkeysOfOrigin;
    if (ofOrigin != null) return ofOrigin(instance.address);
    final domain = passkeyDomain;
    if (domain == null) return passkeys;
    final host = instance.address.host;
    final serves = platform == AppPlatform.android
        ? appLinksHostServes(domain, host)
        : passkeyDomainServes(domain, host);
    return serves ? passkeys : null;
  }

  /// The clock of the auth session, the remaining times and the announcements.
  final Clock clock;

  /// Opens the local database.
  final DatabaseOpener openDatabase;

  /// How long a logout waits for the instance (`unregisterPush` and `logout`) before it cuts
  /// the connection and deletes the local data anyway; [defaultServerLogoutLimit] unless a
  /// test shortens it (docs/decisions.d/AUD-client-onboarding-01.md).
  final Duration serverLogoutLimit;

  /// The [serverLogoutLimit] of a build.
  static const Duration defaultServerLogoutLimit = Duration(seconds: 10);

  /// How long the app waits before it looks again for device keys that cannot be used right now
  /// ([DeviceKeyUnusable]); [defaultDeviceKeyRetry] unless a test shortens it.
  final Duration deviceKeyRetry;

  /// The [deviceKeyRetry] of a build.
  static const Duration defaultDeviceKeyRetry = Duration(seconds: 10);

  /// Whether `http` servers are accepted: only the integration test entry sets it, so no
  /// release build can talk plain HTTP (D-M4-17-6).
  final bool allowPlainHttpForTests;

  /// The navigator of the app's router; dialogs that services open (the step-up) use it.
  final GlobalKey<NavigatorState> navigatorKey;

  final StepUpPrompt? _stepUpPrompt;

  /// The measurement points of the app metrics (brief M4-31); the gateway transport of every
  /// instance runs through [AppMeasurements.wrapTransport].
  final AppMeasurements measurements;

  /// The crash path; starts only when [BuildBranding.crashDsn] names a target (15 16).
  final CrashReports crashReports;

  /// The local, content-free diagnostic log (15 16.1); in memory unless a build gives the file.
  final DiagnosticLog diagnostics;

  /// The file picker, clipboard, opener, microphone and media players (brief M4-22).
  final FilePorts files;

  /// The local notifications of `notification.created` on the desktop (brief M4-30). A phone
  /// build does not use it: it shows the hints as a banner inside the app
  /// (`inAppBannersProvider`, docs/decisions.d/AUD-client-app-01.md).
  final NotificationPresenter notifications;

  /// The app window: hidden to the notification area on Windows, its state decides `idle`
  /// (brief M4-30).
  final DesktopWindow window;

  /// The icon in the Windows notification area (brief M4-30).
  final TrayPort tray;

  /// The panel with the accounts under the tray icon (28 21.9); none on the phones.
  final TrayPanelPort trayPanel;

  /// "Start at login" of the platform, a device setting (brief M4-30 Design note 4).
  final Future<StartAtLogin> Function() startAtLogin;

  static Future<StartAtLogin> _noStartAtLogin() async => const NoStartAtLogin();

  /// Push of the platform: iOS and macOS through APNs and the Notification Service Extension
  /// (brief M5-04), Android through FCM and the Kotlin push service (brief M5-05); null on
  /// Windows and in tests.
  final PushPlatform? push;

  /// The system authentication of the app lock: `local_auth` on the phones, none on the
  /// desktop, which gets the lock with a later ticket (brief M5-08).
  final AppLockPort appLock;

  /// The platform's time since boot that counts sleep and cannot be set (Android
  /// `elapsedRealtime`, iOS `CLOCK_MONOTONIC`), for the app lock's clock; none on the desktop
  /// and in tests (D-M5-08-8).
  final SinceBoot sinceBoot;

  /// The platform side of the phone terminal: the secure window, the screen capture and the
  /// hardware keyboard (brief M5-12); [NoTerminalGuard] on the desktop and in tests.
  final TerminalPlatformGuard terminalGuard;

  static Future<Duration?> _noSinceBoot() async => null;

  /// Sharing of iOS and macOS: the child session of the Share Extension, the settings and
  /// recent targets of the App Group and the takeover of its share inbox (brief M5-06), or
  /// null on Windows, Android and in tests.
  final AppleShare? appleShare;

  /// Sharing of Android: the shares the runner received through `ACTION_SEND` and
  /// `ACTION_SEND_MULTIPLE` (brief M5-06 Design note 6), or null elsewhere and in tests.
  final AndroidShare? androidShare;

  /// Opens the update path of the build (brief M7-13): Sparkle on macOS, the store, TestFlight
  /// or the `.appinstaller` file elsewhere.
  final UpdateLauncher updateLauncher;

  /// The update path of this build, from [BuildBranding.updateUrl] and [platform] (18 8 and 9;
  /// brief M7-13 requirement 16).
  UpdatePath get updatePath =>
      UpdatePath.of(platform: platform, updateUrl: branding.updateUrl);

  /// Explains a step-up before the system asks for the confirmation: by default the
  /// `StepUpDialog` of `admin_ui` over [navigatorKey] (brief M4-25 Design note 3).
  late final StepUpPrompt stepUpPrompt =
      _stepUpPrompt ?? StepUpDialogPrompt(() => navigatorKey.currentContext);

  static Future<LocalDatabase> _openEncrypted(
    io.File file,
    DatabaseKeySource keys,
  ) => openLocalStore(file: file, keys: keys);
}

/// The ports of a real build on macOS, Windows, iOS or Android.
///
/// The secure storage, the device keys of the platform, the application support folder, the
/// lifecycle of Flutter with the derived network status (D-M4-18-8), the scheduler's frames
/// and the deep link channel of the runner. The desktop logs in through the system browser
/// with a loopback receiver per login; iOS through `ASWebAuthenticationSession`, with passkeys
/// only when the build names an associated domain, and protects its database files (brief
/// M5-02 Design notes 3 and 6); Android through a Custom Tab, with passkeys only when the
/// build names an App Links host and the device's Credential Manager serves them ([android],
/// read from the runner at start; brief M5-03 Design note 2). The window, the notification
/// area and "Start at login" are desktop ports. iOS and macOS receive pushes through APNs and
/// the Notification Service Extension ([ApplePush], brief M5-04), Android through FCM and the
/// Kotlin push service ([AndroidPush], brief M5-05).
/// Sharing from other apps: the Share Extension of iOS and macOS sends by itself, the app
/// keeps its child session, settings and recent targets and takes its inbox over
/// ([AppleShare]); Android hands shares to the app's sheet ([AndroidShare], brief M5-06).
/// A test names the [platform] whose runner it stands in for.
AppPorts productionPorts({
  BuildBranding branding = BuildBranding.fromEnvironment,
  AndroidRunnerInfo? android,
  String? iosDeviceName,
  bool windowsHello = false,
  DiagnosticLog? diagnostics,
  @visibleForTesting AppPlatform? platform,
}) {
  final log = diagnostics ?? MemoryDiagnosticLog();
  final lifecycle = FlutterAppLifecycle();
  AppLocalizations texts() => lookupAppLocalizations(
    resolveAppLocale(
      systemLocales: WidgetsBinding.instance.platformDispatcher.locales,
    ),
  );
  platform ??= Platform.isIOS
      ? AppPlatform.ios
      : Platform.isAndroid
      ? AppPlatform.android
      : Platform.isWindows
      ? AppPlatform.windows
      : AppPlatform.macos;
  final ios = platform == AppPlatform.ios ? IosPlatformApi() : null;
  final androidApi = platform == AppPlatform.android
      ? AndroidPlatformApi()
      : null;
  final phone = ios != null || androidApi != null;
  final phoneFiles = phone
      ? PhoneFiles(
          save: ios?.saveFile ?? androidApi!.saveFile,
          share: ios?.shareFile ?? androidApi!.shareFile,
          temporary: getTemporaryDirectory,
          keepShared: androidApi != null,
          log: log.sink('files'),
        )
      : null;
  if (phoneFiles != null) unawaited(phoneFiles.deleteLeftovers());
  final domain = branding.associatedDomain;
  final BrowserSessionLogin? webAuth = ios != null
      ? AppleWebAuthentication(api: ios, bundleId: branding.bundleId)
      : androidApi != null
      ? AndroidCustomTabsLogin(
          api: androidApi,
          applicationId: branding.applicationId,
        )
      : null;
  final PasskeyAuthenticator? passkeys = ios != null
      ? (domain.isEmpty
            ? null
            : ApplePasskeys(api: ios, associatedDomain: domain))
      : androidApi != null
      ? androidPasskeys(
          androidApi,
          supported: android?.passkeysSupported ?? false,
          appLinksHost: domain,
        )
      : null;
  final measurements = AppMeasurements(ClientMetrics());
  // The secrets belong to this app identity (docs/decisions.d/FIX-app-logout.md): another
  // bundle identifier never picks up its session from a shared keychain or file.
  final secrets = FlutterSecureBackend(
    appId: Platform.isAndroid ? branding.applicationId : branding.bundleId,
    localInstances: () async =>
        InstanceServices.localInstances(await getApplicationSupportDirectory()),
    log: log.sink('secure_store'),
  );
  return AppPorts(
    diagnostics: log,
    files: FilePorts(picker: phoneFiles, opener: phoneFiles),
    measurements: measurements,
    push: _platformPush(measurements.metrics, log.sink('push')),
    appleShare: Platform.isIOS || Platform.isMacOS
        ? AppleShare(host: ShareAppleHostApi(), log: log.sink('share'))
        : null,
    androidShare: androidApi != null
        ? AndroidShare(host: ShareAndroidHostApi())
        : null,
    updateLauncher: PlatformUpdateLauncher(),
    branding: branding,
    platform: platform,
    deviceName: registrationDeviceName(
      runner: android?.deviceName ?? iosDeviceName,
      hostName: Platform.localHostname,
      platform: platform,
    ),
    secureBackend: secrets,
    // The device keys of a shared key store belong to this app identity as well
    // (docs/decisions.d/FIX-app-logout.md FIX-AL/4); the macOS keys go to the login keychain
    // exactly when the secrets do (both lack the keychain entitlements).
    deviceKeyScopes: DeviceKeyScopes(
      appId: Platform.isMacOS || Platform.isWindows ? branding.bundleId : null,
      shared: () => secrets.sharedStore,
    ),
    deviceKeys: PlatformDeviceKeyStore(
      dk.DeviceKeyClient(),
      () => dk.StepUpPromptTexts(
        title: texts().shellStepUpTitle,
        negativeButton: texts().onboardingCancel,
      ),
    ),
    discovery: ApiDiscoveryClient(
      platform: platform.name,
      appVersion: branding.appVersion,
      userAgent: branding.userAgent(platform.name),
      log: log.sink('discovery'),
    ),
    dataRoot: getApplicationSupportDirectory,
    browser: webAuth ?? SystemBrowserLauncher(),
    redirects: webAuth == null
        ? () => LoopbackRedirectReceiver(
            doneText: () => texts().onboardingLoopbackDone,
          )
        : () => webAuth,
    passkeys: passkeys,
    passkeyDomain: phone ? domain : null,
    // Windows Hello serves any relying party of the instance's origin ([windowsHello], read
    // at start; V1-14); the Mac keeps no passkey port (D-M4-18-9).
    passkeysOfOrigin: windowsHello
        ? (origin) => WindowsPasskeys(origin: origin.toString())
        : null,
    protectFiles: ios == null ? AppPorts._noProtection : ios.protectFiles,
    backgroundTasks: ios == null
        ? const NoBackgroundTasks()
        : IosBackgroundTasks(api: ios, log: log.sink('auth')),
    transport: IoGatewayTransport(),
    lifecycle: lifecycle,
    network: LifecycleNetworkStatus(lifecycle),
    ticker: SchedulerFrameTicker(),
    deepLinks: MethodChannelDeepLinks(),
    // A phone shows `notification.created` as a banner inside the app, not through this port
    // (`inAppBannersProvider`): it is connected only while it is in front.
    notifications: phone
        ? const NoNotificationPresenter()
        : LocalNotificationPresenter(
            appName: branding.appName,
            appUserModelId: branding.bundleId,
            guid: LocalNotificationPresenter.guidFor(branding.bundleId),
            log: log.sink('notifications'),
          ),
    window: phone ? const NoDesktopWindow() : ChannelDesktopWindow(),
    // macOS: the menu bar icon only while a computer session is live (D-CU-07-4) or the
    // accounts are in the menu bar (D-CA-25-2).
    tray: Platform.isWindows || Platform.isMacOS
        ? ChannelTray(menuOnClick: Platform.isMacOS)
        : const NoTray(),
    trayPanel: Platform.isWindows || Platform.isMacOS
        ? ChannelTrayPanel()
        : const NoTrayPanel(),
    startAtLogin: phone
        ? AppPorts._noStartAtLogin
        : () => platformStartAtLogin(appName: branding.appName),
    appLock: phone ? LocalAuthAppLockPort() : const NoAppLockPort(),
    sinceBoot: ios != null
        ? () async => Duration(milliseconds: await ios.sinceBootMillis())
        : androidApi != null
        ? () async => Duration(milliseconds: await androidApi.sinceBootMillis())
        : AppPorts._noSinceBoot,
    terminalGuard: ios != null
        ? IosTerminalGuard(ios)
        : androidApi != null
        ? AndroidTerminalGuard(androidApi)
        : NoTerminalGuard(),
  );
}

/// The name this device registers with (08 5.1): what the runner reports ([runner], the model
/// on Android and iOS), else the [hostName] of the system; iOS answers `localhost` there, so a
/// host name that names no device gives the [platform] (`ios` becomes `iPhone or iPad`).
String registrationDeviceName({
  required String? runner,
  required String hostName,
  required AppPlatform platform,
}) {
  final reported = runner?.trim() ?? '';
  if (reported.isNotEmpty) return reported;
  final host = hostName.trim();
  if (host.isNotEmpty && host.toLowerCase() != 'localhost') return host;
  return switch (platform) {
    AppPlatform.ios => 'iPhone or iPad',
    AppPlatform.android => 'Android device',
    AppPlatform.windows => 'Windows PC',
    AppPlatform.macos => 'Mac',
  };
}

/// Everything the app holds for one signed-in or signing-in instance.
final class InstanceServices {
  InstanceServices._({
    required this.instance,
    required this.auth,
    required this.database,
    required this.engine,
    required this.wiper,
    required this.secrets,
    required this.ids,
    required this.draftEditing,
    required this.fileCache,
    required this.uploads,
    required this.createdPosts,
    required this.terminalApi,
    required this.versions,
    required this._stopWatching,
    required this._keyLost,
    required this._ending,
  });

  final Future<void> Function() _stopWatching;
  final StreamController<void> _keyLost;
  final ValueNotifier<bool> _ending;

  /// The instance IDs with a folder under [root] (the `dataRoot`): the instances whose old
  /// secrets in a shared store are this app's own ([FlutterSecureBackend],
  /// docs/decisions.d/FIX-secure-store-migration.md).
  static Future<Set<String>> localInstances(Directory root) async {
    final instances = Directory(
      '${root.path}${Platform.pathSeparator}instances',
    );
    if (!await instances.exists()) return {};
    return {
      await for (final entry in instances.list())
        if (entry is Directory)
          entry.uri.pathSegments.lastWhere((s) => s.isNotEmpty),
    };
  }

  /// The folder of the instance with [instanceId]: the database files and the file cache.
  static Future<Directory> _folderOf(AppPorts ports, String instanceId) async {
    final root = await ports.dataRoot();
    return Directory(
      '${root.path}${Platform.pathSeparator}instances'
      '${Platform.pathSeparator}$instanceId',
    );
  }

  /// Whether a refresh token of [instance] is stored (the key `AuthSession` writes, M4-09).
  static Future<bool> _sessionStored(
    InstanceSecrets secrets,
    InstanceInfo instance,
  ) async =>
      await secrets.read(SessionSecretKeys.refreshToken(instance.address)) !=
      null;

  /// Deletes the folder of [instance], the database files and the file cache, while its
  /// services are closed; the session, the device keys and the secrets stay, so the next
  /// [open] creates an empty database and the engine loads everything again. What only the
  /// deleted database held is lost: the outbox, the drafts, the view states of the device and
  /// the pinned host keys of the terminal.
  static Future<void> discardLocalData(
    AppPorts ports,
    InstanceInfo instance,
  ) async {
    final folder = await _folderOf(ports, instance.instanceId);
    if (await folder.exists()) await folder.delete(recursive: true);
  }

  /// The wiper of what an incomplete wipe left of the instance with [instanceId] (R-SY-14):
  /// its folder, the device keys of [keyScope], the push and share items and every secret.
  /// Nothing of the instance may be open; the engine and the database of the account that
  /// ended are gone with the run that started the wipe.
  static Future<AccountWiper> leftoverWiper(
    AppPorts ports, {
    required String instanceId,
    required String keyScope,
  }) async => AccountWiper(
    instanceId: instanceId,
    folder: await _folderOf(ports, instanceId),
    stop: () async {},
    wipeDatabase: () async {},
    keys: ports.deviceKeys,
    keyScope: keyScope,
    secrets: InstanceSecrets(ports.secureBackend, instanceId),
    forgetPush: ports.push?.forget,
    forgetShare: ports.appleShare?.forget,
  );

  static Future<RegisteredDeviceKeys> _registeredKeys(
    AppPorts ports,
    InstanceSecrets secrets,
  ) async => RegisteredDeviceKeys(
    ports.deviceKeys,
    secrets,
    await ports.deviceKeyScopes.resolve(secrets),
    lossIsDefinite: ports.platform != AppPlatform.windows,
  );

  /// Whether the device keys of the stored session of [instance] can be used now; opens and
  /// changes nothing.
  static Future<bool> sessionKeysUsable(
    AppPorts ports,
    InstanceInfo instance,
  ) async {
    final secrets = InstanceSecrets(ports.secureBackend, instance.instanceId);
    try {
      await (await _registeredKeys(ports, secrets)).ofSession();
      return true;
    } on Object {
      return false;
    }
  }

  /// Forgets the device [instance] was registered as, for a login the server refused because
  /// its ID or key is taken: without the record the next [open] creates new keys
  /// ([RegisteredDeviceKeys.forLogin]). The services must be closed.
  static Future<void> forgetDevice(AppPorts ports, InstanceInfo instance) =>
      InstanceSecrets(
        ports.secureBackend,
        instance.instanceId,
      ).delete(RegisteredDeviceKeys.keyName);

  /// Builds the services of [instance] (Design note 1): the device keys with the scope of
  /// [AppPorts.deviceKeyScopes] ([RegisteredDeviceKeys]: created and recorded while no session
  /// is stored, only read and compared with the record while one is), the secrets prefixed
  /// with the instance ID, the database key
  /// (32 random bytes at the first start, kept in the secret store), the encrypted database in
  /// `<dataRoot>/instances/<instance_id>/local.db`, the auth session with its login flows and
  /// the sync engine (not started), whose every gateway attempt first asks the version gate
  /// ([versions], starting from [version], the decision of E1's discovery; brief M7-13).
  ///
  /// A database that the stored key does not open, or whose key is gone, is created anew while
  /// no session is stored and throws [LocalStoreKeyError] while one is; a database the device
  /// cannot read at the moment throws [LocalStoreUnavailableError] and is never deleted.
  ///
  /// Throws [DeviceKeyLost], before anything of the instance is open, when the stored session
  /// belongs to device keys this device no longer has (08 5.4); the caller ends the account
  /// on the device. On Windows it throws [DeviceKeyUnusable] instead, and the caller looks
  /// again later. Throws what the device keys or the database throw otherwise; the caller
  /// shows E1 again.
  static Future<InstanceServices> open(
    AppPorts ports,
    InstanceInfo instance, {
    ClientVersionDecision version = const ClientVersionAllowed(),
  }) async {
    final secrets = InstanceSecrets(ports.secureBackend, instance.instanceId);
    final registered = await _registeredKeys(ports, secrets);
    final (
      keys: stored,
      scope: keyScope,
    ) = await _sessionStored(secrets, instance)
        ? (keys: await registered.ofSession(), scope: registered.scope)
        : await registered.forLogin(
            ports.deviceKeyScopes,
            deviceIdKey: SessionSecretKeys.deviceId(instance.address),
          );
    // A key that stops signing while the app runs (`key_invalidated`) ends the account as a
    // key that was gone at the start does ([deviceKeyLost]).
    final keyLost = StreamController<void>.broadcast();
    final keys = watchInvalidation(stored, () {
      if (!keyLost.isClosed) keyLost.add(null);
    });
    final folder = await _folderOf(ports, instance.instanceId);
    await folder.create(recursive: true);
    final dbPath = '${folder.path}${Platform.pathSeparator}local.db';
    // 15 6.3 (D-M5-02-7): the folder gets the protection class before the database exists, so
    // the file and its `-wal` and `-shm` companions are created with it; existing files of an
    // earlier start get it again here.
    final protected = [folder.path, dbPath, '$dbPath-wal', '$dbPath-shm'];
    await ports.protectFiles(protected);
    final databaseKey = SecureDatabaseKeySource(
      secrets,
      database: io.File(dbPath),
      log: ports.diagnostics.sink('database_key'),
    );
    LocalDatabase database;
    try {
      database = await ports.openDatabase(io.File(dbPath), databaseKey);
    } on LocalStoreKeyError catch (error) {
      // The stored key does not open the stored database, or the secret store has no key for
      // it (the key source creates none while the file exists, FIX-client-db-key); a file the
      // device cannot read at the moment is a LocalStoreUnavailableError instead, which goes
      // to the caller unchanged and deletes nothing. With a session the caller
      // offers the reset, because the unsent work of the person goes with the file
      // ([discardLocalData]). Without one nothing in the folder belongs to an account of this
      // app identity, so it is created anew and E1 leads on to the login
      // (docs/decisions.d/AUD-client-onboarding-01.md, AUD-CO1/4, which also names the limit:
      // app identities that share the data root but not their secrets).
      final session = await _sessionStored(secrets, instance);
      final line =
          'local_db.key_error: ${error.reason.code}, '
          '${session ? 'session stored, reset offered' : 'no session, created anew'}';
      developer.log(line, name: 'bootstrap');
      ports.diagnostics.record('bootstrap', line);
      if (session) rethrow;
      await discardLocalData(ports, instance);
      await folder.create(recursive: true);
      await ports.protectFiles(protected);
      database = await ports.openDatabase(io.File(dbPath), databaseKey);
    }
    try {
      await ports.protectFiles(protected);
    } on Object {
      // The caller shows E1 and "Connect" opens the database again: this connection must not
      // stay open (Windows keeps an open file locked).
      await database.close();
      rethrow;
    }
    final random = Random.secure();
    final ids = Uuid7Generator(
      nowMillis: () => ports.clock.now().millisecondsSinceEpoch,
      random: (bits) => _bits(random, bits),
    );
    ApiClient client(List<Interceptor> interceptors) => createApiClient(
      baseUrl: instance.address,
      traceContext: newTraceContext,
      readRetry: ReadRetryPolicy.fromBackoff(
        base: ports.config.outboxRetryBase,
        cap: ports.config.outboxRetryCap,
      ),
      authInterceptors: interceptors,
      connectTimeout: ports.config.httpConnectTimeout,
      receiveTimeout: ports.config.httpReceiveTimeout,
      // 06 2 "Client identifier" with the build state (V3-88).
      userAgent: ports.branding.userAgent(ports.platform.name),
    );
    final auth = AuthSession(
      serverUrl: instance.address,
      keys: keys,
      secrets: secrets,
      clock: ports.clock,
      ids: ids,
      config: ports.config,
      device: DeviceDescription(
        name: ports.deviceName,
        platform: ports.platform.name,
        // The device entry shows the build state (V3-88).
        appVersion: ports.branding.buildVersion,
      ),
      stepUpPrompt: ports.stepUpPrompt,
      buildClient: client,
      browser: ports.browser,
      redirects: ports.redirects(),
      passkeys: ports.passkeysFor(instance),
      backgroundTasks: ports.backgroundTasks,
    )..logHook = ports.diagnostics.sink('auth');
    // The terminal runs its own step-up after the warning of 24 8.4 and retries an attach once
    // (D-M4-35-8): its REST client has the DPoP and refresh interceptors of the session, but
    // not the one that answers `401 step_up_required` by itself (brief M4-36).
    final terminalApi = client([
      for (final i in auth.interceptors)
        if (i is! StepUpInterceptor) i,
    ]);
    final draftEditing = DraftEditingRegistry();
    // D-M4-22-5: the bytes of the file cache lie in the instance folder, which the wipe
    // deletes; the rows lie in the encrypted database.
    final fileCache = FileCache(
      db: database,
      root: Directory('${folder.path}${Platform.pathSeparator}files'),
    );
    final uploads = UploadProgress();
    final createdPosts = CreatedPosts();
    final versions = VersionWatch(
      discovery: ports.discovery,
      address: instance.address,
      initial: version,
    );
    final ending = ValueNotifier<bool>(false);
    late final SyncEngine engine;
    engine = SyncEngine.create(
      baseUrl: instance.address,
      auth: auth,
      store: database,
      // Catch-up events and reconnects by close code (brief M4-31, `client.catchup.*`,
      // `client.reconnects`).
      transport: ports.measurements.wrapTransport(ports.transport),
      network: ports.network,
      lifecycle: ports.lifecycle,
      ticker: ports.ticker,
      config: ports.config,
      client: GatewayClientInfo(
        (b) => b
          ..platform = DevicePlatform.valueOf(ports.platform.name)
          ..version = ports.branding.appVersion,
      ),
      clock: ports.clock,
      ids: ids,
      logHook: ports.diagnostics.sink('sync'),
      // 15 7.2: the desktop stays connected; a phone closes with `1000` in the background
      // (`Suspended`) and resumes in the foreground (D-M5-02-6).
      keepConnectedInBackground: !ports.formFactor.isPhone,
      allowPlainHttpForTests: ports.allowPlainHttpForTests,
      // 18 9 item 2: below the minimum version no socket opens (brief M7-13).
      connectGate: versions.admit,
      // After a revocation the engine wipes the database before the account ends here.
      onWipe: () => ending.value = true,
      // 04 14: a draft being typed here is not overwritten by another device (M4-20).
      draftEditing: draftEditing,
      // 04 8.3 item 3: the dispatcher hands the paths of removed targets to the cache.
      eraser: fileCache,
      // The app's own writes: the personal sidebar and new forum posts (M4-19), the writes of
      // the thread view (M4-20), the uploads and the attaching of their files (M4-22), the
      // notification levels and quiet hours (M4-33), the interactions, commands and session
      // actions of the agent interface (M4-21).
      registerExecutors: (executors, api) {
        SidebarOps.register(executors, api, database);
        NotifyOps.register(executors, api, database);
        // The executor runs only after the engine exists, so `engine` is set by then.
        ThreadOps.register(
          executors,
          api,
          (thread) => engine.catchUp.storeConfirmedThread(thread),
          // M4-41: the draft of a new post and the thread a new chat created.
          storeDraft: (result) => engine.catchUp.applyDraftPutResult(result),
          onCreated: createdPosts.record,
        );
        AppMessageOps.register(
          executors,
          api,
          AppOpsStore.of(() => engine, database),
        );
        UploadOps.register(
          executors,
          api,
          uploads,
          baseUrl: instance.address,
          sendIdle: ports.config.httpSendIdleTimeout,
          objectStore: UploadOps.objectStoreClient(
            connectTimeout: ports.config.httpConnectTimeout,
            receiveTimeout: ports.config.httpReceiveTimeout,
          ),
        );
        AttachmentMessageOps.wrap(executors, uploads);
        AgentOps.register(executors, api);
        // AR-08: the cancel of a wake-up and the channel switch of autonomous runs.
        WakeOps.register(executors, api, database);
      },
    );
    // 14 6: the done transcripts of cached voice messages join the offline search (M4-23).
    final indexFeed = SearchIndexFeed(
      database: database,
      fetchTranscript: FileTranscripts(engine.api).text,
    )..start();
    final stopEngineWatch = ports.measurements.watchEngine(
      states: engine.states,
      notices: engine.notices,
      outboxDepth: engine.outbox.depth,
    );
    // The feed writes to the database, so it stops before the engine and the database close.
    Future<void> stopWatching() async {
      await indexFeed.stop();
      await stopEngineWatch();
    }

    var stopped = false;
    final wiper = AccountWiper(
      instanceId: instance.instanceId,
      folder: folder,
      stop: () async {
        if (stopped) return;
        stopped = true;
        // The providers let go of the database before the wipe closes it ([ending]).
        ending.value = true;
        await stopWatching();
        await engine.dispose();
      },
      wipeDatabase: database.wipe,
      keys: ports.deviceKeys,
      keyScope: keyScope,
      secrets: secrets,
      // M5-04, M5-05: the stored push registration goes with every end of the account.
      forgetPush: ports.push?.forget,
      // M5-06: the child session of the Share Extension and the shared data go as well.
      forgetShare: ports.appleShare?.forget,
    );
    // 15 6.3: old and excess cache entries go once per start, with their bytes. A failure
    // leaves the cache as it is until the next start.
    unawaited(
      fileCache
          .clean(
            CacheCleaner.fromConfig(
              database,
              ports.config,
              now: ports.clock.now,
            ),
          )
          .then<void>((_) {}, onError: (Object _) {}),
    );
    return InstanceServices._(
      instance: instance,
      auth: auth,
      database: database,
      engine: engine,
      wiper: wiper,
      secrets: secrets,
      ids: ids,
      draftEditing: draftEditing,
      fileCache: fileCache,
      uploads: uploads,
      createdPosts: createdPosts,
      terminalApi: terminalApi,
      versions: versions,
      stopWatching: stopWatching,
      keyLost: keyLost,
      ending: ending,
    );
  }

  /// The instance.
  final InstanceInfo instance;

  /// The login session of the instance.
  final AuthSession auth;

  /// The local database.
  final LocalDatabase database;

  /// The sync engine; started after the login.
  final SyncEngine engine;

  /// Deletes every local datum of the account.
  final AccountWiper wiper;

  /// The secrets of the instance.
  final InstanceSecrets secrets;

  /// The UUIDv7 source of the instance (idempotency keys of the REST actions).
  final Uuid7Generator ids;

  /// The drafts being edited on this device (the `DraftEditing` port of the engine, 04 14).
  final DraftEditingRegistry draftEditing;

  /// The file cache of the instance (15 6.1, 6.3).
  final FileCache fileCache;

  /// The progress of the uploads of this run.
  final UploadProgress uploads;

  /// The threads this run's new posts created (brief M4-41).
  final CreatedPosts createdPosts;

  /// The REST client of the terminal (brief M4-36): the session's DPoP and refresh, without
  /// the interceptor that answers `401 step_up_required` itself, because the terminal view
  /// runs the step-up after its warnings (D-M4-35-8).
  final ApiClient terminalApi;

  /// The version gate of the instance: the decision of the last `getDiscovery` for this build
  /// (18 9 item 2; brief M7-13).
  final VersionWatch versions;

  /// An event when a device key of the session answered a signature with `key_invalidated`
  /// (the system no longer accepts it, for example after new biometrics on Android): the
  /// session cannot go on, and the app ends the account on the device (08 5.4).
  Stream<void> get deviceKeyLost => _keyLost.stream;

  /// The ID of this device at the instance, kept by `AuthSession`
  /// ([SessionSecretKeys.deviceId], M4-09), or null before the first registration.
  Future<String?> storedDeviceId() =>
      secrets.read(SessionSecretKeys.deviceId(instance.address));

  /// Whether the end of these services has begun: true from the first step of the wipe, of the
  /// engine's own wipe after a revocation and of [close], before the engine stops and the
  /// database closes. `signedInServicesProvider` hands out no services from then on, so no
  /// provider reads a closed database while the end runs
  /// (docs/decisions.d/FIX-LOGOUT-DB-ORDER.md).
  ValueListenable<bool> get ending => _ending;

  Future<void>? _closing;

  /// Stops the engine and closes the database without deleting anything (the app quits or
  /// switches to another address). Every call returns the one close: a caller that comes
  /// later, such as a test that deletes the data folder, waits for the close begun before.
  Future<void> close() => _closing ??= _close();

  Future<void> _close() async {
    _ending.value = true;
    await _stopWatching();
    await engine.dispose();
    await database.close();
    await auth.dispose();
    terminalApi.dio.close(force: true);
    await versions.dispose();
    await _keyLost.close();
  }

  static int _bits(Random random, int bits) {
    var value = 0;
    for (var left = bits; left > 0; left -= 30) {
      final take = left > 30 ? 30 : left;
      value = (value << take) | random.nextInt(1 << take);
    }
    return value;
  }
}

/// The push of the platform the app runs on: APNs on iOS and macOS, FCM on Android, none on
/// Windows.
PushPlatform? _platformPush(
  ClientMetrics metrics,
  void Function(String line) log,
) {
  if (Platform.isIOS || Platform.isMacOS) {
    return ApplePush(host: PushAppleHostApi(), metrics: metrics, log: log);
  }
  if (Platform.isAndroid) {
    return AndroidPush(host: PushAndroidHostApi(), metrics: metrics, log: log);
  }
  return null;
}
