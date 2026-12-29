// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_log_action.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudLogAction _$started = const CloudLogAction._('started');
const CloudLogAction _$changed = const CloudLogAction._('changed');
const CloudLogAction _$stopped = const CloudLogAction._('stopped');
const CloudLogAction _$unknownDefaultOpenApi = const CloudLogAction._(
  'unknownDefaultOpenApi',
);

CloudLogAction _$valueOf(String name) {
  switch (name) {
    case 'started':
      return _$started;
    case 'changed':
      return _$changed;
    case 'stopped':
      return _$stopped;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudLogAction> _$values = BuiltSet<CloudLogAction>(
  const <CloudLogAction>[
    _$started,
    _$changed,
    _$stopped,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudLogActionMeta {
  const _$CloudLogActionMeta();
  CloudLogAction get started => _$started;
  CloudLogAction get changed => _$changed;
  CloudLogAction get stopped => _$stopped;
  CloudLogAction get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudLogAction valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudLogAction> get values => _$values;
}

mixin _$CloudLogActionMixin {
  // ignore: non_constant_identifier_names
  _$CloudLogActionMeta get CloudLogAction => const _$CloudLogActionMeta();
}

Serializer<CloudLogAction> _$cloudLogActionSerializer =
    _$CloudLogActionSerializer();

class _$CloudLogActionSerializer
    implements PrimitiveSerializer<CloudLogAction> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'started': 'started',
    'changed': 'changed',
    'stopped': 'stopped',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'started': 'started',
    'changed': 'changed',
    'stopped': 'stopped',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudLogAction];
  @override
  final String wireName = 'CloudLogAction';

  @override
  Object serialize(
    Serializers serializers,
    CloudLogAction object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudLogAction deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudLogAction.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
