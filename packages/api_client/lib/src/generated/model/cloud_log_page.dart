//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:api_client/src/generated/model/cloud_log_entry.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_log_page.g.dart';

/// One page of the log.
///
/// Properties:
/// * [items] - The entries.
/// * [nextCursor] - Absent on the last page.
@BuiltValue()
abstract class CloudLogPage
    implements Built<CloudLogPage, CloudLogPageBuilder> {
  /// The entries.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudLogEntry> get items;

  /// Absent on the last page.
  @BuiltValueField(wireName: r'next_cursor')
  String? get nextCursor;

  CloudLogPage._();

  factory CloudLogPage([void updates(CloudLogPageBuilder b)]) = _$CloudLogPage;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudLogPageBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudLogPage> get serializer => _$CloudLogPageSerializer();
}

class _$CloudLogPageSerializer implements PrimitiveSerializer<CloudLogPage> {
  @override
  final Iterable<Type> types = const [CloudLogPage, _$CloudLogPage];

  @override
  final String wireName = r'CloudLogPage';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudLogPage object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudLogEntry)]),
    );
    if (object.nextCursor != null) {
      yield r'next_cursor';
      yield serializers.serialize(
        object.nextCursor,
        specifiedType: const FullType(String),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudLogPage object, {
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
    required CloudLogPageBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(CloudLogEntry)]),
          ) as BuiltList<CloudLogEntry>;
          result.items.replace(valueDes);
          break;
        case r'next_cursor':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.nextCursor = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudLogPage deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudLogPageBuilder();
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
