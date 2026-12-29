// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_usage_hour.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudUsageHour extends CloudUsageHour {
  @override
  final DateTime hour;
  @override
  final int? fiveHourPercent;
  @override
  final int? sevenDayPercent;

  factory _$CloudUsageHour([void Function(CloudUsageHourBuilder)? updates]) =>
      (CloudUsageHourBuilder()..update(updates))._build();

  _$CloudUsageHour._({
    required this.hour,
    this.fiveHourPercent,
    this.sevenDayPercent,
  }) : super._();
  @override
  CloudUsageHour rebuild(void Function(CloudUsageHourBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudUsageHourBuilder toBuilder() => CloudUsageHourBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudUsageHour &&
        hour == other.hour &&
        fiveHourPercent == other.fiveHourPercent &&
        sevenDayPercent == other.sevenDayPercent;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, hour.hashCode);
    _$hash = $jc(_$hash, fiveHourPercent.hashCode);
    _$hash = $jc(_$hash, sevenDayPercent.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudUsageHour')
          ..add('hour', hour)
          ..add('fiveHourPercent', fiveHourPercent)
          ..add('sevenDayPercent', sevenDayPercent))
        .toString();
  }
}

class CloudUsageHourBuilder
    implements Builder<CloudUsageHour, CloudUsageHourBuilder> {
  _$CloudUsageHour? _$v;

  DateTime? _hour;
  DateTime? get hour => _$this._hour;
  set hour(DateTime? hour) => _$this._hour = hour;

  int? _fiveHourPercent;
  int? get fiveHourPercent => _$this._fiveHourPercent;
  set fiveHourPercent(int? fiveHourPercent) =>
      _$this._fiveHourPercent = fiveHourPercent;

  int? _sevenDayPercent;
  int? get sevenDayPercent => _$this._sevenDayPercent;
  set sevenDayPercent(int? sevenDayPercent) =>
      _$this._sevenDayPercent = sevenDayPercent;

  CloudUsageHourBuilder() {
    CloudUsageHour._defaults(this);
  }

  CloudUsageHourBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _hour = $v.hour;
      _fiveHourPercent = $v.fiveHourPercent;
      _sevenDayPercent = $v.sevenDayPercent;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudUsageHour other) {
    _$v = other as _$CloudUsageHour;
  }

  @override
  void update(void Function(CloudUsageHourBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudUsageHour build() => _build();

  _$CloudUsageHour _build() {
    final _$result =
        _$v ??
        _$CloudUsageHour._(
          hour: BuiltValueNullFieldError.checkNotNull(
            hour,
            r'CloudUsageHour',
            'hour',
          ),
          fiveHourPercent: fiveHourPercent,
          sevenDayPercent: sevenDayPercent,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
