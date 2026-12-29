// SPDX-License-Identifier: Apache-2.0

// Accessibility of the area Cloud on the desktop (28 18; 01 8): every session reads its chat,
// state and time in words, the state never by color alone, and every page has labelled
// controls that stay reachable at text scale 2.

import 'package:client/app/router.dart';
import 'package:design_system/testing.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../cloud/support.dart';
import '../support/structure.dart' show uuid;

void main() {
  for (final section in CloudSection.values) {
    dsAccessibilityTests(
      'Cloud ${section.name}',
      scroll: false,
      build: () => Material(
        child: cloudScene(busyCloud(), path: CloudLocation(section).path),
      ),
      reachable: (l) => [
        for (final s in CloudSection.values)
          find.byKey(ValueKey('cloud.section.${s.name}')),
      ],
    );
  }
  dsAccessibilityTests(
    'Cloud session',
    scroll: false,
    build: () => Material(
      child: cloudScene(busyCloud(), path: '/cloud/sessions/${uuid(0xc01)}'),
    ),
    reachable: (l) => [
      find.byKey(const ValueKey('cloud.session.chat')),
      find.byKey(const ValueKey('cloud.session.claude')),
    ],
  );
}
