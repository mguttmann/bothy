//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_run_place_source.dart';
import 'package:api_client/src/generated/model/cloud_place_value.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_run_place.g.dart';

/// Where the session of a run works.
///
/// Properties:
/// * [place] - The place.
/// * [source_] - What decided.
@BuiltValue()
abstract class CloudRunPlace
    implements Built<CloudRunPlace, CloudRunPlaceBuilder> {
  /// The place.
  @BuiltValueField(wireName: r'place')
  CloudPlaceValue get place;
  // enum placeEnum {  cloud,  local,  };

  /// What decided.
  @BuiltValueField(wireName: r'source')
  CloudRunPlaceSource get source_;
  // enum source_Enum {  session,  run,  thread,  channel,  default,  };

  CloudRunPlace._();

  factory CloudRunPlace([void updates(CloudRunPlaceBuilder b)]) =
      _$CloudRunPlace;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudRunPlaceBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudRunPlace> get serializer =>
      _$CloudRunPlaceSerializer();
}

class _$CloudRunPlaceSerializer implements PrimitiveSerializer<CloudRunPlace> {
  @override
  final Iterable<Type> types = const [CloudRunPlace, _$CloudRunPlace];

  @override
  final String wireName = r'CloudRunPlace';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudRunPlace object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'place';
    yield serializers.serialize(
      object.place,
      specifiedType: const FullType(CloudPlaceValue),
    );
    yield r'source';
    yield serializers.serialize(
      object.source_,
      specifiedType: const FullType(CloudRunPlaceSource),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudRunPlace object, {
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
    required CloudRunPlaceBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'place':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudPlaceValue),
          ) as CloudPlaceValue;
          result.place = valueDes;
          break;
        case r'source':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudRunPlaceSource),
          ) as CloudRunPlaceSource;
          result.source_ = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudRunPlace deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudRunPlaceBuilder();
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
