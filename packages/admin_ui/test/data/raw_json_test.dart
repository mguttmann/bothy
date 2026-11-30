// SPDX-License-Identifier: Apache-2.0

// The routes the administration sends with a raw JSON body past the generated client (issue
// #1212) are held against docs/api/openapi.yaml: operation, method, path template, a JSON
// request body and the security requirement with its schemes. A change of the contract fails
// here instead of at runtime.

import 'dart:io';

import 'package:admin_ui/src/data/raw_json.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:yaml/yaml.dart';

/// The contract, read from the repository root.
YamlMap _contract() {
  var dir = Directory.current;
  while (!File('${dir.path}/docs/api/openapi.yaml').existsSync()) {
    dir = dir.parent;
  }
  return loadYaml(File('${dir.path}/docs/api/openapi.yaml').readAsStringSync())
      as YamlMap;
}

void main() {
  final doc = _contract();
  final paths = doc['paths'] as YamlMap;
  final schemes = (doc['components'] as YamlMap)['securitySchemes'] as YamlMap;

  test('the list holds the seven raw routes, each once', () {
    expect(RawJsonRoute.all, hasLength(7));
    expect(
      RawJsonRoute.all.map((r) => r.operationId).toSet(),
      hasLength(RawJsonRoute.all.length),
    );
  });

  for (final route in RawJsonRoute.all) {
    test('${route.operationId}: ${route.method} ${route.template}', () {
      final item = paths[route.template] as YamlMap?;
      expect(item, isNotNull, reason: 'path ${route.template}');
      final op = item![route.method.toLowerCase()] as YamlMap?;
      expect(op, isNotNull, reason: '${route.method} ${route.template}');
      expect(op!['operationId'], route.operationId);

      final body = op['requestBody'] as YamlMap?;
      expect(
        (body?['content'] as YamlMap?)?.containsKey('application/json'),
        isTrue,
        reason: 'a JSON request body',
      );

      // The operation's own security, else the contract's default.
      final security = (op['security'] ?? doc['security']) as YamlList;
      final names = {for (final r in security) ...(r as YamlMap).keys};
      expect(route.security.map((s) => s['name']).toSet(), names);
      for (final s in route.security) {
        final scheme = schemes[s['name']] as YamlMap;
        expect(s['type'], scheme['type'], reason: s['name']);
        if (scheme['type'] == 'http') {
          expect(
            s['scheme']!.toLowerCase(),
            (scheme['scheme'] as String).toLowerCase(),
            reason: s['name'],
          );
        } else {
          expect(s['keyName'], scheme['name'], reason: s['name']);
        }
      }
    });
  }

  test('a path fills and encodes its parameters', () {
    expect(
      RawJsonRoute.upgradeAppManifest.path({'app_id': 'a 1'}),
      '/apps/a%201/manifest',
    );
    expect(
      RawJsonRoute.putInstanceSetting.path({'key': 'locale.default'}),
      '/instance/settings/locale.default',
    );
    expect(RawJsonRoute.installApp.path(), '/apps');
    expect(
      () => RawJsonRoute.updateIdentityProvider.path(),
      throwsArgumentError,
    );
  });
}
