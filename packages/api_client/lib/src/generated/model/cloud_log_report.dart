//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_log_report.g.dart';

/// One new log entry in a report. An entry with a wrong value is skipped.
///
/// Properties:
/// * [id] - ID that the service chose: a UUID of any version.
/// * [occurredAt] - When.
/// * [action] - A value of `CloudLogAction`.
/// * [subject] - A value of `CloudLogSubject`.
/// * [subjectId] - The session or account; absent for `service`.
/// * [code] - Machine-readable detail, for example `session_launched`: a lower case letter, then lower case letters, digits and `_`, at most 64 characters; never free text.
@BuiltValue()
abstract class CloudLogReport
    implements Built<CloudLogReport, CloudLogReportBuilder> {
  /// ID that the service chose: a UUID of any version.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// When.
  @BuiltValueField(wireName: r'occurred_at')
  DateTime get occurredAt;

  /// A value of `CloudLogAction`.
  @BuiltValueField(wireName: r'action')
  String get action;

  /// A value of `CloudLogSubject`.
  @BuiltValueField(wireName: r'subject')
  String get subject;

  /// The session or account; absent for `service`.
  @BuiltValueField(wireName: r'subject_id')
  String? get subjectId;

  /// Machine-readable detail, for example `session_launched`: a lower case letter, then lower case letters, digits and `_`, at most 64 characters; never free text.
  @BuiltValueField(wireName: r'code')
  String get code;

  CloudLogReport._();

  factory CloudLogReport([void updates(CloudLogReportBuilder b)]) =
      _$CloudLogReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudLogReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudLogReport> get serializer =>
      _$CloudLogReportSerializer();
}

class _$CloudLogReportSerializer
    implements PrimitiveSerializer<CloudLogReport> {
  @override
  final Iterable<Type> types = const [CloudLogReport, _$CloudLogReport];

  @override
  final String wireName = r'CloudLogReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudLogReport object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'id';
    yield serializers.serialize(
      object.id,
      specifiedType: const FullType(String),
    );
    yield r'occurred_at';
    yield serializers.serialize(
      object.occurredAt,
      specifiedType: const FullType(DateTime),
    );
    yield r'action';
    yield serializers.serialize(
      object.action,
      specifiedType: const FullType(String),
    );
    yield r'subject';
    yield serializers.serialize(
      object.subject,
      specifiedType: const FullType(String),
    );
    if (object.subjectId != null) {
      yield r'subject_id';
      yield serializers.serialize(
        object.subjectId,
        specifiedType: const FullType(String),
      );
    }
    yield r'code';
    yield serializers.serialize(
      object.code,
      specifiedType: const FullType(String),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudLogReport object, {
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
    required CloudLogReportBuilder result,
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
        case r'occurred_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.occurredAt = valueDes;
          break;
        case r'action':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.action = valueDes;
          break;
        case r'subject':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.subject = valueDes;
          break;
        case r'subject_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.subjectId = valueDes;
          break;
        case r'code':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.code = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudLogReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudLogReportBuilder();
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
