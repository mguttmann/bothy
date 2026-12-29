//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_usage_window_report.g.dart';

/// One usage window of an account in a report.
///
/// Properties:
/// * [usedPercent] - Used share, 0 to 100. With another number the window counts as not readable.
/// * [resetsAt] - Time of the reset; absent when unknown.
@BuiltValue()
abstract class CloudUsageWindowReport
    implements Built<CloudUsageWindowReport, CloudUsageWindowReportBuilder> {
  /// Used share, 0 to 100. With another number the window counts as not readable.
  @BuiltValueField(wireName: r'used_percent')
  int get usedPercent;

  /// Time of the reset; absent when unknown.
  @BuiltValueField(wireName: r'resets_at')
  DateTime? get resetsAt;

  CloudUsageWindowReport._();

  factory CloudUsageWindowReport([
    void updates(CloudUsageWindowReportBuilder b),
  ]) = _$CloudUsageWindowReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudUsageWindowReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudUsageWindowReport> get serializer =>
      _$CloudUsageWindowReportSerializer();
}

class _$CloudUsageWindowReportSerializer
    implements PrimitiveSerializer<CloudUsageWindowReport> {
  @override
  final Iterable<Type> types = const [
    CloudUsageWindowReport,
    _$CloudUsageWindowReport,
  ];

  @override
  final String wireName = r'CloudUsageWindowReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudUsageWindowReport object, {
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
    CloudUsageWindowReport object, {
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
    required CloudUsageWindowReportBuilder result,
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
  CloudUsageWindowReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudUsageWindowReportBuilder();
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
