//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_session_state.g.dart';

/// State of a cloud session (docs/spec/28-cloud-agents.md 10).
class CloudSessionState extends EnumClass {
  @BuiltValueEnumConst(wireName: r'waiting_place')
  static const CloudSessionState waitingPlace = _$waitingPlace;
  @BuiltValueEnumConst(wireName: r'waiting_account')
  static const CloudSessionState waitingAccount = _$waitingAccount;
  @BuiltValueEnumConst(wireName: r'starts_paused')
  static const CloudSessionState startsPaused = _$startsPaused;
  @BuiltValueEnumConst(wireName: r'launching')
  static const CloudSessionState launching = _$launching;
  @BuiltValueEnumConst(wireName: r'launch_failed')
  static const CloudSessionState launchFailed = _$launchFailed;
  @BuiltValueEnumConst(wireName: r'unknown_dialog')
  static const CloudSessionState unknownDialog = _$unknownDialog;
  @BuiltValueEnumConst(wireName: r'starting')
  static const CloudSessionState starting = _$starting;
  @BuiltValueEnumConst(wireName: r'working')
  static const CloudSessionState working = _$working;
  @BuiltValueEnumConst(wireName: r'sending')
  static const CloudSessionState sending = _$sending;
  @BuiltValueEnumConst(wireName: r'message_unclear')
  static const CloudSessionState messageUnclear = _$messageUnclear;
  @BuiltValueEnumConst(wireName: r'unreadable')
  static const CloudSessionState unreadable = _$unreadable;
  @BuiltValueEnumConst(wireName: r'settling')
  static const CloudSessionState settling = _$settling;
  @BuiltValueEnumConst(wireName: r'limit_reached')
  static const CloudSessionState limitReached = _$limitReached;
  @BuiltValueEnumConst(wireName: r'login_expired')
  static const CloudSessionState loginExpired = _$loginExpired;
  @BuiltValueEnumConst(wireName: r'machine_lost')
  static const CloudSessionState machineLost = _$machineLost;
  @BuiltValueEnumConst(wireName: r'finished')
  static const CloudSessionState finished = _$finished;
  @BuiltValueEnumConst(wireName: r'finished_without_marker')
  static const CloudSessionState finishedWithoutMarker =
      _$finishedWithoutMarker;
  @BuiltValueEnumConst(wireName: r'stopping')
  static const CloudSessionState stopping = _$stopping;
  @BuiltValueEnumConst(wireName: r'stopped')
  static const CloudSessionState stopped = _$stopped;
  @BuiltValueEnumConst(wireName: r'out_of_time')
  static const CloudSessionState outOfTime = _$outOfTime;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudSessionState unknownDefaultOpenApi =
      _$unknownDefaultOpenApi;

  static Serializer<CloudSessionState> get serializer =>
      _$cloudSessionStateSerializer;

  const CloudSessionState._(String name) : super(name);

  static BuiltSet<CloudSessionState> get values => _$values;
  static CloudSessionState valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudSessionStateMixin = Object with _$CloudSessionStateMixin;
