// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudReport extends CloudReport {
  @override
  final BuiltList<CloudAccountReport>? accounts;
  @override
  final BuiltList<String>? removedAccountIds;
  @override
  final BuiltList<CloudSessionReport>? sessions;
  @override
  final BuiltList<CloudLogReport>? log;
  @override
  final BuiltList<CloudAccountTaskReport>? accountTasks;
  @override
  final CloudServiceReport? service;
  @override
  final BuiltList<CloudAlertReport>? alerts;

  factory _$CloudReport([void Function(CloudReportBuilder)? updates]) =>
      (CloudReportBuilder()..update(updates))._build();

  _$CloudReport._({
    this.accounts,
    this.removedAccountIds,
    this.sessions,
    this.log,
    this.accountTasks,
    this.service,
    this.alerts,
  }) : super._();
  @override
  CloudReport rebuild(void Function(CloudReportBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudReportBuilder toBuilder() => CloudReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudReport &&
        accounts == other.accounts &&
        removedAccountIds == other.removedAccountIds &&
        sessions == other.sessions &&
        log == other.log &&
        accountTasks == other.accountTasks &&
        service == other.service &&
        alerts == other.alerts;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, accounts.hashCode);
    _$hash = $jc(_$hash, removedAccountIds.hashCode);
    _$hash = $jc(_$hash, sessions.hashCode);
    _$hash = $jc(_$hash, log.hashCode);
    _$hash = $jc(_$hash, accountTasks.hashCode);
    _$hash = $jc(_$hash, service.hashCode);
    _$hash = $jc(_$hash, alerts.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudReport')
          ..add('accounts', accounts)
          ..add('removedAccountIds', removedAccountIds)
          ..add('sessions', sessions)
          ..add('log', log)
          ..add('accountTasks', accountTasks)
          ..add('service', service)
          ..add('alerts', alerts))
        .toString();
  }
}

class CloudReportBuilder implements Builder<CloudReport, CloudReportBuilder> {
  _$CloudReport? _$v;

  ListBuilder<CloudAccountReport>? _accounts;
  ListBuilder<CloudAccountReport> get accounts =>
      _$this._accounts ??= ListBuilder<CloudAccountReport>();
  set accounts(ListBuilder<CloudAccountReport>? accounts) =>
      _$this._accounts = accounts;

  ListBuilder<String>? _removedAccountIds;
  ListBuilder<String> get removedAccountIds =>
      _$this._removedAccountIds ??= ListBuilder<String>();
  set removedAccountIds(ListBuilder<String>? removedAccountIds) =>
      _$this._removedAccountIds = removedAccountIds;

  ListBuilder<CloudSessionReport>? _sessions;
  ListBuilder<CloudSessionReport> get sessions =>
      _$this._sessions ??= ListBuilder<CloudSessionReport>();
  set sessions(ListBuilder<CloudSessionReport>? sessions) =>
      _$this._sessions = sessions;

  ListBuilder<CloudLogReport>? _log;
  ListBuilder<CloudLogReport> get log =>
      _$this._log ??= ListBuilder<CloudLogReport>();
  set log(ListBuilder<CloudLogReport>? log) => _$this._log = log;

  ListBuilder<CloudAccountTaskReport>? _accountTasks;
  ListBuilder<CloudAccountTaskReport> get accountTasks =>
      _$this._accountTasks ??= ListBuilder<CloudAccountTaskReport>();
  set accountTasks(ListBuilder<CloudAccountTaskReport>? accountTasks) =>
      _$this._accountTasks = accountTasks;

  CloudServiceReportBuilder? _service;
  CloudServiceReportBuilder get service =>
      _$this._service ??= CloudServiceReportBuilder();
  set service(CloudServiceReportBuilder? service) => _$this._service = service;

  ListBuilder<CloudAlertReport>? _alerts;
  ListBuilder<CloudAlertReport> get alerts =>
      _$this._alerts ??= ListBuilder<CloudAlertReport>();
  set alerts(ListBuilder<CloudAlertReport>? alerts) => _$this._alerts = alerts;

  CloudReportBuilder() {
    CloudReport._defaults(this);
  }

  CloudReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _accounts = $v.accounts?.toBuilder();
      _removedAccountIds = $v.removedAccountIds?.toBuilder();
      _sessions = $v.sessions?.toBuilder();
      _log = $v.log?.toBuilder();
      _accountTasks = $v.accountTasks?.toBuilder();
      _service = $v.service?.toBuilder();
      _alerts = $v.alerts?.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudReport other) {
    _$v = other as _$CloudReport;
  }

  @override
  void update(void Function(CloudReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudReport build() => _build();

  _$CloudReport _build() {
    _$CloudReport _$result;
    try {
      _$result =
          _$v ??
          _$CloudReport._(
            accounts: _accounts?.build(),
            removedAccountIds: _removedAccountIds?.build(),
            sessions: _sessions?.build(),
            log: _log?.build(),
            accountTasks: _accountTasks?.build(),
            service: _service?.build(),
            alerts: _alerts?.build(),
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'accounts';
        _accounts?.build();
        _$failedField = 'removedAccountIds';
        _removedAccountIds?.build();
        _$failedField = 'sessions';
        _sessions?.build();
        _$failedField = 'log';
        _log?.build();
        _$failedField = 'accountTasks';
        _accountTasks?.build();
        _$failedField = 'service';
        _service?.build();
        _$failedField = 'alerts';
        _alerts?.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudReport',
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
