//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_actor.g.dart';

/// Who has to act in a state.
class CloudActor extends EnumClass {
  @BuiltValueEnumConst(wireName: r'nobody')
  static const CloudActor nobody = _$nobody;
  @BuiltValueEnumConst(wireName: r'owner')
  static const CloudActor owner = _$owner;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudActor unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudActor> get serializer => _$cloudActorSerializer;

  const CloudActor._(String name) : super(name);

  static BuiltSet<CloudActor> get values => _$values;
  static CloudActor valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudActorMixin = Object with _$CloudActorMixin;
