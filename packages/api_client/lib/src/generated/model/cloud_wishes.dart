//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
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
@BuiltValue()
abstract class CloudWishes implements Built<CloudWishes, CloudWishesBuilder> {
  /// Pause, default place and limits.
  @BuiltValueField(wireName: r'settings')
  CloudSettings get settings;

  /// Accounts the owner paused.
  @BuiltValueField(wireName: r'paused_account_ids')
  BuiltList<String> get pausedAccountIds;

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
