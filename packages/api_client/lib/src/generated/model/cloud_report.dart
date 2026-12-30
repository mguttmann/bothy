//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:api_client/src/generated/model/cloud_log_report.dart';
import 'package:api_client/src/generated/model/cloud_service_report.dart';
import 'package:api_client/src/generated/model/cloud_alert_report.dart';
import 'package:api_client/src/generated/model/cloud_account_task_report.dart';
import 'package:api_client/src/generated/model/cloud_account_report.dart';
import 'package:api_client/src/generated/model/cloud_session_report.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_report.g.dart';

/// Report of a local service. Every member is optional.
///
/// Properties:
/// * [accounts] - Accounts to create or replace. At most one is `active`; it ends the active login of every other account.
/// * [removedAccountIds] - Accounts to remove with their usage history; one that stands in `accounts` too is not removed. A pause holds again when the account comes back.
/// * [sessions] - Cloud sessions to create or replace. More than 200 in one report are refused as a whole with `400`; the rest goes into the next report, and what is not named stays as it is.
/// * [log] - New log entries.
/// * [accountTasks] - News of account tasks. The first one binds the task to this service.
/// * [service] - The service itself; absent keeps what is stored.
/// * [alerts] - Everything this service warns about now; it replaces its former list. Absent keeps it, an empty list ends all.
@BuiltValue()
abstract class CloudReport implements Built<CloudReport, CloudReportBuilder> {
  /// Accounts to create or replace. At most one is `active`; it ends the active login of every other account.
  @BuiltValueField(wireName: r'accounts')
  BuiltList<CloudAccountReport>? get accounts;

  /// Accounts to remove with their usage history; one that stands in `accounts` too is not removed. A pause holds again when the account comes back.
  @BuiltValueField(wireName: r'removed_account_ids')
  BuiltList<String>? get removedAccountIds;

  /// Cloud sessions to create or replace. More than 200 in one report are refused as a whole with `400`; the rest goes into the next report, and what is not named stays as it is.
  @BuiltValueField(wireName: r'sessions')
  BuiltList<CloudSessionReport>? get sessions;

  /// New log entries.
  @BuiltValueField(wireName: r'log')
  BuiltList<CloudLogReport>? get log;

  /// News of account tasks. The first one binds the task to this service.
  @BuiltValueField(wireName: r'account_tasks')
  BuiltList<CloudAccountTaskReport>? get accountTasks;

  /// The service itself; absent keeps what is stored.
  @BuiltValueField(wireName: r'service')
  CloudServiceReport? get service;

  /// Everything this service warns about now; it replaces its former list. Absent keeps it, an empty list ends all.
  @BuiltValueField(wireName: r'alerts')
  BuiltList<CloudAlertReport>? get alerts;

  CloudReport._();

  factory CloudReport([void updates(CloudReportBuilder b)]) = _$CloudReport;

  @BuiltValueHook(initializeBuilder: true)
  static void _defaults(CloudReportBuilder b) => b;

  @BuiltValueSerializer(custom: true)
  static Serializer<CloudReport> get serializer => _$CloudReportSerializer();
}

class _$CloudReportSerializer implements PrimitiveSerializer<CloudReport> {
  @override
  final Iterable<Type> types = const [CloudReport, _$CloudReport];

  @override
  final String wireName = r'CloudReport';

  Iterable<Object?> _serializeProperties(
    Serializers serializers,
    CloudReport object, {
    FullType specifiedType = FullType.unspecified,
  }) sync* {
    if (object.accounts != null) {
      yield r'accounts';
      yield serializers.serialize(
        object.accounts,
        specifiedType: const FullType(BuiltList, [
          FullType(CloudAccountReport),
        ]),
      );
    }
    if (object.removedAccountIds != null) {
      yield r'removed_account_ids';
      yield serializers.serialize(
        object.removedAccountIds,
        specifiedType: const FullType(BuiltList, [FullType(String)]),
      );
    }
    if (object.sessions != null) {
      yield r'sessions';
      yield serializers.serialize(
        object.sessions,
        specifiedType: const FullType(BuiltList, [
          FullType(CloudSessionReport),
        ]),
      );
    }
    if (object.log != null) {
      yield r'log';
      yield serializers.serialize(
        object.log,
        specifiedType: const FullType(BuiltList, [FullType(CloudLogReport)]),
      );
    }
    if (object.accountTasks != null) {
      yield r'account_tasks';
      yield serializers.serialize(
        object.accountTasks,
        specifiedType: const FullType(BuiltList, [
          FullType(CloudAccountTaskReport),
        ]),
      );
    }
    if (object.service != null) {
      yield r'service';
      yield serializers.serialize(
        object.service,
        specifiedType: const FullType(CloudServiceReport),
      );
    }
    if (object.alerts != null) {
      yield r'alerts';
      yield serializers.serialize(
        object.alerts,
        specifiedType: const FullType(BuiltList, [FullType(CloudAlertReport)]),
      );
    }
  }

  @override
  Object serialize(
    Serializers serializers,
    CloudReport object, {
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
    required CloudReportBuilder result,
    required List<Object?> unhandled,
  }) {
    for (var i = 0; i < serializedList.length; i += 2) {
      final key = serializedList[i] as String;
      final value = serializedList[i + 1];
      switch (key) {
        case r'accounts':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(BuiltList, [
              FullType(CloudAccountReport),
            ]),
          ) as BuiltList<CloudAccountReport>?;
          if (valueDes == null) continue;
          result.accounts.replace(valueDes);
          break;
        case r'removed_account_ids':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(BuiltList, [
              FullType(String),
            ]),
          ) as BuiltList<String>?;
          if (valueDes == null) continue;
          result.removedAccountIds.replace(valueDes);
          break;
        case r'sessions':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(BuiltList, [
              FullType(CloudSessionReport),
            ]),
          ) as BuiltList<CloudSessionReport>?;
          if (valueDes == null) continue;
          result.sessions.replace(valueDes);
          break;
        case r'log':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(BuiltList, [
              FullType(CloudLogReport),
            ]),
          ) as BuiltList<CloudLogReport>?;
          if (valueDes == null) continue;
          result.log.replace(valueDes);
          break;
        case r'account_tasks':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(BuiltList, [
              FullType(CloudAccountTaskReport),
            ]),
          ) as BuiltList<CloudAccountTaskReport>?;
          if (valueDes == null) continue;
          result.accountTasks.replace(valueDes);
          break;
        case r'service':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(CloudServiceReport),
          ) as CloudServiceReport?;
          if (valueDes == null) continue;
          result.service.replace(valueDes);
          break;
        case r'alerts':
          final valueDes = serializers.deserialize(
            value,
            specifiedType: const FullType.nullable(BuiltList, [
              FullType(CloudAlertReport),
            ]),
          ) as BuiltList<CloudAlertReport>?;
          if (valueDes == null) continue;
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
  CloudReport deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) {
    final result = CloudReportBuilder();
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
