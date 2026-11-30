// SPDX-License-Identifier: Apache-2.0

/// The state of the console and the flows that change it: start with the version check, the
/// login forms of E2, the step-up directly after the login, the session and E7
/// (docs/spec/08-identity.md 7.5, brief M6-02 Design note 2).
library;

import 'dart:async';
import 'dart:math';

import 'package:admin_ui/admin_ui.dart'
    show AdminLocation, IdentityLinkOutcome, SelfActionFailed, SignInProvider;
import 'package:api_client/api_client.dart';
import 'package:auth/auth.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/json_object.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart' show AppConfig, AppConfigValues;
import 'package:flutter/foundation.dart';

import '../admin/console_route.dart';
import '../admin/step_up.dart';
import '../http/console_client.dart';
import '../login/oidc_flow.dart';
import '../platform/browser.dart';
import '../routes.dart';
import '../version/version_check.dart';
import 'console_location.dart';

/// What the console shows: one state at a time.
sealed class ConsoleState {
  const ConsoleState();
}

/// Discovery and the version check are running.
final class ConsoleStarting extends ConsoleState {
  /// Creates the state.
  const ConsoleStarting();
}

/// The server could not be reached at the start.
final class ConsoleUnavailable extends ConsoleState {
  /// Creates the state.
  const ConsoleUnavailable();
}

/// The console build and the server have different API versions; every action is blocked.
final class ConsoleOutdated extends ConsoleState {
  /// Creates the state.
  const ConsoleOutdated();
}

/// No session: E2.
final class ConsoleSignedOut extends ConsoleState {
  /// Creates the state.
  const ConsoleSignedOut();
}

/// A session without a valid step-up: the step-up screen, nothing else (08 7.5).
final class ConsoleNeedsStepUp extends ConsoleState {
  /// Creates the state for [session].
  const ConsoleNeedsStepUp(this.session);

  /// The session from `getConsoleSession` or the login.
  final ConsoleSession session;
}

/// A session with a step-up: the console with its navigation.
final class ConsoleSignedIn extends ConsoleState {
  /// Creates the state for [session].
  const ConsoleSignedIn(this.session);

  /// The session from `getConsoleSession`.
  final ConsoleSession session;
}

/// E7: the session ended.
final class ConsoleLoggedOut extends ConsoleState {
  /// Creates the state; [reasonCode] is the problem code of the `401`, null after the person's
  /// own logout.
  const ConsoleLoggedOut({this.reasonCode});

  /// Problem code that ended the session (`session_revoked`, `unauthenticated`), or null.
  final String? reasonCode;
}

/// How long before the end of a session the console warns (WCAG 2.2.1, #694); for a short idle
/// timeout half of it.
const Duration sessionEndWarningLead = Duration(minutes: 2);

/// Which end of the session a [SessionEndWarning] announces.
enum SessionEndKind {
  /// The idle end: `auth.console_session_idle_timeout` after the last request; a request keeps
  /// the session ("Stay signed in").
  idle,

  /// The absolute end `expires_at` (`auth.console_session_max_age`); nothing extends it.
  maxAge,
}

/// The warning before the session ends, shown while the console still works.
@immutable
final class SessionEndWarning {
  /// Creates the warning of [kind] for the end [at]; [stayFailed] after a "Stay signed in"
  /// without an answer.
  const SessionEndWarning(this.kind, this.at, {this.stayFailed = false});

  /// Which end comes.
  final SessionEndKind kind;

  /// When the session ends, by the clock of the console.
  final DateTime at;

  /// Whether the last "Stay signed in" got no answer.
  final bool stayFailed;

  @override
  bool operator ==(Object other) =>
      other is SessionEndWarning &&
      other.kind == kind &&
      other.at == at &&
      other.stayFailed == stayFailed;

  @override
  int get hashCode => Object.hash(kind, at, stayFailed);
}

/// A message on the current screen; each names the cause and the next step (01 5.6).
enum ConsoleNotice {
  /// A refused password login.
  loginFailed,

  /// A cancelled or refused passkey.
  passkeyFailed,

  /// An OIDC login the server or the login service refused.
  oidcFailed,

  /// An OIDC login cancelled at the login service.
  oidcCancelled,

  /// An OIDC callback without its stored flow, or an expired flow.
  oidcExpired,

  /// No answer from the server, or a server error.
  unavailable,

  /// A refused step-up.
  stepUpFailed,
}

/// A login provider of `getDiscovery` as the views need it.
class ConsoleProvider {
  /// Creates the provider.
  const ConsoleProvider({
    required this.id,
    required this.kind,
    required this.name,
  });

  /// `auth_providers[].id`.
  final String id;

  /// The kind of the provider.
  final ConsoleProviderKind kind;

  /// The name the button shows.
  final String name;
}

/// The kinds of login providers the console offers a button for.
enum ConsoleProviderKind {
  /// OIDC: the tab goes to the login service.
  oidc,

  /// A trusted reverse proxy: login without input.
  trustedHeader,
}

/// The step-up methods of `step_up_methods_available`.
enum StepUpMethod {
  /// WebAuthn passkey with user verification.
  passkey,

  /// New OIDC login.
  oidcReauth,

  /// Password with TOTP.
  passwordTotp,
}

/// The state machine of the console. One instance per page load; the browser keeps only the
/// cookie, which the console never reads (08 7.5).
///
/// The place the console shows lives in a [ConsoleLocation]; what must not outlive the session
/// (the terminal's pinned host keys) is the composition root's [onSessionEnd], so this layer
/// knows no terminal (issue 1680).
class ConsoleController extends ChangeNotifier {
  /// Creates the controller for [environment]; [random] draws the PKCE verifiers (a secure
  /// source unless a test passes one); [onSessionEnd] deletes what must not outlive the session
  /// before E7 and when the start finds no session (the terminal's pins, ADR 0070 item 3);
  /// [config] gives the timeouts of the HTTP client (`client.http_connect_timeout`,
  /// `client.http_receive_timeout`; the defaults of the configuration when null); [clock] is the
  /// time of the warning before the session ends (a test passes a fake).
  ConsoleController(
    this.environment, {
    Random? random,
    this.onSessionEnd,
    AppConfig? config,
    DateTime Function()? clock,
  }) : _random = random ?? Random.secure(),
       _clock = clock ?? DateTime.now {
    final settings = config ?? AppConfig.defaults();
    actionStepUp = ConsoleActionStepUp(
      api: () => api,
      passkeys: environment.passkeys,
      methods: () => _methodsOf(session),
      oidcProviders: () => [
        for (final p in providers)
          if (p.kind == ConsoleProviderKind.oidc) p,
      ],
      prompt: () => stepUpPrompt,
      onOidc: stepUpWithOidc,
      onConfirmed: _readAfterActionStepUp,
    );
    api = createConsoleApiClient(
      origin: environment.origin,
      onUnauthorized: _onUnauthorized,
      interceptors: [
        _ActivityInterceptor(_onActivity),
        ConsoleStepUpInterceptor(
          dio: () => api.dio,
          stepUp: actionStepUp.confirm,
          active: () => _state is ConsoleSignedIn,
          viewEnded: _storedViewEnded,
        ),
      ],
      adapter: environment.adapter,
      connectTimeout: settings.httpConnectTimeout,
      receiveTimeout: settings.httpReceiveTimeout,
    );
    // A tab that becomes visible again reads its session: a logout or another person's login
    // in another tab of the browser changed the cookie the requests of this tab send.
    _visibility = environment.visibility?.changes.listen((hidden) {
      if (!hidden && _state is ConsoleSignedIn) unawaited(_readQuietly());
    });
  }

  /// The browser ports and the origin.
  final ConsoleEnvironment environment;

  /// The generated API over the console's HTTP factory.
  late final ApiClient api;

  /// The step-up of an administration action (brief M6-04 Design note 2).
  late final ConsoleActionStepUp actionStepUp;

  /// Deletes what must not outlive the session (the terminal's pinned host keys, brief M6-18
  /// Design note 3); runs before E7 and when the start finds no session. A failure or a
  /// deletion that never ends does not keep E7 away for longer than the store allows
  /// (`IndexedDbPinDatabase`).
  final Future<void> Function()? onSessionEnd;

  /// The dialog of the action step-up; the app sets it once its navigator exists, and without
  /// it an action that needs a step-up is cancelled.
  ConsoleStepUpPrompt? stepUpPrompt;

  /// The warning before the session ends, or null (WCAG 2.2.1, #694). Its own listenable, so a
  /// change rebuilds only the banner and never the page with its open forms.
  final ValueNotifier<SessionEndWarning?> sessionWarning = ValueNotifier(null);

  final Random _random;
  final DateTime Function() _clock;
  DateTime? _lastActivity;
  Timer? _warningTimer;
  bool _disposed = false;
  StreamSubscription<bool>? _visibility;
  bool _started = false;
  bool _ending = false;
  Future<void>? _confirming;
  ConsoleState _state = const ConsoleStarting();
  final ConsoleLocation _location = ConsoleLocation();

  /// The public instance metadata, null until the start read it.
  Discovery? discovery;

  /// The message of the current screen, or null.
  ConsoleNotice? notice;

  /// How the last link from the page "Sign-in" ended when it came back by redirect, with the
  /// name of its login service; the page shows it once ([takeLinkResult], V1-14).
  ({IdentityLinkOutcome outcome, String provider})? _linkResult;

  /// Whether a request of the current screen is running.
  bool busy = false;

  /// The current state.
  ConsoleState get state => _state;

  /// The page the browser shows for the state: the login, the step-up, E7 or the administration
  /// page the person chose; null while starting on a path outside the table.
  ConsolePage? get page => switch (_state) {
    ConsoleStarting() ||
    ConsoleUnavailable() ||
    ConsoleOutdated() => _location.initial,
    // The public status page shows in every other state, signed in or not (M7-21).
    _ when _location.public => ConsolePage.publicStatus,
    ConsoleSignedOut() => ConsolePage.login,
    ConsoleNeedsStepUp() => ConsolePage.stepUp,
    ConsoleLoggedOut() => ConsolePage.loggedOut,
    ConsoleSignedIn() => _location.route.page,
  };

  /// The place of the administration the signed-in console shows (brief M6-04 Design note 1).
  ConsoleRoute get route => _location.route;

  /// The session of the current state, or null without one.
  ConsoleSession? get session => switch (_state) {
    ConsoleSignedIn(:final session) ||
    ConsoleNeedsStepUp(:final session) => session,
    _ => null,
  };

  /// The path the browser shows for the current page and place, relative to the console base.
  String? get path => switch (_state) {
    _ when _location.public => ConsolePage.publicStatus.path,
    ConsoleSignedIn() => _location.route.path,
    _ => page?.path,
  };

  /// The login providers of discovery the console offers a button for.
  List<ConsoleProvider> get providers => [
    for (final p in discovery?.authProviders ?? BuiltList<AuthProviderInfo>())
      if (p.kind == IdentityProviderKind.oidc)
        ConsoleProvider(id: p.id, kind: ConsoleProviderKind.oidc, name: p.name)
      else if (p.kind == IdentityProviderKind.trustedHeader)
        ConsoleProvider(
          id: p.id,
          kind: ConsoleProviderKind.trustedHeader,
          name: p.name,
        ),
  ];

  /// Whether a `local` driver is active (passkey login).
  bool get localEnabled =>
      discovery?.authProviders.any(
        (p) => p.kind == IdentityProviderKind.local,
      ) ??
      false;

  /// Whether the password login is on.
  bool get passwordEnabled =>
      localEnabled && (discovery?.localPasswordEnabled ?? false);

  /// The step-up methods of the session of any state (`step_up_methods_available`), in the
  /// order of 08 7.5; empty without a session. The terminal's passkey step-up reads it.
  List<StepUpMethod> get sessionStepUpMethods => _methodsOf(session);

  /// The step-up methods of the current session, in the order of 08 7.5.
  List<StepUpMethod> get stepUpMethods {
    final s = _state;
    if (s is! ConsoleNeedsStepUp) return const [];
    return _methodsOf(s.session);
  }

  static List<StepUpMethod> _methodsOf(ConsoleSession? session) {
    if (session == null) return const [];
    final available = session.stepUpMethodsAvailable;
    return [
      if (available.contains(ConsoleSessionStepUpMethodsAvailableEnum.passkey))
        StepUpMethod.passkey,
      if (available.contains(
        ConsoleSessionStepUpMethodsAvailableEnum.oidcReauth,
      ))
        StepUpMethod.oidcReauth,
      if (available.contains(
        ConsoleSessionStepUpMethodsAvailableEnum.passwordTotp,
      ))
        StepUpMethod.passwordTotp,
    ];
  }

  /// Starts the console at [location], the path below `/console` with its query. Reads
  /// discovery and `version.json` and stops on a version mismatch; completes an OIDC callback;
  /// otherwise reads the session (`401` leads to the login). Runs once; later calls do nothing.
  Future<void> start(Uri location) async {
    if (_started) return;
    _started = true;
    _location.start(ConsoleRoute.parse(location.path));
    final requested = _location.initial;
    try {
      final d = (await api.getDiscoveryApi().getDiscovery()).data!;
      final built = await readBuiltSpecVersion(
        environment.origin,
        adapter: environment.adapter,
      );
      discovery = d;
      if (!versionsMatch(built: built, server: d.specVersion)) {
        _set(const ConsoleOutdated());
        return;
      }
    } on DioException {
      _set(const ConsoleUnavailable());
      return;
    }
    final query = location.queryParameters;
    if (requested == ConsolePage.loginCallback) {
      await _completeOidcLogin(query);
      return;
    }
    // A stored view whose end passed while the tab was closed answers the first request with
    // 401 step_up_required and ends it (07 9.2); the session itself is valid, so read again.
    await _loadSession(again: true);
    if (requested == ConsolePage.stepUpCallback) {
      await _completeStepUpOidc(query);
    }
    if (requested == ConsolePage.signInCallback) {
      await _completeLink(query);
    }
  }

  /// Takes the result of the last link that came back by redirect, once; null without one.
  ({IdentityLinkOutcome outcome, String provider})? takeLinkResult() {
    final r = _linkResult;
    _linkResult = null;
    return r;
  }

  /// Links a further identity at [provider] (`beginIdentityLink`, 08 3.3; V1-14): the tab goes
  /// to the login service and comes back on `/console/sign-in/callback`, where [start]
  /// completes the link. The step-up of `identity.link` is the action step-up. An answer of the
  /// server throws [SelfActionFailed]; a cancelled step-up throws its own error.
  Future<IdentityLinkOutcome> linkIdentity(SignInProvider provider) async {
    final pkce = PkcePair.generate(_random);
    final OidcBeginResponse begun;
    try {
      begun = (await api.getMeApi().beginIdentityLink(
        identityLinkBegin: IdentityLinkBegin(
          (b) => b
            ..providerId = provider.id
            ..appRedirectUri = _redirect(ConsolePage.signInCallback)
            ..clientChallenge = pkce.challenge,
        ),
      )).data!;
    } on DioException catch (e) {
      final cause = e.error;
      if (cause is AuthException) throw cause;
      final response = e.response;
      throw SelfActionFailed(
        ApiProblem.of(e) ??
            (response == null ? null : ApiProblem.fromResponse(response)),
      );
    }
    environment.flowStore.write(
      '${oidcFlowKey(OidcFlowKind.link, begun.loginAttemptId)}.provider',
      provider.name,
    );
    _redirectTo(OidcFlowKind.link, begun, pkce);
    return IdentityLinkOutcome.redirected;
  }

  /// Completes the link of the callback [query] and shows the page "Sign-in" with its result.
  Future<void> _completeLink(Map<String, String> query) async {
    final attempt = query['login_attempt_id'] ?? '';
    final nameKey = '${oidcFlowKey(OidcFlowKind.link, attempt)}.provider';
    final provider = environment.flowStore.read(nameKey) ?? '';
    environment.flowStore.delete(nameKey);
    final verifier = _takeVerifier(OidcFlowKind.link, query);
    if (_state is! ConsoleSignedIn) return;
    final code = query['login_code'];
    final error = query['error'];
    var outcome = IdentityLinkOutcome.failed;
    if (error == 'access_denied') {
      outcome = IdentityLinkOutcome.cancelled;
    } else if (error == null && verifier != null && code != null) {
      try {
        await api.getMeApi().completeIdentityLink(
          identityLinkComplete: IdentityLinkComplete(
            (b) => b
              ..loginCode = code
              ..clientVerifier = verifier,
          ),
        );
        outcome = IdentityLinkOutcome.linked;
      } on DioException {
        // A refused, expired or foreign identity: the page says the link was not made.
      }
    }
    // The page reads the result once when it mounts, so it shows only after the result is set.
    _linkResult = (outcome: outcome, provider: provider);
    _location.replace(ConsoleRoute.ofPage(ConsolePage.signIn));
    notifyListeners();
  }

  /// Reads discovery again, so the branding the console shows (product name, accent) follows a
  /// change the owner just made (brief M6-09 Design note 2; the console has no live updates).
  /// Without an answer the console keeps the discovery it has.
  Future<void> refreshDiscovery() async {
    try {
      discovery = (await api.getDiscoveryApi().getDiscovery()).data!;
      notifyListeners();
    } on DioException {
      // The next start reads it again.
    }
  }

  /// Shows [page] at its first place when the person may see it: an administration page only
  /// with a step-up.
  void open(ConsolePage page) => openRoute(ConsoleRoute.ofPage(page));

  /// Shows the place [to] when the person may see it (an administration page only with a
  /// step-up); the same place again changes nothing.
  void openRoute(ConsoleRoute to) {
    // Leaving the public status page shows the page of the state again.
    if (_location.open(to, administration: _state is ConsoleSignedIn)) {
      notifyListeners();
    }
  }

  /// Shows the public status page (`getPublicStatus`, brief M7-21), which needs no login.
  void openPublicStatus() {
    if (_location.showPublic()) notifyListeners();
  }

  /// Leaves the public status page for the page of the current state (the login when signed
  /// out).
  void leavePublicStatus() {
    if (_location.leavePublic()) notifyListeners();
  }

  /// Shows the place [location] of the administration, on the page of its section.
  void openAdmin(AdminLocation location) =>
      openRoute(ConsoleRoute.forAdmin(location));

  /// Reads the session again; a `401` moves to E7 through the interceptor, and a read without an
  /// answer (no connection, a server error) throws its `DioException` for the caller to show.
  ///
  /// [afterViewEnd] is for the end of a stored view by its time: the server answers the first
  /// request after the end with `401 step_up_required` (07 9.2), so this read leaves that answer
  /// to itself and reads once more instead of starting a step-up.
  Future<void> refreshSession({bool afterViewEnd = false}) =>
      _loadSession(own: afterViewEnd, again: afterViewEnd);

  /// "Stay signed in" of the warning before the idle end: reads the session, which the server
  /// counts as activity (08 7.5), so the idle end moves and the warning goes; the page and its
  /// forms stay. A read without an answer keeps the warning and says so.
  Future<void> staySignedIn() async {
    try {
      await refreshSession();
    } on DioException {
      if (_disposed) return;
      final warning = sessionWarning.value;
      if (warning != null) {
        sessionWarning.value = SessionEndWarning(
          warning.kind,
          warning.at,
          stayFailed: true,
        );
      }
    }
  }

  /// Logs in with [provider]: OIDC sends the tab to the login service, a proxy provider logs in
  /// without input.
  Future<void> loginWithProvider(ConsoleProvider provider) => _run(
    () async {
      if (provider.kind == ConsoleProviderKind.trustedHeader) {
        final r = await api.getAuthApi().loginWithTrustedHeader(
          trustedHeaderLoginRequest: TrustedHeaderLoginRequest(
            (b) => b.client = LoginClient.console,
          ),
        );
        _applySession(r.data!);
        return;
      }
      final pkce = PkcePair.generate(_random);
      final r = await api.getAuthApi().beginOidcLogin(
        oidcBeginRequest: OidcBeginRequest(
          (b) => b
            ..client = LoginClient.console
            ..providerId = provider.id
            ..appRedirectUri = _redirect(ConsolePage.loginCallback)
            ..clientChallenge = pkce.challenge,
        ),
      );
      _redirectTo(OidcFlowKind.login, r.data!, pkce);
    },
    refused: provider.kind == ConsoleProviderKind.oidc
        ? ConsoleNotice.oidcFailed
        : ConsoleNotice.loginFailed,
  );

  /// Logs in with a passkey; an empty [loginName] lets the browser offer discoverable passkeys.
  Future<void> loginWithPasskey(String loginName) => _run(() async {
    final name = loginName.trim();
    final auth = api.getAuthApi();
    final begin = (await auth.beginPasskeyLogin(
      passkeyLoginBeginRequest: PasskeyLoginBeginRequest((b) {
        if (name.isNotEmpty) b.loginName = name;
      }),
    )).data!;
    final credential = await environment.passkeys.get(_plain(begin.publicKey));
    final r = await auth.completePasskeyLogin(
      passkeyLoginCompleteRequest: PasskeyLoginCompleteRequest(
        (b) => b
          ..client = LoginClient.console
          ..challengeId = begin.challengeId
          ..credential.replace(_json(credential)),
      ),
    );
    _applySession(r.data!);
  }, refused: ConsoleNotice.passkeyFailed);

  /// Logs in with login name, password and the TOTP one-time code.
  Future<void> loginWithPassword(
    String loginName,
    String password,
    String code,
  ) => _run(() async {
    final r = await api.getAuthApi().loginWithPassword(
      passwordLoginRequest: PasswordLoginRequest(
        (b) => b
          ..client = LoginClient.console
          ..loginName = loginName.trim()
          ..password = password
          ..totpCode = code.trim(),
      ),
    );
    _applySession(r.data!);
  }, refused: ConsoleNotice.loginFailed);

  /// Step-up with a passkey over a fresh challenge (`createStepUpChallenge`,
  /// `completeStepUpWithPasskey`).
  Future<void> stepUpWithPasskey() => _run(() async {
    final auth = api.getAuthApi();
    final challenge = (await auth.createStepUpChallenge()).data!;
    final options = challenge.passkeyOptions;
    if (options == null) throw const PasskeyCancelled();
    final credential = await environment.passkeys.get(_plain(options));
    await auth.completeStepUpWithPasskey(
      stepUpPasskeyRequest: StepUpPasskeyRequest(
        (b) => b
          ..challengeId = challenge.challengeId
          ..credential.replace(_json(credential)),
      ),
    );
    await _loadSession();
  }, refused: ConsoleNotice.stepUpFailed);

  /// Step-up with a new OIDC login at [provider]; the tab goes to the login service and comes
  /// back on `/console/step-up/callback`.
  Future<void> stepUpWithOidc(ConsoleProvider provider) => _run(() async {
    final auth = api.getAuthApi();
    final challenge = (await auth.createStepUpChallenge()).data!;
    final pkce = PkcePair.generate(_random);
    final r = await auth.beginStepUpOidcReauth(
      stepUpOidcBeginRequest: StepUpOidcBeginRequest(
        (b) => b
          ..challengeId = challenge.challengeId
          ..providerId = provider.id
          ..appRedirectUri = _redirect(ConsolePage.stepUpCallback)
          ..clientChallenge = pkce.challenge,
      ),
    );
    _redirectTo(OidcFlowKind.stepUp, r.data!, pkce);
  }, refused: ConsoleNotice.stepUpFailed);

  /// Step-up with password and TOTP code.
  Future<void> stepUpWithPassword(String password, String code) =>
      _run(() async {
        final auth = api.getAuthApi();
        final challenge = (await auth.createStepUpChallenge()).data!;
        await auth.stepUpWithPassword(
          stepUpPasswordRequest: StepUpPasswordRequest(
            (b) => b
              ..challengeId = challenge.challengeId
              ..password = password
              ..totpCode = code.trim(),
          ),
        );
        await _loadSession();
      }, refused: ConsoleNotice.stepUpFailed);

  /// Ends the session (`logout`), deletes the terminal's pins and shows E7; the server clears
  /// the cookie.
  Future<void> logout() => _run(
    () => _endSession(api.getAuthApi().logout),
    refused: ConsoleNotice.unavailable,
  );

  /// From E7 back to E2.
  void logInAgain() => _set(const ConsoleSignedOut());

  /// Reloads the page (after a version mismatch or a failed start).
  void reload() => environment.navigation.reload();

  Future<void> _completeOidcLogin(Map<String, String> query) async {
    final verifier = _takeVerifier(OidcFlowKind.login, query);
    _set(const ConsoleSignedOut());
    final error = query['error'];
    final code = query['login_code'];
    if (error != null) {
      _notify(switch (error) {
        'access_denied' => ConsoleNotice.oidcCancelled,
        'flow_expired' => ConsoleNotice.oidcExpired,
        _ => ConsoleNotice.oidcFailed,
      });
      return;
    }
    if (verifier == null || code == null) {
      _notify(ConsoleNotice.oidcExpired);
      return;
    }
    await _run(() async {
      final r = await api.getAuthApi().completeOidcLogin(
        oidcCompleteRequest: OidcCompleteRequest(
          (b) => b
            ..client = LoginClient.console
            ..loginCode = code
            ..clientVerifier = verifier,
        ),
      );
      _applySession(r.data!);
    }, refused: ConsoleNotice.oidcFailed);
  }

  Future<void> _completeStepUpOidc(Map<String, String> query) async {
    final verifier = _takeVerifier(OidcFlowKind.stepUp, query);
    // Also a signed-in console: the OIDC re-login of an action step-up (M6-04) returns to a
    // session that had its first step-up already.
    if (_state is! ConsoleNeedsStepUp && _state is! ConsoleSignedIn) return;
    final code = query['login_code'];
    if (query['error'] != null || verifier == null || code == null) {
      _notify(ConsoleNotice.stepUpFailed);
      return;
    }
    await _run(() async {
      await api.getAuthApi().completeStepUpOidcReauth(
        identityLinkComplete: IdentityLinkComplete(
          (b) => b
            ..loginCode = code
            ..clientVerifier = verifier,
        ),
      );
      await _loadSession();
    }, refused: ConsoleNotice.stepUpFailed);
  }

  /// Reads and deletes the stored verifier of the flow of the callback [query]; the entry is
  /// gone after every callback, successful or not.
  String? _takeVerifier(OidcFlowKind kind, Map<String, String> query) {
    final attempt = query['login_attempt_id'];
    if (attempt == null || attempt.isEmpty) return null;
    final key = oidcFlowKey(kind, attempt);
    final verifier = environment.flowStore.read(key);
    environment.flowStore.delete(key);
    return verifier;
  }

  /// Stores the verifier right before the tab leaves for the login service.
  void _redirectTo(OidcFlowKind kind, OidcBeginResponse begin, PkcePair pkce) {
    environment.flowStore.write(
      oidcFlowKey(kind, begin.loginAttemptId),
      pkce.verifier,
    );
    environment.navigation.assign(Uri.parse(begin.authorizationUrl));
  }

  String _redirect(ConsolePage page) =>
      environment.origin.replace(path: page.fullPath).toString();

  /// Reads the session after the step-up of an action; the request of the action repeats either
  /// way, so a read without an answer changes nothing here.
  Future<void> _readAfterActionStepUp() => _readQuietly(own: true);

  /// Reads the session and leaves a failure without an answer to the next read.
  Future<void> _readQuietly({bool own = false}) async {
    try {
      await _loadSession(own: own);
    } on DioException {
      // The session stays as it was read last; the next request or read shows the failure.
    }
  }

  /// Whether a `step_up_required` answer came from the end of the stored view rather than from
  /// an action that needs a step-up (07 9.2): with a stored view the session is read again, and
  /// the view is gone after the read. The browser's clock decides nothing.
  Future<bool> _storedViewEnded() async {
    if (session?.viewAs == null) return false;
    await _readQuietly(own: true);
    return _state is ConsoleSignedIn && session?.viewAs == null;
  }

  /// Reads the session. At the start a failure decides the screen (the login after a `401`,
  /// "unavailable" otherwise); later a `401` leads to E7 through the interceptor, and any other
  /// failure reaches the caller, who shows it.
  Future<void> _loadSession({bool own = false, bool again = false}) async {
    try {
      _applySession(
        (await api.getAuthApi().getConsoleSession(
          extra: own ? const {consoleNoStepUpExtra: true} : null,
        )).data!,
      );
    } on DioException catch (e) {
      final code = e.response == null
          ? null
          : ApiProblem.fromResponse(e.response!).code;
      if (again && code == 'step_up_required') {
        return _loadSession(own: true);
      }
      if (_state is ConsoleStarting) {
        if (e.response?.statusCode == 401) {
          // No session in this browser: one that expired while no tab was open leaves no pins
          // behind either (ADR 0070 item 3).
          await _clearOnEnd();
          _set(const ConsoleSignedOut());
        } else {
          _set(const ConsoleUnavailable());
        }
        return;
      }
      // A cancelled step-up of the read is the person's choice, not a failure to show.
      if (e.response?.statusCode != 401 && e.error is! StepUpCancelled) {
        rethrow;
      }
    }
  }

  void _applySession(ConsoleSession session) => _set(
    session.stepUpAt == null
        ? ConsoleNeedsStepUp(session)
        : ConsoleSignedIn(session),
  );

  /// A `401` of any call: during a session every code but `step_up_required` goes to E7 with
  /// the reason; before a session (login forms, the start) it changes nothing, the caller shows
  /// its own message. `step_up_required` of a signed-in console is the action's step-up (the
  /// adapter of [actionStepUp] runs it and repeats the request, brief M6-04 Design note 2); on
  /// the step-up screen it changes nothing either.
  ///
  /// The terminal's pins are deleted before E7 shows, as at the logout (ADR 0070 item 3).
  ///
  /// `unauthenticated` (an unknown cookie value) first reads the session once
  /// ([_confirmUnauthenticated]): a request that was under way while a step-up rotated the
  /// cookie carried the old value, and the new one still holds the session (issue 1545).
  void _onUnauthorized(ApiProblem problem) {
    final current = session;
    if (current == null || problem.code == 'step_up_required') return;
    if (problem.code == 'unauthenticated') {
      _confirming ??= _confirmUnauthenticated().whenComplete(
        () => _confirming = null,
      );
      return;
    }
    unawaited(_endSession(null, reasonCode: problem.code));
  }

  /// Reads the session once after an `unauthenticated` answer: a session keeps the console as
  /// it is read (the request that failed shows its own failure), a `401` or no answer leads to
  /// E7 with the code of the read, `unauthenticated` without one. Further `unauthenticated`
  /// answers while the read runs wait for it.
  Future<void> _confirmUnauthenticated() async {
    var code = 'unauthenticated';
    try {
      _applySession(
        (await api.getAuthApi().getConsoleSession(
          extra: const {consoleNoStepUpExtra: true},
        )).data!,
      );
      return;
    } on DioException catch (e) {
      final response = e.response;
      if (response != null && response.statusCode == 401) {
        code = ApiProblem.fromResponse(response).code;
      }
      // A stored view that ended answers step_up_required; the session itself holds.
      if (code == 'step_up_required') {
        await _readQuietly(own: true);
        return;
      }
    }
    if (session == null) return;
    await _endSession(null, reasonCode: code);
  }

  /// Ends the session of the tab: runs [request] (the logout) when given, deletes the pinned
  /// host keys of the terminal and only then shows E7, so no pin outlives the session
  /// (R-CL-15). A deletion the browser refuses still shows E7: the session is over on the
  /// server either way, and a pin in the console protects nothing against the server (24 5.1).
  /// While one end runs, a second (another `401` of the same end) changes nothing.
  Future<void> _endSession(
    Future<Object?> Function()? request, {
    String? reasonCode,
  }) async {
    if (_ending) return;
    if (request != null) await request();
    _ending = true;
    try {
      await _clearOnEnd();
    } finally {
      _ending = false;
    }
    _set(ConsoleLoggedOut(reasonCode: reasonCode));
  }

  /// Runs [onSessionEnd]; a failure shows nothing (the store is gone or blocked), the next
  /// screen follows regardless.
  Future<void> _clearOnEnd() async {
    try {
      await onSessionEnd?.call();
    } on Object {
      // E7 or the login shows regardless.
    }
  }

  /// Runs [action] as the request of the current screen: busy while it runs, then the notice of
  /// its failure ([refused] for a refusal by the server or a passkey, unavailable without an
  /// answer or on a server error).
  Future<void> _run(
    Future<void> Function() action, {
    required ConsoleNotice refused,
  }) async {
    busy = true;
    notice = null;
    notifyListeners();
    try {
      await action();
    } on DioException catch (e) {
      final status = e.response?.statusCode;
      notice = status == null || status >= 500
          ? ConsoleNotice.unavailable
          : refused;
    } on PasskeyCancelled {
      notice = refused;
    } on FormatException {
      notice = refused;
    } finally {
      busy = false;
      notifyListeners();
    }
  }

  @override
  void dispose() {
    unawaited(_visibility?.cancel());
    _disposed = true;
    _warningTimer?.cancel();
    sessionWarning.dispose();
    super.dispose();
  }

  void _set(ConsoleState state) {
    // E7 ends the session: the next login in this tab starts at the first page, not at a place
    // of the person who logged out (brief M6-04, D-M6-04-3).
    if (state is ConsoleLoggedOut) _location.reset();
    _state = state;
    notice = null;
    _scheduleWarning();
    notifyListeners();
  }

  /// A request the server answered (any status below 500 but `401`): it counts as activity of
  /// the session (08 7.5), so the idle end moves.
  void _onActivity() {
    _lastActivity = _clock();
    _scheduleWarning();
  }

  /// Plans the warning before the next end of the session: the idle end
  /// (`idle_timeout_seconds` after the last answered request) or `expires_at`, whichever comes
  /// first, [sessionEndWarningLead] before it (half of the idle timeout when that is shorter).
  /// An `expires_at` that has passed by the console's clock is left to the server's `401`.
  void _scheduleWarning() {
    _warningTimer?.cancel();
    _warningTimer = null;
    // An answer may arrive after the page is gone.
    if (_disposed) return;
    final s = session;
    final last = _lastActivity;
    if (s == null || last == null) {
      sessionWarning.value = null;
      return;
    }
    final now = _clock();
    final idle = Duration(seconds: s.idleTimeoutSeconds);
    var kind = SessionEndKind.idle;
    var end = last.add(idle);
    final halfIdle = idle ~/ 2;
    var lead = halfIdle < sessionEndWarningLead
        ? halfIdle
        : sessionEndWarningLead;
    final expires = s.expiresAt;
    if (expires.isAfter(now) && !expires.isAfter(end)) {
      kind = SessionEndKind.maxAge;
      end = expires;
      lead = sessionEndWarningLead;
    }
    final warnIn = end.subtract(lead).difference(now);
    if (warnIn <= Duration.zero) {
      _warn(kind, end);
      return;
    }
    sessionWarning.value = null;
    _warningTimer = Timer(warnIn, () => _warn(kind, end));
  }

  void _warn(SessionEndKind kind, DateTime end) {
    final current = sessionWarning.value;
    if (current?.kind == kind && current?.at == end) return;
    sessionWarning.value = SessionEndWarning(kind, end);
  }

  void _notify(ConsoleNotice value) {
    notice = value;
    notifyListeners();
  }

  static BuiltMap<String, JsonObject?> _json(Map<String, Object?> map) =>
      BuiltMap<String, JsonObject?>({
        for (final e in map.entries)
          e.key: e.value == null ? null : JsonObject(e.value),
      });

  static Map<String, Object?> _plain(BuiltMap<String, JsonObject?> map) => {
    for (final e in map.entries) e.key: e.value?.value,
  };
}

/// Reports every request the server answered, except a `401` and a server error (which a proxy
/// may have sent without asking the server), as activity of the session.
final class _ActivityInterceptor extends Interceptor {
  _ActivityInterceptor(this._onActivity);

  final void Function() _onActivity;

  @override
  void onResponse(
    Response<dynamic> response,
    ResponseInterceptorHandler handler,
  ) {
    _onActivity();
    handler.next(response);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    final status = err.response?.statusCode;
    if (status != null && status != 401 && status < 500) _onActivity();
    handler.next(err);
  }
}
