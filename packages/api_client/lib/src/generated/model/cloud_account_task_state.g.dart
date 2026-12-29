// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task_state.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudAccountTaskState _$waiting = const CloudAccountTaskState._(
  'waiting',
);
const CloudAccountTaskState _$link = const CloudAccountTaskState._('link');
const CloudAccountTaskState _$checking = const CloudAccountTaskState._(
  'checking',
);
const CloudAccountTaskState _$done = const CloudAccountTaskState._('done');
const CloudAccountTaskState _$refused = const CloudAccountTaskState._(
  'refused',
);
const CloudAccountTaskState _$unknownDefaultOpenApi =
    const CloudAccountTaskState._('unknownDefaultOpenApi');

CloudAccountTaskState _$valueOf(String name) {
  switch (name) {
    case 'waiting':
      return _$waiting;
    case 'link':
      return _$link;
    case 'checking':
      return _$checking;
    case 'done':
      return _$done;
    case 'refused':
      return _$refused;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudAccountTaskState> _$values =
    BuiltSet<CloudAccountTaskState>(const <CloudAccountTaskState>[
      _$waiting,
      _$link,
      _$checking,
      _$done,
      _$refused,
      _$unknownDefaultOpenApi,
    ]);

class _$CloudAccountTaskStateMeta {
  const _$CloudAccountTaskStateMeta();
  CloudAccountTaskState get waiting => _$waiting;
  CloudAccountTaskState get link => _$link;
  CloudAccountTaskState get checking => _$checking;
  CloudAccountTaskState get done => _$done;
  CloudAccountTaskState get refused => _$refused;
  CloudAccountTaskState get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudAccountTaskState valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudAccountTaskState> get values => _$values;
}

mixin _$CloudAccountTaskStateMixin {
  // ignore: non_constant_identifier_names
  _$CloudAccountTaskStateMeta get CloudAccountTaskState =>
      const _$CloudAccountTaskStateMeta();
}

Serializer<CloudAccountTaskState> _$cloudAccountTaskStateSerializer =
    _$CloudAccountTaskStateSerializer();

class _$CloudAccountTaskStateSerializer
    implements PrimitiveSerializer<CloudAccountTaskState> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'waiting': 'waiting',
    'link': 'link',
    'checking': 'checking',
    'done': 'done',
    'refused': 'refused',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'waiting': 'waiting',
    'link': 'link',
    'checking': 'checking',
    'done': 'done',
    'refused': 'refused',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudAccountTaskState];
  @override
  final String wireName = 'CloudAccountTaskState';

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountTaskState object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudAccountTaskState deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudAccountTaskState.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
