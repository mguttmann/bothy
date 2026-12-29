//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_account_use.dart';
import 'package:api_client/src/generated/model/cloud_usage.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account.g.dart';

/// An account of the owner. Never an email address, an organization, an ID of the provider or anything of a login.
///
/// Properties:
/// * [id] - ID that the local service chose, never an ID of the provider.
/// * [label] - Name the owner chose; never an email address, so `@` is refused.
/// * [use] - What the login is for.
/// * [activeLocal] - This account is the active login of the local machines.
/// * [paused] - The owner paused the account.
/// * [usage] - Last reading; absent before the first one.
/// * [loginExpiresAt] - When the login expires; absent when unknown.
/// * [reportedAt] - Last report.
@BuiltValue()
abstract class CloudAccount
    implements Built<CloudAccount, CloudAccountBuilder> {
  /// ID that the local service chose, never an ID of the provider.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// Name the owner chose; never an email address, so `@` is refused.
  @BuiltValueField(wireName: r'label')
  String get label;

  /// What the login is for.
  @BuiltValueField(wireName: r'use')
  CloudAccountUse get use;
  // enum useEnum {  cloud,  local,  };

  /// This account is the active login of the local machines.
  @BuiltValueField(wireName: r'active_local')
  bool get activeLocal;

  /// The owner paused the account.
  @BuiltValueField(wireName: r'paused')
  bool get paused;

  /// Last reading; absent before the first one.
  @BuiltValueField(wireName: r'usage')
  CloudUsage? get usage;

  /// When the login expires; absent when unknown.
  @BuiltValueField(wireName: r'login_expires_at')
  DateTime? get loginExpiresAt;

  /// Last report.
  @BuiltValueField(wireName: r'reported_at')
  DateTime get reportedAt;

  CloudAccount._();

  factory CloudAccount([void updates(CloudAccountBuilder b)]) = _$CloudAccount;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccount> get serializer => _$CloudAccountSerializer();
}

class _$CloudAccountSerializer implements PrimitiveSerializer<CloudAccount> {
  @override
  final Iterable<Type> types = const [CloudAccount, _$CloudAccount];

  @override
  final String wireName = r'CloudAccount';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccount object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'id';
    yield serializers.serialize(
      object.id,
      specifiedType: const FullType(String),
    );
    yield r'label';
    yield serializers.serialize(
      object.label,
      specifiedType: const FullType(String),
    );
    yield r'use';
    yield serializers.serialize(
      object.use,
      specifiedType: const FullType(CloudAccountUse),
    );
    yield r'active_local';
    yield serializers.serialize(
      object.activeLocal,
      specifiedType: const FullType(bool),
    );
    yield r'paused';
    yield serializers.serialize(
      object.paused,
      specifiedType: const FullType(bool),
    );
    if (object.usage != null) {
      yield r'usage';
      yield serializers.serialize(
        object.usage,
        specifiedType: const FullType(CloudUsage),
      );
    }
    if (object.loginExpiresAt != null) {
      yield r'login_expires_at';
      yield serializers.serialize(
        object.loginExpiresAt,
        specifiedType: const FullType(DateTime),
      );
    }
    yield r'reported_at';
    yield serializers.serialize(
      object.reportedAt,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccount object, {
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
    required CloudAccountBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.id = valueDes;
          break;
        case r'label':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.label = valueDes;
          break;
        case r'use':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudAccountUse),
          ) as CloudAccountUse;
          result.use = valueDes;
          break;
        case r'active_local':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.activeLocal = valueDes;
          break;
        case r'paused':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.paused = valueDes;
          break;
        case r'usage':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(CloudUsage),
          ) as CloudUsage?;
          if (valueDes == null) continue;
          result.usage.replace(valueDes);
          break;
        case r'login_expires_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(DateTime),
          ) as DateTime?;
          if (valueDes == null) continue;
          result.loginExpiresAt = valueDes;
          break;
        case r'reported_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.reportedAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccount deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountBuilder();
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
