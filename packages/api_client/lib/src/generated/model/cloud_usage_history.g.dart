// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_usage_history.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudUsageHistory extends CloudUsageHistory {
  @override
  final BuiltList<CloudUsageHour> items;

  factory _$CloudUsageHistory([
    void Function(CloudUsageHistoryBuilder)? updates,
  ]) => (CloudUsageHistoryBuilder()..update(updates))._build();

  _$CloudUsageHistory._({required this.items}) : super._();
  @override
  CloudUsageHistory rebuild(void Function(CloudUsageHistoryBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudUsageHistoryBuilder toBuilder() =>
      CloudUsageHistoryBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudUsageHistory && items == other.items;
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
      r'CloudUsageHistory',
    )..add('items', items)).toString();
  }
}

class CloudUsageHistoryBuilder
    implements Builder<CloudUsageHistory, CloudUsageHistoryBuilder> {
  _$CloudUsageHistory? _$v;

  ListBuilder<CloudUsageHour>? _items;
  ListBuilder<CloudUsageHour> get items =>
      _$this._items ??= ListBuilder<CloudUsageHour>();
  set items(ListBuilder<CloudUsageHour>? items) => _$this._items = items;

  CloudUsageHistoryBuilder() {
    CloudUsageHistory._defaults(this);
  }

  CloudUsageHistoryBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudUsageHistory other) {
    _$v = other as _$CloudUsageHistory;
  }

  @override
  void update(void Function(CloudUsageHistoryBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudUsageHistory build() => _build();

  _$CloudUsageHistory _build() {
    _$CloudUsageHistory _$result;
    try {
      _$result = _$v ?? _$CloudUsageHistory._(items: items.build());
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudUsageHistory',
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
