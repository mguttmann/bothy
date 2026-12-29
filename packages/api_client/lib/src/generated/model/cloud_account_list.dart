//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_account.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_list.g.dart';

/// The accounts by label.
///
/// Properties:
/// * [items] - The accounts.
@BuiltValue()
abstract class CloudAccountList
    implements Built<CloudAccountList, CloudAccountListBuilder> {
  /// The accounts.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudAccount> get items;

  CloudAccountList._();

  factory CloudAccountList([void updates(CloudAccountListBuilder b)]) =
      _$CloudAccountList;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountListBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountList> get serializer =>
      _$CloudAccountListSerializer();
}

class _$CloudAccountListSerializer
    implements PrimitiveSerializer<CloudAccountList> {
  @override
  final Iterable<Type> types = const [CloudAccountList, _$CloudAccountList];

  @override
  final String wireName = r'CloudAccountList';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountList object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudAccount)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountList object, {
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
    required CloudAccountListBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(CloudAccount)]),
          ) as BuiltList<CloudAccount>;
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
  CloudAccountList deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountListBuilder();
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
