//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session_dismissal.g.dart';

/// Request of `cloud.session.dismiss` for one session.
///
/// Properties:
/// * [stateSince] - `state_since` of the session as the owner saw it, so a newer end is never dismissed unseen.
@BuiltValue()
abstract class CloudSessionDismissal
    implements Built<CloudSessionDismissal, CloudSessionDismissalBuilder> {
  /// `state_since` of the session as the owner saw it, so a newer end is never dismissed unseen.
  @BuiltValueField(wireName: r'state_since')
  DateTime get stateSince;

  CloudSessionDismissal._();

  factory CloudSessionDismissal([
    void updates(CloudSessionDismissalBuilder b),
  ]) = _$CloudSessionDismissal;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSessionDismissalBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSessionDismissal> get serializer =>
      _$CloudSessionDismissalSerializer();
}

class _$CloudSessionDismissalSerializer
    implements PrimitiveSerializer<CloudSessionDismissal> {
  @override
  final Iterable<Type> types = const [
    CloudSessionDismissal,
    _$CloudSessionDismissal,
  ];

  @override
  final String wireName = r'CloudSessionDismissal';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSessionDismissal object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'state_since';
    yield serializers.serialize(
      object.stateSince,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSessionDismissal object, {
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
    required CloudSessionDismissalBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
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
  CloudSessionDismissal deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSessionDismissalBuilder();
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
