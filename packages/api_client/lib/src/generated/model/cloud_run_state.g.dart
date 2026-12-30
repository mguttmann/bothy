// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_run_state.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudRunState _$queued = const CloudRunState._('queued');
const CloudRunState _$running = const CloudRunState._('running');
const CloudRunState _$completed = const CloudRunState._('completed');
const CloudRunState _$failed = const CloudRunState._('failed');
const CloudRunState _$cancelled = const CloudRunState._('cancelled');
const CloudRunState _$unknownDefaultOpenApi = const CloudRunState._(
  'unknownDefaultOpenApi',
);

CloudRunState _$valueOf(String name) {
  switch (name) {
    case 'queued':
      return _$queued;
    case 'running':
      return _$running;
    case 'completed':
      return _$completed;
    case 'failed':
      return _$failed;
    case 'cancelled':
      return _$cancelled;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudRunState> _$values = BuiltSet<CloudRunState>(
  const <CloudRunState>[
    _$queued,
    _$running,
    _$completed,
    _$failed,
    _$cancelled,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudRunStateMeta {
  const _$CloudRunStateMeta();
  CloudRunState get queued => _$queued;
  CloudRunState get running => _$running;
  CloudRunState get completed => _$completed;
  CloudRunState get failed => _$failed;
  CloudRunState get cancelled => _$cancelled;
  CloudRunState get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudRunState valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudRunState> get values => _$values;
}

mixin _$CloudRunStateMixin {
  // ignore: non_constant_identifier_names
  _$CloudRunStateMeta get CloudRunState => const _$CloudRunStateMeta();
}

Serializer<CloudRunState> _$cloudRunStateSerializer =
    _$CloudRunStateSerializer();

class _$CloudRunStateSerializer implements PrimitiveSerializer<CloudRunState> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'queued': 'queued',
    'running': 'running',
    'completed': 'completed',
    'failed': 'failed',
    'cancelled': 'cancelled',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'queued': 'queued',
    'running': 'running',
    'completed': 'completed',
    'failed': 'failed',
    'cancelled': 'cancelled',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudRunState];
  @override
  final String wireName = 'CloudRunState';

  @override
  Object serialize(
    Serializers serializers,
    CloudRunState object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudRunState deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudRunState.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
