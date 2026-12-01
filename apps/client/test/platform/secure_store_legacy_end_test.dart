// SPDX-License-Identifier: Apache-2.0

// The copy of the secrets of a build before the app scope has a fixed end (client-shell-8):
// the release that drops it is a constant of the store, and the secure storage chapter of the
// specification names the same release.

import 'dart:io';

import 'package:client/platform/secure_store.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('the end of the legacy secret copy is one release, named in 15 9', () {
    const end = FlutterSecureBackend.legacyMigrationEndsWith;
    expect(end, matches(RegExp(r'^\d+\.\d+\.\d+$')));
    final spec = File('../../docs/spec/15-client-architecture.md')
        .readAsStringSync();
    expect(
      spec,
      contains('`FlutterSecureBackend.legacyMigrationEndsWith` ($end)'),
    );
  });
}
