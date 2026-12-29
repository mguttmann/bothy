//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:api_client/src/generated/model/cloud_session.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session_page.g.dart';

/// One page of cloud sessions.
///
/// Properties:
/// * [items] - The sessions.
/// * [nextCursor] - Absent on the last page.
@BuiltValue()
abstract class CloudSessionPage
    implements Built<CloudSessionPage, CloudSessionPageBuilder> {
  /// The sessions.
  @BuiltValueField(wireName: r'items')
  BuiltList<CloudSession> get items;

  /// Absent on the last page.
  @BuiltValueField(wireName: r'next_cursor')
  String? get nextCursor;

  CloudSessionPage._();

  factory CloudSessionPage([void updates(CloudSessionPageBuilder b)]) =
      _$CloudSessionPage;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudSessionPageBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudSessionPage> get serializer =>
      _$CloudSessionPageSerializer();
}

class _$CloudSessionPageSerializer
    implements PrimitiveSerializer<CloudSessionPage> {
  @override
  final Iterable<Type> types = const [CloudSessionPage, _$CloudSessionPage];

  @override
  final String wireName = r'CloudSessionPage';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudSessionPage object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'items';
    yield serializers.serialize(
      object.items,
      specifiedType: const FullType(BuiltList, [FullType(CloudSession)]),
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
    CloudSessionPage object, {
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
    required CloudSessionPageBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'items':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(CloudSession)]),
          ) as BuiltList<CloudSession>;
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
  CloudSessionPage deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudSessionPageBuilder();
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
