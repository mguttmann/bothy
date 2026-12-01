// SPDX-License-Identifier: Apache-2.0

/// The shared state of one `AuthSession`: token holder, secrets, events and the rule how a
/// token response is adopted and how a session ends. Not exported; the public classes of the
/// session use it.
library;

import 'dart:async';

import 'package:api_client/api_client.dart';
import 'package:auth/src/auth_events.dart';
import 'package:auth/src/nonce_store.dart';
import 'package:auth/src/ports.dart';
import 'package:auth/src/tokens.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart';

/// The names under which an `AuthSession` keeps its session in the `SecretStore`: the one
/// place that knows them, so an app that asks whether a session is stored, or reads the device
/// ID, uses the same names the session writes.
///
/// Example: `await secrets.read(SessionSecretKeys.refreshToken(serverUrl)) != null`.
abstract final class SessionSecretKeys {
  /// The first segment of every key of a session.
  static const String root = 'auth';

  /// The last segment of the refresh token's key.
  static const String refreshTokenName = 'refresh_token';

  /// The last segment of the device ID's key.
  static const String deviceIdName = 'device_id';

  /// The key of the refresh token of the server at [serverUrl] (its origin).
  static String refreshToken(Uri serverUrl) =>
      '$root/${serverUrl.origin}/$refreshTokenName';

  /// The key of the device ID of the server at [serverUrl] (its origin).
  static String deviceId(Uri serverUrl) =>
      '$root/${serverUrl.origin}/$deviceIdName';
}

/// Internal: the state every part of one session shares.
final class SessionCore {
  /// Creates the core for the server at [serverUrl].
  SessionCore({
    required this.serverUrl,
    required this.keys,
    required this.secrets,
    required this.clock,
    required this.ids,
    required this.config,
  });

  /// The server address (origin) this session belongs to.
  final Uri serverUrl;

  /// The device keys.
  final DeviceKeys keys;

  /// The persistent secret store.
  final SecretStore secrets;

  /// Time.
  final Clock clock;

  /// UUIDv7 source for `jti` and `device_id`.
  final Uuid7Generator ids;

  /// The app configuration (polling backoff keys).
  final AppConfig config;

  /// How far the server's clock is ahead of [clock] (negative when behind), learned from the
  /// `Date` header of the last `401 invalid_dpop_proof` ([learnServerClock]); zero until then.
  Duration serverClockOffset = Duration.zero;

  /// [clock] corrected by [serverClockOffset]: the time of the `iat` of every proof and of the
  /// expiry check of the access token, so a device clock that deviates from the server's by
  /// more than `auth.clock_leeway` still signs in and keeps its session (issue 1532).
  DateTime serverNow() => clock.now().add(serverClockOffset);

  /// [clock] with the time of [serverNow]; its `delay` is the one of [clock].
  late final Clock serverClock = _ServerClock(this);

  /// Adopts the server's time from [date], the `Date` header (IMF-fixdate, RFC 9110 5.6.7) of
  /// an answer that just arrived: the next proofs carry an `iat` of the server's clock. A
  /// missing or unreadable header changes nothing.
  void learnServerClock(String? date) {
    final server = parseImfFixdate(date);
    if (server == null) return;
    serverClockOffset = server.difference(clock.now());
    log('server clock offset ${serverClockOffset.inSeconds}s');
  }

  /// How long a flow that ends at [expiresAt] of the server still runs, measured against the
  /// `Date` header [date] of the answer that began it (else [serverNow]), so a device clock
  /// that deviates does not end the wait at once or keep it past its end (issue 1532).
  Duration leftUntil(DateTime expiresAt, String? date) {
    final left = expiresAt.difference(parseImfFixdate(date) ?? serverNow());
    return left.isNegative ? Duration.zero : left;
  }

  /// The current tokens.
  final TokenHolder tokens = TokenHolder();

  /// The newest DPoP nonce of this server.
  final NonceStore nonces = NonceStore();

  /// Receives one line per notable step; never a secret (Design note 7).
  void Function(String line)? logHook;

  final StreamController<AuthEvent> _events = StreamController.broadcast();

  /// Counts sign-outs, so a refresh that completes after a sign-out is not adopted.
  int generation = 0;

  /// The API client of this session; set once by the session after construction.
  late final ApiClient api;

  /// The event stream.
  Stream<AuthEvent> get events => _events.stream;

  /// Store key of the refresh token of this server.
  String get refreshTokenKey => SessionSecretKeys.refreshToken(serverUrl);

  /// Store key of the device ID of this server.
  String get deviceIdKey => SessionSecretKeys.deviceId(serverUrl);

  /// Emits [event] and logs it.
  void emit(AuthEvent event) {
    log('event $event');
    _events.add(event);
  }

  /// Writes a log line through [logHook].
  void log(String line) => logHook?.call('auth: $line');

  /// Adopts a `TokenResponse`: writes the refresh token and waits for the write, then
  /// publishes the access token (docs/DECISIONS.md D-M4-09-3, 08 7.4).
  ///
  /// Returns the new state, or `null` when the session was signed out while [generationAtStart]
  /// was current (a late answer is then dropped, never adopted).
  Future<TokenState?> adopt(
    TokenResponse response, {
    required int generationAtStart,
  }) async {
    final session = SessionInfo(
      sid: response.session.id,
      deviceId: DeviceId.parse(response.device.id),
      accessExpiresAt:
          accessTokenExpiry(response.accessToken) ??
          serverNow().add(Duration(seconds: response.expiresIn)),
    );
    final state = TokenState(
      accessToken: response.accessToken,
      session: session,
    );
    if (generation != generationAtStart) return null;
    await secrets.write(refreshTokenKey, response.refreshToken);
    if (generation != generationAtStart) {
      await secrets.delete(refreshTokenKey);
      return null;
    }
    tokens.state = state;
    log('tokens adopted: $state');
    return state;
  }

  /// Ends the session for [reason]: clears the access token, deletes the refresh token (and
  /// the device ID when the device or session was revoked, R-SY-14) and emits `SignedOut`
  /// once.
  ///
  /// `SignedOut` is emitted also when the store fails to delete (its error is rethrown after
  /// the event), so the app still leaves the session and deletes its local data.
  Future<void> signOut(SignOutReason reason) async {
    final hadSession = tokens.state != null || await _storedRefreshToken();
    generation++;
    tokens.state = null;
    try {
      await secrets.delete(refreshTokenKey);
      if (reason == SignOutReason.sessionRevoked ||
          reason == SignOutReason.deviceRevoked) {
        await secrets.delete(deviceIdKey);
      }
    } finally {
      if (hadSession) emit(SignedOut(reason));
    }
  }

  /// Whether a refresh token is stored; a store that cannot be read counts as one, so a
  /// sign-out is never silent.
  Future<bool> _storedRefreshToken() async {
    try {
      return await secrets.read(refreshTokenKey) != null;
    } on Object {
      return true;
    }
  }

  /// Signs out for [reason] only while [generationAtStart] is still current, so a late answer
  /// of an earlier session never ends the session that replaced it; returns whether it did.
  /// A `null` [generationAtStart] counts as current.
  Future<bool> signOutIfCurrent(
    int? generationAtStart,
    SignOutReason reason,
  ) async {
    if (generationAtStart != null && generationAtStart != generation) {
      log('late answer of an earlier session ignored');
      return false;
    }
    await signOut(reason);
    return true;
  }

  /// Closes the event stream.
  Future<void> close() => _events.close();
}

final class _ServerClock implements Clock {
  _ServerClock(this._core);

  final SessionCore _core;

  @override
  DateTime now() => _core.serverNow();

  @override
  Future<void> delay(Duration duration) => _core.clock.delay(duration);
}

const List<String> _months = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

final RegExp _imfFixdate = RegExp(
  r'^[A-Z][a-z]{2}, (\d{2}) ([A-Z][a-z]{2}) (\d{4}) (\d{2}):(\d{2}):(\d{2}) GMT$',
);

/// The UTC time of [value] in the IMF-fixdate form of HTTP (`Sun, 06 Nov 1994 08:49:37 GMT`,
/// RFC 9110 5.6.7), the form every server of the instance writes in `Date`; null for any
/// other text.
DateTime? parseImfFixdate(String? value) {
  final m = _imfFixdate.firstMatch(value?.trim() ?? '');
  if (m == null) return null;
  final month = _months.indexOf(m[2]!) + 1;
  if (month == 0) return null;
  return DateTime.utc(
    int.parse(m[3]!),
    month,
    int.parse(m[1]!),
    int.parse(m[4]!),
    int.parse(m[5]!),
    int.parse(m[6]!),
  );
}

/// Key of `RequestOptions.extra` that marks the requests of `auth` itself, which the
/// interceptors never repeat for refresh or step-up.
const String internalRequestExtra = 'auth.internal';

/// Key of `RequestOptions.extra` with a [Duration] that the `DpopInterceptor` sets as the
/// connect, send and receive timeout of the request, so a request cannot outlive its proof
/// (every request of `auth` itself sets it, [authRequestTimeout]).
const String requestTimeoutExtra = 'auth.request_timeout';

/// Connect, send and receive timeout of every request `auth` sends itself: the refresh, the
/// login begins and completions, the pairing, the step-up and the logout.
///
/// Together they end such a request well inside `auth.dpop_proof_max_age` (default 60 s,
/// 08 7.3), so a request whose proof was signed before the device slept fails as a network
/// error instead of reaching the server minutes later with an expired proof, and a server that
/// accepts and stays silent ends a login, a step-up or a logout instead of keeping its screen
/// busy until `client.http_receive_timeout` (AUD-PKG-Q15/A1).
const Duration authRequestTimeout = Duration(seconds: 15);

/// The `extra` of a request `auth` sends itself with [authRequestTimeout], merged over [extra].
Map<String, Object?> boundedExtra([Map<String, Object?> extra = const {}]) => {
  ...extra,
  requestTimeoutExtra: authRequestTimeout,
};

/// Whether [options] belongs to an operation that needs a person's token: the generated client
/// lists the security schemes in `extra['secure']`, empty for `security: []` (06 3).
bool needsToken(RequestOptions options) {
  final secure = options.extra['secure'];
  return secure is List &&
      secure.any((s) => s is Map && s['name'] == 'dpopAuth');
}

/// Whether [options] carries the header parameter `DPoP` of a login operation.
bool carriesProofHeader(RequestOptions options) =>
    options.headers.keys.any((k) => k.toLowerCase() == 'dpop');

/// The problem of a response error, read from the response when the problem interceptor has
/// not mapped it yet (it runs after the auth interceptors, M4-02).
ApiProblem? problemOf(DioException error) {
  final mapped = ApiProblem.of(error);
  if (mapped != null) return mapped;
  final response = error.response;
  if (response == null || error.type != DioExceptionType.badResponse) {
    return null;
  }
  return ApiProblem.fromResponse(response);
}

/// A [DioException] for [options] that carries [error] (an `AuthException`), with the error's
/// own text as the message so no request detail reaches logs.
DioException authError(RequestOptions options, Object error) => DioException(
  requestOptions: options,
  error: error,
  message: error.toString(),
);
