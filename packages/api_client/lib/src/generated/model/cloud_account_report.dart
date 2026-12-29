//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_usage_report.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_report.g.dart';

/// The state of one account in a report.
///
/// Properties:
/// * [id] - ID that the local service chose: a UUID of any version, never an ID of the provider.
/// * [label] - Name the owner chose, 1 to 64 characters; never an email address. With an invalid one a known account keeps its name, and a new one is skipped.
/// * [cloudEnabled] - The account may take cloud sessions.
/// * [localLogin] - A value of `CloudLocalLogin`: whether the local machines can use the login of this account, and whether they use it now. Another value keeps the stored one.
/// * [localLoginSince] - Since when `local_login` holds at the service. An older one than the stored one changes nothing, and an `active` older than that of another account counts as `available`.
/// * [next] - The account the seat service would switch to next. True ends it for every other account, absent keeps what is stored; a second one in a report is not stored.
/// * [usage] - A new reading; absent keeps the stored one.
/// * [loginExpiresAt] - When the login expires; absent when unknown.
@BuiltValue()
abstract class CloudAccountReport
    implements Built<CloudAccountReport, CloudAccountReportBuilder> {
  /// ID that the local service chose: a UUID of any version, never an ID of the provider.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// Name the owner chose, 1 to 64 characters; never an email address. With an invalid one a known account keeps its name, and a new one is skipped.
  @BuiltValueField(wireName: r'label')
  String get label;

  /// The account may take cloud sessions.
  @BuiltValueField(wireName: r'cloud_enabled')
  bool get cloudEnabled;

  /// A value of `CloudLocalLogin`: whether the local machines can use the login of this account, and whether they use it now. Another value keeps the stored one.
  @BuiltValueField(wireName: r'local_login')
  String get localLogin;

  /// Since when `local_login` holds at the service. An older one than the stored one changes nothing, and an `active` older than that of another account counts as `available`.
  @BuiltValueField(wireName: r'local_login_since')
  DateTime get localLoginSince;

  /// The account the seat service would switch to next. True ends it for every other account, absent keeps what is stored; a second one in a report is not stored.
  @BuiltValueField(wireName: r'next')
  bool? get next;

  /// A new reading; absent keeps the stored one.
  @BuiltValueField(wireName: r'usage')
  CloudUsageReport? get usage;

  /// When the login expires; absent when unknown.
  @BuiltValueField(wireName: r'login_expires_at')
  DateTime? get loginExpiresAt;

  CloudAccountReport._();

  factory CloudAccountReport([void updates(CloudAccountReportBuilder b)]) =
      _$CloudAccountReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountReport> get serializer =>
      _$CloudAccountReportSerializer();
}

class _$CloudAccountReportSerializer
    implements PrimitiveSerializer<CloudAccountReport> {
  @override
  final Iterable<Type> types = const [CloudAccountReport, _$CloudAccountReport];

  @override
  final String wireName = r'CloudAccountReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountReport object, {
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
      specifiedType: const FullType(String),
    );
    yield r'local_login_since';
    yield serializers.serialize(
      object.localLoginSince,
      specifiedType: const FullType(DateTime),
    );
    if (object.next != null) {
      yield r'next';
      yield serializers.serialize(
        object.next,
        specifiedType: const FullType(bool),
      );
    }
    if (object.usage != null) {
      yield r'usage';
      yield serializers.serialize(
        object.usage,
        specifiedType: const FullType(CloudUsageReport),
      );
    }
    if (object.loginExpiresAt != null) {
      yield r'login_expires_at';
      yield serializers.serialize(
        object.loginExpiresAt,
        specifiedType: const FullType(DateTime),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountReport object, {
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
    required CloudAccountReportBuilder result,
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
            specifiedType: const FullType(String),
          ) as String;
          result.localLogin = valueDes;
          break;
        case r'local_login_since':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.localLoginSince = valueDes;
          break;
        case r'next':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(bool),
          ) as bool?;
          if (valueDes == null) continue;
          result.next = valueDes;
          break;
        case r'usage':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(CloudUsageReport),
          ) as CloudUsageReport?;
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
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountReportBuilder();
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
