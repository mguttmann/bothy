//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_usage_window.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_usage.g.dart';

/// A reading of the usage of an account.
///
/// Properties:
/// * [readAt] - Time of the reading. An old reading counts as unknown.
/// * [fiveHour] - The window of five hours; absent when it was not readable.
/// * [sevenDay] - The window of seven days; absent when it was not readable.
@BuiltValue()
abstract class CloudUsage implements Built<CloudUsage, CloudUsageBuilder> {
  /// Time of the reading. An old reading counts as unknown.
  @BuiltValueField(wireName: r'read_at')
  DateTime get readAt;

  /// The window of five hours; absent when it was not readable.
  @BuiltValueField(wireName: r'five_hour')
  CloudUsageWindow? get fiveHour;

  /// The window of seven days; absent when it was not readable.
  @BuiltValueField(wireName: r'seven_day')
  CloudUsageWindow? get sevenDay;

  CloudUsage._();

  factory CloudUsage([void updates(CloudUsageBuilder b)]) = _$CloudUsage;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudUsageBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudUsage> get serializer => _$CloudUsageSerializer();
}

class _$CloudUsageSerializer implements PrimitiveSerializer<CloudUsage> {
  @override
  final Iterable<Type> types = const [CloudUsage, _$CloudUsage];

  @override
  final String wireName = r'CloudUsage';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudUsage object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'read_at';
    yield serializers.serialize(
      object.readAt,
      specifiedType: const FullType(DateTime),
    );
    if (object.fiveHour != null) {
      yield r'five_hour';
      yield serializers.serialize(
        object.fiveHour,
        specifiedType: const FullType(CloudUsageWindow),
      );
    }
    if (object.sevenDay != null) {
      yield r'seven_day';
      yield serializers.serialize(
        object.sevenDay,
        specifiedType: const FullType(CloudUsageWindow),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudUsage object, {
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
    required CloudUsageBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'read_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.readAt = valueDes;
          break;
        case r'five_hour':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(CloudUsageWindow),
          ) as CloudUsageWindow?;
          if (valueDes == null) continue;
          result.fiveHour.replace(valueDes);
          break;
        case r'seven_day':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(CloudUsageWindow),
          ) as CloudUsageWindow?;
          if (valueDes == null) continue;
          result.sevenDay.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudUsage deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudUsageBuilder();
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
