//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_place_value.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_place_setting.g.dart';

/// One switch that is not `inherit`. Exactly one of `channel_id` and `thread_id` is set.
///
/// Properties:
/// * [channelId] - The channel.
/// * [threadId] - The thread.
/// * [place] - The place.
/// * [reason] - Why.
/// * [updatedAt] - Last change.
@BuiltValue()
abstract class CloudPlaceSetting
    implements Built<CloudPlaceSetting, CloudPlaceSettingBuilder> {
  /// The channel.
  @BuiltValueField(wireName: r'channel_id')
  String? get channelId;

  /// The thread.
  @BuiltValueField(wireName: r'thread_id')
  String? get threadId;

  /// The place.
  @BuiltValueField(wireName: r'place')
  CloudPlaceValue get place;
  // enum placeEnum {  cloud,  local,  };

  /// Why.
  @BuiltValueField(wireName: r'reason')
  String? get reason;

  /// Last change.
  @BuiltValueField(wireName: r'updated_at')
  DateTime get updatedAt;

  CloudPlaceSetting._();

  factory CloudPlaceSetting([void updates(CloudPlaceSettingBuilder b)]) =
      _$CloudPlaceSetting;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudPlaceSettingBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudPlaceSetting> get serializer =>
      _$CloudPlaceSettingSerializer();
}

class _$CloudPlaceSettingSerializer
    implements PrimitiveSerializer<CloudPlaceSetting> {
  @override
  final Iterable<Type> types = const [CloudPlaceSetting, _$CloudPlaceSetting];

  @override
  final String wireName = r'CloudPlaceSetting';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudPlaceSetting object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    if (object.channelId != null) {
      yield r'channel_id';
      yield serializers.serialize(
        object.channelId,
        specifiedType: const FullType(String),
      );
    }
    if (object.threadId != null) {
      yield r'thread_id';
      yield serializers.serialize(
        object.threadId,
        specifiedType: const FullType(String),
      );
    }
    yield r'place';
    yield serializers.serialize(
      object.place,
      specifiedType: const FullType(CloudPlaceValue),
    );
    if (object.reason != null) {
      yield r'reason';
      yield serializers.serialize(
        object.reason,
        specifiedType: const FullType(String),
      );
    }
    yield r'updated_at';
    yield serializers.serialize(
      object.updatedAt,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudPlaceSetting object, {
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
    required CloudPlaceSettingBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'channel_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.channelId = valueDes;
          break;
        case r'thread_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.threadId = valueDes;
          break;
        case r'place':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudPlaceValue),
          ) as CloudPlaceValue;
          result.place = valueDes;
          break;
        case r'reason':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.reason = valueDes;
          break;
        case r'updated_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.updatedAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudPlaceSetting deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudPlaceSettingBuilder();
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
