//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_seen_session.g.dart';

/// A session as the owner saw it.
///
/// Properties:
/// * [id] - The session.
/// * [stateSince] - Its `state_since`.
@BuiltValue()
abstract class CloudSeenSession
    implements Built<CloudSeenSession, CloudSeenSessionBuilder> {
  /// The session.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// Its `state_since`.
  @BuiltValueField(wireName: r'state_since')
  DateTime get stateSince;

  CloudSeenSession._();

  factory CloudSeenSession([void updates(CloudSeenSessionBuilder b)]) =
      _$CloudSeenSession;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSeenSessionBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSeenSession> get serializer =>
      _$CloudSeenSessionSerializer();
}

class _$CloudSeenSessionSerializer
    implements PrimitiveSerializer<CloudSeenSession> {
  @override
  final Iterable<Type> types = const [CloudSeenSession, _$CloudSeenSession];

  @override
  final String wireName = r'CloudSeenSession';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSeenSession object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'id';
    yield serializers.serialize(
      object.id,
      specifiedType: const FullType(String),
    );
    yield r'state_since';
    yield serializers.serialize(
      object.stateSince,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSeenSession object, {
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
    required CloudSeenSessionBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.id = valueDes;
          break;
        case r'state_since':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.stateSince = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudSeenSession deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSeenSessionBuilder();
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
