// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place_value.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudPlaceValue _$cloud = const CloudPlaceValue._('cloud');
const CloudPlaceValue _$local = const CloudPlaceValue._('local');
const CloudPlaceValue _$unknownDefaultOpenApi = const CloudPlaceValue._(
  'unknownDefaultOpenApi',
);

CloudPlaceValue _$valueOf(String name) {
  switch (name) {
    case 'cloud':
      return _$cloud;
    case 'local':
      return _$local;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudPlaceValue> _$values = BuiltSet<CloudPlaceValue>(
  const <CloudPlaceValue>[_$cloud, _$local, _$unknownDefaultOpenApi],
);

class _$CloudPlaceValueMeta {
  const _$CloudPlaceValueMeta();
  CloudPlaceValue get cloud => _$cloud;
  CloudPlaceValue get local => _$local;
  CloudPlaceValue get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudPlaceValue valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudPlaceValue> get values => _$values;
}

mixin _$CloudPlaceValueMixin {
  // ignore: non_constant_identifier_names
  _$CloudPlaceValueMeta get CloudPlaceValue => const _$CloudPlaceValueMeta();
}

Serializer<CloudPlaceValue> _$cloudPlaceValueSerializer =
    _$CloudPlaceValueSerializer();

class _$CloudPlaceValueSerializer
    implements PrimitiveSerializer<CloudPlaceValue> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'cloud': 'cloud',
    'local': 'local',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'cloud': 'cloud',
    'local': 'local',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudPlaceValue];
  @override
  final String wireName = 'CloudPlaceValue';

  @override
  Object serialize(
    Serializers serializers,
    CloudPlaceValue object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudPlaceValue deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudPlaceValue.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
