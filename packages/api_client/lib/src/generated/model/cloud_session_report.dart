//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_session_state.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session_report.g.dart';

/// The whole current state of one cloud session in a report.
///
/// Properties:
/// * [id] - ID that the cloud service chose.
/// * [state] - State.
/// * [changedAt] - When this entry last changed at the service; an older entry than the stored one is skipped.
/// * [threadId] - Thread the session works for.
/// * [accountId] - Account the session runs on.
/// * [branch] - Branch with the result.
/// * [sessionRef] - ID of the session at the provider; absent until it is known.
@BuiltValue()
abstract class CloudSessionReport
    implements Built<CloudSessionReport, CloudSessionReportBuilder> {
  /// ID that the cloud service chose.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// State.
  @BuiltValueField(wireName: r'state')
  CloudSessionState get state;
  // enum stateEnum {  waiting_place,  waiting_account,  starts_paused,  launching,  launch_failed,  unknown_dialog,  starting,  working,  sending,  message_unclear,  unreadable,  settling,  limit_reached,  login_expired,  machine_lost,  finished,  finished_without_marker,  stopping,  stopped,  out_of_time,  };

  /// When this entry last changed at the service; an older entry than the stored one is skipped.
  @BuiltValueField(wireName: r'changed_at')
  DateTime get changedAt;

  /// Thread the session works for.
  @BuiltValueField(wireName: r'thread_id')
  String? get threadId;

  /// Account the session runs on.
  @BuiltValueField(wireName: r'account_id')
  String? get accountId;

  /// Branch with the result.
  @BuiltValueField(wireName: r'branch')
  String? get branch;

  /// ID of the session at the provider; absent until it is known.
  @BuiltValueField(wireName: r'session_ref')
  String? get sessionRef;

  CloudSessionReport._();

  factory CloudSessionReport([void updates(CloudSessionReportBuilder b)]) =
      _$CloudSessionReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSessionReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSessionReport> get serializer =>
      _$CloudSessionReportSerializer();
}

class _$CloudSessionReportSerializer
    implements PrimitiveSerializer<CloudSessionReport> {
  @override
  final Iterable<Type> types = const [CloudSessionReport, _$CloudSessionReport];

  @override
  final String wireName = r'CloudSessionReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSessionReport object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'id';
    yield serializers.serialize(
      object.id,
      specifiedType: const FullType(String),
    );
    yield r'state';
    yield serializers.serialize(
      object.state,
      specifiedType: const FullType(CloudSessionState),
    );
    yield r'changed_at';
    yield serializers.serialize(
      object.changedAt,
      specifiedType: const FullType(DateTime),
    );
    if (object.threadId != null) {
      yield r'thread_id';
      yield serializers.serialize(
        object.threadId,
        specifiedType: const FullType(String),
      );
    }
    if (object.accountId != null) {
      yield r'account_id';
      yield serializers.serialize(
        object.accountId,
        specifiedType: const FullType(String),
      );
    }
    if (object.branch != null) {
      yield r'branch';
      yield serializers.serialize(
        object.branch,
        specifiedType: const FullType(String),
      );
    }
    if (object.sessionRef != null) {
      yield r'session_ref';
      yield serializers.serialize(
        object.sessionRef,
        specifiedType: const FullType(String),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSessionReport object, {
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
    required CloudSessionReportBuilder result,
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
        case r'state':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudSessionState),
          ) as CloudSessionState;
          result.state = valueDes;
          break;
        case r'changed_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.changedAt = valueDes;
          break;
        case r'thread_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.threadId = valueDes;
          break;
        case r'account_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.accountId = valueDes;
          break;
        case r'branch':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.branch = valueDes;
          break;
        case r'session_ref':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.sessionRef = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudSessionReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSessionReportBuilder();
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
