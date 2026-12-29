//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_use.g.dart';

/// `cloud`: a login for cloud sessions; `local`: a login of the local machines.
class CloudAccountUse extends EnumClass {
  @BuiltValueEnumConst(wireName: r'cloud')
  static const CloudAccountUse cloud = _$cloud;
  @BuiltValueEnumConst(wireName: r'local')
  static const CloudAccountUse local = _$local;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudAccountUse unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudAccountUse> get serializer =>
      _$cloudAccountUseSerializer;

  const CloudAccountUse._(String name) : super(name);

  static BuiltSet<CloudAccountUse> get values => _$values;
  static CloudAccountUse valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudAccountUseMixin = Object with _$CloudAccountUseMixin;
