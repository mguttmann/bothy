//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task_report.g.dart';

/// News of an account task in a report.
///
/// Properties:
/// * [id] - The task.
/// * [state] - `link` with a new link, `done`, or `refused` with a code. Another one is skipped.
/// * [code] - Why it was refused: lower case, digits and `_`, at most 64 characters; never free text.
/// * [link] - Where the owner signs in: https, without a user name, at most 2048 characters, with a valid host and port and not this device (`localhost`, loopback). Each link once: one whose code was taken changes nothing.
/// * [linkExpiresAt] - End of the validity of the link; required with it.
/// * [accountId] - With `done` of `add`: the new account.
@BuiltValue()
abstract class CloudAccountTaskReport
    implements Built<CloudAccountTaskReport, CloudAccountTaskReportBuilder> {
  /// The task.
  @BuiltValueField(wireName: r'id')
  String get id;

  /// `link` with a new link, `done`, or `refused` with a code. Another one is skipped.
  @BuiltValueField(wireName: r'state')
  String get state;

  /// Why it was refused: lower case, digits and `_`, at most 64 characters; never free text.
  @BuiltValueField(wireName: r'code')
  String? get code;

  /// Where the owner signs in: https, without a user name, at most 2048 characters, with a valid host and port and not this device (`localhost`, loopback). Each link once: one whose code was taken changes nothing.
  @BuiltValueField(wireName: r'link')
  String? get link;

  /// End of the validity of the link; required with it.
  @BuiltValueField(wireName: r'link_expires_at')
  DateTime? get linkExpiresAt;

  /// With `done` of `add`: the new account.
  @BuiltValueField(wireName: r'account_id')
  String? get accountId;

  CloudAccountTaskReport._();

  factory CloudAccountTaskReport([
    void updates(CloudAccountTaskReportBuilder b),
  ]) = _$CloudAccountTaskReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudAccountTaskReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudAccountTaskReport> get serializer =>
      _$CloudAccountTaskReportSerializer();
}

class _$CloudAccountTaskReportSerializer
    implements PrimitiveSerializer<CloudAccountTaskReport> {
  @override
  final Iterable<Type> types = const [
    CloudAccountTaskReport,
    _$CloudAccountTaskReport,
  ];

  @override
  final String wireName = r'CloudAccountTaskReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudAccountTaskReport object, {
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
      specifiedType: const FullType(String),
    );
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
    if (object.accountId != null) {
      yield r'account_id';
      yield serializers.serialize(
        object.accountId,
        specifiedType: const FullType(String),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountTaskReport object, {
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
    required CloudAccountTaskReportBuilder result,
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
            specifiedType: const FullType(String),
          ) as String;
          result.state = valueDes;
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
        case r'account_id':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(String),
          ) as String?;
          if (valueDes == null) continue;
          result.accountId = valueDes;
          break;
        default:
          unhandled.add(key);
          unhandled.add(value);
          break;
      }
    }
  }

  @override
  CloudAccountTaskReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudAccountTaskReportBuilder();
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
