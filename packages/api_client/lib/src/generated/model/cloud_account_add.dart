//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_add.g.dart';

/// Request to add an account (`cloud.account.sign_in`).
///
/// Properties:
/// * [label] - Name for the new account; never an email address, so `@` is refused.
@BuiltValue()
abstract class CloudAccountAdd
    implements Built<CloudAccountAdd, CloudAccountAddBuilder> {
  /// Name for the new account; never an email address, so `@` is refused.
  @BuiltValueField(wireName: r'label')
  String get label;

  CloudAccountAdd._();

  factory CloudAccountAdd([void updates(CloudAccountAddBuilder b)]) =
      _$CloudAccountAdd;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountAddBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountAdd> get serializer =>
      _$CloudAccountAddSerializer();
}

class _$CloudAccountAddSerializer
    implements PrimitiveSerializer<CloudAccountAdd> {
  @override
  final Iterable<Type> types = const [CloudAccountAdd, _$CloudAccountAdd];

  @override
  final String wireName = r'CloudAccountAdd';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountAdd object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'label';
    yield serializers.serialize(
      object.label,
      specifiedType: const FullType(String),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountAdd object, {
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
    required CloudAccountAddBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'label':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.label = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountAdd deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountAddBuilder();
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
