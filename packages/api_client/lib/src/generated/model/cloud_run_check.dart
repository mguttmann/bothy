//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_run_check.g.dart';

/// A run that an active owner of the instance triggered.
///
/// Properties:
/// * [runId] - The run.
/// * [active] - True while the run is `queued`, `running` or `waiting_input`; false once it ended.
/// * [threadId] - The thread the run works in.
/// * [channelId] - The channel of that thread.
@BuiltValue()
abstract class CloudRunCheck
    implements Built<CloudRunCheck, CloudRunCheckBuilder> {
  /// The run.
  @BuiltValueField(wireName: r'run_id')
  String get runId;

  /// True while the run is `queued`, `running` or `waiting_input`; false once it ended.
  @BuiltValueField(wireName: r'active')
  bool get active;

  /// The thread the run works in.
  @BuiltValueField(wireName: r'thread_id')
  String get threadId;

  /// The channel of that thread.
  @BuiltValueField(wireName: r'channel_id')
  String get channelId;

  CloudRunCheck._();

  factory CloudRunCheck([void updates(CloudRunCheckBuilder b)]) =
      _$CloudRunCheck;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudRunCheckBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudRunCheck> get serializer =>
      _$CloudRunCheckSerializer();
}

class _$CloudRunCheckSerializer implements PrimitiveSerializer<CloudRunCheck> {
  @override
  final Iterable<Type> types = const [CloudRunCheck, _$CloudRunCheck];

  @override
  final String wireName = r'CloudRunCheck';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudRunCheck object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'run_id';
    yield serializers.serialize(
      object.runId,
      specifiedType: const FullType(String),
    );
    yield r'active';
    yield serializers.serialize(
      object.active,
      specifiedType: const FullType(bool),
    );
    yield r'thread_id';
    yield serializers.serialize(
      object.threadId,
      specifiedType: const FullType(String),
    );
    yield r'channel_id';
    yield serializers.serialize(
      object.channelId,
      specifiedType: const FullType(String),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudRunCheck object, {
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
    required CloudRunCheckBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'run_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.runId = valueDes;
          break;
        case r'active':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(bool),
          ) as bool;
          result.active = valueDes;
          break;
        case r'thread_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.threadId = valueDes;
          break;
        case r'channel_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.channelId = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudRunCheck deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudRunCheckBuilder();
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
