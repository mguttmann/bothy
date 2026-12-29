// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_service_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudServiceReport extends CloudServiceReport {
  @override
  final String? version;
  @override
  final int? reportIntervalSeconds;

  factory _$CloudServiceReport([
    void Function(CloudServiceReportBuilder)? updates,
  ]) => (CloudServiceReportBuilder()..update(updates))._build();

  _$CloudServiceReport._({this.version, this.reportIntervalSeconds})
    : super._();
  @override
  CloudServiceReport rebuild(
    void Function(CloudServiceReportBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudServiceReportBuilder toBuilder() =>
      CloudServiceReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudServiceReport &&
        version == other.version &&
        reportIntervalSeconds == other.reportIntervalSeconds;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, version.hashCode);
    _$hash = $jc(_$hash, reportIntervalSeconds.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudServiceReport')
          ..add('version', version)
          ..add('reportIntervalSeconds', reportIntervalSeconds))
        .toString();
  }
}

class CloudServiceReportBuilder
    implements Builder<CloudServiceReport, CloudServiceReportBuilder> {
  _$CloudServiceReport? _$v;

  String? _version;
  String? get version => _$this._version;
  set version(String? version) => _$this._version = version;

  int? _reportIntervalSeconds;
  int? get reportIntervalSeconds => _$this._reportIntervalSeconds;
  set reportIntervalSeconds(int? reportIntervalSeconds) =>
      _$this._reportIntervalSeconds = reportIntervalSeconds;

  CloudServiceReportBuilder() {
    CloudServiceReport._defaults(this);
  }

  CloudServiceReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _version = $v.version;
      _reportIntervalSeconds = $v.reportIntervalSeconds;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudServiceReport other) {
    _$v = other as _$CloudServiceReport;
  }

  @override
  void update(void Function(CloudServiceReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudServiceReport build() => _build();

  _$CloudServiceReport _build() {
    final _$result =
        _$v ??
        _$CloudServiceReport._(
          version: version,
          reportIntervalSeconds: reportIntervalSeconds,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
