//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_usage_hour.g.dart';

/// The highest used share of each window in one hour.
///
/// Properties:
/// * [hour] - Start of the hour.
/// * [fiveHourPercent] - Window of five hours; absent without a reading.
/// * [sevenDayPercent] - Window of seven days; absent without a reading.
@BuiltValue()
abstract class CloudUsageHour
    implements Built<CloudUsageHour, CloudUsageHourBuilder> {
  /// Start of the hour.
  @BuiltValueField(wireName: r'hour')
  DateTime get hour;

  /// Window of five hours; absent without a reading.
  @BuiltValueField(wireName: r'five_hour_percent')
  int? get fiveHourPercent;

  /// Window of seven days; absent without a reading.
  @BuiltValueField(wireName: r'seven_day_percent')
  int? get sevenDayPercent;

  CloudUsageHour._();

  factory CloudUsageHour([void updates(CloudUsageHourBuilder b)]) =
      _$CloudUsageHour;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudUsageHourBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudUsageHour> get serializer =>
      _$CloudUsageHourSerializer();
}

class _$CloudUsageHourSerializer
    implements PrimitiveSerializer<CloudUsageHour> {
  @override
  final Iterable<Type> types = const [CloudUsageHour, _$CloudUsageHour];

  @override
  final String wireName = r'CloudUsageHour';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudUsageHour object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'hour';
    yield serializers.serialize(
      object.hour,
      specifiedType: const FullType(DateTime),
    );
    if (object.fiveHourPercent != null) {
      yield r'five_hour_percent';
      yield serializers.serialize(
        object.fiveHourPercent,
        specifiedType: const FullType(int),
      );
    }
    if (object.sevenDayPercent != null) {
      yield r'seven_day_percent';
      yield serializers.serialize(
        object.sevenDayPercent,
        specifiedType: const FullType(int),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudUsageHour object, {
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
    required CloudUsageHourBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'hour':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.hour = valueDes;
          break;
        case r'five_hour_percent':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.fiveHourPercent = valueDes;
          break;
        case r'seven_day_percent':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.sevenDayPercent = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudUsageHour deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudUsageHourBuilder();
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
