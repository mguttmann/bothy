//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_place_value.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_settings.g.dart';

/// The wishes of the owner for cloud sessions. An absent limit of orders means the own value of the cloud service.
///
/// Properties:
/// * [startsPaused] - No new cloud session starts while true.
/// * [defaultPlace] - Place of a channel without an own switch.
/// * [maxSessions] - Most cloud sessions at the same time on all accounts together. Absent: no total limit.
/// * [maxSessionsPerAccount] - Most cloud sessions at the same time on one account; 15 when the owner sets nothing.
/// * [maxOrdersPerRun] - Most orders of one run.
/// * [maxOrdersPerDay] - Most orders of one day.
/// * [version] - Version for `If-Match`.
/// * [updatedAt] - Last change.
@BuiltValue()
abstract class CloudSettings
    implements Built<CloudSettings, CloudSettingsBuilder> {
  /// No new cloud session starts while true.
  @BuiltValueField(wireName: r'starts_paused')
  bool get startsPaused;

  /// Place of a channel without an own switch.
  @BuiltValueField(wireName: r'default_place')
  CloudPlaceValue get defaultPlace;
  // enum defaultPlaceEnum {  cloud,  local,  };

  /// Most cloud sessions at the same time on all accounts together. Absent: no total limit.
  @BuiltValueField(wireName: r'max_sessions')
  int? get maxSessions;

  /// Most cloud sessions at the same time on one account; 15 when the owner sets nothing.
  @BuiltValueField(wireName: r'max_sessions_per_account')
  int get maxSessionsPerAccount;

  /// Most orders of one run.
  @BuiltValueField(wireName: r'max_orders_per_run')
  int? get maxOrdersPerRun;

  /// Most orders of one day.
  @BuiltValueField(wireName: r'max_orders_per_day')
  int? get maxOrdersPerDay;

  /// Version for `If-Match`.
  @BuiltValueField(wireName: r'version')
  int get version;

  /// Last change.
  @BuiltValueField(wireName: r'updated_at')
  DateTime get updatedAt;

  CloudSettings._();

  factory CloudSettings([void updates(CloudSettingsBuilder b)]) =
      _$CloudSettings;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSettingsBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSettings> get serializer =>
      _$CloudSettingsSerializer();
}

class _$CloudSettingsSerializer implements PrimitiveSerializer<CloudSettings> {
  @override
  final Iterable<Type> types = const [CloudSettings, _$CloudSettings];

  @override
  final String wireName = r'CloudSettings';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSettings object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'starts_paused';
    yield serializers.serialize(
      object.startsPaused,
      specifiedType: const FullType(bool),
    );
    yield r'default_place';
    yield serializers.serialize(
      object.defaultPlace,
      specifiedType: const FullType(CloudPlaceValue),
    );
    if (object.maxSessions != null) {
      yield r'max_sessions';
      yield serializers.serialize(
        object.maxSessions,
        specifiedType: const FullType(int),
      );
    }
    yield r'max_sessions_per_account';
    yield serializers.serialize(
      object.maxSessionsPerAccount,
      specifiedType: const FullType(int),
    );
    if (object.maxOrdersPerRun != null) {
      yield r'max_orders_per_run';
      yield serializers.serialize(
        object.maxOrdersPerRun,
        specifiedType: const FullType(int),
      );
    }
    if (object.maxOrdersPerDay != null) {
      yield r'max_orders_per_day';
      yield serializers.serialize(
        object.maxOrdersPerDay,
        specifiedType: const FullType(int),
      );
    }
    yield r'version';
    yield serializers.serialize(
      object.version,
      specifiedType: const FullType(int),
    );
    yield r'updated_at';
    yield serializers.serialize(
      object.updatedAt,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSettings object, {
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
    required CloudSettingsBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'starts_paused':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.startsPaused = valueDes;
          break;
        case r'default_place':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudPlaceValue),
          ) as CloudPlaceValue;
          result.defaultPlace = valueDes;
          break;
        case r'max_sessions':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.maxSessions = valueDes;
          break;
        case r'max_sessions_per_account':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(int),
          ) as int;
          result.maxSessionsPerAccount = valueDes;
          break;
        case r'max_orders_per_run':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.maxOrdersPerRun = valueDes;
          break;
        case r'max_orders_per_day':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.maxOrdersPerDay = valueDes;
          break;
        case r'version':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(int),
          ) as int;
          result.version = valueDes;
          break;
        case r'updated_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.updatedAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudSettings deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSettingsBuilder();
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
