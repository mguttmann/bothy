//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_place_choice.dart';
import 'package:api_client/src/generated/model/cloud_place_value.dart';
import 'package:api_client/src/generated/model/cloud_place_source.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_place.g.dart';

/// The switch of one channel or thread and the place that applies to a session that starts now. Exactly one of `channel_id` and `thread_id` is set.
///
/// Properties:
/// * [channelId] - The channel.
/// * [threadId] - The thread.
/// * [place] - The own switch.
/// * [reason] - Reason of the own switch.
/// * [effective] - The place after inheritance.
/// * [source_] - The level that decided.
/// * [updatedAt] - Last change of the own switch; absent for `inherit`.
@BuiltValue()
abstract class CloudPlace implements Built<CloudPlace, CloudPlaceBuilder> {
  /// The channel.
  @BuiltValueField(wireName: r'channel_id')
  String? get channelId;

  /// The thread.
  @BuiltValueField(wireName: r'thread_id')
  String? get threadId;

  /// The own switch.
  @BuiltValueField(wireName: r'place')
  CloudPlaceChoice get place;
  // enum placeEnum {  inherit,  cloud,  local,  };

  /// Reason of the own switch.
  @BuiltValueField(wireName: r'reason')
  String? get reason;

  /// The place after inheritance.
  @BuiltValueField(wireName: r'effective')
  CloudPlaceValue get effective;
  // enum effectiveEnum {  cloud,  local,  };

  /// The level that decided.
  @BuiltValueField(wireName: r'source')
  CloudPlaceSource get source_;
  // enum source_Enum {  thread,  channel,  default,  };

  /// Last change of the own switch; absent for `inherit`.
  @BuiltValueField(wireName: r'updated_at')
  DateTime? get updatedAt;

  CloudPlace._();

  factory CloudPlace([void updates(CloudPlaceBuilder b)]) = _$CloudPlace;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudPlaceBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudPlace> get serializer => _$CloudPlaceSerializer();
}

class _$CloudPlaceSerializer implements PrimitiveSerializer<CloudPlace> {
  @override
  final Iterable<Type> types = const [CloudPlace, _$CloudPlace];

  @override
  final String wireName = r'CloudPlace';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudPlace object, {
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
      specifiedType: const FullType(CloudPlaceChoice),
    );
    if (object.reason != null) {
      yield r'reason';
      yield serializers.serialize(
        object.reason,
        specifiedType: const FullType(String),
      );
    }
    yield r'effective';
    yield serializers.serialize(
      object.effective,
      specifiedType: const FullType(CloudPlaceValue),
    );
    yield r'source';
    yield serializers.serialize(
      object.source_,
      specifiedType: const FullType(CloudPlaceSource),
    );
    if (object.updatedAt != null) {
      yield r'updated_at';
      yield serializers.serialize(
        object.updatedAt,
        specifiedType: const FullType(DateTime),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudPlace object, {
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
    required CloudPlaceBuilder result,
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
            specifiedType: const FullType(CloudPlaceChoice),
          ) as CloudPlaceChoice;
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
        case r'effective':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudPlaceValue),
          ) as CloudPlaceValue;
          result.effective = valueDes;
          break;
        case r'source':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudPlaceSource),
          ) as CloudPlaceSource;
          result.source_ = valueDes;
          break;
        case r'updated_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(DateTime),
          ) as DateTime?;
          if (valueDes == null) continue;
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
  CloudPlace deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudPlaceBuilder();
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
