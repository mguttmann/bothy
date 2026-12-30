//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_place_source.g.dart';

/// The level whose switch applies.
class CloudPlaceSource extends EnumClass {
  @BuiltValueEnumConst(wireName: r'thread')
  static const CloudPlaceSource thread = _$thread;
  @BuiltValueEnumConst(wireName: r'channel')
  static const CloudPlaceSource channel = _$channel;
  @BuiltValueEnumConst(wireName: r'default')
  static const CloudPlaceSource default_ = _$default_;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudPlaceSource unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudPlaceSource> get serializer =>
      _$cloudPlaceSourceSerializer;

  const CloudPlaceSource._(String name) : super(name);

  static BuiltSet<CloudPlaceSource> get values => _$values;
  static CloudPlaceSource valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudPlaceSourceMixin = Object with _$CloudPlaceSourceMixin;
