// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_log_subject.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const CloudLogSubject _$session = const CloudLogSubject._('session');
const CloudLogSubject _$account = const CloudLogSubject._('account');
const CloudLogSubject _$service = const CloudLogSubject._('service');
const CloudLogSubject _$unknownDefaultOpenApi = const CloudLogSubject._(
  'unknownDefaultOpenApi',
);

CloudLogSubject _$valueOf(String name) {
  switch (name) {
    case 'session':
      return _$session;
    case 'account':
      return _$account;
    case 'service':
      return _$service;
    case 'unknownDefaultOpenApi':
      return _$unknownDefaultOpenApi;
    default:
      return _$unknownDefaultOpenApi;
  }
}

final BuiltSet<CloudLogSubject> _$values = BuiltSet<CloudLogSubject>(
  const <CloudLogSubject>[
    _$session,
    _$account,
    _$service,
    _$unknownDefaultOpenApi,
  ],
);

class _$CloudLogSubjectMeta {
  const _$CloudLogSubjectMeta();
  CloudLogSubject get session => _$session;
  CloudLogSubject get account => _$account;
  CloudLogSubject get service => _$service;
  CloudLogSubject get unknownDefaultOpenApi => _$unknownDefaultOpenApi;
  CloudLogSubject valueOf(String name) => _$valueOf(name);
  BuiltSet<CloudLogSubject> get values => _$values;
}

mixin _$CloudLogSubjectMixin {
  // ignore: non_constant_identifier_names
  _$CloudLogSubjectMeta get CloudLogSubject => const _$CloudLogSubjectMeta();
}

Serializer<CloudLogSubject> _$cloudLogSubjectSerializer =
    _$CloudLogSubjectSerializer();

class _$CloudLogSubjectSerializer
    implements PrimitiveSerializer<CloudLogSubject> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'session': 'session',
    'account': 'account',
    'service': 'service',
    'unknownDefaultOpenApi': 'unknown_default_open_api',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'session': 'session',
    'account': 'account',
    'service': 'service',
    'unknown_default_open_api': 'unknownDefaultOpenApi',
  };

  @override
  final Iterable<Type> types = const <Type>[CloudLogSubject];
  @override
  final String wireName = 'CloudLogSubject';

  @override
  Object serialize(
    Serializers serializers,
    CloudLogSubject object, {
    FullType specifiedType = FullType.unspecified,
  }) => _toWire[object.name] ?? object.name;

  @override
  CloudLogSubject deserialize(
    Serializers serializers,
    Object serialized, {
    FullType specifiedType = FullType.unspecified,
  }) => CloudLogSubject.valueOf(
    _fromWire[serialized] ?? (serialized is String ? serialized : ''),
  );
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
