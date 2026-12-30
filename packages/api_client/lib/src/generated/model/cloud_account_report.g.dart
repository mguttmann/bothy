// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountReport extends CloudAccountReport {
  @override
  final String id;
  @override
  final String label;
  @override
  final bool cloudEnabled;
  @override
  final String localLogin;
  @override
  final DateTime localLoginSince;
  @override
  final bool? next;
  @override
  final CloudUsageReport? usage;
  @override
  final DateTime? loginExpiresAt;

  factory _$CloudAccountReport([
    void Function(CloudAccountReportBuilder)? updates,
  ]) => (CloudAccountReportBuilder()..update(updates))._build();

  _$CloudAccountReport._({
    required this.id,
    required this.label,
    required this.cloudEnabled,
    required this.localLogin,
    required this.localLoginSince,
    this.next,
    this.usage,
    this.loginExpiresAt,
  }) : super._();
  @override
  CloudAccountReport rebuild(
    void Function(CloudAccountReportBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudAccountReportBuilder toBuilder() =>
      CloudAccountReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountReport &&
        id == other.id &&
        label == other.label &&
        cloudEnabled == other.cloudEnabled &&
        localLogin == other.localLogin &&
        localLoginSince == other.localLoginSince &&
        next == other.next &&
        usage == other.usage &&
        loginExpiresAt == other.loginExpiresAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, label.hashCode);
    _$hash = $jc(_$hash, cloudEnabled.hashCode);
    _$hash = $jc(_$hash, localLogin.hashCode);
    _$hash = $jc(_$hash, localLoginSince.hashCode);
    _$hash = $jc(_$hash, next.hashCode);
    _$hash = $jc(_$hash, usage.hashCode);
    _$hash = $jc(_$hash, loginExpiresAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudAccountReport')
          ..add('id', id)
          ..add('label', label)
          ..add('cloudEnabled', cloudEnabled)
          ..add('localLogin', localLogin)
          ..add('localLoginSince', localLoginSince)
          ..add('next', next)
          ..add('usage', usage)
          ..add('loginExpiresAt', loginExpiresAt))
        .toString();
  }
}

class CloudAccountReportBuilder
    implements Builder<CloudAccountReport, CloudAccountReportBuilder> {
  _$CloudAccountReport? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  String? _label;
  String? get label => _$this._label;
  set label(String? label) => _$this._label = label;

  bool? _cloudEnabled;
  bool? get cloudEnabled => _$this._cloudEnabled;
  set cloudEnabled(bool? cloudEnabled) => _$this._cloudEnabled = cloudEnabled;

  String? _localLogin;
  String? get localLogin => _$this._localLogin;
  set localLogin(String? localLogin) => _$this._localLogin = localLogin;

  DateTime? _localLoginSince;
  DateTime? get localLoginSince => _$this._localLoginSince;
  set localLoginSince(DateTime? localLoginSince) =>
      _$this._localLoginSince = localLoginSince;

  bool? _next;
  bool? get next => _$this._next;
  set next(bool? next) => _$this._next = next;

  CloudUsageReportBuilder? _usage;
  CloudUsageReportBuilder get usage =>
      _$this._usage ??= CloudUsageReportBuilder();
  set usage(CloudUsageReportBuilder? usage) => _$this._usage = usage;

  DateTime? _loginExpiresAt;
  DateTime? get loginExpiresAt => _$this._loginExpiresAt;
  set loginExpiresAt(DateTime? loginExpiresAt) =>
      _$this._loginExpiresAt = loginExpiresAt;

  CloudAccountReportBuilder() {
    CloudAccountReport._defaults(this);
  }

  CloudAccountReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _label = $v.label;
      _cloudEnabled = $v.cloudEnabled;
      _localLogin = $v.localLogin;
      _localLoginSince = $v.localLoginSince;
      _next = $v.next;
      _usage = $v.usage?.toBuilder();
      _loginExpiresAt = $v.loginExpiresAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountReport other) {
    _$v = other as _$CloudAccountReport;
  }

  @override
  void update(void Function(CloudAccountReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountReport build() => _build();

  _$CloudAccountReport _build() {
    _$CloudAccountReport _$result;
    try {
      _$result =
          _$v ??
          _$CloudAccountReport._(
            id: BuiltValueNullFieldError.checkNotNull(
              id,
              r'CloudAccountReport',
              'id',
            ),
            label: BuiltValueNullFieldError.checkNotNull(
              label,
              r'CloudAccountReport',
              'label',
            ),
            cloudEnabled: BuiltValueNullFieldError.checkNotNull(
              cloudEnabled,
              r'CloudAccountReport',
              'cloudEnabled',
            ),
            localLogin: BuiltValueNullFieldError.checkNotNull(
              localLogin,
              r'CloudAccountReport',
              'localLogin',
            ),
            localLoginSince: BuiltValueNullFieldError.checkNotNull(
              localLoginSince,
              r'CloudAccountReport',
              'localLoginSince',
            ),
            next: next,
            usage: _usage?.build(),
            loginExpiresAt: loginExpiresAt,
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'usage';
        _usage?.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudAccountReport',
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
