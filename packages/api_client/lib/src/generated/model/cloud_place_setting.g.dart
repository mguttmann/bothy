// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_place_setting.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudPlaceSetting extends CloudPlaceSetting {
  @override
  final String? channelId;
  @override
  final String? threadId;
  @override
  final CloudPlaceValue place;
  @override
  final String? reason;
  @override
  final DateTime updatedAt;

  factory _$CloudPlaceSetting([
    void Function(CloudPlaceSettingBuilder)? updates,
  ]) => (CloudPlaceSettingBuilder()..update(updates))._build();

  _$CloudPlaceSetting._({
    this.channelId,
    this.threadId,
    required this.place,
    this.reason,
    required this.updatedAt,
  }) : super._();
  @override
  CloudPlaceSetting rebuild(void Function(CloudPlaceSettingBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudPlaceSettingBuilder toBuilder() =>
      CloudPlaceSettingBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudPlaceSetting &&
        channelId == other.channelId &&
        threadId == other.threadId &&
        place == other.place &&
        reason == other.reason &&
        updatedAt == other.updatedAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, channelId.hashCode);
    _$hash = $jc(_$hash, threadId.hashCode);
    _$hash = $jc(_$hash, place.hashCode);
    _$hash = $jc(_$hash, reason.hashCode);
    _$hash = $jc(_$hash, updatedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudPlaceSetting')
          ..add('channelId', channelId)
          ..add('threadId', threadId)
          ..add('place', place)
          ..add('reason', reason)
          ..add('updatedAt', updatedAt))
        .toString();
  }
}

class CloudPlaceSettingBuilder
    implements Builder<CloudPlaceSetting, CloudPlaceSettingBuilder> {
  _$CloudPlaceSetting? _$v;

  String? _channelId;
  String? get channelId => _$this._channelId;
  set channelId(String? channelId) => _$this._channelId = channelId;

  String? _threadId;
  String? get threadId => _$this._threadId;
  set threadId(String? threadId) => _$this._threadId = threadId;

  CloudPlaceValue? _place;
  CloudPlaceValue? get place => _$this._place;
  set place(CloudPlaceValue? place) => _$this._place = place;

  String? _reason;
  String? get reason => _$this._reason;
  set reason(String? reason) => _$this._reason = reason;

  DateTime? _updatedAt;
  DateTime? get updatedAt => _$this._updatedAt;
  set updatedAt(DateTime? updatedAt) => _$this._updatedAt = updatedAt;

  CloudPlaceSettingBuilder() {
    CloudPlaceSetting._defaults(this);
  }

  CloudPlaceSettingBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _channelId = $v.channelId;
      _threadId = $v.threadId;
      _place = $v.place;
      _reason = $v.reason;
      _updatedAt = $v.updatedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudPlaceSetting other) {
    _$v = other as _$CloudPlaceSetting;
  }

  @override
  void update(void Function(CloudPlaceSettingBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudPlaceSetting build() => _build();

  _$CloudPlaceSetting _build() {
    final _$result =
        _$v ??
        _$CloudPlaceSetting._(
          channelId: channelId,
          threadId: threadId,
          place: BuiltValueNullFieldError.checkNotNull(
            place,
            r'CloudPlaceSetting',
            'place',
          ),
          reason: reason,
          updatedAt: BuiltValueNullFieldError.checkNotNull(
            updatedAt,
            r'CloudPlaceSetting',
            'updatedAt',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
