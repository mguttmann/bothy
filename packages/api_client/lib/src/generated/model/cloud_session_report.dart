//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session_report.g.dart';

/// The whole current state of one cloud session in a report.
///
/// Properties:
/// * [id] - ID that the cloud service chose: a UUID of any version, the same one in every report.
/// * [state] - A value of `CloudSessionState`; another one is stored as `unknown` and named in `skipped`.
/// * [changedAt] - When this entry last changed at the service; an older entry than the stored one is skipped. Repeat it as it is while nothing changed: in a state that ended or in which the owner has to act, a newer one asks the owner again.
/// * [threadId] - Thread the session works for.
/// * [accountId] - Account the session runs on.
/// * [branch] - Branch with the result: 1 to 255 characters, none of them a space, a control character, `@` or one of `~^:?*[\\`, and not `/`, `.` or `-` as the first.
/// * [sessionRef] - ID of the session at the provider; absent until it is known.
/// * [pullRequestUrl] - Address of the pull or merge request with the result: `https`, ends in `/pull/` or `/merge_requests/` and the number, without a query. Another form is skipped.
/// * [unclearMessageId] - With the state `message_unclear`: the random ID of the message in doubt (28 6.1), 32 hex digits in lower case. The owner answers for exactly this message.
@BuiltValue()
abstract class CloudSessionReport
    implements Built<CloudSessionReport, CloudSessionReportBuilder> {
  /// ID that the cloud service chose: a UUID of any version, the same one in every report.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// A value of `CloudSessionState`; another one is stored as `unknown` and named in `skipped`.
  @BuiltValueField(wireName: r'state')
  String get state;

  /// When this entry last changed at the service; an older entry than the stored one is skipped. Repeat it as it is while nothing changed: in a state that ended or in which the owner has to act, a newer one asks the owner again.
  @BuiltValueField(wireName: r'changed_at')
  DateTime get changedAt;

  /// Thread the session works for.
  @BuiltValueField(wireName: r'thread_id')
  String? get threadId;

  /// Account the session runs on.
  @BuiltValueField(wireName: r'account_id')
  String? get accountId;

  /// Branch with the result: 1 to 255 characters, none of them a space, a control character, `@` or one of `~^:?*[\\`, and not `/`, `.` or `-` as the first.
  @BuiltValueField(wireName: r'branch')
  String? get branch;

  /// ID of the session at the provider; absent until it is known.
  @BuiltValueField(wireName: r'session_ref')
  String? get sessionRef;

  /// Address of the pull or merge request with the result: `https`, ends in `/pull/` or `/merge_requests/` and the number, without a query. Another form is skipped.
  @BuiltValueField(wireName: r'pull_request_url')
  String? get pullRequestUrl;

  /// With the state `message_unclear`: the random ID of the message in doubt (28 6.1), 32 hex digits in lower case. The owner answers for exactly this message.
  @BuiltValueField(wireName: r'unclear_message_id')
  String? get unclearMessageId;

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
      specifiedType: const FullType(String),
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
    if (object.pullRequestUrl != null) {
      yield r'pull_request_url';
      yield serializers.serialize(
        object.pullRequestUrl,
        specifiedType: const FullType(String),
      );
    }
    if (object.unclearMessageId != null) {
      yield r'unclear_message_id';
      yield serializers.serialize(
        object.unclearMessageId,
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
            specifiedType: const FullType(String),
          ) as String;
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
        case r'pull_request_url':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.pullRequestUrl = valueDes;
          break;
        case r'unclear_message_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.unclearMessageId = valueDes;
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
