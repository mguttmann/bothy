// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_run_place.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudRunPlace extends CloudRunPlace {
  @override
  final CloudPlaceValue place;
  @override
  final CloudRunPlaceSource source_;

  factory _$CloudRunPlace([void Function(CloudRunPlaceBuilder)? updates]) =>
      (CloudRunPlaceBuilder()..update(updates))._build();

  _$CloudRunPlace._({required this.place, required this.source_}) : super._();
  @override
  CloudRunPlace rebuild(void Function(CloudRunPlaceBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudRunPlaceBuilder toBuilder() => CloudRunPlaceBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudRunPlace &&
        place == other.place &&
        source_ == other.source_;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, place.hashCode);
    _$hash = $jc(_$hash, source_.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudRunPlace')
          ..add('place', place)
          ..add('source_', source_))
        .toString();
  }
}

class CloudRunPlaceBuilder
    implements Builder<CloudRunPlace, CloudRunPlaceBuilder> {
  _$CloudRunPlace? _$v;

  CloudPlaceValue? _place;
  CloudPlaceValue? get place => _$this._place;
  set place(CloudPlaceValue? place) => _$this._place = place;

  CloudRunPlaceSource? _source_;
  CloudRunPlaceSource? get source_ => _$this._source_;
  set source_(CloudRunPlaceSource? source_) => _$this._source_ = source_;

  CloudRunPlaceBuilder() {
    CloudRunPlace._defaults(this);
  }

  CloudRunPlaceBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _place = $v.place;
      _source_ = $v.source_;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudRunPlace other) {
    _$v = other as _$CloudRunPlace;
  }

  @override
  void update(void Function(CloudRunPlaceBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudRunPlace build() => _build();

  _$CloudRunPlace _build() {
    final _$result =
        _$v ??
        _$CloudRunPlace._(
          place: BuiltValueNullFieldError.checkNotNull(
            place,
            r'CloudRunPlace',
            'place',
          ),
          source_: BuiltValueNullFieldError.checkNotNull(
            source_,
            r'CloudRunPlace',
            'source_',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
