// SPDX-License-Identifier: Apache-2.0

// The note texts of the server against the client's reader (#1242): every text of the shared
// fixture `services/server/internal/runs/domain/testdata/wake_notes.json`, which the server's
// `TestWakeNoteTextsMatchTheClientFixture` holds equal to `domain.WakeNoteText` and
// `domain.AutonomyNoteText`, decodes to the kind, label and reason the fixture names; null
// means the client shows the server's own line. A changed sentence of the server fails one of
// the two tests.

import 'dart:convert';
import 'dart:io';

import 'package:client/agents/wakes/wake_notes.dart';
import 'package:flutter_test/flutter_test.dart';

/// The repository root (the directory with `services/server/go.mod`).
Directory _root() {
  var dir = Directory.current;
  while (!File('${dir.path}/services/server/go.mod').existsSync()) {
    dir = dir.parent;
  }
  return dir;
}

void main() {
  final cases = (jsonDecode(
    File(
      '${_root().path}/services/server/internal/runs/domain/'
      'testdata/wake_notes.json',
    ).readAsStringSync(),
  ) as List).cast<Map<String, Object?>>();

  test('the fixture holds notes', () => expect(cases, isNotEmpty));

  for (final c in cases) {
    final text = c['text']! as String;
    test('reads "$text"', () {
      final note = decodeWakeNote(text);
      final expected = c['expect'] as Map<String, Object?>?;
      if (expected == null) {
        expect(note, isNull);
        return;
      }
      expect(note, isNotNull);
      expect(
        (note!.kind.name, note.label, note.reason),
        (expected['kind'], expected['label'], expected['reason']),
      );
    });
  }
}
