//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:built_collection/built_collection.dart';
import 'package:built_value/built_value.dart';
import 'package:built_value/serializer.dart';

part 'cloud_account_task_kind.g.dart';

/// What the owner wants done: switch the local machines to an account, remove it, sign it in again, or add a new one.
class CloudAccountTaskKind extends EnumClass {
  @BuiltValueEnumConst(wireName: r'activate')
  static const CloudAccountTaskKind activate = _$activate;
  @BuiltValueEnumConst(wireName: r'remove')
  static const CloudAccountTaskKind remove = _$remove;
  @BuiltValueEnumConst(wireName: r'sign_in')
  static const CloudAccountTaskKind signIn = _$signIn;
  @BuiltValueEnumConst(wireName: r'add')
  static const CloudAccountTaskKind add = _$add;
  @BuiltValueEnumConst(wireName: r'unknown_default_open_api', fallback: true)
  static const CloudAccountTaskKind unknownDefaultOpenApi =
      _$unknownDefaultOpenApi;

  static Serializer<CloudAccountTaskKind> get serializer =>
      _$cloudAccountTaskKindSerializer;

  const CloudAccountTaskKind._(String name) : super(name);

  static BuiltSet<CloudAccountTaskKind> get values => _$values;
  static CloudAccountTaskKind valueOf(String name) => _$valueOf(name);
}

/// Optionally, enum_class can generate a mixin to go with your enum for use
/// with Angular. It exposes your enum constants as getters. So, if you mix it
/// in to your Dart component class, the values become available to the
/// corresponding Angular template.
///
/// Trigger mixin generation by writing a line like this one next to your enum.
abstract class CloudAccountTaskKindMixin = Object
    with _$CloudAccountTaskKindMixin;
