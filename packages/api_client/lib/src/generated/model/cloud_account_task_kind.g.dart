// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task_kind.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudAccountTaskKind _$activate = const CloudAccountTaskKind._(
  'activate',
);
const CloudAccountTaskKind _$remove = const CloudAccountTaskKind._('remove');
const CloudAccountTaskKind _$signIn = const CloudAccountTaskKind._('signIn');
const CloudAccountTaskKind _$add = const CloudAccountTaskKind._('add');
const CloudAccountTaskKind _$unknownDefaultOpenApi =
    const CloudAccountTaskKind._('unknownDefaultOpenApi');

CloudAccountTaskKind _$valueOf(String name) {
  switch (name) {
    case 'activate':
      return _$activate;
    case 'remove':
      return _$remove;
    case 'signIn':
      return _$signIn;
    case 'add':
      return _$add;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudAccountTaskKind> _$values = BuiltSet<CloudAccountTaskKind>(
  const <CloudAccountTaskKind>[
    _$activate,
    _$remove,
    _$signIn,
    _$add,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudAccountTaskKindMeta {
  const _$CloudAccountTaskKindMeta();
  CloudAccountTaskKind get activate => _$activate;
  CloudAccountTaskKind get remove => _$remove;
  CloudAccountTaskKind get signIn => _$signIn;
  CloudAccountTaskKind get add => _$add;
  CloudAccountTaskKind get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudAccountTaskKind valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudAccountTaskKind> get values => _$values;
}

mixin _$CloudAccountTaskKindMixin {
  // ignore: non_constant_identifier_names
  _$CloudAccountTaskKindMeta get CloudAccountTaskKind =>
      const _$CloudAccountTaskKindMeta();
}

Serializer<CloudAccountTaskKind> _$cloudAccountTaskKindSerializer =
    _$CloudAccountTaskKindSerializer();

class _$CloudAccountTaskKindSerializer
    implements PrimitiveSerializer<CloudAccountTaskKind> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'activate': 'activate',
    'remove': 'remove',
    'signIn': 'sign_in',
    'add': 'add',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'activate': 'activate',
    'remove': 'remove',
    'sign_in': 'signIn',
    'add': 'add',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudAccountTaskKind];
  @override
  final String wireName = 'CloudAccountTaskKind';

  @override
  Object serialize(
    Serializers serializers,
    CloudAccountTaskKind object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudAccountTaskKind deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudAccountTaskKind.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
