//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_run_state.g.dart';

/// State of the run that belongs to a state of a cloud session.
class CloudRunState extends EnumClass {
  @BuiltValueEnumConst(wireName: r'queued')
  static const CloudRunState queued = _$queued;
  @BuiltValueEnumConst(wireName: r'running')
  static const CloudRunState running = _$running;
  @BuiltValueEnumConst(wireName: r'completed')
  static const CloudRunState completed = _$completed;
  @BuiltValueEnumConst(wireName: r'failed')
  static const CloudRunState failed = _$failed;
  @BuiltValueEnumConst(wireName: r'cancelled')
  static const CloudRunState cancelled = _$cancelled;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudRunState unknownDefaultOpenApi = _$unknownDefaultOpenApi;

  static Serializer<CloudRunState> get serializer => _$cloudRunStateSerializer;

  const CloudRunState._(String name) : super(name);

  static BuiltSet<CloudRunState> get values => _$values;
  static CloudRunState valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudRunStateMixin = Object with _$CloudRunStateMixin;
