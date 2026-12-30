//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:api_client/src/generated/model/cloud_alert.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_service_state.g.dart';

/// A reporting service.
///
/// Properties:
/// * [id] - The app the service reports as.
/// * [version] - Version of the program; absent when it does not tell.
/// * [reportIntervalSeconds] - How often it reports; absent when it does not tell.
/// * [reportedAt] - Last report.
/// * [alerts] - What it warns about.
@BuiltValue()
abstract class CloudServiceState
    implements Built<CloudServiceState, CloudServiceStateBuilder> {
  /// The app the service reports as.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// Version of the program; absent when it does not tell.
  @BuiltValueField(wireName: r'version')
  String? get version;

  /// How often it reports; absent when it does not tell.
  @BuiltValueField(wireName: r'report_interval_seconds')
  int? get reportIntervalSeconds;

  /// Last report.
  @BuiltValueField(wireName: r'reported_at')
  DateTime get reportedAt;

  /// What it warns about.
  @BuiltValueField(wireName: r'alerts')
  BuiltList<CloudAlert> get alerts;

  CloudServiceState._();

  factory CloudServiceState([void updates(CloudServiceStateBuilder b)]) =
      _$CloudServiceState;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudServiceStateBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudServiceState> get serializer =>
      _$CloudServiceStateSerializer();
}

class _$CloudServiceStateSerializer
    implements PrimitiveSerializer<CloudServiceState> {
  @override
  final Iterable<Type> types = const [CloudServiceState, _$CloudServiceState];

  @override
  final String wireName = r'CloudServiceState';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudServiceState object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    yield r'id';
    yield serializers.serialize(
      object.id,
      specifiedType: const FullType(String),
    );
    if (object.version != null) {
      yield r'version';
      yield serializers.serialize(
        object.version,
        specifiedType: const FullType(String),
      );
    }
    if (object.reportIntervalSeconds != null) {
      yield r'report_interval_seconds';
      yield serializers.serialize(
        object.reportIntervalSeconds,
        specifiedType: const FullType(int),
      );
    }
    yield r'reported_at';
    yield serializers.serialize(
      object.reportedAt,
      specifiedType: const FullType(DateTime),
    );
    yield r'alerts';
    yield serializers.serialize(
      object.alerts,
      specifiedType: const FullType(BuiltList, [FullType(CloudAlert)]),
    );
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudServiceState object, {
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
    required CloudServiceStateBuilder result,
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
        case r'version':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.version = valueDes;
          break;
        case r'report_interval_seconds':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(int),
          ) as int?;
          if (valueDes == null) continue;
          result.reportIntervalSeconds = valueDes;
          break;
        case r'reported_at':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(DateTime),
          ) as DateTime;
          result.reportedAt = valueDes;
          break;
        case r'alerts':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType(BuiltList, [FullType(CloudAlert)]),
          ) as BuiltList<CloudAlert>;
          result.alerts.replace(valueDes);
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudServiceState deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudServiceStateBuilder();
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
