//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session_answer.g.dart';

/// Request of `cloud.session.answer`.
///
/// Properties:
/// * [messageId] - `unclear_message_id` of the session, so an answer never meets a later message.
/// * [sendAgain] - True: send it again. False: leave it.
@BuiltValue()
abstract class CloudSessionAnswer
    implements Built<CloudSessionAnswer, CloudSessionAnswerBuilder> {
  /// `unclear_message_id` of the session, so an answer never meets a later message.
  @BuiltValueField(wireName: r'message_id')
  String get messageId;

  /// True: send it again. False: leave it.
  @BuiltValueField(wireName: r'send_again')
  bool get sendAgain;

  CloudSessionAnswer._();

  factory CloudSessionAnswer([void updates(CloudSessionAnswerBuilder b)]) =
      _$CloudSessionAnswer;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSessionAnswerBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSessionAnswer> get serializer =>
      _$CloudSessionAnswerSerializer();
}

class _$CloudSessionAnswerSerializer
    implements PrimitiveSerializer<CloudSessionAnswer> {
  @override
  final Iterable<Type> types = const [CloudSessionAnswer, _$CloudSessionAnswer];

  @override
  final String wireName = r'CloudSessionAnswer';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSessionAnswer object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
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
    CloudSessionAnswer object, {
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
    required CloudSessionAnswerBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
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
  CloudSessionAnswer deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSessionAnswerBuilder();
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
