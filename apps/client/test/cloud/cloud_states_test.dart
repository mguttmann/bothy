// SPDX-License-Identifier: Apache-2.0

// CA-19: one table maps every state of a cloud session to who acts and to a sentence in both
// languages (28 10, 18.1). The table of the app equals the one of the chapter.

import 'dart:io';

import 'package:api_client/api_client.dart' hide File;
import 'package:client/cloud/cloud_states.dart';
import 'package:flutter/widgets.dart' show Locale;
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import 'support.dart';

/// The rows of the table in section 10 of the chapter: state, run state, actor, sentence.
List<List<String>> chapterRows() {
  var dir = Directory.current;
  while (!File('${dir.path}/docs/spec/28-cloud-agents.md').existsSync()) {
    dir = dir.parent;
  }
  final text = File('${dir.path}/docs/spec/28-cloud-agents.md')
      .readAsStringSync();
  final section = text.split('\n## 10. States\n')[1].split('\n## ').first;
  return [
    for (final line in section.split('\n').where((l) => l.startsWith('| `')))
      [
        for (final cell in line.split('|').skip(1).take(4))
          cell.trim().replaceAll('`', ''),
      ],
  ];
}

void main() {
  final en = lookupAppLocalizations(const Locale('en'));
  final de = lookupAppLocalizations(const Locale('de'));

  test('the table equals the one of the chapter, in its order', () {
    expect([
      for (final MapEntry(:key, :value) in cloudStates.entries)
        [
          standardSerializers.serializeWith(CloudSessionState.serializer, key),
          standardSerializers.serializeWith(
            CloudRunState.serializer,
            value.runState,
          ),
          standardSerializers.serializeWith(CloudActor.serializer, value.actor),
          value.sentence(en),
        ],
    ], chapterRows());
  });

  test('every state of the contract is in the table', () {
    expect(
      cloudStates.keys.toSet(),
      CloudSessionState.values.toSet()..removeAll([
        CloudSessionState.unknown,
        CloudSessionState.unknownDefaultOpenApi,
      ]),
    );
  });

  test('every state has a sentence of its own in both languages', () {
    for (final l in [en, de]) {
      final sentences = {for (final i in cloudStates.values) i.sentence(l)};
      expect(sentences, hasLength(cloudStates.length));
      for (final s in sentences) {
        expect(s, endsWith('.'));
      }
    }
    for (final info in cloudStates.values) {
      expect(info.sentence(de), isNot(info.sentence(en)));
    }
  });

  test(
    'an unknown state gets a neutral sentence and the actor of the server',
    () {
      for (final actor in [CloudActor.owner, CloudActor.nobody]) {
        final info = cloudStateOf(
          session(1, CloudSessionState.unknownDefaultOpenApi, actor: actor),
        );
        expect(info.actor, actor);
        expect(info.sentence(en), en.cloudStateUnknown);
        expect(info.sentence(de), de.cloudStateUnknown);
      }
      final service = cloudStateOf(session(1, CloudSessionState.unknown));
      expect(service.sentence(en), en.cloudStateServiceUnknown);
      expect(service.runState, CloudRunState.running);
    },
  );

  test('once the owner decided, the sentence says what happens next and '
      'nobody has to act', () {
    for (final (s, sentence) in [
      (
        session(1, CloudSessionState.loginExpired, stopAsked: true),
        en.cloudStopAsked,
      ),
      (
        session(1, CloudSessionState.messageUnclear, sendAgain: true),
        en.cloudAnswerSend,
      ),
      (
        session(1, CloudSessionState.messageUnclear, sendAgain: false),
        en.cloudAnswerLeave,
      ),
    ]) {
      final info = cloudStateOf(s);
      expect(info.sentence(en), sentence);
      expect(info.actor, CloudActor.nobody);
      expect(info.runState, CloudRunState.running);
    }
  });

  test('a stop that still stands after the end says nothing any more', () {
    final failed = session(1, CloudSessionState.resultRefused, stopAsked: true);
    expect(cloudStateOf(failed).sentence(en), en.cloudStateResultRefused);
    expect(cloudStateOf(failed).actor, CloudActor.owner);
    final done = session(2, CloudSessionState.finished, stopAsked: true);
    expect(cloudStateOf(done).sentence(en), en.cloudStateFinished);
  });
}
