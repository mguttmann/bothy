// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place_put.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudPlacePut extends CloudPlacePut {
  @override
  final CloudPlaceChoice place;
  @override
  final String? reason;

  factory _$CloudPlacePut([void Function(CloudPlacePutBuilder)? updates]) =>
      (CloudPlacePutBuilder()..update(updates))._build();

  _$CloudPlacePut._({required this.place, this.reason}) : super._();
  @override
  CloudPlacePut rebuild(void Function(CloudPlacePutBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudPlacePutBuilder toBuilder() => CloudPlacePutBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudPlacePut &&
        place == other.place &&
        reason == other.reason;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, place.hashCode);
    _$hash = $jc(_$hash, reason.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudPlacePut')
          ..add('place', place)
          ..add('reason', reason))
        .toString();
  }
}

class CloudPlacePutBuilder
    implements Builder<CloudPlacePut, CloudPlacePutBuilder> {
  _$CloudPlacePut? _$v;

  CloudPlaceChoice? _place;
  CloudPlaceChoice? get place => _$this._place;
  set place(CloudPlaceChoice? place) => _$this._place = place;

  String? _reason;
  String? get reason => _$this._reason;
  set reason(String? reason) => _$this._reason = reason;

  CloudPlacePutBuilder() {
    CloudPlacePut._defaults(this);
  }

  CloudPlacePutBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _place = $v.place;
      _reason = $v.reason;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudPlacePut other) {
    _$v = other as _$CloudPlacePut;
  }

  @override
  void update(void Function(CloudPlacePutBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudPlacePut build() => _build();

  _$CloudPlacePut _build() {
    final _$result =
        _$v ??
        _$CloudPlacePut._(
          place: BuiltValueNullFieldError.checkNotNull(
            place,
            r'CloudPlacePut',
            'place',
          ),
          reason: reason,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
