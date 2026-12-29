// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_usage_window_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudUsageWindowReport extends CloudUsageWindowReport {
  @override
  final int usedPercent;
  @override
  final DateTime? resetsAt;

  factory _$CloudUsageWindowReport([
    void Function(CloudUsageWindowReportBuilder)? updates,
  ]) => (CloudUsageWindowReportBuilder()..update(updates))._build();

  _$CloudUsageWindowReport._({required this.usedPercent, this.resetsAt})
    : super._();
  @override
  CloudUsageWindowReport rebuild(
    void Function(CloudUsageWindowReportBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudUsageWindowReportBuilder toBuilder() =>
      CloudUsageWindowReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudUsageWindowReport &&
        usedPercent == other.usedPercent &&
        resetsAt == other.resetsAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, usedPercent.hashCode);
    _$hash = $jc(_$hash, resetsAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudUsageWindowReport')
          ..add('usedPercent', usedPercent)
          ..add('resetsAt', resetsAt))
        .toString();
  }
}

class CloudUsageWindowReportBuilder
    implements Builder<CloudUsageWindowReport, CloudUsageWindowReportBuilder> {
  _$CloudUsageWindowReport? _$v;

  int? _usedPercent;
  int? get usedPercent => _$this._usedPercent;
  set usedPercent(int? usedPercent) => _$this._usedPercent = usedPercent;

  DateTime? _resetsAt;
  DateTime? get resetsAt => _$this._resetsAt;
  set resetsAt(DateTime? resetsAt) => _$this._resetsAt = resetsAt;

  CloudUsageWindowReportBuilder() {
    CloudUsageWindowReport._defaults(this);
  }

  CloudUsageWindowReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _usedPercent = $v.usedPercent;
      _resetsAt = $v.resetsAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudUsageWindowReport other) {
    _$v = other as _$CloudUsageWindowReport;
  }

  @override
  void update(void Function(CloudUsageWindowReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudUsageWindowReport build() => _build();

  _$CloudUsageWindowReport _build() {
    final _$result =
        _$v ??
        _$CloudUsageWindowReport._(
          usedPercent: BuiltValueNullFieldError.checkNotNull(
            usedPercent,
            r'CloudUsageWindowReport',
            'usedPercent',
          ),
          resetsAt: resetsAt,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
