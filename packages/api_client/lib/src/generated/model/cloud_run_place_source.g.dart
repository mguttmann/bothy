// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_run_place_source.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudRunPlaceSource _$session = const CloudRunPlaceSource._('session');
const CloudRunPlaceSource _$run = const CloudRunPlaceSource._('run');
const CloudRunPlaceSource _$thread = const CloudRunPlaceSource._('thread');
const CloudRunPlaceSource _$channel = const CloudRunPlaceSource._('channel');
const CloudRunPlaceSource _$default_ = const CloudRunPlaceSource._('default_');
const CloudRunPlaceSource _$unknownDefaultOpenApi = const CloudRunPlaceSource._(
  'unknownDefaultOpenApi',
);

CloudRunPlaceSource _$valueOf(String name) {
  switch (name) {
    case 'session':
      return _$session;
    case 'run':
      return _$run;
    case 'thread':
      return _$thread;
    case 'channel':
      return _$channel;
    case 'default_':
      return _$default_;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudRunPlaceSource> _$values = BuiltSet<CloudRunPlaceSource>(
  const <CloudRunPlaceSource>[
    _$session,
    _$run,
    _$thread,
    _$channel,
    _$default_,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudRunPlaceSourceMeta {
  const _$CloudRunPlaceSourceMeta();
  CloudRunPlaceSource get session => _$session;
  CloudRunPlaceSource get run => _$run;
  CloudRunPlaceSource get thread => _$thread;
  CloudRunPlaceSource get channel => _$channel;
  CloudRunPlaceSource get default_ => _$default_;
  CloudRunPlaceSource get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudRunPlaceSource valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudRunPlaceSource> get values => _$values;
}

mixin _$CloudRunPlaceSourceMixin {
  // ignore: non_constant_identifier_names
  _$CloudRunPlaceSourceMeta get CloudRunPlaceSource =>
      const _$CloudRunPlaceSourceMeta();
}

Serializer<CloudRunPlaceSource> _$cloudRunPlaceSourceSerializer =
    _$CloudRunPlaceSourceSerializer();

class _$CloudRunPlaceSourceSerializer
    implements PrimitiveSerializer<CloudRunPlaceSource> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'session': 'session',
    'run': 'run',
    'thread': 'thread',
    'channel': 'channel',
    'default_': 'default',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'session': 'session',
    'run': 'run',
    'thread': 'thread',
    'channel': 'channel',
    'default': 'default_',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudRunPlaceSource];
  @override
  final String wireName = 'CloudRunPlaceSource';

  @override
  Object serialize(
    Serializers serializers,
    CloudRunPlaceSource object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudRunPlaceSource deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudRunPlaceSource.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
