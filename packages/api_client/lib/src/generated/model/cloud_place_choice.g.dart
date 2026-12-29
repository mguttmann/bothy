// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place_choice.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudPlaceChoice _$inherit = const CloudPlaceChoice._('inherit');
const CloudPlaceChoice _$cloud = const CloudPlaceChoice._('cloud');
const CloudPlaceChoice _$local = const CloudPlaceChoice._('local');
const CloudPlaceChoice _$unknownDefaultOpenApi = const CloudPlaceChoice._(
  'unknownDefaultOpenApi',
);

CloudPlaceChoice _$valueOf(String name) {
  switch (name) {
    case 'inherit':
      return _$inherit;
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

final BuiltSet<CloudPlaceChoice> _$values = BuiltSet<CloudPlaceChoice>(
  const <CloudPlaceChoice>[
    _$inherit,
    _$cloud,
    _$local,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudPlaceChoiceMeta {
  const _$CloudPlaceChoiceMeta();
  CloudPlaceChoice get inherit => _$inherit;
  CloudPlaceChoice get cloud => _$cloud;
  CloudPlaceChoice get local => _$local;
  CloudPlaceChoice get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudPlaceChoice valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudPlaceChoice> get values => _$values;
}

mixin _$CloudPlaceChoiceMixin {
  // ignore: non_constant_identifier_names
  _$CloudPlaceChoiceMeta get CloudPlaceChoice => const _$CloudPlaceChoiceMeta();
}

Serializer<CloudPlaceChoice> _$cloudPlaceChoiceSerializer =
    _$CloudPlaceChoiceSerializer();

class _$CloudPlaceChoiceSerializer
    implements PrimitiveSerializer<CloudPlaceChoice> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'inherit': 'inherit',
    'cloud': 'cloud',
    'local': 'local',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'inherit': 'inherit',
    'cloud': 'cloud',
    'local': 'local',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudPlaceChoice];
  @override
  final String wireName = 'CloudPlaceChoice';

  @override
  Object serialize(
    Serializers serializers,
    CloudPlaceChoice object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudPlaceChoice deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudPlaceChoice.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
