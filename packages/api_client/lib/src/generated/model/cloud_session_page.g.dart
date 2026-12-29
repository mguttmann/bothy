// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_session_page.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSessionPage extends CloudSessionPage {
  @override
  final BuiltList<CloudSession> items;
  @override
  final String? nextCursor;

  factory _$CloudSessionPage([
    void Function(CloudSessionPageBuilder)? updates,
  ]) => (CloudSessionPageBuilder()..update(updates))._build();

  _$CloudSessionPage._({required this.items, this.nextCursor}) : super._();
  @override
  CloudSessionPage rebuild(void Function(CloudSessionPageBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudSessionPageBuilder toBuilder() =>
      CloudSessionPageBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSessionPage &&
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
    return (newBuiltValueToStringHelper(r'CloudSessionPage')
          ..add('items', items)
          ..add('nextCursor', nextCursor))
        .toString();
  }
}

class CloudSessionPageBuilder
    implements Builder<CloudSessionPage, CloudSessionPageBuilder> {
  _$CloudSessionPage? _$v;

  ListBuilder<CloudSession>? _items;
  ListBuilder<CloudSession> get items =>
      _$this._items ??= ListBuilder<CloudSession>();
  set items(ListBuilder<CloudSession>? items) => _$this._items = items;

  String? _nextCursor;
  String? get nextCursor => _$this._nextCursor;
  set nextCursor(String? nextCursor) => _$this._nextCursor = nextCursor;

  CloudSessionPageBuilder() {
    CloudSessionPage._defaults(this);
  }

  CloudSessionPageBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _nextCursor = $v.nextCursor;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSessionPage other) {
    _$v = other as _$CloudSessionPage;
  }

  @override
  void update(void Function(CloudSessionPageBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSessionPage build() => _build();

  _$CloudSessionPage _build() {
    _$CloudSessionPage _$result;
    try {
      _$result =
          _$v ??
          _$CloudSessionPage._(items: items.build(), nextCursor: nextCursor);
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudSessionPage',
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
