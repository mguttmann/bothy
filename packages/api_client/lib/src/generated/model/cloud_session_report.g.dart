// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_session_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSessionReport extends CloudSessionReport {
  @override
  final String id;
  @override
  final String state;
  @override
  final DateTime changedAt;
  @override
  final String? threadId;
  @override
  final String? accountId;
  @override
  final String? branch;
  @override
  final String? sessionRef;
  @override
  final String? pullRequestUrl;
  @override
  final String? unclearMessageId;

  factory _$CloudSessionReport([
    void Function(CloudSessionReportBuilder)? updates,
  ]) => (CloudSessionReportBuilder()..update(updates))._build();

  _$CloudSessionReport._({
    required this.id,
    required this.state,
    required this.changedAt,
    this.threadId,
    this.accountId,
    this.branch,
    this.sessionRef,
    this.pullRequestUrl,
    this.unclearMessageId,
  }) : super._();
  @override
  CloudSessionReport rebuild(
    void Function(CloudSessionReportBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudSessionReportBuilder toBuilder() =>
      CloudSessionReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSessionReport &&
        id == other.id &&
        state == other.state &&
        changedAt == other.changedAt &&
        threadId == other.threadId &&
        accountId == other.accountId &&
        branch == other.branch &&
        sessionRef == other.sessionRef &&
        pullRequestUrl == other.pullRequestUrl &&
        unclearMessageId == other.unclearMessageId;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, state.hashCode);
    _$hash = $jc(_$hash, changedAt.hashCode);
    _$hash = $jc(_$hash, threadId.hashCode);
    _$hash = $jc(_$hash, accountId.hashCode);
    _$hash = $jc(_$hash, branch.hashCode);
    _$hash = $jc(_$hash, sessionRef.hashCode);
    _$hash = $jc(_$hash, pullRequestUrl.hashCode);
    _$hash = $jc(_$hash, unclearMessageId.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudSessionReport')
          ..add('id', id)
          ..add('state', state)
          ..add('changedAt', changedAt)
          ..add('threadId', threadId)
          ..add('accountId', accountId)
          ..add('branch', branch)
          ..add('sessionRef', sessionRef)
          ..add('pullRequestUrl', pullRequestUrl)
          ..add('unclearMessageId', unclearMessageId))
        .toString();
  }
}

class CloudSessionReportBuilder
    implements Builder<CloudSessionReport, CloudSessionReportBuilder> {
  _$CloudSessionReport? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  String? _state;
  String? get state => _$this._state;
  set state(String? state) => _$this._state = state;

  DateTime? _changedAt;
  DateTime? get changedAt => _$this._changedAt;
  set changedAt(DateTime? changedAt) => _$this._changedAt = changedAt;

  String? _threadId;
  String? get threadId => _$this._threadId;
  set threadId(String? threadId) => _$this._threadId = threadId;

  String? _accountId;
  String? get accountId => _$this._accountId;
  set accountId(String? accountId) => _$this._accountId = accountId;

  String? _branch;
  String? get branch => _$this._branch;
  set branch(String? branch) => _$this._branch = branch;

  String? _sessionRef;
  String? get sessionRef => _$this._sessionRef;
  set sessionRef(String? sessionRef) => _$this._sessionRef = sessionRef;

  String? _pullRequestUrl;
  String? get pullRequestUrl => _$this._pullRequestUrl;
  set pullRequestUrl(String? pullRequestUrl) =>
      _$this._pullRequestUrl = pullRequestUrl;

  String? _unclearMessageId;
  String? get unclearMessageId => _$this._unclearMessageId;
  set unclearMessageId(String? unclearMessageId) =>
      _$this._unclearMessageId = unclearMessageId;

  CloudSessionReportBuilder() {
    CloudSessionReport._defaults(this);
  }

  CloudSessionReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _state = $v.state;
      _changedAt = $v.changedAt;
      _threadId = $v.threadId;
      _accountId = $v.accountId;
      _branch = $v.branch;
      _sessionRef = $v.sessionRef;
      _pullRequestUrl = $v.pullRequestUrl;
      _unclearMessageId = $v.unclearMessageId;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSessionReport other) {
    _$v = other as _$CloudSessionReport;
  }

  @override
  void update(void Function(CloudSessionReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSessionReport build() => _build();

  _$CloudSessionReport _build() {
    final _$result =
        _$v ??
        _$CloudSessionReport._(
          id: BuiltValueNullFieldError.checkNotNull(
            id,
            r'CloudSessionReport',
            'id',
          ),
          state: BuiltValueNullFieldError.checkNotNull(
            state,
            r'CloudSessionReport',
            'state',
          ),
          changedAt: BuiltValueNullFieldError.checkNotNull(
            changedAt,
            r'CloudSessionReport',
            'changedAt',
          ),
          threadId: threadId,
          accountId: accountId,
          branch: branch,
          sessionRef: sessionRef,
          pullRequestUrl: pullRequestUrl,
          unclearMessageId: unclearMessageId,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
