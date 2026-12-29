//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_stop_request.g.dart';

/// The wish of the owner that a session ends.
///
/// Properties:
/// * [sessionId] - The session.
/// * [requestedAt] - When the owner asked, the last time.
@BuiltValue()
abstract class CloudStopRequest
    implements Built<CloudStopRequest, CloudStopRequestBuilder> {
  /// The session.
  @BuiltValueField(wireName: r'session_id')
  String get sessionId;

  /// When the owner asked, the last time.
  @BuiltValueField(wireName: r'requested_at')
  DateTime get requestedAt;

  CloudStopRequest._();

  factory CloudStopRequest([void updates(CloudStopRequestBuilder b)]) =
      _$CloudStopRequest;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudStopRequestBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudStopRequest> get serializer =>
      _$CloudStopRequestSerializer();
}

class _$CloudStopRequestSerializer
    implements PrimitiveSerializer<CloudStopRequest> {
  @override
  final Iterable<Type> types = const [CloudStopRequest, _$CloudStopRequest];

  @override
  final String wireName = r'CloudStopRequest';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudStopRequest object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'session_id';
    yield serializers.serialize(
      object.sessionId,
      specifiedType: const FullType(String),
    );
    yield r'requested_at';
    yield serializers.serialize(
      object.requestedAt,
      specifiedType: const FullType(DateTime),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudStopRequest object, {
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
    required CloudStopRequestBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'session_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(String),
          ) as String;
          result.sessionId = valueDes;
          break;
        case r'requested_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.requestedAt = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudStopRequest deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudStopRequestBuilder();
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
