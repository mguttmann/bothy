//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task_state.g.dart';

/// `waiting` for the service, `link`: the owner signs in at the link and enters the code, `checking`: the service took the code, `done`, or `refused` with a code.
class CloudAccountTaskState extends EnumClass {
  @BuiltValueEnumConst(wireName: r'waiting')
  static const CloudAccountTaskState waiting = _$waiting;
  @BuiltValueEnumConst(wireName: r'link')
  static const CloudAccountTaskState link = _$link;
  @BuiltValueEnumConst(wireName: r'checking')
  static const CloudAccountTaskState checking = _$checking;
  @BuiltValueEnumConst(wireName: r'done')
  static const CloudAccountTaskState done = _$done;
  @BuiltValueEnumConst(wireName: r'refused')
  static const CloudAccountTaskState refused = _$refused;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudAccountTaskState unknownDefaultOpenApi =
      _$unknownDefaultOpenApi;

  static Serializer<CloudAccountTaskState> get serializer =>
      _$cloudAccountTaskStateSerializer;

  const CloudAccountTaskState._(String name) : super(name);

  static BuiltSet<CloudAccountTaskState> get values => _$values;
  static CloudAccountTaskState valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudAccountTaskStateMixin = Object
    with _$CloudAccountTaskStateMixin;
