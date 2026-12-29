//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_log_action.g.dart';

/// What Bothy did.
class CloudLogAction extends EnumClass {
  @BuiltValueEnumConst(wireName: r'started')
  static const CloudLogAction started = _$started;
  @BuiltValueEnumConst(wireName: r'changed')
  static const CloudLogAction changed = _$changed;
  @BuiltValueEnumConst(wireName: r'stopped')
  static const CloudLogAction stopped = _$stopped;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudLogAction unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudLogAction> get serializer =>
      _$cloudLogActionSerializer;

  const CloudLogAction._(String name) : super(name);

  static BuiltSet<CloudLogAction> get values => _$values;
  static CloudLogAction valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudLogActionMixin = Object with _$CloudLogActionMixin;
