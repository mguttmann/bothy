//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_alert.g.dart';

/// Something a service warns about. The app has the text.
///
/// Properties:
/// * [code] - Stable code, for example `login_expires_soon`; never free text.
/// * [accountId] - The account it is about; absent when it is about none.
/// * [since] - Since when.
@BuiltValue()
abstract class CloudAlert implements Built<CloudAlert, CloudAlertBuilder> {
  /// Stable code, for example `login_expires_soon`; never free text.
  @BuiltValueField(wireName: r'code')
  String get code;

  /// The account it is about; absent when it is about none.
  @BuiltValueField(wireName: r'account_id')
  String? get accountId;

  /// Since when.
  @BuiltValueField(wireName: r'since')
  DateTime get since;

  CloudAlert._();

  factory CloudAlert([void updates(CloudAlertBuilder b)]) = _$CloudAlert;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAlertBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAlert> get serializer => _$CloudAlertSerializer();
}

class _$CloudAlertSerializer implements PrimitiveSerializer<CloudAlert> {
  @override
  final Iterable<Type> types = const [CloudAlert, _$CloudAlert];

  @override
  final String wireName = r'CloudAlert';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAlert object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'code';
    yield serializers.serialize(
      object.code,
      specifiedType: const FullType(String),
    );
    if (object.accountId != null) {
      yield r'account_id';
      yield serializers.serialize(
        object.accountId,
        specifiedType: const FullType(String),
      );
    }
    yield r'since';
    yield serializers.serialize(
      object.since,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAlert object, {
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
    required CloudAlertBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'code':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.code = valueDes;
          break;
        case r'account_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.accountId = valueDes;
          break;
        case r'since':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.since = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAlert deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAlertBuilder();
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
