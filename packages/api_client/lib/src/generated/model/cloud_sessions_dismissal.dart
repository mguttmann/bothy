//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_seen_session.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_sessions_dismissal.g.dart';

/// Request of `cloud.session.dismiss` for several sessions.
///
/// Properties:
/// * [sessions] - The sessions the owner saw.
@BuiltValue()
abstract class CloudSessionsDismissal
    implements Built<CloudSessionsDismissal, CloudSessionsDismissalBuilder> {
  /// The sessions the owner saw.
  @BuiltValueField(wireName: r'sessions')
  BuiltList<CloudSeenSession> get sessions;

  CloudSessionsDismissal._();

  factory CloudSessionsDismissal([
    void updates(CloudSessionsDismissalBuilder b),
  ]) = _$CloudSessionsDismissal;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSessionsDismissalBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSessionsDismissal> get serializer =>
      _$CloudSessionsDismissalSerializer();
}

class _$CloudSessionsDismissalSerializer
    implements PrimitiveSerializer<CloudSessionsDismissal> {
  @override
  final Iterable<Type> types = const [
    CloudSessionsDismissal,
    _$CloudSessionsDismissal,
  ];

  @override
  final String wireName = r'CloudSessionsDismissal';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSessionsDismissal object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'sessions';
    yield serializers.serialize(
      object.sessions,
      specifiedType: const FullType(BuiltList, [FullType(CloudSeenSession)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSessionsDismissal object, {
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
    required CloudSessionsDismissalBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'sessions':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudSeenSession),
            ]),
          ) as BuiltList<CloudSeenSession>;
          result.sessions.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudSessionsDismissal deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSessionsDismissalBuilder();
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
