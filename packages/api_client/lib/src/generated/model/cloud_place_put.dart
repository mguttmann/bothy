//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_place_choice.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_place_put.g.dart';

/// Request of `cloud.place.set`.
///
/// Properties:
/// * [place] - The switch.
/// * [reason] - Why, for example why this work stays local; not stored for `inherit`.
@BuiltValue()
abstract class CloudPlacePut
    implements Built<CloudPlacePut, CloudPlacePutBuilder> {
  /// The switch.
  @BuiltValueField(wireName: r'place')
  CloudPlaceChoice get place;
  // enum placeEnum {  inherit,  cloud,  local,  };

  /// Why, for example why this work stays local; not stored for `inherit`.
  @BuiltValueField(wireName: r'reason')
  String? get reason;

  CloudPlacePut._();

  factory CloudPlacePut([void updates(CloudPlacePutBuilder b)]) =
      _$CloudPlacePut;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudPlacePutBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudPlacePut> get serializer =>
      _$CloudPlacePutSerializer();
}

class _$CloudPlacePutSerializer implements PrimitiveSerializer<CloudPlacePut> {
  @override
  final Iterable<Type> types = const [CloudPlacePut, _$CloudPlacePut];

  @override
  final String wireName = r'CloudPlacePut';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudPlacePut object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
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
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudPlacePut object, {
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
    required CloudPlacePutBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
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
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudPlacePut deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudPlacePutBuilder();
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
