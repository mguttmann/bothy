//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_place_setting.dart';
import 'package:built_collection/built_collection.dart';
import 'package:api_client/src/generated/model/cloud_place_value.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_place_page.g.dart';

/// One page of switches.
///
/// Properties:
/// * [defaultPlace] - Place of a channel without an own switch.
/// * [items] - The switches.
/// * [nextCursor] - Absent on the last page.
@BuiltValue()
abstract class CloudPlacePage
    implements Built<CloudPlacePage, CloudPlacePageBuilder> {
  /// Place of a channel without an own switch.
  @BuiltValueField(wireName: r'default_place')
  CloudPlaceValue get defaultPlace;
  // enum defaultPlaceEnum {  cloud,  local,  };

  /// The switches.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudPlaceSetting> get items;

  /// Absent on the last page.
  @BuiltValueField(wireName: r'next_cursor')
  String? get nextCursor;

  CloudPlacePage._();

  factory CloudPlacePage([void updates(CloudPlacePageBuilder b)]) =
      _$CloudPlacePage;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudPlacePageBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudPlacePage> get serializer =>
      _$CloudPlacePageSerializer();
}

class _$CloudPlacePageSerializer
    implements PrimitiveSerializer<CloudPlacePage> {
  @override
  final Iterable<Type> types = const [CloudPlacePage, _$CloudPlacePage];

  @override
  final String wireName = r'CloudPlacePage';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudPlacePage object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'default_place';
    yield serializers.serialize(
      object.defaultPlace,
      specifiedType: const FullType(CloudPlaceValue),
    );
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudPlaceSetting)]),
    );
    if (object.nextCursor != null) {
      yield r'next_cursor';
      yield serializers.serialize(
        object.nextCursor,
        specifiedType: const FullType(String),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudPlacePage object, {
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
    required CloudPlacePageBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'default_place':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudPlaceValue),
          ) as CloudPlaceValue;
          result.defaultPlace = valueDes;
          break;
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudPlaceSetting),
            ]),
          ) as BuiltList<CloudPlaceSetting>;
          result.items.replace(valueDes);
          break;
        case r'next_cursor':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.nextCursor = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudPlacePage deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudPlacePageBuilder();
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
