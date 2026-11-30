// SPDX-License-Identifier: Apache-2.0

// The class guard of issue 1251: the folders of the client's lists, projects and agents take
// their buttons, icons and sizes from the design system. A raw Material text button
// (`TextButton`, `FilledButton`, `ElevatedButton`, `OutlinedButton`; use `DsButton`), a Material
// icon (`Icons.`; use `DsIcons` with `DsIcon`) or a fixed size written as a number (`width: 420`;
// use `DsSpace`, `DsLayout`, `DsSize`, `DsIconSize` or `DsBorderWidth`) fails the test.
//
// Not covered: `ChoiceChip`, `Checkbox`, `CheckboxListTile` and `IconButton` have no design
// system component yet and stay Material (themed by the design system). The other folders of
// `lib` are not scanned yet (raw buttons and fixed sizes remain in onboarding, settings,
// export, lock and others; plan row of package Q10).

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// The folders under `lib` the guard scans.
const _folders = [
  'new_project',
  'agents',
  'forum',
  'sidebar',
  'switcher',
  'delete',
];

final _rules = <(RegExp, String)>[
  (
    RegExp(r'\b(TextButton|FilledButton|ElevatedButton|OutlinedButton)\b'),
    'a Material button; use DsButton',
  ),
  (RegExp(r'(?<![A-Za-z])Icons\.'), 'a Material icon; use DsIcons'),
  (
    RegExp(
      r'\b(width|height|maxWidth|minWidth|maxHeight|minHeight|dimension)'
      r':\s*[0-9]',
    ),
    'a fixed size; use a layout token',
  ),
];

/// The findings of [source] (the lines of a Dart file) as `line: reason`.
List<String> findings(List<String> source) => [
  for (var i = 0; i < source.length; i++)
    if (!source[i].trimLeft().startsWith('//'))
      for (final (pattern, reason) in _rules)
        if (pattern.hasMatch(source[i])) '${i + 1}: $reason',
];

void main() {
  test('the rules find each kind and pass the design system forms', () {
    expect(
      findings([
        '  TextButton(onPressed: close, child: Text(l.close)),',
        '  Icon(Icons.check),',
        '  constraints: const BoxConstraints(maxWidth: 520),',
        '  const SizedBox(height: 2),',
        '  DsButton(label: l.close, onPressed: close),',
        '  DsIcon(DsIcons.runCompleted, decorative: true),',
        '  constraints: const BoxConstraints(maxWidth: DsLayout.overlayWidth),',
        '  const SizedBox(height: DsSpace.s8),',
        '  // A TextButton in a comment is no use.',
      ]),
      [
        '1: a Material button; use DsButton',
        '2: a Material icon; use DsIcons',
        '3: a fixed size; use a layout token',
        '4: a fixed size; use a layout token',
      ],
    );
  });

  test('lists, projects and agents use buttons, icons and sizes of the design '
      'system', () {
    final found = <String>[];
    for (final folder in _folders) {
      for (final file in Directory('lib/$folder').listSync(recursive: true)) {
        if (file is! File ||
            !file.path.endsWith('.dart') ||
            file.path.endsWith('.g.dart')) {
          continue;
        }
        for (final f in findings(file.readAsLinesSync())) {
          found.add('${file.path}:$f');
        }
      }
    }
    expect(found, isEmpty, reason: found.join('\n'));
  });
}
