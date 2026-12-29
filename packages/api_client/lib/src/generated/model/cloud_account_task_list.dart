//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_account_task.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task_list.g.dart';

/// The newest account tasks, newest first.
///
/// Properties:
/// * [items] - The tasks.
@BuiltValue()
abstract class CloudAccountTaskList
    implements Built<CloudAccountTaskList, CloudAccountTaskListBuilder> {
  /// The tasks.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudAccountTask> get items;

  CloudAccountTaskList._();

  factory CloudAccountTaskList([void updates(CloudAccountTaskListBuilder b)]) =
      _$CloudAccountTaskList;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountTaskListBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountTaskList> get serializer =>
      _$CloudAccountTaskListSerializer();
}

class _$CloudAccountTaskListSerializer
    implements PrimitiveSerializer<CloudAccountTaskList> {
  @override
  final Iterable<Type> types = const [
    CloudAccountTaskList,
    _$CloudAccountTaskList,
  ];

  @override
  final String wireName = r'CloudAccountTaskList';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountTaskList object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudAccountTask)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountTaskList object, {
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
    required CloudAccountTaskListBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [
              FullType(CloudAccountTask),
            ]),
          ) as BuiltList<CloudAccountTask>;
          result.items.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountTaskList deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountTaskListBuilder();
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
