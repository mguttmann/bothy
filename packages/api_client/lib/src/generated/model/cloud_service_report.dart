//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_service_report.g.dart';

/// What a service says about itself.
///
/// Properties:
/// * [version] - Version of the program: letters, digits, `.`, `+`, `_` and `-`. Another form is skipped.
/// * [reportIntervalSeconds] - How often it reports, 1 to 86400, so a missing report can be seen. Another number is skipped.
@BuiltValue()
abstract class CloudServiceReport
    implements Built<CloudServiceReport, CloudServiceReportBuilder> {
  /// Version of the program: letters, digits, `.`, `+`, `_` and `-`. Another form is skipped.
  @BuiltValueField(wireName: r'version')
  String? get version;

  /// How often it reports, 1 to 86400, so a missing report can be seen. Another number is skipped.
  @BuiltValueField(wireName: r'report_interval_seconds')
  int? get reportIntervalSeconds;

  CloudServiceReport._();

  factory CloudServiceReport([void updates(CloudServiceReportBuilder b)]) =
      _$CloudServiceReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudServiceReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudServiceReport> get serializer =>
      _$CloudServiceReportSerializer();
}

class _$CloudServiceReportSerializer
    implements PrimitiveSerializer<CloudServiceReport> {
  @override
  final Iterable<Type> types = const [CloudServiceReport, _$CloudServiceReport];

  @override
  final String wireName = r'CloudServiceReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudServiceReport object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    if (object.version != null) {
      yield r'version';
      yield serializers.serialize(
        object.version,
        specifiedType: const FullType(String),
      );
    }
    if (object.reportIntervalSeconds != null) {
      yield r'report_interval_seconds';
      yield serializers.serialize(
        object.reportIntervalSeconds,
        specifiedType: const FullType(int),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudServiceReport object, {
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
    required CloudServiceReportBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'version':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.version = valueDes;
          break;
        case r'report_interval_seconds':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.reportIntervalSeconds = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudServiceReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudServiceReportBuilder();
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
