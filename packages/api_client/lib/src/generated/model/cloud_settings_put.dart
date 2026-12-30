//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_place_value.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_settings_put.g.dart';

/// Request of `cloud.settings.set`: all wishes. An absent `max_sessions` means no total limit, an absent `max_sessions_per_account` 15, and an absent limit of orders the own value of the cloud service.
///
/// Properties:
/// * [startsPaused] - No new cloud session starts while true.
/// * [defaultPlace] - Place of a channel without an own switch.
/// * [maxSessions] - Most cloud sessions at the same time on all accounts together. Absent: no total limit.
/// * [maxSessionsPerAccount] - Most cloud sessions at the same time on one account; 15 when the owner sets nothing.
/// * [maxOrdersPerRun] - Most orders of one run.
/// * [maxOrdersPerDay] - Most orders of one day.
@BuiltValue()
abstract class CloudSettingsPut
    implements Built<CloudSettingsPut, CloudSettingsPutBuilder> {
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
  int? get maxSessionsPerAccount;

  /// Most orders of one run.
  @BuiltValueField(wireName: r'max_orders_per_run')
  int? get maxOrdersPerRun;

  /// Most orders of one day.
  @BuiltValueField(wireName: r'max_orders_per_day')
  int? get maxOrdersPerDay;

  CloudSettingsPut._();

  factory CloudSettingsPut([void updates(CloudSettingsPutBuilder b)]) =
      _$CloudSettingsPut;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSettingsPutBuilder b) =>
      b..maxSessionsPerAccount = 15;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSettingsPut> get serializer =>
      _$CloudSettingsPutSerializer();
}

class _$CloudSettingsPutSerializer
    implements PrimitiveSerializer<CloudSettingsPut> {
  @override
  final Iterable<Type> types = const [CloudSettingsPut, _$CloudSettingsPut];

  @override
  final String wireName = r'CloudSettingsPut';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSettingsPut object, {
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
    if (object.maxSessionsPerAccount != null) {
      yield r'max_sessions_per_account';
      yield serializers.serialize(
        object.maxSessionsPerAccount,
        specifiedType: const FullType(int),
      );
    }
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
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSettingsPut object, {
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
    required CloudSettingsPutBuilder result,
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
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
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
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudSettingsPut deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSettingsPutBuilder();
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
