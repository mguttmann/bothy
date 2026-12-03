//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'gateway_notification_ack.g.dart';

/// The client received the hint `notification.created` with this `nid` and can show it (13 4.7). Clients send it for every hint with `ack_requested`; it stops the push the server would send for that hint after `notify.fallback_push_after` (13 4.7). People only; only a hint with `ack_requested` that the same connection received counts, any other `nid` changes nothing.
///
/// Properties:
/// * [nid] - UUIDv7 (RFC 9562), lowercase canonical form.
@BuiltValue()
abstract class GatewayNotificationAck
    implements Built<GatewayNotificationAck, GatewayNotificationAckBuilder> {
  /// UUIDv7 (RFC 9562), lowercase canonical form.
  @BuiltValueField(wireName: r'nid')
  String get nid;

  GatewayNotificationAck._();

  factory GatewayNotificationAck([
    void updates(GatewayNotificationAckBuilder b),
  ]) = _$GatewayNotificationAck;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(GatewayNotificationAckBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<GatewayNotificationAck> get serializer =>
      _$GatewayNotificationAckSerializer();
}

class _$GatewayNotificationAckSerializer
    implements PrimitiveSerializer<GatewayNotificationAck> {
  @override
  final Iterable<Type> types = const [
    GatewayNotificationAck,
    _$GatewayNotificationAck,
  ];

  @override
  final String wireName = r'GatewayNotificationAck';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    GatewayNotificationAck object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'nid';
    yield serializers.serialize(
      object.nid,
      specifiedType: const FullType(String),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    GatewayNotificationAck object, {
    FullType specifiedType = FullType.unspecified,
  }) {
    return _serializeProperties(
      serializers,
      object,
      specifiedType: specifiedType,
    ).toList();
  }

  void _deserializeProperties(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
    required List<Object?> serializedList,
    required GatewayNotificationAckBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'nid':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.nid = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  GatewayNotificationAck deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = GatewayNotificationAckBuilder();
    final serializedList = (serialized as Iterable<Object?>).toList();
    final unhandled = <Object?>[];
    _deserializeProperties(
      serializers,
      serialized,
      specifiedType: specifiedType,
      serializedList: serializedList,
      unhandled: unhandled,
      result: result,
    );
    return result.build();
  }
}
