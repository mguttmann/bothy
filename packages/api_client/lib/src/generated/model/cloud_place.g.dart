// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudPlace extends CloudPlace {
  @override
  final String? channelId;
  @override
  final String? threadId;
  @override
  final CloudPlaceChoice place;
  @override
  final String? reason;
  @override
  final CloudPlaceValue effective;
  @override
  final CloudPlaceSource source_;
  @override
  final DateTime? updatedAt;

  factory _$CloudPlace([void Function(CloudPlaceBuilder)? updates]) =>
      (CloudPlaceBuilder()..update(updates))._build();

  _$CloudPlace._({
    this.channelId,
    this.threadId,
    required this.place,
    this.reason,
    required this.effective,
    required this.source_,
    this.updatedAt,
  }) : super._();
  @override
  CloudPlace rebuild(void Function(CloudPlaceBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudPlaceBuilder toBuilder() => CloudPlaceBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudPlace &&
        channelId == other.channelId &&
        threadId == other.threadId &&
        place == other.place &&
        reason == other.reason &&
        effective == other.effective &&
        source_ == other.source_ &&
        updatedAt == other.updatedAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, channelId.hashCode);
    _$hash = $jc(_$hash, threadId.hashCode);
    _$hash = $jc(_$hash, place.hashCode);
    _$hash = $jc(_$hash, reason.hashCode);
    _$hash = $jc(_$hash, effective.hashCode);
    _$hash = $jc(_$hash, source_.hashCode);
    _$hash = $jc(_$hash, updatedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudPlace')
          ..add('channelId', channelId)
          ..add('threadId', threadId)
          ..add('place', place)
          ..add('reason', reason)
          ..add('effective', effective)
          ..add('source_', source_)
          ..add('updatedAt', updatedAt))
        .toString();
  }
}

class CloudPlaceBuilder implements Builder<CloudPlace, CloudPlaceBuilder> {
  _$CloudPlace? _$v;

  String? _channelId;
  String? get channelId => _$this._channelId;
  set channelId(String? channelId) => _$this._channelId = channelId;

  String? _threadId;
  String? get threadId => _$this._threadId;
  set threadId(String? threadId) => _$this._threadId = threadId;

  CloudPlaceChoice? _place;
  CloudPlaceChoice? get place => _$this._place;
  set place(CloudPlaceChoice? place) => _$this._place = place;

  String? _reason;
  String? get reason => _$this._reason;
  set reason(String? reason) => _$this._reason = reason;

  CloudPlaceValue? _effective;
  CloudPlaceValue? get effective => _$this._effective;
  set effective(CloudPlaceValue? effective) => _$this._effective = effective;

  CloudPlaceSource? _source_;
  CloudPlaceSource? get source_ => _$this._source_;
  set source_(CloudPlaceSource? source_) => _$this._source_ = source_;

  DateTime? _updatedAt;
  DateTime? get updatedAt => _$this._updatedAt;
  set updatedAt(DateTime? updatedAt) => _$this._updatedAt = updatedAt;

  CloudPlaceBuilder() {
    CloudPlace._defaults(this);
  }

  CloudPlaceBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _channelId = $v.channelId;
      _threadId = $v.threadId;
      _place = $v.place;
      _reason = $v.reason;
      _effective = $v.effective;
      _source_ = $v.source_;
      _updatedAt = $v.updatedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudPlace other) {
    _$v = other as _$CloudPlace;
  }

  @override
  void update(void Function(CloudPlaceBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudPlace build() => _build();

  _$CloudPlace _build() {
    final _$result =
        _$v ??
        _$CloudPlace._(
          channelId: channelId,
          threadId: threadId,
          place: BuiltValueNullFieldError.checkNotNull(
            place,
            r'CloudPlace',
            'place',
          ),
          reason: reason,
          effective: BuiltValueNullFieldError.checkNotNull(
            effective,
            r'CloudPlace',
            'effective',
          ),
          source_: BuiltValueNullFieldError.checkNotNull(
            source_,
            r'CloudPlace',
            'source_',
          ),
          updatedAt: updatedAt,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
