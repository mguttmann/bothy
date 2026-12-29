// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_usage_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudUsageReport extends CloudUsageReport {
  @override
  final DateTime readAt;
  @override
  final CloudUsageWindowReport? fiveHour;
  @override
  final CloudUsageWindowReport? sevenDay;

  factory _$CloudUsageReport([
    void Function(CloudUsageReportBuilder)? updates,
  ]) => (CloudUsageReportBuilder()..update(updates))._build();

  _$CloudUsageReport._({required this.readAt, this.fiveHour, this.sevenDay})
    : super._();
  @override
  CloudUsageReport rebuild(void Function(CloudUsageReportBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudUsageReportBuilder toBuilder() =>
      CloudUsageReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudUsageReport &&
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
    return (newBuiltValueToStringHelper(r'CloudUsageReport')
          ..add('readAt', readAt)
          ..add('fiveHour', fiveHour)
          ..add('sevenDay', sevenDay))
        .toString();
  }
}

class CloudUsageReportBuilder
    implements Builder<CloudUsageReport, CloudUsageReportBuilder> {
  _$CloudUsageReport? _$v;

  DateTime? _readAt;
  DateTime? get readAt => _$this._readAt;
  set readAt(DateTime? readAt) => _$this._readAt = readAt;

  CloudUsageWindowReportBuilder? _fiveHour;
  CloudUsageWindowReportBuilder get fiveHour =>
      _$this._fiveHour ??= CloudUsageWindowReportBuilder();
  set fiveHour(CloudUsageWindowReportBuilder? fiveHour) =>
      _$this._fiveHour = fiveHour;

  CloudUsageWindowReportBuilder? _sevenDay;
  CloudUsageWindowReportBuilder get sevenDay =>
      _$this._sevenDay ??= CloudUsageWindowReportBuilder();
  set sevenDay(CloudUsageWindowReportBuilder? sevenDay) =>
      _$this._sevenDay = sevenDay;

  CloudUsageReportBuilder() {
    CloudUsageReport._defaults(this);
  }

  CloudUsageReportBuilder get _$this {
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
  void replace(CloudUsageReport other) {
    _$v = other as _$CloudUsageReport;
  }

  @override
  void update(void Function(CloudUsageReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudUsageReport build() => _build();

  _$CloudUsageReport _build() {
    _$CloudUsageReport _$result;
    try {
      _$result =
          _$v ??
          _$CloudUsageReport._(
            readAt: BuiltValueNullFieldError.checkNotNull(
              readAt,
              r'CloudUsageReport',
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
          r'CloudUsageReport',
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
