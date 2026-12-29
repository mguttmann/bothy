//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_place_value.g.dart';

/// Where a session works.
class CloudPlaceValue extends EnumClass {
  @BuiltValueEnumConst(wireName: r'cloud')
  static const CloudPlaceValue cloud = _$cloud;
  @BuiltValueEnumConst(wireName: r'local')
  static const CloudPlaceValue local = _$local;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudPlaceValue unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudPlaceValue> get serializer =>
      _$cloudPlaceValueSerializer;

  const CloudPlaceValue._(String name) : super(name);

  static BuiltSet<CloudPlaceValue> get values => _$values;
  static CloudPlaceValue valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudPlaceValueMixin = Object with _$CloudPlaceValueMixin;
