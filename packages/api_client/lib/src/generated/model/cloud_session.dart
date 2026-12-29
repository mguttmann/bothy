//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_run_state.dart';
import 'package:api_client/src/generated/model/cloud_session_state.dart';
import 'package:api_client/src/generated/model/cloud_actor.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session.g.dart';

/// A cloud session.
///
/// Properties:
/// * [id] - ID that the cloud service chose: a UUID of any version, the same one in every report.
/// * [state] - State.
/// * [runState] - State of the run that belongs to it.
/// * [actor] - Who has to act.
/// * [stateSince] - Since when the state holds. In a state that ended or in which the owner has to act it is the last change the service reported, also under the same name: a newer one than the owner saw is a new end or a new need.
/// * [threadId] - Thread the session works for.
/// * [accountId] - Account the session runs on.
/// * [branch] - Branch with the result.
/// * [sessionRef] - ID of the session at the provider; absent until it is known.
/// * [pullRequestUrl] - Address of the pull or merge request with the result.
/// * [stopRequestedAt] - When the owner last asked to stop the session; absent without the wish and once an end that lies not before it was reported. An app shows no pending stop for a session that ended.
/// * [dismissedAt] - When the owner marked this end as settled; `actor` is `nobody` then. Absent without it and after a later change that the service reports.
/// * [unclearMessageId] - The message of which nobody knows whether it arrived; `answerCloudSession` decides about it. Only with the state `message_unclear`.
/// * [sendAgain] - The answer of the owner about `unclear_message_id`; absent before it.
/// * [url] - Address of the session on claude.ai, made from `session_ref`.
/// * [createdAt] - First report.
/// * [reportedAt] - Last report.
@BuiltValue()
abstract class CloudSession
    implements Built<CloudSession, CloudSessionBuilder> {
  /// ID that the cloud service chose: a UUID of any version, the same one in every report.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// State.
  @BuiltValueField(wireName: r'state')
  CloudSessionState get state;
  // enum stateEnum {  waiting_place,  waiting_account,  account_blocked,  clock_unknown,  starts_paused,  not_prepared,  launching,  launch_failed,  unknown_dialog,  starting,  working,  sending,  message_unclear,  unreadable,  settling,  importing,  waiting_agent,  client_missing,  limit_reached,  login_expired,  paid_usage_on,  machine_lost,  finished,  finished_without_marker,  import_failed,  limit_too_long,  records_broken,  result_refused,  stopping,  stopped,  platform_tools,  out_of_time,  unknown,  };

  /// State of the run that belongs to it.
  @BuiltValueField(wireName: r'run_state')
  CloudRunState get runState;
  // enum runStateEnum {  queued,  running,  completed,  failed,  cancelled,  };

  /// Who has to act.
  @BuiltValueField(wireName: r'actor')
  CloudActor get actor;
  // enum actorEnum {  nobody,  owner,  };

  /// Since when the state holds. In a state that ended or in which the owner has to act it is the last change the service reported, also under the same name: a newer one than the owner saw is a new end or a new need.
  @BuiltValueField(wireName: r'state_since')
  DateTime get stateSince;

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

  /// Address of the pull or merge request with the result.
  @BuiltValueField(wireName: r'pull_request_url')
  String? get pullRequestUrl;

  /// When the owner last asked to stop the session; absent without the wish and once an end that lies not before it was reported. An app shows no pending stop for a session that ended.
  @BuiltValueField(wireName: r'stop_requested_at')
  DateTime? get stopRequestedAt;

  /// When the owner marked this end as settled; `actor` is `nobody` then. Absent without it and after a later change that the service reports.
  @BuiltValueField(wireName: r'dismissed_at')
  DateTime? get dismissedAt;

  /// The message of which nobody knows whether it arrived; `answerCloudSession` decides about it. Only with the state `message_unclear`.
  @BuiltValueField(wireName: r'unclear_message_id')
  String? get unclearMessageId;

  /// The answer of the owner about `unclear_message_id`; absent before it.
  @BuiltValueField(wireName: r'send_again')
  bool? get sendAgain;

  /// Address of the session on claude.ai, made from `session_ref`.
  @BuiltValueField(wireName: r'url')
  String? get url;

  /// First report.
  @BuiltValueField(wireName: r'created_at')
  DateTime get createdAt;

  /// Last report.
  @BuiltValueField(wireName: r'reported_at')
  DateTime get reportedAt;

  CloudSession._();

  factory CloudSession([void updates(CloudSessionBuilder b)]) = _$CloudSession;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSessionBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSession> get serializer => _$CloudSessionSerializer();
}

class _$CloudSessionSerializer implements PrimitiveSerializer<CloudSession> {
  @override
  final Iterable<Type> types = const [CloudSession, _$CloudSession];

  @override
  final String wireName = r'CloudSession';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSession object, {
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
    yield r'run_state';
    yield serializers.serialize(
      object.runState,
      specifiedType: const FullType(CloudRunState),
    );
    yield r'actor';
    yield serializers.serialize(
      object.actor,
      specifiedType: const FullType(CloudActor),
    );
    yield r'state_since';
    yield serializers.serialize(
      object.stateSince,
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
    if (object.stopRequestedAt != null) {
      yield r'stop_requested_at';
      yield serializers.serialize(
        object.stopRequestedAt,
        specifiedType: const FullType(DateTime),
      );
    }
    if (object.dismissedAt != null) {
      yield r'dismissed_at';
      yield serializers.serialize(
        object.dismissedAt,
        specifiedType: const FullType(DateTime),
      );
    }
    if (object.unclearMessageId != null) {
      yield r'unclear_message_id';
      yield serializers.serialize(
        object.unclearMessageId,
        specifiedType: const FullType(String),
      );
    }
    if (object.sendAgain != null) {
      yield r'send_again';
      yield serializers.serialize(
        object.sendAgain,
        specifiedType: const FullType(bool),
      );
    }
    if (object.url != null) {
      yield r'url';
      yield serializers.serialize(
        object.url,
        specifiedType: const FullType(String),
      );
    }
    yield r'created_at';
    yield serializers.serialize(
      object.createdAt,
      specifiedType: const FullType(DateTime),
    );
    yield r'reported_at';
    yield serializers.serialize(
      object.reportedAt,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudSession object, {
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
    required CloudSessionBuilder result,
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
        case r'run_state':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudRunState),
          ) as CloudRunState;
          result.runState = valueDes;
          break;
        case r'actor':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudActor),
          ) as CloudActor;
          result.actor = valueDes;
          break;
        case r'state_since':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.stateSince = valueDes;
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
        case r'stop_requested_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(DateTime),
          ) as DateTime?;
          if (valueDes == null) continue;
          result.stopRequestedAt = valueDes;
          break;
        case r'dismissed_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(DateTime),
          ) as DateTime?;
          if (valueDes == null) continue;
          result.dismissedAt = valueDes;
          break;
        case r'unclear_message_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.unclearMessageId = valueDes;
          break;
        case r'send_again':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(bool),
          ) as bool?;
          if (valueDes == null) continue;
          result.sendAgain = valueDes;
          break;
        case r'url':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.url = valueDes;
          break;
        case r'created_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.createdAt = valueDes;
          break;
        case r'reported_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.reportedAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudSession deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSessionBuilder();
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
