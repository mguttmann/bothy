//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_account_task_kind.dart';
import 'package:api_client/src/generated/model/cloud_account_task_state.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task.g.dart';

/// An account task (docs/spec/28-cloud-agents.md 17.8).
///
/// Properties:
/// * [id] - ID of the task.
/// * [kind] - What is to be done.
/// * [accountId] - The account; for `add` the new one, once the service named it.
/// * [label] - Name for the new account; only for `add`.
/// * [state] - State.
/// * [serviceId] - The service that does the task, an `id` of `listCloudServices`; absent before its first report about it.
/// * [code] - Why it was refused: a code of the service, or `replaced`, `expired` or `too_many_answers` of the server. Only with `refused`.
/// * [link] - Where the owner signs in, https. Only with the state `link` and only for the owner. The server cannot judge the address: the app shows its host before it opens it, and a host in punycode (`xn--`) as it stands here, not translated.
/// * [linkExpiresAt] - End of the validity of the link.
/// * [answerReady] - A code waits for the service. False again when the service took it, when it became too old and after a restart of the server; the owner can then enter it again.
/// * [createdAt] - When the owner started it.
/// * [expiresAt] - When it ends as `refused` with `expired`.
/// * [updatedAt] - Last change.
@BuiltValue()
abstract class CloudAccountTask
    implements Built<CloudAccountTask, CloudAccountTaskBuilder> {
  /// ID of the task.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// What is to be done.
  @BuiltValueField(wireName: r'kind')
  CloudAccountTaskKind get kind;
  // enum kindEnum {  activate,  remove,  sign_in,  add,  };

  /// The account; for `add` the new one, once the service named it.
  @BuiltValueField(wireName: r'account_id')
  String? get accountId;

  /// Name for the new account; only for `add`.
  @BuiltValueField(wireName: r'label')
  String? get label;

  /// State.
  @BuiltValueField(wireName: r'state')
  CloudAccountTaskState get state;
  // enum stateEnum {  waiting,  link,  checking,  done,  refused,  };

  /// The service that does the task, an `id` of `listCloudServices`; absent before its first report about it.
  @BuiltValueField(wireName: r'service_id')
  String? get serviceId;

  /// Why it was refused: a code of the service, or `replaced`, `expired` or `too_many_answers` of the server. Only with `refused`.
  @BuiltValueField(wireName: r'code')
  String? get code;

  /// Where the owner signs in, https. Only with the state `link` and only for the owner. The server cannot judge the address: the app shows its host before it opens it, and a host in punycode (`xn--`) as it stands here, not translated.
  @BuiltValueField(wireName: r'link')
  String? get link;

  /// End of the validity of the link.
  @BuiltValueField(wireName: r'link_expires_at')
  DateTime? get linkExpiresAt;

  /// A code waits for the service. False again when the service took it, when it became too old and after a restart of the server; the owner can then enter it again.
  @BuiltValueField(wireName: r'answer_ready')
  bool get answerReady;

  /// When the owner started it.
  @BuiltValueField(wireName: r'created_at')
  DateTime get createdAt;

  /// When it ends as `refused` with `expired`.
  @BuiltValueField(wireName: r'expires_at')
  DateTime get expiresAt;

  /// Last change.
  @BuiltValueField(wireName: r'updated_at')
  DateTime get updatedAt;

  CloudAccountTask._();

  factory CloudAccountTask([void updates(CloudAccountTaskBuilder b)]) =
      _$CloudAccountTask;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountTaskBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountTask> get serializer =>
      _$CloudAccountTaskSerializer();
}

class _$CloudAccountTaskSerializer
    implements PrimitiveSerializer<CloudAccountTask> {
  @override
  final Iterable<Type> types = const [CloudAccountTask, _$CloudAccountTask];

  @override
  final String wireName = r'CloudAccountTask';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountTask object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'id';
    yield serializers.serialize(
      object.id,
      specifiedType: const FullType(String),
    );
    yield r'kind';
    yield serializers.serialize(
      object.kind,
      specifiedType: const FullType(CloudAccountTaskKind),
    );
    if (object.accountId != null) {
      yield r'account_id';
      yield serializers.serialize(
        object.accountId,
        specifiedType: const FullType(String),
      );
    }
    if (object.label != null) {
      yield r'label';
      yield serializers.serialize(
        object.label,
        specifiedType: const FullType(String),
      );
    }
    yield r'state';
    yield serializers.serialize(
      object.state,
      specifiedType: const FullType(CloudAccountTaskState),
    );
    if (object.serviceId != null) {
      yield r'service_id';
      yield serializers.serialize(
        object.serviceId,
        specifiedType: const FullType(String),
      );
    }
    if (object.code != null) {
      yield r'code';
      yield serializers.serialize(
        object.code,
        specifiedType: const FullType(String),
      );
    }
    if (object.link != null) {
      yield r'link';
      yield serializers.serialize(
        object.link,
        specifiedType: const FullType(String),
      );
    }
    if (object.linkExpiresAt != null) {
      yield r'link_expires_at';
      yield serializers.serialize(
        object.linkExpiresAt,
        specifiedType: const FullType(DateTime),
      );
    }
    yield r'answer_ready';
    yield serializers.serialize(
      object.answerReady,
      specifiedType: const FullType(bool),
    );
    yield r'created_at';
    yield serializers.serialize(
      object.createdAt,
      specifiedType: const FullType(DateTime),
    );
    yield r'expires_at';
    yield serializers.serialize(
      object.expiresAt,
      specifiedType: const FullType(DateTime),
    );
    yield r'updated_at';
    yield serializers.serialize(
      object.updatedAt,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountTask object, {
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
    required CloudAccountTaskBuilder result,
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
        case r'kind':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudAccountTaskKind),
          ) as CloudAccountTaskKind;
          result.kind = valueDes;
          break;
        case r'account_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.accountId = valueDes;
          break;
        case r'label':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.label = valueDes;
          break;
        case r'state':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(CloudAccountTaskState),
          ) as CloudAccountTaskState;
          result.state = valueDes;
          break;
        case r'service_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.serviceId = valueDes;
          break;
        case r'code':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.code = valueDes;
          break;
        case r'link':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.link = valueDes;
          break;
        case r'link_expires_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(DateTime),
          ) as DateTime?;
          if (valueDes == null) continue;
          result.linkExpiresAt = valueDes;
          break;
        case r'answer_ready':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.answerReady = valueDes;
          break;
        case r'created_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.createdAt = valueDes;
          break;
        case r'expires_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.expiresAt = valueDes;
          break;
        case r'updated_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.updatedAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountTask deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountTaskBuilder();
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
