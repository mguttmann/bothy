// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_local_login.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudLocalLogin _$none = const CloudLocalLogin._('none');
const CloudLocalLogin _$available = const CloudLocalLogin._('available');
const CloudLocalLogin _$active = const CloudLocalLogin._('active');
const CloudLocalLogin _$unknownDefaultOpenApi = const CloudLocalLogin._(
  'unknownDefaultOpenApi',
);

CloudLocalLogin _$valueOf(String name) {
  switch (name) {
    case 'none':
      return _$none;
    case 'available':
      return _$available;
    case 'active':
      return _$active;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudLocalLogin> _$values = BuiltSet<CloudLocalLogin>(
  const <CloudLocalLogin>[
    _$none,
    _$available,
    _$active,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudLocalLoginMeta {
  const _$CloudLocalLoginMeta();
  CloudLocalLogin get none => _$none;
  CloudLocalLogin get available => _$available;
  CloudLocalLogin get active => _$active;
  CloudLocalLogin get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudLocalLogin valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudLocalLogin> get values => _$values;
}

mixin _$CloudLocalLoginMixin {
  // ignore: non_constant_identifier_names
  _$CloudLocalLoginMeta get CloudLocalLogin => const _$CloudLocalLoginMeta();
}

Serializer<CloudLocalLogin> _$cloudLocalLoginSerializer =
    _$CloudLocalLoginSerializer();

class _$CloudLocalLoginSerializer
    implements PrimitiveSerializer<CloudLocalLogin> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'none': 'none',
    'available': 'available',
    'active': 'active',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'none': 'none',
    'available': 'available',
    'active': 'active',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudLocalLogin];
  @override
  final String wireName = 'CloudLocalLogin';

  @override
  Object serialize(
    Serializers serializers,
    CloudLocalLogin object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudLocalLogin deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudLocalLogin.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
