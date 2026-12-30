// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_actor.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudActor _$nobody = const CloudActor._('nobody');
const CloudActor _$owner = const CloudActor._('owner');
const CloudActor _$unknownDefaultOpenApi = const CloudActor._(
  'unknownDefaultOpenApi',
);

CloudActor _$valueOf(String name) {
  switch (name) {
    case 'nobody':
      return _$nobody;
    case 'owner':
      return _$owner;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudActor> _$values = BuiltSet<CloudActor>(const <CloudActor>[
  _$nobody,
  _$owner,
  _$unknownDefaultOpenApi,
]);

class _$CloudActorMeta {
  const _$CloudActorMeta();
  CloudActor get nobody => _$nobody;
  CloudActor get owner => _$owner;
  CloudActor get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudActor valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudActor> get values => _$values;
}

mixin _$CloudActorMixin {
  // ignore: non_constant_identifier_names
  _$CloudActorMeta get CloudActor => const _$CloudActorMeta();
}

Serializer<CloudActor> _$cloudActorSerializer = _$CloudActorSerializer();

class _$CloudActorSerializer implements PrimitiveSerializer<CloudActor> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'nobody': 'nobody',
    'owner': 'owner',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'nobody': 'nobody',
    'owner': 'owner',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudActor];
  @override
  final String wireName = 'CloudActor';

  @override
  Object serialize(
    Serializers serializers,
    CloudActor object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudActor deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudActor.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
