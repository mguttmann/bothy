// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_use.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudAccountUse _$cloud = const CloudAccountUse._('cloud');
const CloudAccountUse _$local = const CloudAccountUse._('local');
const CloudAccountUse _$unknownDefaultOpenApi = const CloudAccountUse._(
  'unknownDefaultOpenApi',
);

CloudAccountUse _$valueOf(String name) {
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

final BuiltSet<CloudAccountUse> _$values = BuiltSet<CloudAccountUse>(
  const <CloudAccountUse>[_$cloud, _$local, _$unknownDefaultOpenApi],
);

class _$CloudAccountUseMeta {
  const _$CloudAccountUseMeta();
  CloudAccountUse get cloud => _$cloud;
  CloudAccountUse get local => _$local;
  CloudAccountUse get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudAccountUse valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudAccountUse> get values => _$values;
}

mixin _$CloudAccountUseMixin {
  // ignore: non_constant_identifier_names
  _$CloudAccountUseMeta get CloudAccountUse => const _$CloudAccountUseMeta();
}

Serializer<CloudAccountUse> _$cloudAccountUseSerializer =
    _$CloudAccountUseSerializer();

class _$CloudAccountUseSerializer
    implements PrimitiveSerializer<CloudAccountUse> {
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
  final Iterable<Type> types = const <Type>[CloudAccountUse];
  @override
  final String wireName = 'CloudAccountUse';

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountUse object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudAccountUse deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudAccountUse.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
