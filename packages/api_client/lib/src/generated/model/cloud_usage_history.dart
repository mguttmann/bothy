//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:api_client/src/generated/model/cloud_usage_hour.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_usage_history.g.dart';

/// Usage history of one account, oldest first.
///
/// Properties:
/// * [items] - The hours with a reading.
@BuiltValue()
abstract class CloudUsageHistory
    implements Built<CloudUsageHistory, CloudUsageHistoryBuilder> {
  /// The hours with a reading.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudUsageHour> get items;

  CloudUsageHistory._();

  factory CloudUsageHistory([void updates(CloudUsageHistoryBuilder b)]) =
      _$CloudUsageHistory;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudUsageHistoryBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudUsageHistory> get serializer =>
      _$CloudUsageHistorySerializer();
}

class _$CloudUsageHistorySerializer
    implements PrimitiveSerializer<CloudUsageHistory> {
  @override
  final Iterable<Type> types = const [CloudUsageHistory, _$CloudUsageHistory];

  @override
  final String wireName = r'CloudUsageHistory';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudUsageHistory object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudUsageHour)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudUsageHistory object, {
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
    required CloudUsageHistoryBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudUsageHour),
            ]),
          ) as BuiltList<CloudUsageHour>;
          result.items.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudUsageHistory deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudUsageHistoryBuilder();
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
