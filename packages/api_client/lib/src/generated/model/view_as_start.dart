//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'view_as_start.g.dart';

/// The person whose view `startViewAs` stores on the console session.
///
/// Properties:
/// * [userId] - UUIDv7 (RFC 9562), lowercase canonical form.
@BuiltValue()
abstract class ViewAsStart implements Built<ViewAsStart, ViewAsStartBuilder> {
  /// UUIDv7 (RFC 9562), lowercase canonical form.
  @BuiltValueField(wireName: r'user_id')
  String get userId;

  ViewAsStart._();

  factory ViewAsStart([void updates(ViewAsStartBuilder b)]) = _$ViewAsStart;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(ViewAsStartBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<ViewAsStart> get serializer => _$ViewAsStartSerializer();
}

class _$ViewAsStartSerializer implements PrimitiveSerializer<ViewAsStart> {
  @override
  final Iterable<Type> types = const [ViewAsStart, _$ViewAsStart];

  @override
  final String wireName = r'ViewAsStart';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    ViewAsStart object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'user_id';
    yield serializers.serialize(
      object.userId,
      specifiedType: const FullType(String),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    ViewAsStart object, {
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
    required ViewAsStartBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'user_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.userId = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  ViewAsStart deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = ViewAsStartBuilder();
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
