// SPDX-License-Identifier: Apache-2.0

// Tolerant decoding of single gateway dispatch envelopes (brief M4-02 Design note 6; 04 2.2).

import 'dart:convert';
import 'dart:io' as io;

import 'package:api_client/api_client.dart';
import 'package:test/test.dart';

Map<String, Object?> fixture(String name) =>
    jsonDecode(io.File('test/fixtures/g5/$name').readAsStringSync())
        as Map<String, Object?>;

/// A gateway frame `dispatch` around the first event of the G5 page.
Map<String, Object?> dispatch(Map<String, Object?> event) => {
  'op': 'dispatch',
  'd': event,
};

Map<String, Object?> firstEvent() =>
    (fixture('events_unknown_type.json')['events']! as List<Object?>).first!
        as Map<String, Object?>;

void main() {
  test('decodeEnvelope of a message.created dispatch', () {
    final frame = dispatch(firstEvent());

    final decoded = EventsPageDecoder.decodeEnvelope(
      frame['d']! as Map<String, Object?>,
    );

    final known = decoded as KnownEvent;
    expect(known.type, 'message.created');
    expect(known.seq, 101);
    expect(known.truncated, isFalse);
    final event = known.event.oneOf.value as MessageCreatedEvent;
    expect(event.payload.message.contentMd, 'Sam, the export runs again.');
  });

  test('decodeEnvelope of an unknown type', () {
    final raw = {...firstEvent(), 'type': 'future.happened', 'truncated': true};

    final decoded = EventsPageDecoder.decodeEnvelope(raw);

    final unknown = decoded as UnknownEvent;
    expect(unknown.type, 'future.happened');
    expect(unknown.id, raw['id']);
    expect(unknown.seq, 101);
    expect(unknown.schemaVersion, 1);
    expect(unknown.truncated, isTrue);
    expect(unknown.raw, raw);
  });

  test('decodeEnvelope keeps truncated: true', () {
    final event = firstEvent();
    final payload = event['payload']! as Map<String, Object?>;
    final message = {
      ...payload['message']! as Map<String, Object?>,
      'content_truncated': true,
    };
    final raw = {
      ...event,
      'truncated': true,
      'payload': {'message': message},
    };

    final known = EventsPageDecoder.decodeEnvelope(raw) as KnownEvent;

    expect(known.truncated, isTrue);
    expect((known.event.oneOf.value as MessageCreatedEvent).truncated, isTrue);
  });

  test('an ephemeral event without seq decodes', () {
    final raw = {...firstEvent()}..remove('seq');

    expect(EventsPageDecoder.decodeEnvelope(raw).seq, isNull);
    expect(
      EventsPageDecoder.decodeEnvelope({...raw, 'type': 'future.happened'}).seq,
      isNull,
    );
  });

  test('an element without a string type is a format error', () {
    expect(
      () => EventsPageDecoder.decodeEnvelope({...firstEvent()}..remove('type')),
      throwsFormatException,
    );
  });
}
