//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_local_login.dart';
import 'package:api_client/src/generated/model/cloud_usage.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account.g.dart';

/// An account of the owner. Never an email address, an organization, an ID of the provider or anything of a login.
///
/// Properties:
/// * [id] - ID that the local service chose: a UUID of any version, never an ID of the provider.
/// * [label] - Name the owner chose; never an email address, so `@` is refused.
/// * [cloudEnabled] - The account may take cloud sessions.
/// * [localLogin] - Whether the local machines can use the login of this account, and whether they use it now.
/// * [paused] - The owner paused the account for new cloud sessions. It does not move the local login.
/// * [next] - The account the seat service would switch to next; true for at most one.
/// * [usage] - Last reading; absent before the first one.
/// * [loginExpiresAt] - When the login expires; absent when unknown.
/// * [reportedAt] - Last report.
@BuiltValue()
abstract class CloudAccount
    implements Built<CloudAccount, CloudAccountBuilder> {
  /// ID that the local service chose: a UUID of any version, never an ID of the provider.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// Name the owner chose; never an email address, so `@` is refused.
  @BuiltValueField(wireName: r'label')
  String get label;

  /// The account may take cloud sessions.
  @BuiltValueField(wireName: r'cloud_enabled')
  bool get cloudEnabled;

  /// Whether the local machines can use the login of this account, and whether they use it now.
  @BuiltValueField(wireName: r'local_login')
  CloudLocalLogin get localLogin;
  // enum localLoginEnum {  none,  available,  active,  };

  /// The owner paused the account for new cloud sessions. It does not move the local login.
  @BuiltValueField(wireName: r'paused')
  bool get paused;

  /// The account the seat service would switch to next; true for at most one.
  @BuiltValueField(wireName: r'next')
  bool get next;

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
    yield r'cloud_enabled';
    yield serializers.serialize(
      object.cloudEnabled,
      specifiedType: const FullType(bool),
    );
    yield r'local_login';
    yield serializers.serialize(
      object.localLogin,
      specifiedType: const FullType(CloudLocalLogin),
    );
    yield r'paused';
    yield serializers.serialize(
      object.paused,
      specifiedType: const FullType(bool),
    );
    yield r'next';
    yield serializers.serialize(
      object.next,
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
        case r'cloud_enabled':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.cloudEnabled = valueDes;
          break;
        case r'local_login':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudLocalLogin),
          ) as CloudLocalLogin;
          result.localLogin = valueDes;
          break;
        case r'paused':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.paused = valueDes;
          break;
        case r'next':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.next = valueDes;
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
