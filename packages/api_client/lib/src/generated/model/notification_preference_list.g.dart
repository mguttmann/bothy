// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'notification_preference_list.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$NotificationPreferenceList extends NotificationPreferenceList {
  @override
  final BuiltList<NotificationPreference> items;
  @override
  final String? nextCursor;

  factory _$NotificationPreferenceList([
    void Function(NotificationPreferenceListBuilder)? updates,
  ]) => (NotificationPreferenceListBuilder()..update(updates))._build();

  _$NotificationPreferenceList._({required this.items, this.nextCursor})
    : super._();
  @override
  NotificationPreferenceList rebuild(
    void Function(NotificationPreferenceListBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  NotificationPreferenceListBuilder toBuilder() =>
      NotificationPreferenceListBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is NotificationPreferenceList &&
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
    return (newBuiltValueToStringHelper(r'NotificationPreferenceList')
          ..add('items', items)
          ..add('nextCursor', nextCursor))
        .toString();
  }
}

class NotificationPreferenceListBuilder
    implements
        Builder<NotificationPreferenceList, NotificationPreferenceListBuilder> {
  _$NotificationPreferenceList? _$v;

  ListBuilder<NotificationPreference>? _items;
  ListBuilder<NotificationPreference> get items =>
      _$this._items ??= ListBuilder<NotificationPreference>();
  set items(ListBuilder<NotificationPreference>? items) =>
      _$this._items = items;

  String? _nextCursor;
  String? get nextCursor => _$this._nextCursor;
  set nextCursor(String? nextCursor) => _$this._nextCursor = nextCursor;

  NotificationPreferenceListBuilder() {
    NotificationPreferenceList._defaults(this);
  }

  NotificationPreferenceListBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _items = $v.items.toBuilder();
      _nextCursor = $v.nextCursor;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(NotificationPreferenceList other) {
    _$v = other as _$NotificationPreferenceList;
  }

  @override
  void update(void Function(NotificationPreferenceListBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  NotificationPreferenceList build() => _build();

  _$NotificationPreferenceList _build() {
    _$NotificationPreferenceList _$result;
    try {
      _$result =
          _$v ??
          _$NotificationPreferenceList._(
            items: items.build(),
            nextCursor: nextCursor,
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'items';
        items.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'NotificationPreferenceList',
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
