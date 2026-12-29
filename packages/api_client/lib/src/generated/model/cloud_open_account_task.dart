//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_account_task_kind.dart';
import 'package:api_client/src/generated/model/cloud_account_task_state.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_open_account_task.g.dart';

/// An account task that a service has to do.
///
/// Properties:
/// * [id] - ID of the task.
/// * [kind] - What is to be done. A service ignores a kind it does not know or does not do.
/// * [accountId] - The account; absent for `add`.
/// * [label] - Name for the new account; only for `add`.
/// * [state] - `waiting`, `link` or `checking`.
/// * [answerReady] - A code waits; `takeCloudAccountTaskAnswer` hands it out once.
/// * [createdAt] - When the owner started it.
/// * [expiresAt] - When the service has to give up.
@BuiltValue()
abstract class CloudOpenAccountTask
    implements Built<CloudOpenAccountTask, CloudOpenAccountTaskBuilder> {
  /// ID of the task.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// What is to be done. A service ignores a kind it does not know or does not do.
  @BuiltValueField(wireName: r'kind')
  CloudAccountTaskKind get kind;
  // enum kindEnum {  activate,  remove,  sign_in,  add,  };

  /// The account; absent for `add`.
  @BuiltValueField(wireName: r'account_id')
  String? get accountId;

  /// Name for the new account; only for `add`.
  @BuiltValueField(wireName: r'label')
  String? get label;

  /// `waiting`, `link` or `checking`.
  @BuiltValueField(wireName: r'state')
  CloudAccountTaskState get state;
  // enum stateEnum {  waiting,  link,  checking,  done,  refused,  };

  /// A code waits; `takeCloudAccountTaskAnswer` hands it out once.
  @BuiltValueField(wireName: r'answer_ready')
  bool get answerReady;

  /// When the owner started it.
  @BuiltValueField(wireName: r'created_at')
  DateTime get createdAt;

  /// When the service has to give up.
  @BuiltValueField(wireName: r'expires_at')
  DateTime get expiresAt;

  CloudOpenAccountTask._();

  factory CloudOpenAccountTask([void updates(CloudOpenAccountTaskBuilder b)]) =
      _$CloudOpenAccountTask;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudOpenAccountTaskBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudOpenAccountTask> get serializer =>
      _$CloudOpenAccountTaskSerializer();
}

class _$CloudOpenAccountTaskSerializer
    implements PrimitiveSerializer<CloudOpenAccountTask> {
  @override
  final Iterable<Type> types = const [
    CloudOpenAccountTask,
    _$CloudOpenAccountTask,
  ];

  @override
  final String wireName = r'CloudOpenAccountTask';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudOpenAccountTask object, {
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
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudOpenAccountTask object, {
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
    required CloudOpenAccountTaskBuilder result,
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
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudOpenAccountTask deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudOpenAccountTaskBuilder();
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
