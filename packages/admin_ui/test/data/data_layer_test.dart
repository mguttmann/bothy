// SPDX-License-Identifier: Apache-2.0

// The data layer of the administration (architecture-12, AUD-PKG-Q16-admin-ui): the
// repositories and the data sources of the screens live in `lib/src/data/` and nowhere else,
// and no file there imports a screen folder, so the data layer never depends on the UI.

import 'dart:io' as io;

import 'package:flutter_test/flutter_test.dart';

final RegExp _relativeImport = RegExp(
  r'''^(?:import|export)\s+'(\.\./[^']+)'\s*''',
  multiLine: true,
);

final RegExp _repositoryName = RegExp(r'_(?:repository|source)\.dart$');

Iterable<io.File> _dartFiles(String dir) =>
    io.Directory(dir)
        .listSync(recursive: true)
        .whereType<io.File>()
        .where((f) => f.path.endsWith('.dart'));

void main() {
  test('no file of lib/src/data imports a file outside lib/src/data', () {
    final offenders = <String>[];
    for (final file in _dartFiles('lib/src/data')) {
      for (final m in _relativeImport.allMatches(file.readAsStringSync())) {
        offenders.add('${file.path}: ${m.group(1)}');
      }
    }
    expect(offenders, isEmpty);
  });

  test('repositories and data sources live in lib/src/data only', () {
    final outside = [
      for (final file in _dartFiles('lib/src'))
        if (_repositoryName.hasMatch(file.path) &&
            !file.path.replaceAll(r'\', '/').startsWith('lib/src/data/'))
          file.path,
    ];
    expect(outside, isEmpty);
  });
}
