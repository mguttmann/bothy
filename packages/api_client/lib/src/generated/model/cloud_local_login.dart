//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_local_login.g.dart';

/// `none`: the local machines cannot use this login; `available`: they can switch to it; `active`: they use it now. At most one account is `active`.
class CloudLocalLogin extends EnumClass {
  @BuiltValueEnumConst(wireName: r'none')
  static const CloudLocalLogin none = _$none;
  @BuiltValueEnumConst(wireName: r'available')
  static const CloudLocalLogin available = _$available;
  @BuiltValueEnumConst(wireName: r'active')
  static const CloudLocalLogin active = _$active;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudLocalLogin unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudLocalLogin> get serializer =>
      _$cloudLocalLoginSerializer;

  const CloudLocalLogin._(String name) : super(name);

  static BuiltSet<CloudLocalLogin> get values => _$values;
  static CloudLocalLogin valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudLocalLoginMixin = Object with _$CloudLocalLoginMixin;
