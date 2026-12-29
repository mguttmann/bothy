// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_log_page.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudLogPage extends CloudLogPage {
  @override
  final BuiltList<CloudLogEntry> items;
  @override
  final String? nextCursor;

  factory _$CloudLogPage([void Function(CloudLogPageBuilder)? updates]) =>
      (CloudLogPageBuilder()..update(updates))._build();

  _$CloudLogPage._({required this.items, this.nextCursor}) : super._();
  @override
  CloudLogPage rebuild(void Function(CloudLogPageBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudLogPageBuilder toBuilder() => CloudLogPageBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudLogPage &&
        items == other.items &&
        nextCursor == other.nextCursor;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, items.hashCode);
    _$hash = $jc(_$hash, nextCursor.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudLogPage')
          ..add('items', items)
          ..add('nextCursor', nextCursor))
        .toString();
  }
}

class CloudLogPageBuilder
    implements Builder<CloudLogPage, CloudLogPageBuilder> {
  _$CloudLogPage? _$v;

  ListBuilder<CloudLogEntry>? _items;
  ListBuilder<CloudLogEntry> get items =>
      _$this._items ??= ListBuilder<CloudLogEntry>();
  set items(ListBuilder<CloudLogEntry>? items) => _$this._items = items;

  String? _nextCursor;
  String? get nextCursor => _$this._nextCursor;
  set nextCursor(String? nextCursor) => _$this._nextCursor = nextCursor;

  CloudLogPageBuilder() {
    CloudLogPage._defaults(this);
  }

  CloudLogPageBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _nextCursor = $v.nextCursor;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudLogPage other) {
    _$v = other as _$CloudLogPage;
  }

  @override
  void update(void Function(CloudLogPageBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudLogPage build() => _build();

  _$CloudLogPage _build() {
    _$CloudLogPage _$result;
    try {
      _$result =
          _$v ?? _$CloudLogPage._(items: items.build(), nextCursor: nextCursor);
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudLogPage',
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
