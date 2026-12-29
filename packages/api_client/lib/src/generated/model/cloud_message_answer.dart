//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_message_answer.g.dart';

/// The answer of the owner about a message in doubt.
///
/// Properties:
/// * [sessionId] - The session.
/// * [messageId] - The message, as the service reported it.
/// * [sendAgain] - True: send it again. False: leave it.
@BuiltValue()
abstract class CloudMessageAnswer
    implements Built<CloudMessageAnswer, CloudMessageAnswerBuilder> {
  /// The session.
  @BuiltValueField(wireName: r'session_id')
  String get sessionId;

  /// The message, as the service reported it.
  @BuiltValueField(wireName: r'message_id')
  String get messageId;

  /// True: send it again. False: leave it.
  @BuiltValueField(wireName: r'send_again')
  bool get sendAgain;

  CloudMessageAnswer._();

  factory CloudMessageAnswer([void updates(CloudMessageAnswerBuilder b)]) =
      _$CloudMessageAnswer;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudMessageAnswerBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudMessageAnswer> get serializer =>
      _$CloudMessageAnswerSerializer();
}

class _$CloudMessageAnswerSerializer
    implements PrimitiveSerializer<CloudMessageAnswer> {
  @override
  final Iterable<Type> types = const [CloudMessageAnswer, _$CloudMessageAnswer];

  @override
  final String wireName = r'CloudMessageAnswer';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudMessageAnswer object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'session_id';
    yield serializers.serialize(
      object.sessionId,
      specifiedType: const FullType(String),
    );
    yield r'message_id';
    yield serializers.serialize(
      object.messageId,
      specifiedType: const FullType(String),
    );
    yield r'send_again';
    yield serializers.serialize(
      object.sendAgain,
      specifiedType: const FullType(bool),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudMessageAnswer object, {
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
    required CloudMessageAnswerBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'session_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.sessionId = valueDes;
          break;
        case r'message_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.messageId = valueDes;
          break;
        case r'send_again':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.sendAgain = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudMessageAnswer deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudMessageAnswerBuilder();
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
