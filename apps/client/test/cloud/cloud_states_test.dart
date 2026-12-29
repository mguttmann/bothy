// SPDX-License-Identifier: Apache-2.0

// CA-19: one table maps every state of a cloud session to who acts and to a sentence in both
// languages (28 10, 21.1). The table of the app equals the one of the chapter.

import 'dart:io';

import 'package:api_client/api_client.dart' hide File;
import 'package:client/cloud/cloud_session_actions.dart'
    show cloudAsksForDone, cloudAsksToSendAgain;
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

  // CA-T126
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

  test('an end marked as done keeps its sentence and needs nobody', () {
    final done = session(1, CloudSessionState.resultRefused, dismissed: true);
    expect(cloudStateOf(done).sentence(en), en.cloudStateResultRefused);
    expect(cloudStateOf(done).runState, CloudRunState.failed);
    expect(cloudStateOf(done).actor, CloudActor.nobody);
    expect(cloudAsksForDone(done), isFalse);
    bool asks(CloudSessionState s) => cloudAsksForDone(session(1, s));
    expect(asks(CloudSessionState.resultRefused), isTrue);
    expect(asks(CloudSessionState.finished), isFalse);
    expect(asks(CloudSessionState.loginExpired), isFalse, reason: 'open');
  });

  // CA-T135
  test('a stop that still stands after the end says nothing any more', () {
    final failed = session(1, CloudSessionState.resultRefused, stopAsked: true);
    expect(cloudStateOf(failed).sentence(en), en.cloudStateResultRefused);
    expect(cloudStateOf(failed).actor, CloudActor.owner);
    final done = session(2, CloudSessionState.finished, stopAsked: true);
    expect(cloudStateOf(done).sentence(en), en.cloudStateFinished);
  });

  for (final state in [
    CloudSessionState.messageUnclear,
    CloudSessionState.loginExpired,
    CloudSessionState.paidUsageOn,
    CloudSessionState.clientMissing,
  ]) {
    test('an old stop does not hide that later work waits: $state', () {
      final before = session(
        1,
        state,
        since: 5,
      ).rebuild((b) => b.stopRequestedAt = ago(100));
      expect(
        cloudStateOf(before).sentence(en),
        cloudStates[state]!.sentence(en),
      );
      expect(cloudStateOf(before).actor, CloudActor.owner);
      expect(
        cloudAsksToSendAgain(before),
        state == CloudSessionState.messageUnclear,
      );
      // At the same moment or later the stop is about this very state.
      for (final at in [ago(5), ago(1)]) {
        final after = before.rebuild((b) => b.stopRequestedAt = at);
        expect(cloudStateOf(after).sentence(en), en.cloudStopAsked);
        expect(cloudAsksToSendAgain(after), isFalse);
      }
    });
  }

  test('a stop stands while the work runs on without the owner', () {
    final working = session(
      1,
      CloudSessionState.working,
      since: 5,
    ).rebuild((b) => b.stopRequestedAt = ago(100));
    expect(cloudStateOf(working).sentence(en), en.cloudStopAsked);
  });
}
