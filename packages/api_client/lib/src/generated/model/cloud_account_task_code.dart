//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task_code.g.dart';

/// The code of a sign-in, handed out once.
///
/// Properties:
/// * [answer] - The code as the owner entered it.
@BuiltValue()
abstract class CloudAccountTaskCode
    implements Built<CloudAccountTaskCode, CloudAccountTaskCodeBuilder> {
  /// The code as the owner entered it.
  @BuiltValueField(wireName: r'answer')
  String get answer;

  CloudAccountTaskCode._();

  factory CloudAccountTaskCode([void updates(CloudAccountTaskCodeBuilder b)]) =
      _$CloudAccountTaskCode;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountTaskCodeBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountTaskCode> get serializer =>
      _$CloudAccountTaskCodeSerializer();
}

class _$CloudAccountTaskCodeSerializer
    implements PrimitiveSerializer<CloudAccountTaskCode> {
  @override
  final Iterable<Type> types = const [
    CloudAccountTaskCode,
    _$CloudAccountTaskCode,
  ];

  @override
  final String wireName = r'CloudAccountTaskCode';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountTaskCode object, {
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
    CloudAccountTaskCode object, {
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
    required CloudAccountTaskCodeBuilder result,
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
  CloudAccountTaskCode deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountTaskCodeBuilder();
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
