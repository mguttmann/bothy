//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_usage_window.g.dart';

/// One usage window of an account.
///
/// Properties:
/// * [usedPercent] - Used share.
/// * [resetsAt] - Time of the reset; absent when unknown.
@BuiltValue()
abstract class CloudUsageWindow
    implements Built<CloudUsageWindow, CloudUsageWindowBuilder> {
  /// Used share.
  @BuiltValueField(wireName: r'used_percent')
  int get usedPercent;

  /// Time of the reset; absent when unknown.
  @BuiltValueField(wireName: r'resets_at')
  DateTime? get resetsAt;

  CloudUsageWindow._();

  factory CloudUsageWindow([void updates(CloudUsageWindowBuilder b)]) =
      _$CloudUsageWindow;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudUsageWindowBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudUsageWindow> get serializer =>
      _$CloudUsageWindowSerializer();
}

class _$CloudUsageWindowSerializer
    implements PrimitiveSerializer<CloudUsageWindow> {
  @override
  final Iterable<Type> types = const [CloudUsageWindow, _$CloudUsageWindow];

  @override
  final String wireName = r'CloudUsageWindow';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudUsageWindow object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'used_percent';
    yield serializers.serialize(
      object.usedPercent,
      specifiedType: const FullType(int),
    );
    if (object.resetsAt != null) {
      yield r'resets_at';
      yield serializers.serialize(
        object.resetsAt,
        specifiedType: const FullType(DateTime),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudUsageWindow object, {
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
    required CloudUsageWindowBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'used_percent':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(int),
          ) as int;
          result.usedPercent = valueDes;
          break;
        case r'resets_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(DateTime),
          ) as DateTime?;
          if (valueDes == null) continue;
          result.resetsAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudUsageWindow deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudUsageWindowBuilder();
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
