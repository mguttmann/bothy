//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_log_subject.dart';
import 'package:api_client/src/generated/model/cloud_log_action.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_log_entry.g.dart';

/// One entry of the log.
///
/// Properties:
/// * [id] - ID that the service chose: a UUID of any version.
/// * [occurredAt] - When.
/// * [action] - What Bothy did.
/// * [subject] - To what.
/// * [subjectId] - The session or account; absent for `service`.
/// * [code] - Machine-readable detail, for example `session_launched`; never free text.
@BuiltValue()
abstract class CloudLogEntry
    implements Built<CloudLogEntry, CloudLogEntryBuilder> {
  /// ID that the service chose: a UUID of any version.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// When.
  @BuiltValueField(wireName: r'occurred_at')
  DateTime get occurredAt;

  /// What Bothy did.
  @BuiltValueField(wireName: r'action')
  CloudLogAction get action;
  // enum actionEnum {  started,  changed,  stopped,  };

  /// To what.
  @BuiltValueField(wireName: r'subject')
  CloudLogSubject get subject;
  // enum subjectEnum {  session,  account,  service,  };

  /// The session or account; absent for `service`.
  @BuiltValueField(wireName: r'subject_id')
  String? get subjectId;

  /// Machine-readable detail, for example `session_launched`; never free text.
  @BuiltValueField(wireName: r'code')
  String get code;

  CloudLogEntry._();

  factory CloudLogEntry([void updates(CloudLogEntryBuilder b)]) =
      _$CloudLogEntry;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudLogEntryBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudLogEntry> get serializer =>
      _$CloudLogEntrySerializer();
}

class _$CloudLogEntrySerializer implements PrimitiveSerializer<CloudLogEntry> {
  @override
  final Iterable<Type> types = const [CloudLogEntry, _$CloudLogEntry];

  @override
  final String wireName = r'CloudLogEntry';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudLogEntry object, {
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
      specifiedType: const FullType(CloudLogAction),
    );
    yield r'subject';
    yield serializers.serialize(
      object.subject,
      specifiedType: const FullType(CloudLogSubject),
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
    CloudLogEntry object, {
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
    required CloudLogEntryBuilder result,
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
            specifiedType: const FullType(CloudLogAction),
          ) as CloudLogAction;
          result.action = valueDes;
          break;
        case r'subject':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudLogSubject),
          ) as CloudLogSubject;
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
  CloudLogEntry deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudLogEntryBuilder();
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
