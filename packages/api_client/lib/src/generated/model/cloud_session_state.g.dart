// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_session_state.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudSessionState _$waitingPlace = const CloudSessionState._(
  'waitingPlace',
);
const CloudSessionState _$waitingAccount = const CloudSessionState._(
  'waitingAccount',
);
const CloudSessionState _$startsPaused = const CloudSessionState._(
  'startsPaused',
);
const CloudSessionState _$launching = const CloudSessionState._('launching');
const CloudSessionState _$launchFailed = const CloudSessionState._(
  'launchFailed',
);
const CloudSessionState _$unknownDialog = const CloudSessionState._(
  'unknownDialog',
);
const CloudSessionState _$starting = const CloudSessionState._('starting');
const CloudSessionState _$working = const CloudSessionState._('working');
const CloudSessionState _$sending = const CloudSessionState._('sending');
const CloudSessionState _$messageUnclear = const CloudSessionState._(
  'messageUnclear',
);
const CloudSessionState _$unreadable = const CloudSessionState._('unreadable');
const CloudSessionState _$settling = const CloudSessionState._('settling');
const CloudSessionState _$limitReached = const CloudSessionState._(
  'limitReached',
);
const CloudSessionState _$loginExpired = const CloudSessionState._(
  'loginExpired',
);
const CloudSessionState _$machineLost = const CloudSessionState._(
  'machineLost',
);
const CloudSessionState _$finished = const CloudSessionState._('finished');
const CloudSessionState _$finishedWithoutMarker = const CloudSessionState._(
  'finishedWithoutMarker',
);
const CloudSessionState _$stopping = const CloudSessionState._('stopping');
const CloudSessionState _$stopped = const CloudSessionState._('stopped');
const CloudSessionState _$outOfTime = const CloudSessionState._('outOfTime');
const CloudSessionState _$unknownDefaultOpenApi = const CloudSessionState._(
  'unknownDefaultOpenApi',
);

CloudSessionState _$valueOf(String name) {
  switch (name) {
    case 'waitingPlace':
      return _$waitingPlace;
    case 'waitingAccount':
      return _$waitingAccount;
    case 'startsPaused':
      return _$startsPaused;
    case 'launching':
      return _$launching;
    case 'launchFailed':
      return _$launchFailed;
    case 'unknownDialog':
      return _$unknownDialog;
    case 'starting':
      return _$starting;
    case 'working':
      return _$working;
    case 'sending':
      return _$sending;
    case 'messageUnclear':
      return _$messageUnclear;
    case 'unreadable':
      return _$unreadable;
    case 'settling':
      return _$settling;
    case 'limitReached':
      return _$limitReached;
    case 'loginExpired':
      return _$loginExpired;
    case 'machineLost':
      return _$machineLost;
    case 'finished':
      return _$finished;
    case 'finishedWithoutMarker':
      return _$finishedWithoutMarker;
    case 'stopping':
      return _$stopping;
    case 'stopped':
      return _$stopped;
    case 'outOfTime':
      return _$outOfTime;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudSessionState> _$values = BuiltSet<CloudSessionState>(
  const <CloudSessionState>[
    _$waitingPlace,
    _$waitingAccount,
    _$startsPaused,
    _$launching,
    _$launchFailed,
    _$unknownDialog,
    _$starting,
    _$working,
    _$sending,
    _$messageUnclear,
    _$unreadable,
    _$settling,
    _$limitReached,
    _$loginExpired,
    _$machineLost,
    _$finished,
    _$finishedWithoutMarker,
    _$stopping,
    _$stopped,
    _$outOfTime,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudSessionStateMeta {
  const _$CloudSessionStateMeta();
  CloudSessionState get waitingPlace => _$waitingPlace;
  CloudSessionState get waitingAccount => _$waitingAccount;
  CloudSessionState get startsPaused => _$startsPaused;
  CloudSessionState get launching => _$launching;
  CloudSessionState get launchFailed => _$launchFailed;
  CloudSessionState get unknownDialog => _$unknownDialog;
  CloudSessionState get starting => _$starting;
  CloudSessionState get working => _$working;
  CloudSessionState get sending => _$sending;
  CloudSessionState get messageUnclear => _$messageUnclear;
  CloudSessionState get unreadable => _$unreadable;
  CloudSessionState get settling => _$settling;
  CloudSessionState get limitReached => _$limitReached;
  CloudSessionState get loginExpired => _$loginExpired;
  CloudSessionState get machineLost => _$machineLost;
  CloudSessionState get finished => _$finished;
  CloudSessionState get finishedWithoutMarker => _$finishedWithoutMarker;
  CloudSessionState get stopping => _$stopping;
  CloudSessionState get stopped => _$stopped;
  CloudSessionState get outOfTime => _$outOfTime;
  CloudSessionState get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudSessionState valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudSessionState> get values => _$values;
}

mixin _$CloudSessionStateMixin {
  // ignore: non_constant_identifier_names
  _$CloudSessionStateMeta get CloudSessionState =>
      const _$CloudSessionStateMeta();
}

Serializer<CloudSessionState> _$cloudSessionStateSerializer =
    _$CloudSessionStateSerializer();

class _$CloudSessionStateSerializer
    implements PrimitiveSerializer<CloudSessionState> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'waitingPlace': 'waiting_place',
    'waitingAccount': 'waiting_account',
    'startsPaused': 'starts_paused',
    'launching': 'launching',
    'launchFailed': 'launch_failed',
    'unknownDialog': 'unknown_dialog',
    'starting': 'starting',
    'working': 'working',
    'sending': 'sending',
    'messageUnclear': 'message_unclear',
    'unreadable': 'unreadable',
    'settling': 'settling',
    'limitReached': 'limit_reached',
    'loginExpired': 'login_expired',
    'machineLost': 'machine_lost',
    'finished': 'finished',
    'finishedWithoutMarker': 'finished_without_marker',
    'stopping': 'stopping',
    'stopped': 'stopped',
    'outOfTime': 'out_of_time',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'waiting_place': 'waitingPlace',
    'waiting_account': 'waitingAccount',
    'starts_paused': 'startsPaused',
    'launching': 'launching',
    'launch_failed': 'launchFailed',
    'unknown_dialog': 'unknownDialog',
    'starting': 'starting',
    'working': 'working',
    'sending': 'sending',
    'message_unclear': 'messageUnclear',
    'unreadable': 'unreadable',
    'settling': 'settling',
    'limit_reached': 'limitReached',
    'login_expired': 'loginExpired',
    'machine_lost': 'machineLost',
    'finished': 'finished',
    'finished_without_marker': 'finishedWithoutMarker',
    'stopping': 'stopping',
    'stopped': 'stopped',
    'out_of_time': 'outOfTime',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudSessionState];
  @override
  final String wireName = 'CloudSessionState';

  @override
  Object serialize(
    Serializers serializers,
    CloudSessionState object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudSessionState deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudSessionState.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
