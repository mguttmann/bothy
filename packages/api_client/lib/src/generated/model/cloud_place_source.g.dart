// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place_source.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudPlaceSource _$thread = const CloudPlaceSource._('thread');
const CloudPlaceSource _$channel = const CloudPlaceSource._('channel');
const CloudPlaceSource _$default_ = const CloudPlaceSource._('default_');
const CloudPlaceSource _$unknownDefaultOpenApi = const CloudPlaceSource._(
  'unknownDefaultOpenApi',
);

CloudPlaceSource _$valueOf(String name) {
  switch (name) {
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

final BuiltSet<CloudPlaceSource> _$values = BuiltSet<CloudPlaceSource>(
  const <CloudPlaceSource>[
    _$thread,
    _$channel,
    _$default_,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudPlaceSourceMeta {
  const _$CloudPlaceSourceMeta();
  CloudPlaceSource get thread => _$thread;
  CloudPlaceSource get channel => _$channel;
  CloudPlaceSource get default_ => _$default_;
  CloudPlaceSource get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudPlaceSource valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudPlaceSource> get values => _$values;
}

mixin _$CloudPlaceSourceMixin {
  // ignore: non_constant_identifier_names
  _$CloudPlaceSourceMeta get CloudPlaceSource => const _$CloudPlaceSourceMeta();
}

Serializer<CloudPlaceSource> _$cloudPlaceSourceSerializer =
    _$CloudPlaceSourceSerializer();

class _$CloudPlaceSourceSerializer
    implements PrimitiveSerializer<CloudPlaceSource> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'thread': 'thread',
    'channel': 'channel',
    'default_': 'default',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'thread': 'thread',
    'channel': 'channel',
    'default': 'default_',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudPlaceSource];
  @override
  final String wireName = 'CloudPlaceSource';

  @override
  Object serialize(
    Serializers serializers,
    CloudPlaceSource object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudPlaceSource deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudPlaceSource.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
