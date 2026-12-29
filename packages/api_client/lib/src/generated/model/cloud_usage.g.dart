// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_usage.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudUsage extends CloudUsage {
  @override
  final DateTime readAt;
  @override
  final CloudUsageWindow? fiveHour;
  @override
  final CloudUsageWindow? sevenDay;

  factory _$CloudUsage([void Function(CloudUsageBuilder)? updates]) =>
      (CloudUsageBuilder()..update(updates))._build();

  _$CloudUsage._({required this.readAt, this.fiveHour, this.sevenDay})
    : super._();
  @override
  CloudUsage rebuild(void Function(CloudUsageBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudUsageBuilder toBuilder() => CloudUsageBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudUsage &&
        readAt == other.readAt &&
        fiveHour == other.fiveHour &&
        sevenDay == other.sevenDay;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, readAt.hashCode);
    _$hash = $jc(_$hash, fiveHour.hashCode);
    _$hash = $jc(_$hash, sevenDay.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudUsage')
          ..add('readAt', readAt)
          ..add('fiveHour', fiveHour)
          ..add('sevenDay', sevenDay))
        .toString();
  }
}

class CloudUsageBuilder implements Builder<CloudUsage, CloudUsageBuilder> {
  _$CloudUsage? _$v;

  DateTime? _readAt;
  DateTime? get readAt => _$this._readAt;
  set readAt(DateTime? readAt) => _$this._readAt = readAt;

  CloudUsageWindowBuilder? _fiveHour;
  CloudUsageWindowBuilder get fiveHour =>
      _$this._fiveHour ??= CloudUsageWindowBuilder();
  set fiveHour(CloudUsageWindowBuilder? fiveHour) =>
      _$this._fiveHour = fiveHour;

  CloudUsageWindowBuilder? _sevenDay;
  CloudUsageWindowBuilder get sevenDay =>
      _$this._sevenDay ??= CloudUsageWindowBuilder();
  set sevenDay(CloudUsageWindowBuilder? sevenDay) =>
      _$this._sevenDay = sevenDay;

  CloudUsageBuilder() {
    CloudUsage._defaults(this);
  }

  CloudUsageBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _readAt = $v.readAt;
      _fiveHour = $v.fiveHour?.toBuilder();
      _sevenDay = $v.sevenDay?.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudUsage other) {
    _$v = other as _$CloudUsage;
  }

  @override
  void update(void Function(CloudUsageBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudUsage build() => _build();

  _$CloudUsage _build() {
    _$CloudUsage _$result;
    try {
      _$result =
          _$v ??
          _$CloudUsage._(
            readAt: BuiltValueNullFieldError.checkNotNull(
              readAt,
              r'CloudUsage',
              'readAt',
            ),
            fiveHour: _fiveHour?.build(),
            sevenDay: _sevenDay?.build(),
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'fiveHour';
        _fiveHour?.build();
        _$failedField = 'sevenDay';
        _sevenDay?.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudUsage',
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
