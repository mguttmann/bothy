// SPDX-License-Identifier: Apache-2.0

/// The REST side of the fake server (brief M4-17 Design note 3): routing by the paths of
/// `docs/api/openapi.yaml`, token and DPoP checks, `Idempotency-Key`, faults and the contract
/// check of every request and response. The handlers live in `rest/`, one file per operation
/// group, and register through [RestFake.handle].
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

import 'dpop_verifier.dart';
import 'faults.dart';
import 'schema_validator.dart';
import 'world.dart';

/// One REST request as a handler sees it, after routing, token and proof checks.
final class FakeRequest {
  /// Creates the request.
  FakeRequest({
    required this.operationId,
    required this.method,
    required this.uri,
    required this.pathParams,
    required this.headers,
    required this.body,
    required this.world,
    required this.baseUri,
    this.session,
    this.proofJkt,
    this.bytes,
  });

  /// The `operationId` of the route.
  final String operationId;

  /// The HTTP method in upper case.
  final String method;

  /// The request URI as received.
  final Uri uri;

  /// The path parameters by name (`thread_id`, ...), decoded.
  final Map<String, String> pathParams;

  /// The headers, names in lower case.
  final Map<String, String> headers;

  /// The decoded JSON body, or null.
  final Object? body;

  /// The world.
  final FakeWorld world;

  /// The address of the fake (`http://127.0.0.1:<port>`).
  final Uri baseUri;

  /// The session of the access token of a secured operation.
  final FakeSession? session;

  /// The thumbprint of the DPoP proof's key, when the request carried a valid proof.
  final String? proofJkt;

  /// The raw body of an `application/octet-stream` request (`uploadPart`), or null.
  final Uint8List? bytes;

  /// The person of [session]; throws a [StateError] for an unsecured operation.
  FakePerson get person =>
      world.people[session?.userId] ?? (throw StateError('no session'));

  /// The body as a JSON object (empty without a body).
  JsonMap get json => body is JsonMap ? body! as JsonMap : const {};

  /// The query parameter [name], or null.
  String? query(String name) => uri.queryParameters[name];

  /// The path parameter [name]; throws when the route has none.
  String param(String name) => pathParams[name]!;
}

/// The answer of a handler.
final class FakeResponse {
  /// A response with [status], a JSON [body] (none when null) and extra [headers].
  const FakeResponse(this.status, [this.body, this.headers = const {}])
    : bytes = null,
      _contentType = null;

  /// A response with the binary [bytes] of [contentType] (an `image/*` download such as
  /// `getBrandingLogo`, a file of `downloadFile`); the contract check sees no JSON body.
  /// [status] is `200` unless a range gives `206`; [headers] adds `ETag`, `Repr-Digest` and
  /// the like.
  const FakeResponse.bytes(
    List<int> this.bytes, {
    required String this._contentType,
    this.status = 200,
    this.headers = const {},
  }) : body = null;

  /// `204 No Content`.
  const FakeResponse.noContent() : this(204);

  /// [response] with the [extra] headers added.
  FakeResponse._withHeaders(FakeResponse response, Map<String, String> extra)
    : status = response.status,
      body = response.body,
      headers = {...response.headers, ...extra},
      bytes = response.bytes,
      _contentType = response._contentType;

  /// The HTTP status.
  final int status;

  /// The JSON body, or null.
  final Object? body;

  /// Extra headers.
  final Map<String, String> headers;

  /// The binary body of [FakeResponse.bytes], or null.
  final List<int>? bytes;

  final String? _contentType;
}

/// Handles one operation; throw [FakeProblem] for a problem answer.
typedef FakeHandler = FutureOr<FakeResponse> Function(FakeRequest request);

/// Thrown by a handler that plays a server of an older version without the operation: the
/// request is answered as an unknown path (`404 not_found`), outside the contract of the
/// operation, as the router of such a server does.
final class FakeUnknownRoute implements Exception {
  /// Creates the signal.
  const FakeUnknownRoute();
}

/// The `4xx` statuses the real server answers for an operation although `docs/api/openapi.yaml`
/// does not list them, so the contract check of the fake accepts them there (a gap of the
/// contract, not of the fake). Each entry names the server rule; `contract_test.dart` fails
/// once the contract lists the status, so the entry is removed then.
const Map<String, Set<int>> undocumentedServerStatuses = {
  // identity/app/owners.go `AddOwner`: an unknown person is `404 not_found`
  // (`checkThenFound`).
  'addOwner': {404},
  // runs/app/cancel.go: an ended run cannot be cancelled, `409 invalid_state_transition`.
  'cancelRun': {409},
  // authz/resolvei1.go: an ID of `resolve_i1` without an agents row is `404 not_found`, and
  // so is an unknown target (10 11).
  'createGrant': {404},
  // identity/app/devices.go `Register`: a device ID or a key the server knows from another
  // registration is `409 conflict`, also when that one is revoked.
  'loginWithPassword': {409},
  // identity/app/pairing.go `approvePairingWrite`: it registers the device by the same rule.
  'approvePairing': {409},
};

/// One request as the fake answered it, for assertions.
final class FakeRequestRecord {
  /// Creates the record.
  const FakeRequestRecord({
    required this.operationId,
    required this.method,
    required this.path,
    required this.status,
    required this.body,
    required this.headers,
  });

  /// The operation, or `unknown`.
  final String operationId;

  /// The HTTP method.
  final String method;

  /// The path below the origin.
  final String path;

  /// The status sent; `0` when the response was dropped.
  final int status;

  /// The decoded request body.
  final Object? body;

  /// The request headers, names in lower case.
  final Map<String, String> headers;
}

class _Route {
  _Route(this.op, this.pattern, this.names);

  final ContractOperation op;
  final RegExp pattern;
  final List<String> names;
}

/// Operations a waiting device may use (08 5.2): everything else ends with
/// `403 device_pending`.
const Set<String> _pendingAllowed = {'getMe', 'getDevice', 'logout'};

/// Serves `/api/v1/` on the fake server.
///
/// Every secured operation needs `Authorization: DPoP <token>` of a known session and a valid
/// proof bound to its key (08 7.3); proofs without the current or the previous nonce get
/// `401 use_dpop_nonce` with a `DPoP-Nonce` header. A waiting device gets
/// `403 device_pending` outside the allowed operations. Writes with `Idempotency-Key` repeat
/// their stored answer (04 5.2). Faults of the [FaultPlan] apply after the checks.
final class RestFake {
  /// Creates the REST side.
  RestFake({
    required this.world,
    required this.contract,
    required this.verifier,
    required this.faults,
  }) {
    for (final op in contract.operations) {
      final names = <String>[];
      final source = op.path.replaceAllMapped(RegExp(r'\{([a-z_]+)\}'), (m) {
        names.add(m[1]!);
        return '([^/]+)';
      });
      _routes.add(_Route(op, RegExp('^/api/v1$source\$'), names));
    }
    // A literal segment wins over a parameter (`/me/devices/pairings` before
    // `/me/devices/{device_id}`).
    _routes.sort((a, b) => a.names.length.compareTo(b.names.length));
  }

  /// The world.
  final FakeWorld world;

  /// The API documents.
  final ContractSchemas contract;

  /// The DPoP check.
  final DpopVerifier verifier;

  /// The faults.
  final FaultPlan faults;

  final List<_Route> _routes = [];
  final Map<String, FakeHandler> _handlers = {};

  /// Operations whose successful answer carries a one-time secret: a replay of the same
  /// `Idempotency-Key` answers `409 conflict` with `reason: one_time_secret` (06 7).
  final Set<String> oneTimeSecrets = {};

  /// Every request answered, in order.
  final List<FakeRequestRecord> requests = [];

  /// Contract violations of requests and responses, as text with the pointer.
  final List<String> violations = [];

  /// Registers [handler] for [operationId], replacing an earlier one (Design note 3: later
  /// tickets add operations this way). Throws an [ArgumentError] for an operation that is not
  /// in `openapi.yaml`.
  void handle(String operationId, FakeHandler handler) {
    contract.operation(operationId);
    _handlers[operationId] = handler;
  }

  /// The operations with a handler.
  Set<String> get handled => Set.unmodifiable(_handlers.keys);

  /// Serves [request]; [baseUri] is the address of the fake.
  Future<void> serve(HttpRequest request, Uri baseUri) async {
    final method = request.method.toUpperCase();
    final path = request.uri.path;
    final headers = <String, String>{};
    request.headers.forEach(
      (name, values) => headers[name.toLowerCase()] = values.join(','),
    );
    final received = BytesBuilder(copy: false);
    await request.forEach(received.add);
    final rawBytes = received.takeBytes();
    // 12 3.2: a part is the raw bytes of `application/octet-stream`, never JSON.
    final binary =
        request.headers.contentType?.mimeType == 'application/octet-stream';
    final raw = binary ? '' : utf8.decode(rawBytes, allowMalformed: true);
    Object? body;
    if (raw.isNotEmpty) {
      try {
        body = jsonDecode(raw);
      } on FormatException {
        await _send(
          request,
          'unknown',
          method,
          path,
          null,
          headers,
          _problem(400, 'malformed_request'),
        );
        return;
      }
    }
    _Route? route;
    final params = <String, String>{};
    for (final r in _routes) {
      if (r.op.method != method) continue;
      final m = r.pattern.firstMatch(path);
      if (m == null) continue;
      route = r;
      for (var i = 0; i < r.names.length; i++) {
        params[r.names[i]] = Uri.decodeComponent(m[i + 1]!);
      }
      break;
    }
    if (route == null) {
      await _send(
        request,
        'unknown',
        method,
        path,
        body,
        headers,
        _problem(404, 'not_found'),
      );
      return;
    }
    final op = route.op.operationId;
    final handler = _handlers[op];
    if (handler == null) {
      await _send(
        request,
        op,
        method,
        path,
        body,
        headers,
        _problem(501, 'internal_error', detail: 'not implemented by the fake'),
      );
      return;
    }
    final htu = '${baseUri.origin}$path';
    FakeResponse response;
    FakeSession? session;
    String? jkt;
    var previousNonce = false;
    try {
      final ticket = _ticketSession(op, headers, request.uri);
      if (ticket != null) {
        (session, jkt) = ticket;
      } else {
        final auth = _authenticate(route.op, method, htu, headers);
        (session, jkt) = (auth.session, auth.jkt);
        previousNonce = auth.previousNonce;
      }
      final parameterViolations = contract.parameters(
        op,
        path: params,
        query: request.uri.queryParametersAll,
        headers: headers,
      );
      // As the server (M1-34): a missing required DPoP header is the `401` of a missing proof,
      // not a parameter error.
      if (parameterViolations.any(
        (v) => v.pointer == '#header/DPoP' && v.code == 'required',
      )) {
        throw _Unauthorized(_dpopProblem('invalid_dpop_proof'));
      }
      final requestViolations = [
        ...parameterViolations,
        ...contract.request(op, body),
      ];
      if (requestViolations.isNotEmpty) {
        violations.add('request $op: ${requestViolations.join('; ')}');
        throw FakeProblem(
          400,
          'validation_failed',
          errors: [
            for (final v in requestViolations)
              {'pointer': v.pointer, 'code': v.code},
          ],
        );
      }
      final fake = FakeRequest(
        operationId: op,
        method: method,
        uri: request.uri,
        pathParams: params,
        headers: headers,
        body: body,
        world: world,
        baseUri: baseUri,
        session: session,
        proofJkt: jkt,
        bytes: binary ? rawBytes : null,
      );
      final wait = faults.limit(op);
      final fault = wait == null ? faults.take(op) : null;
      if (wait != null) {
        // As the server: the seconds until one token is back, rounded up, at least 1.
        response = _problem(
          429,
          'rate_limited',
          retryAfter: wait < const Duration(seconds: 1)
              ? const Duration(seconds: 1)
              : wait,
        );
      } else if (fault is AnswerFault) {
        response = _problem(
          fault.status,
          fault.code,
          reason: fault.reason,
          retryAfter: fault.retryAfter,
        );
      } else {
        response = await _idempotent(fake, handler);
        if (fault is DelayFault) await Future<void>.delayed(fault.duration);
        if (fault is HoldFault) await faults.held();
        if (fault is DropResponseFault) {
          requests.add(
            FakeRequestRecord(
              operationId: op,
              method: method,
              path: path,
              status: 0,
              body: body,
              headers: headers,
            ),
          );
          final socket = await request.response.detachSocket(
            writeHeaders: false,
          );
          socket.destroy();
          return;
        }
      }
    } on FakeProblem catch (p) {
      response = _problem(
        p.status,
        p.code,
        current: p.current,
        reason: p.reason,
        retryAfter: p.retryAfter,
        errors: p.errors,
        extra: p.extra,
      );
    } on _Unauthorized catch (u) {
      response = u.response;
    } on FakeUnknownRoute {
      await _send(
        request,
        op,
        method,
        path,
        body,
        headers,
        _problem(404, 'not_found'),
        checked: false,
      );
      return;
    } on Object catch (error) {
      // A defect of the fake itself (a TypeError, StateError or parse error in a handler): as
      // the server answers an unexpected error, `500 internal_error`, and the violation fails
      // every test that checks [violations], so a broken handler cannot pass as an empty
      // success.
      violations.add('handler $op threw: $error');
      response = _problem(
        500,
        'internal_error',
        detail: 'the fake handler failed',
      );
    }
    if (previousNonce) {
      // 08 7.3: a proof over the previous nonce gets the current one with the answer, also a
      // successful one, so the client moves on before the previous one goes stale.
      response = FakeResponse._withHeaders(response, {
        'DPoP-Nonce': verifier.currentNonce,
      });
    }
    await _send(request, op, method, path, body, headers, response);
  }

  ({FakeSession? session, String? jkt, bool previousNonce}) _authenticate(
    ContractOperation op,
    String method,
    String htu,
    Map<String, String> headers,
  ) {
    final proof = headers['dpop'];
    if (!op.secured) {
      if (proof == null) {
        return (session: null, jkt: null, previousNonce: false);
      }
      final result = verifier.verify(proof, method: method, htu: htu);
      return (
        session: null,
        jkt: _accept(result),
        previousNonce: result is DpopAccepted && result.previousNonce,
      );
    }
    final authorization = headers['authorization'] ?? '';
    if (authorization.startsWith('Bearer ')) {
      // A DPoP-bound token sent as Bearer (RFC 9449 7.2).
      throw _Unauthorized(_dpopProblem('invalid_dpop_proof'));
    }
    if (!authorization.startsWith('DPoP ')) {
      throw _Unauthorized(_problem(401, 'unauthenticated'));
    }
    final token = authorization.substring(5);
    final session = _sessionOf(token);
    if (session == null) throw _Unauthorized(_problem(401, 'unauthenticated'));
    if (session.revoked) throw _Unauthorized(_problem(401, 'session_revoked'));
    if (tokenExpired(token)) {
      throw _Unauthorized(_problem(401, 'token_expired'));
    }
    final result = verifier.verify(
      proof,
      method: method,
      htu: htu,
      accessToken: token,
      expectedJkt: session.jkt,
    );
    final jkt = _accept(result);
    final device = world.devices[session.deviceId]!;
    if (device.state == 'revoked') {
      throw _Unauthorized(_problem(401, 'session_revoked'));
    }
    if (device.state == 'pending' &&
        !_pendingAllowed.contains(op.operationId)) {
      throw const FakeProblem(403, 'device_pending');
    }
    final seen = world.stamp();
    device.lastSeenAt = seen;
    session.lastSeenAt = seen;
    return (
      session: session,
      jkt: jkt,
      previousNonce: result is DpopAccepted && result.previousNonce,
    );
  }

  /// The session of a file ticket (12 9.2) of `downloadFile` and `downloadThumbnail`: only
  /// without `Authorization` (an `Authorization` header wins). Every failed check, a ticket
  /// of another file or variant included, answers `404` (12 9.2 item 3).
  (FakeSession?, String?)? _ticketSession(
    String op,
    Map<String, String> headers,
    Uri uri,
  ) {
    if (op != 'downloadFile' && op != 'downloadThumbnail') return null;
    final ticket = uri.queryParameters['ticket'];
    if (ticket == null || headers.containsKey('authorization')) return null;
    final grant = world.fileTickets[ticket];
    if (grant == null || !world.now().isBefore(grant.expiresAt)) {
      throw const FakeProblem(404, 'not_found');
    }
    final session = world.sessions[grant.sessionId];
    if (session == null ||
        session.revoked ||
        world.devices[session.deviceId]?.state == 'revoked') {
      throw const FakeProblem(404, 'not_found');
    }
    final path = uri.pathSegments;
    final fileId = path.length > 3 ? path[3] : '';
    final variant = op == 'downloadFile' ? 'original' : path.last;
    if (fileId != grant.fileId || variant != grant.variant) {
      throw const FakeProblem(404, 'not_found');
    }
    return (session, null);
  }

  String _accept(DpopResult result) => switch (result) {
    DpopAccepted(:final jkt) => jkt,
    DpopRejected(:final code) => throw _Unauthorized(_dpopProblem(code)),
  };

  FakeSession? _sessionOf(String token) {
    for (final s in world.sessions.values) {
      if (s.accessToken == token || s.olderAccessTokens.contains(token)) {
        return s;
      }
    }
    return null;
  }

  /// Whether the `exp` of a token issued by the fake lies in the past.
  bool tokenExpired(String token) => world.accessTokenExpired(token);

  /// The error statuses the server stores as the final answer of a key (06 7 point 2, the
  /// server's `finalStatuses`); `409 request_in_progress` is never stored.
  static const _finalStatuses = {400, 403, 404, 409, 410, 412, 413, 415, 422};

  static final RegExp _uuid7 = RegExp(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
  );

  static bool _stored(int status, String? code) =>
      (status >= 200 && status < 300) ||
      (_finalStatuses.contains(status) && code != 'request_in_progress');

  Future<FakeResponse> _idempotent(FakeRequest r, FakeHandler handler) async {
    final key = r.headers['idempotency-key'];
    // As the server's stage: only an operation that declares the header, with a signed-in
    // caller; anywhere else the header has no effect.
    if (key == null ||
        r.session == null ||
        r.operationId == 'createMessage' ||
        !contract.operation(r.operationId).idempotencyKey) {
      return handler(r);
    }
    if (!_uuid7.hasMatch(key.toLowerCase())) {
      throw const FakeProblem(
        400,
        'validation_failed',
        errors: [
          {'pointer': '#header/Idempotency-Key', 'code': 'invalid_format'},
        ],
      );
    }
    final hash = sha256
        .convert(utf8.encode('${r.method} ${r.uri.path} ${jsonEncode(r.body)}'))
        .toString();
    final slot = '${r.session!.userId}|$key';
    final stored = world.idempotency[slot];
    if (stored != null) {
      if (stored.hash != hash) {
        throw const FakeProblem(422, 'idempotency_key_reuse');
      }
      // 06 7, R-API-26: a one-time secret is never repeated.
      if (oneTimeSecrets.contains(r.operationId) && stored.status < 300) {
        throw const FakeProblem(409, 'conflict', reason: 'one_time_secret');
      }
      // As the server: a replay says so (06 7).
      return FakeResponse(stored.status, stored.body, const {
        'Idempotent-Replay': 'true',
      });
    }
    FakeResponse response;
    try {
      response = await handler(r);
    } on FakeProblem catch (p) {
      // A `401` is an answer of the authentication in front of the operation (06 7): the
      // repeat after a step-up or refresh with the same key runs the operation again.
      if (_stored(p.status, p.code)) {
        world.idempotency[slot] = StoredResponse(
          hash,
          p.status,
          _problemBody(
            p.status,
            p.code,
            current: p.current,
            reason: p.reason,
            extra: p.extra,
          ),
        );
      }
      rethrow;
    }
    final code = response.body is JsonMap
        ? (response.body! as JsonMap)['code'] as String?
        : null;
    if (_stored(response.status, code)) {
      world.idempotency[slot] = StoredResponse(
        hash,
        response.status,
        response.body,
      );
    }
    return response;
  }

  FakeResponse _dpopProblem(String code) => _problem(
    401,
    code,
    headers: {
      'DPoP-Nonce': verifier.currentNonce,
      'WWW-Authenticate': 'DPoP error="$code"',
    },
  );

  FakeResponse _problem(
    int status,
    String code, {
    JsonMap? current,
    String? reason,
    String? detail,
    Duration? retryAfter,
    List<JsonMap>? errors,
    JsonMap extra = const {},
    Map<String, String> headers = const {},
  }) => FakeResponse(
    status,
    _problemBody(
      status,
      code,
      current: current,
      reason: reason,
      detail: detail,
      errors: errors,
      extra: extra,
    ),
    {
      ...headers,
      if (retryAfter != null)
        'Retry-After': '${(retryAfter.inMilliseconds + 999) ~/ 1000}',
    },
  );

  JsonMap _problemBody(
    int status,
    String code, {
    JsonMap? current,
    String? reason,
    String? detail,
    List<JsonMap>? errors,
    JsonMap extra = const {},
  }) => {
    'type': '/api/v1/problems/$code',
    'title': code,
    'status': status,
    'code': code,
    'correlation_id': world.nextId(),
    'detail': ?detail,
    'reason': ?reason,
    'errors': ?errors,
    'current': ?current,
    ...extra,
  };

  Future<void> _send(
    HttpRequest request,
    String op,
    String method,
    String path,
    Object? requestBody,
    Map<String, String> requestHeaders,
    FakeResponse response, {
    bool checked = true,
  }) async {
    var out = response;
    if (checked && op != 'unknown' && out.status != 501) {
      final problems = contract.response(
        op,
        out.status,
        out.body,
        alsoListed: undocumentedServerStatuses[op] ?? const {},
      );
      if (problems.isNotEmpty) {
        violations.add('response $op ${out.status}: ${problems.join('; ')}');
        out = _problem(
          500,
          'internal_error',
          detail: 'the fake broke the contract',
        );
      }
    }
    requests.add(
      FakeRequestRecord(
        operationId: op,
        method: method,
        path: path,
        status: out.status,
        body: requestBody,
        headers: requestHeaders,
      ),
    );
    final res = request.response..statusCode = out.status;
    // One correlation ID per answer: a problem body carries the same one as the header.
    final problemId = out.body is JsonMap
        ? (out.body! as JsonMap)['correlation_id']
        : null;
    res.headers.set(
      'Correlation-Id',
      problemId is String && out.status >= 400 ? problemId : world.nextId(),
    );
    out.headers.forEach(res.headers.set);
    final bytes = out.bytes;
    if (bytes != null) {
      res.headers.contentType = ContentType.parse(out._contentType!);
      res.add(bytes);
    } else if (out.body != null) {
      final problem =
          out.body is JsonMap &&
          (out.body! as JsonMap)['correlation_id'] != null &&
          out.status >= 400;
      res.headers.contentType = problem
          ? ContentType('application', 'problem+json', charset: 'utf-8')
          : ContentType.json;
      res.write(jsonEncode(out.body));
    }
    await res.close();
  }
}

final class _Unauthorized implements Exception {
  const _Unauthorized(this.response);

  final FakeResponse response;
}
