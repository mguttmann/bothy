// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_list.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountList extends CloudAccountList {
  @override
  final BuiltList<CloudAccount> items;

  factory _$CloudAccountList([
    void Function(CloudAccountListBuilder)? updates,
  ]) => (CloudAccountListBuilder()..update(updates))._build();

  _$CloudAccountList._({required this.items}) : super._();
  @override
  CloudAccountList rebuild(void Function(CloudAccountListBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudAccountListBuilder toBuilder() =>
      CloudAccountListBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountList && items == other.items;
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
      r'CloudAccountList',
    )..add('items', items)).toString();
  }
}

class CloudAccountListBuilder
    implements Builder<CloudAccountList, CloudAccountListBuilder> {
  _$CloudAccountList? _$v;

  ListBuilder<CloudAccount>? _items;
  ListBuilder<CloudAccount> get items =>
      _$this._items ??= ListBuilder<CloudAccount>();
  set items(ListBuilder<CloudAccount>? items) => _$this._items = items;

  CloudAccountListBuilder() {
    CloudAccountList._defaults(this);
  }

  CloudAccountListBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountList other) {
    _$v = other as _$CloudAccountList;
  }

  @override
  void update(void Function(CloudAccountListBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountList build() => _build();

  _$CloudAccountList _build() {
    _$CloudAccountList _$result;
    try {
      _$result = _$v ?? _$CloudAccountList._(items: items.build());
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudAccountList',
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
