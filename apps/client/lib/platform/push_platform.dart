// SPDX-License-Identifier: Apache-2.0

/// What push on every phone and Mac platform shares: the registration with the server, the
/// signed-in account and the interface the app drives (docs/spec/13-push-notifications.md 6.4,
/// 13; docs/spec/15-client-architecture.md 10; briefs M5-04 and M5-05).
library;

import 'dart:async';
import 'dart:developer' as developer;

import 'package:api_client/api_client.dart';

import '../telemetry/client_metrics.dart' as telemetry;
import 'guarded.dart';
import 'secure_store.dart';

/// What `registerPush` returned that the app keeps: the registration ID and the preview token.
///
/// [toString] names neither, so a log line never carries the token.
final class RegisteredPush {
  /// Creates the value.
  const RegisteredPush({required this.id, required this.previewToken});

  /// The ID of the registration, for `unregisterPush`.
  final String id;

  /// The preview token, shown once (13 6.4).
  final String previewToken;

  @override
  String toString() => 'RegisteredPush(<redacted>)';
}

/// The two REST operations of a push registration (13 13).
abstract interface class PushRegistrations {
  /// `registerPush` with [provider] (`apns` or `fcm`): [token] of the provider (hex for APNs),
  /// [appId] the bundle identifier or package name, [environment] `production` or `sandbox`
  /// (APNs only; absent means `production`). Throws what the API client throws.
  Future<RegisteredPush> register({
    required String provider,
    required String token,
    required String appId,
    String? environment,
  });

  /// `unregisterPush` of [registrationId]. Throws what the API client throws.
  Future<void> unregister(String registrationId);

  /// What the server says about [registrationId] of this device: `getDevice` of the device of
  /// the session, its member `push_registrations` (13 13). Throws what the API client throws.
  Future<PushRegistrationState> state(String registrationId);
}

/// The state of a stored push registration on the server (13 7.3 and 13).
final class PushRegistrationState {
  /// The registration is active.
  const PushRegistrationState.active() : exists = true, disabledReason = null;

  /// The device has no registration with that ID (a takeover, `unregisterPush` or the retention
  /// removed it).
  const PushRegistrationState.missing() : exists = false, disabledReason = null;

  /// The server disabled the registration for [reason] (`disabled_reason`).
  const PushRegistrationState.disabled(String reason)
    : exists = true,
      disabledReason = reason;

  /// Whether the device still has the registration.
  final bool exists;

  /// `disabled_reason` of a disabled registration, null for an active or missing one.
  final String? disabledReason;

  /// Whether the app registers its token again: when the registration is missing, or the
  /// server disabled it after transient failures (`repeated_failures`), which say nothing
  /// about the token. Not for an ended session or a revoked device (`logout`,
  /// `device_revoked`), nor for an answer of the provider about the token or the app
  /// (`token_invalid`, `topic_mismatch`, `sender_mismatch`): the same token would fail again,
  /// and a new token registers anyway (docs/decisions.d/FIX-PUSH-RENEW.md).
  bool get renew => !exists || disabledReason == 'repeated_failures';

  @override
  String toString() => exists
      ? 'PushRegistrationState(${disabledReason ?? 'active'})'
      : 'PushRegistrationState(missing)';
}

/// [PushRegistrations] over the generated API client of a signed-in session; [idempotencyKey]
/// gives a fresh key per registration (the preview token is a one-time secret, so a replay
/// answers `409`); [deviceId] reads the ID of the session's device.
final class ApiPushRegistrations implements PushRegistrations {
  /// Creates the adapter over [api].
  ApiPushRegistrations(this._api, this._idempotencyKey, this._deviceId);

  final ApiClient _api;
  final String Function() _idempotencyKey;
  final Future<String?> Function() _deviceId;

  @override
  Future<RegisteredPush> register({
    required String provider,
    required String token,
    required String appId,
    String? environment,
  }) async {
    final response = await _api.getDevicesApi().registerPush(
      idempotencyKey: _idempotencyKey(),
      pushRegistrationCreate: PushRegistrationCreate(
        (b) => b
          ..provider = PushProvider.valueOf(provider)
          ..token = token
          ..environment = environment == null
              ? null
              : PushEnvironment.valueOf(environment)
          ..appId = appId,
      ),
    );
    final created = response.data;
    if (created == null) {
      throw StateError('registerPush answered without a body');
    }
    return RegisteredPush(id: created.id, previewToken: created.previewToken);
  }

  @override
  Future<void> unregister(String registrationId) =>
      _api.getDevicesApi().unregisterPush(registrationId: registrationId);

  @override
  Future<PushRegistrationState> state(String registrationId) async {
    final deviceId = await _deviceId();
    if (deviceId == null) {
      throw StateError('no device ID is stored');
    }
    final device = (await _api.getDevicesApi().getDevice(deviceId: deviceId))
        .data;
    if (device == null) {
      throw StateError('getDevice answered without a body');
    }
    for (final r in device.pushRegistrations ?? const <PushRegistration>[]) {
      if (r.id != registrationId) continue;
      final reason = r.disabledReason;
      return r.disabledAt == null
          ? const PushRegistrationState.active()
          : PushRegistrationState.disabled(reason ?? '');
    }
    return const PushRegistrationState.missing();
  }
}

/// What D9 shows about push on this device (15 16.1; issue client-phone-background-3): whether
/// notifications are allowed, whether the signed-in account has a registration on this device
/// and the last swallowed failure, a step and an error code, never content.
final class PushStatus {
  /// Creates the value.
  const PushStatus({
    required this.permitted,
    required this.registered,
    this.lastError,
  });

  /// Whether the person allowed notifications; null when the runner did not answer.
  final bool? permitted;

  /// Whether the runner keeps a registration of the signed-in account.
  final bool registered;

  /// The last swallowed failure of this run, for example
  /// `registration failed (PlatformException(unavailable))`, or null.
  final String? lastError;
}

/// The signed-in account as push needs it.
final class PushAccount {
  /// Creates the account.
  const PushAccount({
    required this.instanceId,
    required this.serverUrl,
    required this.secrets,
    required this.registrations,
    required this.fetchTimeout,
  });

  /// The `instance_id`, the scope of the device keys and of the keychain items.
  final String instanceId;

  /// The server address.
  final Uri serverUrl;

  /// The secrets of the instance; they keep the provider token last registered, never the
  /// preview token.
  final InstanceSecrets secrets;

  /// The REST operations.
  final PushRegistrations registrations;

  /// `client.push.fetch_timeout` of `AppConfig`, written for the extension or the push service.
  final Duration fetchTimeout;
}

/// Push of one platform as the app drives it: `ApplePush` on iOS and macOS, `AndroidPush` on
/// Android (in their own libraries).
///
/// Every method swallows platform failures: push is an addition, the app works without it.
abstract interface class PushPlatform {
  /// Whether this build receives pushes on this device (a Firebase configuration on Android,
  /// the shared groups of a team signature on iOS and macOS); false when the runner fails.
  Future<bool> isAvailable();

  /// The app path of every tapped notification (`/t/<thread>?m=<message>`); one listener.
  Stream<String> get targets;

  /// Connects the runner's calls and takes the taps that started the app.
  Future<void> listen();

  /// The account signed in (at start or after a login) with [previewMode] of its settings.
  Future<void> signedIn(PushAccount account, {required String previewMode});

  /// The person opened a history (a thread, or the main history of a text channel): the
  /// moment to ask for the permission.
  Future<void> threadOpened();

  /// `notify.preview_mode` changed in the synced settings.
  Future<void> previewModeChanged(String previewMode);

  /// The app came back to the foreground: checks the stored registration on the server and
  /// registers again when it is missing or was disabled after transient failures, or when a
  /// registration failed before (13 13).
  Future<void> foreground();

  /// The person logs out: `unregisterPush` best effort, then [forget].
  Future<void> logout();

  /// Every end of the account of [instanceId]: deletes what the platform keeps for it.
  Future<void> forget(String instanceId);

  /// The app showed the gateway hint [nid] itself (a local notification or an in-app banner):
  /// a push of the same `nid`, the fallback push of 13 4.7 after a lost acknowledgement, shows
  /// no second notification while the app process runs (in front on iOS and macOS).
  Future<void> hintShown(String nid);

  /// The state D9 shows, read from the runner now; never asks the person and never throws.
  Future<PushStatus> status();
}

/// The app path of a tapped notification (15 11): `/t/<thread>?m=<message>`, or `/t/<thread>`
/// without a message.
String pushTargetPath(String threadId, String? messageId) {
  final thread = Uri.encodeComponent(threadId);
  return messageId == null || messageId.isEmpty
      ? '/t/$thread'
      : '/t/$thread?m=${Uri.encodeQueryComponent(messageId)}';
}

/// Submits display counters of a native push component as client metrics (M4-31): one
/// histogram value per counted push at its bucket's upper bound (the bound falls into its own
/// bucket of the app's collector) and the placeholders as a counter.
void recordPushCounters(
  telemetry.ClientMetrics collector, {
  required List<double> bounds,
  required List<int> counts,
  required int placeholders,
}) {
  for (var i = 0; i < bounds.length && i < counts.length; i++) {
    for (var n = 0; n < counts[i]; n++) {
      collector.record(telemetry.ClientMetric.pushDisplayDuration, bounds[i]);
    }
  }
  if (placeholders > 0) {
    collector.record(telemetry.ClientMetric.pushPlaceholder, placeholders);
  }
}

/// The flow push shares on every platform with a native receiver (briefs M5-04 Design note 5
/// and M5-05 Design note 4); a subclass connects it to its runner's Pigeon host.
///
/// - Permission: [threadOpened] asks once per run, after the login, when the person opens a
///   history (a thread, or the main history of a text channel), the first moment they can
///   understand why; never before the login. Without the permission nothing registers.
/// - Registration: with the permission the provider's token is registered with `registerPush`
///   ([registerToken]); the runner keeps the preview token and the registration ID at once
///   ([saveRegistration]), Dart never persists them. A token that differs from the one last
///   registered (kept under [tokenKey] in the instance's secrets) registers again, and so does
///   a token whose registration the server no longer has or disabled after transient failures
///   ([PushRegistrationState.renew], read with `getDevice` at every start and every return to
///   the foreground, [foreground]); a failed registration is tried again at those moments.
/// - [logout] calls `unregisterPush` best effort; [forget] deletes what the runner keeps on every
///   end of the account (logout, `4012`, a revoked device).
/// - [previewModeChanged] hands `notify.preview_mode` to the runner.
/// - [signedIn] takes the runner's display counters into the client metrics.
/// - [targets] gives the app path of every tapped notification ([tapped]).
///
/// Every platform failure is swallowed: push is an addition, the app works without it, and the
/// next start or return to the foreground tries again. Each swallowed failure leaves one line
/// in the log that names the step and the type of the error, never a token, an ID or a text of
/// the error.
abstract base class NativePush implements PushPlatform {
  /// Creates the flow; [metrics] receives the display counters; [log] receives one line per
  /// swallowed failure, never content, and is the developer log of the app unless given.
  NativePush(this.metrics, {void Function(String line)? log})
    : _sink = log ?? _developerLog;

  /// The collector of the client metrics.
  final telemetry.ClientMetrics metrics;

  final void Function(String line) _sink;
  String? _lastError;

  /// Writes [line] to the log and keeps it, without the area, as the last failure of
  /// [status].
  void _log(String line) {
    _lastError = line.startsWith('push: ') ? line.substring(6) : line;
    _sink(line);
  }

  static void _developerLog(String line) => developer.log(line, name: 'push');

  final StreamController<String> _targets = StreamController<String>();
  PushAccount? _account;
  String _previewMode = 'full';
  bool _asked = false;
  Future<void>? _registering;

  /// The secret key of the provider token last registered for an instance.
  String get tokenKey;

  /// Whether the runner can receive pushes in this build.
  Future<bool> hostAvailable();

  /// Whether the person allowed notifications already, without asking.
  Future<bool> hostAuthorized();

  /// Asks the person; returns whether notifications are allowed afterwards.
  Future<bool> hostRequestAuthorization();

  /// The provider token of this device.
  Future<String> hostToken();

  /// `registerPush` of [token] through [registrations] with the provider's parameters.
  Future<RegisteredPush> registerToken(
    PushRegistrations registrations,
    String token,
  );

  /// Hands what `registerPush` returned for [account] to the runner's store.
  Future<void> saveRegistration(PushAccount account, RegisteredPush created);

  /// The registration ID the runner keeps for [instanceId], or null.
  Future<String?> hostRegistrationId(String instanceId);

  /// Deletes what the runner keeps for [instanceId].
  Future<void> hostDeleteRegistration(String instanceId);

  /// Tells the runner that the app showed the hint [nid] (13 4.7).
  Future<void> hostHintShown(String nid);

  /// Writes the signed-in instance, `notify.preview_mode` and `client.push.fetch_timeout`.
  Future<void> hostWriteSettings(
    String instanceId,
    String previewMode,
    int fetchTimeoutMillis,
  );

  /// Takes the runner's display counters into [metrics] and resets them.
  Future<void> takeCounters();

  /// Connects the runner's calls and returns the taps that arrived before (thread and
  /// message of each).
  Future<List<(String, String?)>> connectHost();

  @override
  Stream<String> get targets => _targets.stream;

  @override
  Future<bool> isAvailable() => _available();

  @override
  Future<void> listen() async {
    try {
      for (final (thread, message) in await connectHost()) {
        tapped(thread, message);
      }
    } on Object catch (e) {
      // A host without the runner's channel (widget tests): no taps.
      _log('push: connect failed (${e.runtimeType})');
    }
  }

  /// A notification of [threadId] at [messageId] was tapped; an empty thread is ignored.
  void tapped(String threadId, String? messageId) {
    if (threadId.isEmpty) return;
    _targets.add(pushTargetPath(threadId, messageId));
  }

  /// The provider issued a new token: registers it when an account is signed in and the
  /// permission is given; otherwise the next start compares the token and registers then.
  void tokenChanged() {
    if (_account == null) return;
    unawaited(_registerIfAuthorized());
  }

  @override
  Future<void> signedIn(
    PushAccount account, {
    required String previewMode,
  }) async {
    _account = account;
    _previewMode = previewMode;
    if (!await _available()) return;
    await _guard('settings', _writeSettings);
    await _guard('counters', takeCounters);
    await _registerIfAuthorized();
  }

  @override
  Future<void> threadOpened() async {
    if (_account == null || _asked) return;
    _asked = true;
    if (!await _available()) return;
    if (await _guardValue('authorization', hostAuthorized) ?? false) return;
    if (await _guardValue('permission request', hostRequestAuthorization) ??
        false) {
      await _register();
    }
  }

  @override
  Future<void> previewModeChanged(String previewMode) async {
    if (previewMode == _previewMode) return;
    _previewMode = previewMode;
    if (_account == null || !await _available()) return;
    await _guard('settings', _writeSettings);
  }

  @override
  Future<void> foreground() async {
    if (_account == null) return;
    await _registerIfAuthorized();
  }

  @override
  Future<void> logout() async {
    final account = _account;
    if (account == null) return;
    if (!await _available()) return;
    final id = await _guardValue(
      'registration lookup',
      () => hostRegistrationId(account.instanceId),
    );
    if (id != null) {
      await _guard(
        'unregistration',
        () => account.registrations.unregister(id),
      );
    }
    await forget(account.instanceId);
  }

  @override
  Future<void> forget(String instanceId) async {
    final account = _account;
    if (account?.instanceId == instanceId) {
      _account = null;
      _asked = false;
      await _guard('token removal', () => account!.secrets.delete(tokenKey));
    }
    if (!await _available()) return;
    await _guard(
      'registration removal',
      () => hostDeleteRegistration(instanceId),
    );
  }

  @override
  Future<void> hintShown(String nid) async {
    if (!await _available()) return;
    await _guard('shown hint', () => hostHintShown(nid));
  }

  @override
  Future<PushStatus> status() async {
    final account = _account;
    Future<T?> quiet<T>(Future<T> Function() read) async {
      try {
        return await read();
      } on Object {
        return null;
      }
    }

    final available = await quiet(hostAvailable) ?? false;
    final permitted = available ? await quiet(hostAuthorized) : null;
    final id = available && account != null
        ? await quiet(() => hostRegistrationId(account.instanceId))
        : null;
    return PushStatus(
      permitted: permitted,
      registered: id != null,
      lastError: _lastError,
    );
  }

  Future<bool> _available() async =>
      await _guardValue('availability', hostAvailable) ?? false;

  Future<void> _writeSettings() async {
    final account = _account;
    if (account == null) return;
    await hostWriteSettings(
      account.instanceId,
      _previewMode,
      account.fetchTimeout.inMilliseconds,
    );
  }

  Future<void> _registerIfAuthorized() async {
    if (!await _available()) return;
    if (await _guardValue('authorization', hostAuthorized) ?? false) {
      await _register();
    }
  }

  Future<void> _register() =>
      _registering ??= _registerOnce().whenComplete(() => _registering = null);

  Future<void> _registerOnce() async {
    final account = _account;
    if (account == null) return;
    await _guard('registration', () async {
      final token = await hostToken();
      final known = await account.secrets.read(tokenKey);
      final stored = await hostRegistrationId(account.instanceId);
      if (known == token && stored != null) {
        // The server may have disabled or removed the registration (13 7.3): read its state;
        // a failed read leaves it for the next start or return to the foreground.
        final state = await account.registrations.state(stored);
        if (!state.renew || !identical(_account, account)) return;
      }
      final created = await registerToken(account.registrations, token);
      // The account may have ended while the call ran: then nothing is stored.
      if (!identical(_account, account)) return;
      await saveRegistration(account, created);
      await account.secrets.write(tokenKey, token);
    });
  }

  /// Runs [body], the step [what]; a failure is logged without content and swallowed: push is
  /// an addition, and the next start or return to the foreground tries again (see the class
  /// comment).
  Future<void> _guard(String what, FutureOr<void> Function() body) =>
      guarded(_log, 'push', what, body);

  /// The value of [body], the step [what], or null after a failure, which is logged without
  /// content.
  Future<T?> _guardValue<T>(String what, Future<T> Function() body) =>
      guardedValue(_log, 'push', what, body);
}
