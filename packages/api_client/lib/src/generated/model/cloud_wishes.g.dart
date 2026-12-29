// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_wishes.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudWishes extends CloudWishes {
  @override
  final CloudSettings settings;
  @override
  final BuiltList<String> pausedAccountIds;

  factory _$CloudWishes([void Function(CloudWishesBuilder)? updates]) =>
      (CloudWishesBuilder()..update(updates))._build();

  _$CloudWishes._({required this.settings, required this.pausedAccountIds})
    : super._();
  @override
  CloudWishes rebuild(void Function(CloudWishesBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudWishesBuilder toBuilder() => CloudWishesBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudWishes &&
        settings == other.settings &&
        pausedAccountIds == other.pausedAccountIds;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, settings.hashCode);
    _$hash = $jc(_$hash, pausedAccountIds.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudWishes')
          ..add('settings', settings)
          ..add('pausedAccountIds', pausedAccountIds))
        .toString();
  }
}

class CloudWishesBuilder implements Builder<CloudWishes, CloudWishesBuilder> {
  _$CloudWishes? _$v;

  CloudSettingsBuilder? _settings;
  CloudSettingsBuilder get settings =>
      _$this._settings ??= CloudSettingsBuilder();
  set settings(CloudSettingsBuilder? settings) => _$this._settings = settings;

  ListBuilder<String>? _pausedAccountIds;
  ListBuilder<String> get pausedAccountIds =>
      _$this._pausedAccountIds ??= ListBuilder<String>();
  set pausedAccountIds(ListBuilder<String>? pausedAccountIds) =>
      _$this._pausedAccountIds = pausedAccountIds;

  CloudWishesBuilder() {
    CloudWishes._defaults(this);
  }

  CloudWishesBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _settings = $v.settings.toBuilder();
      _pausedAccountIds = $v.pausedAccountIds.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudWishes other) {
    _$v = other as _$CloudWishes;
  }

  @override
  void update(void Function(CloudWishesBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudWishes build() => _build();

  _$CloudWishes _build() {
    _$CloudWishes _$result;
    try {
      _$result =
          _$v ??
          _$CloudWishes._(
            settings: settings.build(),
            pausedAccountIds: pausedAccountIds.build(),
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'settings';
        settings.build();
        _$failedField = 'pausedAccountIds';
        pausedAccountIds.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudWishes',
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
