// SPDX-License-Identifier: Apache-2.0

/// The operations of docs/api/openapi.yaml whose free-form JSON body the administration sends
/// past the generated client, and the one way they are sent (issue #1212). The generated
/// client would re-serialize a free-form member (`value` of a setting, `config` of a provider
/// or an import source, an app manifest), so the server's closed schema would not see exactly
/// what the screen built; these routes send the JSON as it is. Each route names its method,
/// its path template and its security requirement as the contract states them;
/// test/data/raw_json_test.dart holds all three against the contract.
library;

import 'package:api_client/api_client.dart';
import 'package:dio/dio.dart';

/// The security requirement of a route as the generated client hands it to the auth
/// interceptors (`extra['secure']`), so they sign a raw request as they sign a generated one.
const List<Map<String, String>> rawJsonSessionSecurity = [
  {
    'type': 'apiKey',
    'name': 'consoleSession',
    'keyName': '__Host-console_session',
    'where': '',
  },
  {'type': 'http', 'scheme': 'DPoP', 'name': 'dpopAuth'},
  {'type': 'http', 'scheme': 'bearer', 'name': 'bearerAuth'},
];

/// One operation sent with a raw JSON body: [method], the path [template] of the contract
/// (`/apps/{app_id}/manifest`) and its [security].
final class RawJsonRoute {
  const RawJsonRoute._(this.operationId, this.method, this.template);

  /// `putInstanceSetting`: one instance setting with its free-form `value`.
  static const putInstanceSetting = RawJsonRoute._(
    'putInstanceSetting',
    'PUT',
    '/instance/settings/{key}',
  );

  /// `createIdentityProvider`: a login provider with its free-form `config`.
  static const createIdentityProvider = RawJsonRoute._(
    'createIdentityProvider',
    'POST',
    '/identity-providers',
  );

  /// `updateIdentityProvider`: a change of a login provider.
  static const updateIdentityProvider = RawJsonRoute._(
    'updateIdentityProvider',
    'PATCH',
    '/identity-providers/{provider_id}',
  );

  /// `validateManifest`: the check of a manifest as the owner's file has it.
  static const validateManifest = RawJsonRoute._(
    'validateManifest',
    'POST',
    '/app-manifests/validate',
  );

  /// `installApp`: the install with the manifest inserted unchanged.
  static const installApp = RawJsonRoute._('installApp', 'POST', '/apps');

  /// `upgradeAppManifest`: a new manifest of an installed app.
  static const upgradeAppManifest = RawJsonRoute._(
    'upgradeAppManifest',
    'PUT',
    '/apps/{app_id}/manifest',
  );

  /// `createImport`: an import source with its mapping as free-form `config`.
  static const createImport = RawJsonRoute._(
    'createImport',
    'POST',
    '/imports',
  );

  /// Every route; the contract test walks this list.
  static const List<RawJsonRoute> all = [
    putInstanceSetting,
    createIdentityProvider,
    updateIdentityProvider,
    validateManifest,
    installApp,
    upgradeAppManifest,
    createImport,
  ];

  /// The `operationId` of the contract.
  final String operationId;

  /// The HTTP method.
  final String method;

  /// The path template of the contract.
  final String template;

  /// The security requirement in the generated client's format; every route has the
  /// contract's default (a person's session, an API token or the console cookie).
  List<Map<String, String>> get security => rawJsonSessionSecurity;

  /// The path with each `{name}` of [template] replaced by its encoded value in [params].
  ///
  /// Example: `RawJsonRoute.upgradeAppManifest.path({'app_id': 'a 1'})` is
  /// `/apps/a%201/manifest`.
  String path([Map<String, String> params = const {}]) =>
      template.replaceAllMapped(RegExp(r'\{([a-z_]+)\}'), (m) {
        final value = params[m[1]];
        if (value == null) throw ArgumentError.value(params, 'params', m[1]);
        return Uri.encodeComponent(value);
      });
}

/// Sends [data] (a JSON text or a JSON value) as `application/json` on [route] through the
/// session's client [api], with [params] for the path, [headers] (an `If-Match`, an
/// `Idempotency-Key`) and [extra] (the step-up purpose) next to the route's security.
Future<Response<Object>> sendRawJson(
  ApiClient api,
  RawJsonRoute route, {
  Map<String, String> params = const {},
  Object? data,
  Map<String, Object?> headers = const {},
  Map<String, Object?> extra = const {},
}) => api.dio.request<Object>(
  route.path(params),
  data: data,
  options: Options(
    method: route.method,
    contentType: 'application/json',
    headers: headers,
    extra: {'secure': route.security, ...extra},
  ),
);
