// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_service_list.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudServiceList extends CloudServiceList {
  @override
  final BuiltList<CloudServiceState> items;

  factory _$CloudServiceList([
    void Function(CloudServiceListBuilder)? updates,
  ]) => (CloudServiceListBuilder()..update(updates))._build();

  _$CloudServiceList._({required this.items}) : super._();
  @override
  CloudServiceList rebuild(void Function(CloudServiceListBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudServiceListBuilder toBuilder() =>
      CloudServiceListBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudServiceList && items == other.items;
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
      r'CloudServiceList',
    )..add('items', items)).toString();
  }
}

class CloudServiceListBuilder
    implements Builder<CloudServiceList, CloudServiceListBuilder> {
  _$CloudServiceList? _$v;

  ListBuilder<CloudServiceState>? _items;
  ListBuilder<CloudServiceState> get items =>
      _$this._items ??= ListBuilder<CloudServiceState>();
  set items(ListBuilder<CloudServiceState>? items) => _$this._items = items;

  CloudServiceListBuilder() {
    CloudServiceList._defaults(this);
  }

  CloudServiceListBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudServiceList other) {
    _$v = other as _$CloudServiceList;
  }

  @override
  void update(void Function(CloudServiceListBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudServiceList build() => _build();

  _$CloudServiceList _build() {
    _$CloudServiceList _$result;
    try {
      _$result = _$v ?? _$CloudServiceList._(items: items.build());
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudServiceList',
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
