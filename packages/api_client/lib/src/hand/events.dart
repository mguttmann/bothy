// SPDX-License-Identifier: Apache-2.0

import 'package:api_client/src/generated/model/event.dart';
import 'package:api_client/src/generated/serializers.dart';
import 'package:built_value/serializer.dart';

/// One decoded element of an event page or one gateway `dispatch` envelope.
///
/// The sync engine (M4-14) applies only [KnownEvent]s and advances its cursor over
/// [UnknownEvent]s (docs/spec/04-sync-protocol 9 item 3, 06 13).
sealed class DecodedEvent {
  /// Wraps the [raw] JSON of the element; only the two subclasses below exist.
  const DecodedEvent({required this.raw});

  /// The element as received; for logs and for a later client that knows the type.
  final Map<String, Object?> raw;

  /// The member `type`.
  String get type => raw['type']! as String;

  /// The member `seq`; `null` for ephemeral events.
  int? get seq => raw['seq'] is int ? raw['seq']! as int : null;

  /// Whether the server cut the payload to `sync.event_payload_max_bytes`; the client then
  /// loads the resource over REST (04 2.2).
  bool get truncated => raw['truncated'] == true;
}

/// An event whose `type` the generated serializers know, decoded into the generated union.
///
/// Unknown members are ignored and unknown enum values decode to the generated unknown
/// default case (G5).
final class KnownEvent extends DecodedEvent {
  /// Wraps the decoded [event] and its [raw] JSON.
  const KnownEvent({required this.event, required super.raw});

  /// The generated union; `event.oneOf.value` is the typed event, for example
  /// `MessageCreatedEvent`.
  final Event event;
}

/// An event of a type this client does not know; kept, never thrown (06 13).
final class UnknownEvent extends DecodedEvent {
  /// Wraps the [raw] JSON of the element.
  const UnknownEvent({required super.raw});

  /// The member `id`, when it is a string.
  String? get id => raw['id'] is String ? raw['id']! as String : null;

  /// The member `schema_version`, when it is an integer.
  int? get schemaVersion =>
      raw['schema_version'] is int ? raw['schema_version']! as int : null;
}

/// Tolerant decoding of events (docs/DECISIONS.md D-M4-02-3, narrowed by AUD-PKG-Q18).
///
/// The generated `Event` union throws on an unknown discriminator value, so one new event type
/// would make a whole page unreadable; the caller decodes each element on its own with
/// [decodeEnvelope] (the sync engine does so for every gateway `dispatch` envelope).
abstract final class EventsPageDecoder {
  /// Decodes one event: an element of a page or the `d` member of a gateway `dispatch` frame.
  ///
  /// Throws a [FormatException] when the event has no string `type`; a known type that does
  /// not match its schema fails with the error of the generated serializer.
  static DecodedEvent decodeEnvelope(Map<String, Object?> json) {
    if (json['type'] is! String) {
      throw const FormatException('an event without a string member type');
    }
    if (!Event.discriminatorMapping.containsKey(json['type'])) {
      return UnknownEvent(raw: json);
    }
    final event =
        standardSerializers.deserialize(
              json,
              specifiedType: const FullType(Event),
            )!
            as Event;
    return KnownEvent(event: event, raw: json);
  }
}
