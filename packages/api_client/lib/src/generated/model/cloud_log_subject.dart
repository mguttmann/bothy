//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_log_subject.g.dart';

/// What it did it to.
class CloudLogSubject extends EnumClass {
  @BuiltValueEnumConst(wireName: r'session')
  static const CloudLogSubject session = _$session;
  @BuiltValueEnumConst(wireName: r'account')
  static const CloudLogSubject account = _$account;
  @BuiltValueEnumConst(wireName: r'service')
  static const CloudLogSubject service = _$service;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudLogSubject unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudLogSubject> get serializer =>
      _$cloudLogSubjectSerializer;

  const CloudLogSubject._(String name) : super(name);

  static BuiltSet<CloudLogSubject> get values => _$values;
  static CloudLogSubject valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudLogSubjectMixin = Object with _$CloudLogSubjectMixin;
