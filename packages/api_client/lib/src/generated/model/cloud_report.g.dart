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

  factory _$CloudReport([void Function(CloudReportBuilder)? updates]) =>
      (CloudReportBuilder()..update(updates))._build();

  _$CloudReport._({
    this.accounts,
    this.removedAccountIds,
    this.sessions,
    this.log,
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
        log == other.log;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, accounts.hashCode);
    _$hash = $jc(_$hash, removedAccountIds.hashCode);
    _$hash = $jc(_$hash, sessions.hashCode);
    _$hash = $jc(_$hash, log.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudReport')
          ..add('accounts', accounts)
          ..add('removedAccountIds', removedAccountIds)
          ..add('sessions', sessions)
          ..add('log', log))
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
