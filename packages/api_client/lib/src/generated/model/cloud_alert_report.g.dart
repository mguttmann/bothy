// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_alert_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAlertReport extends CloudAlertReport {
  @override
  final String code;
  @override
  final String? accountId;
  @override
  final DateTime since;

  factory _$CloudAlertReport([
    void Function(CloudAlertReportBuilder)? updates,
  ]) => (CloudAlertReportBuilder()..update(updates))._build();

  _$CloudAlertReport._({
    required this.code,
    this.accountId,
    required this.since,
  }) : super._();
  @override
  CloudAlertReport rebuild(void Function(CloudAlertReportBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudAlertReportBuilder toBuilder() =>
      CloudAlertReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAlertReport &&
        code == other.code &&
        accountId == other.accountId &&
        since == other.since;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, code.hashCode);
    _$hash = $jc(_$hash, accountId.hashCode);
    _$hash = $jc(_$hash, since.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudAlertReport')
          ..add('code', code)
          ..add('accountId', accountId)
          ..add('since', since))
        .toString();
  }
}

class CloudAlertReportBuilder
    implements Builder<CloudAlertReport, CloudAlertReportBuilder> {
  _$CloudAlertReport? _$v;

  String? _code;
  String? get code => _$this._code;
  set code(String? code) => _$this._code = code;

  String? _accountId;
  String? get accountId => _$this._accountId;
  set accountId(String? accountId) => _$this._accountId = accountId;

  DateTime? _since;
  DateTime? get since => _$this._since;
  set since(DateTime? since) => _$this._since = since;

  CloudAlertReportBuilder() {
    CloudAlertReport._defaults(this);
  }

  CloudAlertReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _code = $v.code;
      _accountId = $v.accountId;
      _since = $v.since;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAlertReport other) {
    _$v = other as _$CloudAlertReport;
  }

  @override
  void update(void Function(CloudAlertReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAlertReport build() => _build();

  _$CloudAlertReport _build() {
    final _$result =
        _$v ??
        _$CloudAlertReport._(
          code: BuiltValueNullFieldError.checkNotNull(
            code,
            r'CloudAlertReport',
            'code',
          ),
          accountId: accountId,
          since: BuiltValueNullFieldError.checkNotNull(
            since,
            r'CloudAlertReport',
            'since',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
