// SPDX-License-Identifier: Apache-2.0

/// The iOS adapters of the login ports, of the background tasks of the refresh and of the file
/// protection over the Pigeon channel of the runner (docs/spec/15-client-architecture.md 6.3
/// and 8; 08 2.5 and 14.1; brief M5-02 Design notes 3 and 6; docs/decisions.d/M5-02.md
/// D-M5-02-4, D-M5-02-5, D-M5-02-7; docs/decisions.d/FIX-ios-refresh-suspend.md).
library;

import 'package:auth/auth.dart' show BackgroundTasks;

import '../src/generated/ios_platform_api.g.dart';
import 'browser_session.dart';

export '../src/generated/ios_platform_api.g.dart' show IosPlatformApi;
export 'browser_session.dart' show oidcCallbackPath, oidcRedirectUri;

/// [BrowserSessionLogin] over one `ASWebAuthenticationSession` per login (15 8), never a web
/// view.
///
/// The session keeps the browser's cookies (`prefersEphemeralWebBrowserSession` off), so the
/// identity provider's own session can be reused as RFC 8252 intends (D-M5-02-4). When the
/// person closes the sheet the redirect carries `error=cancelled`.
///
/// Example:
/// ```dart
/// final login = AppleWebAuthentication(api: IosPlatformApi(), bundleId: 'com.example.chat');
/// ```
final class AppleWebAuthentication extends BrowserSessionLogin {
  /// Creates the adapter over [api] for the build with [bundleId].
  AppleWebAuthentication({required this._api, required String bundleId})
    : super(appId: bundleId);

  final IosPlatformApi _api;

  @override
  Future<String> runSession(String url, String callbackScheme) =>
      _api.authenticate(url, callbackScheme);
}

/// [DomainPasskeys] over `ASAuthorizationPlatformPublicKeyCredentialProvider` for the relying
/// party [associatedDomain] of the build (15 8: passkeys in native apps only with an
/// associated domain; D-M5-02-5).
final class ApplePasskeys extends DomainPasskeys {
  /// Creates the authenticator over [api] for [associatedDomain].
  ApplePasskeys({required this._api, required String associatedDomain})
    : super(domain: associatedDomain);

  final IosPlatformApi _api;

  /// The domain of the build's `webcredentials` entitlement.
  String get associatedDomain => domain;

  @override
  Future<String> assertion(String requestOptionsJson) =>
      _api.passkeyAssertion(requestOptionsJson);

  @override
  Future<String> registration(String creationOptionsJson) =>
      _api.passkeyRegistration(creationOptionsJson);
}

/// Whether passkeys of a build with [associatedDomain] can serve the instance at [host]: the
/// relying party ID defaults to the host of `server.public_url` (08 2.5), and the system
/// accepts a relying party that is the associated domain or a domain above the host.
///
/// Example: `passkeyDomainServes('example.com', 'chat.example.com')` is true.
bool passkeyDomainServes(String associatedDomain, String host) =>
    associatedDomain.isNotEmpty &&
    (host == associatedDomain || host.endsWith('.$associatedDomain'));

/// [BackgroundTasks] over `UIApplication.beginBackgroundTask` of the runner
/// (docs/decisions.d/FIX-ios-refresh-suspend.md): the session runs each refresh in one task, so
/// iOS does not suspend the app between the server's rotation of the refresh token and its
/// write to the keychain.
///
/// A begin that fails, or a system that gives no task, is logged and the work runs anyway; the
/// end follows the work also when it throws. The runner ends a task whose background time ran out
/// by itself.
///
/// Example: `AuthSession(..., backgroundTasks: IosBackgroundTasks(api: IosPlatformApi()))`.
final class IosBackgroundTasks implements BackgroundTasks {
  /// Creates the adapter over [api]; [log] gets one line per task the system did not give.
  IosBackgroundTasks({required this.api, void Function(String line)? log})
    : _log = log ?? ((_) {});

  /// The channel of the runner.
  final IosPlatformApi api;

  final void Function(String line) _log;

  /// `UIBackgroundTaskIdentifier.invalid`.
  static const int invalidTask = 0;

  @override
  Future<T> run<T>(String name, Future<T> Function() work) async {
    int? task;
    try {
      task = await api.beginBackgroundTask(name);
    } on Object catch (error) {
      _log('background task "$name" not begun: ${error.runtimeType}');
    }
    if (task == invalidTask) {
      _log('background task "$name" not given by the system');
      task = null;
    }
    try {
      return await work();
    } finally {
      if (task != null) await _end(name, task);
    }
  }

  Future<void> _end(String name, int task) async {
    try {
      await api.endBackgroundTask(task);
    } on Object catch (error) {
      _log('background task "$name" not ended: ${error.runtimeType}');
    }
  }
}
