//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_run_place_source.g.dart';

/// What decided the place of a run: the run itself (no active owner triggered it or gave the named input), its existing session, or a switch.
class CloudRunPlaceSource extends EnumClass {
  @BuiltValueEnumConst(wireName: r'session')
  static const CloudRunPlaceSource session = _$session;
  @BuiltValueEnumConst(wireName: r'run')
  static const CloudRunPlaceSource run = _$run;
  @BuiltValueEnumConst(wireName: r'thread')
  static const CloudRunPlaceSource thread = _$thread;
  @BuiltValueEnumConst(wireName: r'channel')
  static const CloudRunPlaceSource channel = _$channel;
  @BuiltValueEnumConst(wireName: r'default')
  static const CloudRunPlaceSource default_ = _$default_;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudRunPlaceSource unknownDefaultOpenApi =
      _$unknownDefaultOpenApi;

  static Serializer<CloudRunPlaceSource> get serializer =>
      _$cloudRunPlaceSourceSerializer;

  const CloudRunPlaceSource._(String name) : super(name);

  static BuiltSet<CloudRunPlaceSource> get values => _$values;
  static CloudRunPlaceSource valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudRunPlaceSourceMixin = Object
    with _$CloudRunPlaceSourceMixin;
