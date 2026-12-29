// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place_page.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudPlacePage extends CloudPlacePage {
  @override
  final CloudPlaceValue defaultPlace;
  @override
  final BuiltList<CloudPlaceSetting> items;
  @override
  final String? nextCursor;

  factory _$CloudPlacePage([void Function(CloudPlacePageBuilder)? updates]) =>
      (CloudPlacePageBuilder()..update(updates))._build();

  _$CloudPlacePage._({
    required this.defaultPlace,
    required this.items,
    this.nextCursor,
  }) : super._();
  @override
  CloudPlacePage rebuild(void Function(CloudPlacePageBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudPlacePageBuilder toBuilder() => CloudPlacePageBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudPlacePage &&
        defaultPlace == other.defaultPlace &&
        items == other.items &&
        nextCursor == other.nextCursor;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, defaultPlace.hashCode);
    _$hash = $jc(_$hash, items.hashCode);
    _$hash = $jc(_$hash, nextCursor.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudPlacePage')
          ..add('defaultPlace', defaultPlace)
          ..add('items', items)
          ..add('nextCursor', nextCursor))
        .toString();
  }
}

class CloudPlacePageBuilder
    implements Builder<CloudPlacePage, CloudPlacePageBuilder> {
  _$CloudPlacePage? _$v;

  CloudPlaceValue? _defaultPlace;
  CloudPlaceValue? get defaultPlace => _$this._defaultPlace;
  set defaultPlace(CloudPlaceValue? defaultPlace) =>
      _$this._defaultPlace = defaultPlace;

  ListBuilder<CloudPlaceSetting>? _items;
  ListBuilder<CloudPlaceSetting> get items =>
      _$this._items ??= ListBuilder<CloudPlaceSetting>();
  set items(ListBuilder<CloudPlaceSetting>? items) => _$this._items = items;

  String? _nextCursor;
  String? get nextCursor => _$this._nextCursor;
  set nextCursor(String? nextCursor) => _$this._nextCursor = nextCursor;

  CloudPlacePageBuilder() {
    CloudPlacePage._defaults(this);
  }

  CloudPlacePageBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _defaultPlace = $v.defaultPlace;
      _items = $v.items.toBuilder();
      _nextCursor = $v.nextCursor;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudPlacePage other) {
    _$v = other as _$CloudPlacePage;
  }

  @override
  void update(void Function(CloudPlacePageBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudPlacePage build() => _build();

  _$CloudPlacePage _build() {
    _$CloudPlacePage _$result;
    try {
      _$result =
          _$v ??
          _$CloudPlacePage._(
            defaultPlace: BuiltValueNullFieldError.checkNotNull(
              defaultPlace,
              r'CloudPlacePage',
              'defaultPlace',
            ),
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
          r'CloudPlacePage',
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
