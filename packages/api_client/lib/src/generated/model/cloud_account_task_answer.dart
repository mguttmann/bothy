//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task_answer.g.dart';

/// Request of `cloud.account_task.answer`.
///
/// Properties:
/// * [answer] - The code: printable ASCII without spaces, at most 2048 characters.
@BuiltValue()
abstract class CloudAccountTaskAnswer
    implements Built<CloudAccountTaskAnswer, CloudAccountTaskAnswerBuilder> {
  /// The code: printable ASCII without spaces, at most 2048 characters.
  @BuiltValueField(wireName: r'answer')
  String get answer;

  CloudAccountTaskAnswer._();

  factory CloudAccountTaskAnswer([
    void updates(CloudAccountTaskAnswerBuilder b),
  ]) = _$CloudAccountTaskAnswer;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountTaskAnswerBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountTaskAnswer> get serializer =>
      _$CloudAccountTaskAnswerSerializer();
}

class _$CloudAccountTaskAnswerSerializer
    implements PrimitiveSerializer<CloudAccountTaskAnswer> {
  @override
  final Iterable<Type> types = const [
    CloudAccountTaskAnswer,
    _$CloudAccountTaskAnswer,
  ];

  @override
  final String wireName = r'CloudAccountTaskAnswer';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountTaskAnswer object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'answer';
    yield serializers.serialize(
      object.answer,
      specifiedType: const FullType(String),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountTaskAnswer object, {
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
    required CloudAccountTaskAnswerBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'answer':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.answer = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountTaskAnswer deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountTaskAnswerBuilder();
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
