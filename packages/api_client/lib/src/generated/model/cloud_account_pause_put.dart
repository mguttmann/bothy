//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_pause_put.g.dart';

/// Request of `cloud.account.pause`.
///
/// Properties:
/// * [paused] - Whether the account is paused.
@BuiltValue()
abstract class CloudAccountPausePut
    implements Built<CloudAccountPausePut, CloudAccountPausePutBuilder> {
  /// Whether the account is paused.
  @BuiltValueField(wireName: r'paused')
  bool get paused;

  CloudAccountPausePut._();

  factory CloudAccountPausePut([void updates(CloudAccountPausePutBuilder b)]) =
      _$CloudAccountPausePut;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountPausePutBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountPausePut> get serializer =>
      _$CloudAccountPausePutSerializer();
}

class _$CloudAccountPausePutSerializer
    implements PrimitiveSerializer<CloudAccountPausePut> {
  @override
  final Iterable<Type> types = const [
    CloudAccountPausePut,
    _$CloudAccountPausePut,
  ];

  @override
  final String wireName = r'CloudAccountPausePut';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountPausePut object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'paused';
    yield serializers.serialize(
      object.paused,
      specifiedType: const FullType(bool),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountPausePut object, {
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
    required CloudAccountPausePutBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'paused':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.paused = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountPausePut deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountPausePutBuilder();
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
