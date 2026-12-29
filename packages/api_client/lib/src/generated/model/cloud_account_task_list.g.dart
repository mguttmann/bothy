// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task_list.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountTaskList extends CloudAccountTaskList {
  @override
  final BuiltList<CloudAccountTask> items;

  factory _$CloudAccountTaskList([
    void Function(CloudAccountTaskListBuilder)? updates,
  ]) => (CloudAccountTaskListBuilder()..update(updates))._build();

  _$CloudAccountTaskList._({required this.items}) : super._();
  @override
  CloudAccountTaskList rebuild(
    void Function(CloudAccountTaskListBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudAccountTaskListBuilder toBuilder() =>
      CloudAccountTaskListBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountTaskList && items == other.items;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, items.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'CloudAccountTaskList',
    )..add('items', items)).toString();
  }
}

class CloudAccountTaskListBuilder
    implements Builder<CloudAccountTaskList, CloudAccountTaskListBuilder> {
  _$CloudAccountTaskList? _$v;

  ListBuilder<CloudAccountTask>? _items;
  ListBuilder<CloudAccountTask> get items =>
      _$this._items ??= ListBuilder<CloudAccountTask>();
  set items(ListBuilder<CloudAccountTask>? items) => _$this._items = items;

  CloudAccountTaskListBuilder() {
    CloudAccountTaskList._defaults(this);
  }

  CloudAccountTaskListBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountTaskList other) {
    _$v = other as _$CloudAccountTaskList;
  }

  @override
  void update(void Function(CloudAccountTaskListBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountTaskList build() => _build();

  _$CloudAccountTaskList _build() {
    _$CloudAccountTaskList _$result;
    try {
      _$result = _$v ?? _$CloudAccountTaskList._(items: items.build());
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudAccountTaskList',
          _$failedField,
          e.toString(),
        );
      }
      rethrow;
    }
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
