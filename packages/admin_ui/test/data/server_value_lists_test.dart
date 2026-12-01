// SPDX-License-Identifier: Apache-2.0

// Value lists the administration copies from the server are held equal to their sources, as
// setting_kinds_test.dart does for the instance settings (issue #1215): the health_source keys
// of the status form against the status domain of the server, the doctor checks of a host
// against the host service, and the OIDC client authentication methods and key algorithms of
// the provider form against the identity domain of the server.

import 'dart:io';

import 'package:admin_ui/admin_ui.dart';
import 'package:api_client/api_client.dart' show HostDoctorCheckCheckEnum;
import 'package:flutter_test/flutter_test.dart';

/// The repository root (the directory with `docs/api/openapi.yaml`).
Directory _root() {
  var dir = Directory.current;
  while (!File('${dir.path}/docs/api/openapi.yaml').existsSync()) {
    dir = dir.parent;
  }
  return dir;
}

String _read(String path) => File('${_root().path}/$path').readAsStringSync();

/// The string constants `<name> = "<value>"` of [source] whose name matches [name].
Map<String, String> _constants(String source, RegExp name) => {
  for (final m in RegExp(
    r'^\s*(?:const\s+)?([A-Za-z0-9]+)\s*=\s*"([^"]*)"',
    multiLine: true,
  ).allMatches(source))
    if (name.hasMatch(m[1]!)) m[1]!: m[2]!,
};

void main() {
  test(
    'the status form offers every health_source key an owner may choose',
    () {
      final page = _read('services/server/internal/status/domain/page.go');
      final keys = _constants(page, RegExp(r'^(Group|Source)'));
      // agent.presence belongs to the components of agents, which the server creates.
      final chooseable = {
        for (final MapEntry(:key, :value) in keys.entries)
          if (key != 'SourceAgentPresence') value,
      };
      expect(keys['SourceAgentPresence'], 'agent.presence');
      expect(chooseable, isNotEmpty);
      expect(statusHealthSources.toSet(), chooseable);
      expect(statusHealthSources, hasLength(chooseable.length));
    },
  );

  test('the doctor checks are those of the host service, in order', () {
    final model = _read('services/host/internal/doctor/model.go');
    final names = _constants(model, RegExp(r'^HD[0-9]+$'));
    final order = RegExp(r'var Checks = \[\]string\{([^}]*)\}')
        .firstMatch(model)![1]!
        .split(',')
        .map((s) => names[s.trim()]!)
        .toList();
    expect(ApiHostsRepository.doctorCheckNames.values.toList(), order);
    // Every generated value of the contract has its wire name in the table.
    expect(ApiHostsRepository.doctorCheckNames.keys.toSet(), {
      for (final c in HostDoctorCheckCheckEnum.values)
        if (c != HostDoctorCheckCheckEnum.unknownDefaultOpenApi) c.name,
    });
  });

  test('the OIDC methods and algorithms are those the server accepts', () {
    final oidc = _read(
      'services/server/internal/identity/domain/provider/oidc.go',
    );
    final methods = _constants(oidc, RegExp(r'^ClientAuth'));
    expect(oidcClientAuthMethods.toSet(), methods.values.toSet());
    expect(oidcClientAuthMethods, hasLength(methods.length));
    // The preferred method first (08 2.6).
    expect(oidcClientAuthMethods.first, methods['ClientAuthPrivateKeyJWT']);

    final algorithms = RegExp(r'c\.ClientKeyAlg != "([A-Z0-9]+)"')
        .allMatches(oidc)
        .map((m) => m[1]!)
        .toSet();
    expect(algorithms, isNotEmpty);
    expect(oidcKeyAlgorithms.toSet(), algorithms);
    expect(oidcKeyAlgorithms, hasLength(algorithms.length));
    // The default first.
    expect(
      oidcKeyAlgorithms.first,
      _constants(oidc, RegExp(r'^DefaultClientKeyAlg$')).values.single,
    );
  });
}
