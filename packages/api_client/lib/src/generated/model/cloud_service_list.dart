//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_service_state.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_service_list.g.dart';

/// The reporting services.
///
/// Properties:
/// * [items] - The services.
@BuiltValue()
abstract class CloudServiceList
    implements Built<CloudServiceList, CloudServiceListBuilder> {
  /// The services.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudServiceState> get items;

  CloudServiceList._();

  factory CloudServiceList([void updates(CloudServiceListBuilder b)]) =
      _$CloudServiceList;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudServiceListBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudServiceList> get serializer =>
      _$CloudServiceListSerializer();
}

class _$CloudServiceListSerializer
    implements PrimitiveSerializer<CloudServiceList> {
  @override
  final Iterable<Type> types = const [CloudServiceList, _$CloudServiceList];

  @override
  final String wireName = r'CloudServiceList';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudServiceList object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudServiceState)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudServiceList object, {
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
    required CloudServiceListBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudServiceState),
            ]),
          ) as BuiltList<CloudServiceState>;
          result.items.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudServiceList deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudServiceListBuilder();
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
