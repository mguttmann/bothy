// SPDX-License-Identifier: Apache-2.0

// Accessibility of M14 Cloud on the phone, portrait (28 21; 01 5.3 M14, 8): the overview, every
// section and the page of a session, with the state of every session in words.

import 'package:client/app/router.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../goldens/cloud/cloud_golden_test.dart' as golden;
import '../../support/structure.dart' show uuid;
import 'support.dart';

void main() {
  for (final section in CloudSection.values) {
    phoneScreenTests(
      'M14 Cloud ${section.name}',
      build: () => golden.phoneScene(CloudLocation(section).path),
    );
  }
  phoneScreenTests(
    'M14 Cloud session',
    build: () => golden.phoneScene('/cloud/sessions/${uuid(0xc01)}'),
    reachable: (l) => [
      find.byKey(const ValueKey('cloud.session.chat')),
      find.byKey(const ValueKey('cloud.session.claude')),
    ],
  );
}
