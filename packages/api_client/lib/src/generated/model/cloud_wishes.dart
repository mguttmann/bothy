//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/field_error.dart';
import 'package:api_client/src/generated/model/cloud_message_answer.dart';
import 'package:api_client/src/generated/model/cloud_stop_request.dart';
import 'package:built_collection/built_collection.dart';
import 'package:api_client/src/generated/model/cloud_settings.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_wishes.g.dart';

/// What the services have to respect.
///
/// Properties:
/// * [settings] - Pause, default place and limits.
/// * [pausedAccountIds] - Accounts the owner paused.
/// * [stopSessionIds] - Sessions the owner wants to end; each stays in the list until the service reports a state in which the session ended.
/// * [stopRequests] - The sessions of `stop_session_ids`, each with the time of the wish. A wish means the work of before its time, so a service that never reported an end does not stop later work.
/// * [messageAnswers] - Answers of the owner about messages in doubt; each stays until the service reports another state or message.
/// * [skipped] - Parts of this report that were not stored because they are invalid, and states that were stored as `unknown`. The pointer names the member of the request; everything else was stored.
@BuiltValue()
abstract class CloudWishes implements Built<CloudWishes, CloudWishesBuilder> {
  /// Pause, default place and limits.
  @BuiltValueField(wireName: r'settings')
  CloudSettings get settings;

  /// Accounts the owner paused.
  @BuiltValueField(wireName: r'paused_account_ids')
  BuiltList<String> get pausedAccountIds;

  /// Sessions the owner wants to end; each stays in the list until the service reports a state in which the session ended.
  @BuiltValueField(wireName: r'stop_session_ids')
  BuiltList<String> get stopSessionIds;

  /// The sessions of `stop_session_ids`, each with the time of the wish. A wish means the work of before its time, so a service that never reported an end does not stop later work.
  @BuiltValueField(wireName: r'stop_requests')
  BuiltList<CloudStopRequest> get stopRequests;

  /// Answers of the owner about messages in doubt; each stays until the service reports another state or message.
  @BuiltValueField(wireName: r'message_answers')
  BuiltList<CloudMessageAnswer> get messageAnswers;

  /// Parts of this report that were not stored because they are invalid, and states that were stored as `unknown`. The pointer names the member of the request; everything else was stored.
  @BuiltValueField(wireName: r'skipped')
  BuiltList<FieldError> get skipped;

  CloudWishes._();

  factory CloudWishes([void updates(CloudWishesBuilder b)]) = _$CloudWishes;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudWishesBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudWishes> get serializer => _$CloudWishesSerializer();
}

class _$CloudWishesSerializer implements PrimitiveSerializer<CloudWishes> {
  @override
  final Iterable<Type> types = const [CloudWishes, _$CloudWishes];

  @override
  final String wireName = r'CloudWishes';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudWishes object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'settings';
    yield serializers.serialize(
      object.settings,
      specifiedType: const FullType(CloudSettings),
    );
    yield r'paused_account_ids';
    yield serializers.serialize(
      object.pausedAccountIds,
      specifiedType: const FullType(BuiltList, [FullType(String)]),
    );
    yield r'stop_session_ids';
    yield serializers.serialize(
      object.stopSessionIds,
      specifiedType: const FullType(BuiltList, [FullType(String)]),
    );
    yield r'stop_requests';
    yield serializers.serialize(
      object.stopRequests,
      specifiedType: const FullType(BuiltList, [FullType(CloudStopRequest)]),
    );
    yield r'message_answers';
    yield serializers.serialize(
      object.messageAnswers,
      specifiedType: const FullType(BuiltList, [FullType(CloudMessageAnswer)]),
    );
    yield r'skipped';
    yield serializers.serialize(
      object.skipped,
      specifiedType: const FullType(BuiltList, [FullType(FieldError)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudWishes object, {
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
    required CloudWishesBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'settings':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudSettings),
          ) as CloudSettings;
          result.settings.replace(valueDes);
          break;
        case r'paused_account_ids':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(String)]),
          ) as BuiltList<String>;
          result.pausedAccountIds.replace(valueDes);
          break;
        case r'stop_session_ids':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(String)]),
          ) as BuiltList<String>;
          result.stopSessionIds.replace(valueDes);
          break;
        case r'stop_requests':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudStopRequest),
            ]),
          ) as BuiltList<CloudStopRequest>;
          result.stopRequests.replace(valueDes);
          break;
        case r'message_answers':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudMessageAnswer),
            ]),
          ) as BuiltList<CloudMessageAnswer>;
          result.messageAnswers.replace(valueDes);
          break;
        case r'skipped':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(FieldError)]),
          ) as BuiltList<FieldError>;
          result.skipped.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudWishes deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudWishesBuilder();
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
