// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_session.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSession extends CloudSession {
  @override
  final String id;
  @override
  final CloudSessionState state;
  @override
  final CloudRunState runState;
  @override
  final CloudActor actor;
  @override
  final DateTime stateSince;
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
  final DateTime? stopRequestedAt;
  @override
  final DateTime? dismissedAt;
  @override
  final String? unclearMessageId;
  @override
  final bool? sendAgain;
  @override
  final String? url;
  @override
  final DateTime createdAt;
  @override
  final DateTime reportedAt;

  factory _$CloudSession([void Function(CloudSessionBuilder)? updates]) =>
      (CloudSessionBuilder()..update(updates))._build();

  _$CloudSession._({
    required this.id,
    required this.state,
    required this.runState,
    required this.actor,
    required this.stateSince,
    this.threadId,
    this.accountId,
    this.branch,
    this.sessionRef,
    this.pullRequestUrl,
    this.stopRequestedAt,
    this.dismissedAt,
    this.unclearMessageId,
    this.sendAgain,
    this.url,
    required this.createdAt,
    required this.reportedAt,
  }) : super._();
  @override
  CloudSession rebuild(void Function(CloudSessionBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudSessionBuilder toBuilder() => CloudSessionBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSession &&
        id == other.id &&
        state == other.state &&
        runState == other.runState &&
        actor == other.actor &&
        stateSince == other.stateSince &&
        threadId == other.threadId &&
        accountId == other.accountId &&
        branch == other.branch &&
        sessionRef == other.sessionRef &&
        pullRequestUrl == other.pullRequestUrl &&
        stopRequestedAt == other.stopRequestedAt &&
        dismissedAt == other.dismissedAt &&
        unclearMessageId == other.unclearMessageId &&
        sendAgain == other.sendAgain &&
        url == other.url &&
        createdAt == other.createdAt &&
        reportedAt == other.reportedAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, state.hashCode);
    _$hash = $jc(_$hash, runState.hashCode);
    _$hash = $jc(_$hash, actor.hashCode);
    _$hash = $jc(_$hash, stateSince.hashCode);
    _$hash = $jc(_$hash, threadId.hashCode);
    _$hash = $jc(_$hash, accountId.hashCode);
    _$hash = $jc(_$hash, branch.hashCode);
    _$hash = $jc(_$hash, sessionRef.hashCode);
    _$hash = $jc(_$hash, pullRequestUrl.hashCode);
    _$hash = $jc(_$hash, stopRequestedAt.hashCode);
    _$hash = $jc(_$hash, dismissedAt.hashCode);
    _$hash = $jc(_$hash, unclearMessageId.hashCode);
    _$hash = $jc(_$hash, sendAgain.hashCode);
    _$hash = $jc(_$hash, url.hashCode);
    _$hash = $jc(_$hash, createdAt.hashCode);
    _$hash = $jc(_$hash, reportedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudSession')
          ..add('id', id)
          ..add('state', state)
          ..add('runState', runState)
          ..add('actor', actor)
          ..add('stateSince', stateSince)
          ..add('threadId', threadId)
          ..add('accountId', accountId)
          ..add('branch', branch)
          ..add('sessionRef', sessionRef)
          ..add('pullRequestUrl', pullRequestUrl)
          ..add('stopRequestedAt', stopRequestedAt)
          ..add('dismissedAt', dismissedAt)
          ..add('unclearMessageId', unclearMessageId)
          ..add('sendAgain', sendAgain)
          ..add('url', url)
          ..add('createdAt', createdAt)
          ..add('reportedAt', reportedAt))
        .toString();
  }
}

class CloudSessionBuilder
    implements Builder<CloudSession, CloudSessionBuilder> {
  _$CloudSession? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  CloudSessionState? _state;
  CloudSessionState? get state => _$this._state;
  set state(CloudSessionState? state) => _$this._state = state;

  CloudRunState? _runState;
  CloudRunState? get runState => _$this._runState;
  set runState(CloudRunState? runState) => _$this._runState = runState;

  CloudActor? _actor;
  CloudActor? get actor => _$this._actor;
  set actor(CloudActor? actor) => _$this._actor = actor;

  DateTime? _stateSince;
  DateTime? get stateSince => _$this._stateSince;
  set stateSince(DateTime? stateSince) => _$this._stateSince = stateSince;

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

  DateTime? _stopRequestedAt;
  DateTime? get stopRequestedAt => _$this._stopRequestedAt;
  set stopRequestedAt(DateTime? stopRequestedAt) =>
      _$this._stopRequestedAt = stopRequestedAt;

  DateTime? _dismissedAt;
  DateTime? get dismissedAt => _$this._dismissedAt;
  set dismissedAt(DateTime? dismissedAt) => _$this._dismissedAt = dismissedAt;

  String? _unclearMessageId;
  String? get unclearMessageId => _$this._unclearMessageId;
  set unclearMessageId(String? unclearMessageId) =>
      _$this._unclearMessageId = unclearMessageId;

  bool? _sendAgain;
  bool? get sendAgain => _$this._sendAgain;
  set sendAgain(bool? sendAgain) => _$this._sendAgain = sendAgain;

  String? _url;
  String? get url => _$this._url;
  set url(String? url) => _$this._url = url;

  DateTime? _createdAt;
  DateTime? get createdAt => _$this._createdAt;
  set createdAt(DateTime? createdAt) => _$this._createdAt = createdAt;

  DateTime? _reportedAt;
  DateTime? get reportedAt => _$this._reportedAt;
  set reportedAt(DateTime? reportedAt) => _$this._reportedAt = reportedAt;

  CloudSessionBuilder() {
    CloudSession._defaults(this);
  }

  CloudSessionBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _state = $v.state;
      _runState = $v.runState;
      _actor = $v.actor;
      _stateSince = $v.stateSince;
      _threadId = $v.threadId;
      _accountId = $v.accountId;
      _branch = $v.branch;
      _sessionRef = $v.sessionRef;
      _pullRequestUrl = $v.pullRequestUrl;
      _stopRequestedAt = $v.stopRequestedAt;
      _dismissedAt = $v.dismissedAt;
      _unclearMessageId = $v.unclearMessageId;
      _sendAgain = $v.sendAgain;
      _url = $v.url;
      _createdAt = $v.createdAt;
      _reportedAt = $v.reportedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSession other) {
    _$v = other as _$CloudSession;
  }

  @override
  void update(void Function(CloudSessionBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSession build() => _build();

  _$CloudSession _build() {
    final _$result =
        _$v ??
        _$CloudSession._(
          id: BuiltValueNullFieldError.checkNotNull(id, r'CloudSession', 'id'),
          state: BuiltValueNullFieldError.checkNotNull(
            state,
            r'CloudSession',
            'state',
          ),
          runState: BuiltValueNullFieldError.checkNotNull(
            runState,
            r'CloudSession',
            'runState',
          ),
          actor: BuiltValueNullFieldError.checkNotNull(
            actor,
            r'CloudSession',
            'actor',
          ),
          stateSince: BuiltValueNullFieldError.checkNotNull(
            stateSince,
            r'CloudSession',
            'stateSince',
          ),
          threadId: threadId,
          accountId: accountId,
          branch: branch,
          sessionRef: sessionRef,
          pullRequestUrl: pullRequestUrl,
          stopRequestedAt: stopRequestedAt,
          dismissedAt: dismissedAt,
          unclearMessageId: unclearMessageId,
          sendAgain: sendAgain,
          url: url,
          createdAt: BuiltValueNullFieldError.checkNotNull(
            createdAt,
            r'CloudSession',
            'createdAt',
          ),
          reportedAt: BuiltValueNullFieldError.checkNotNull(
            reportedAt,
            r'CloudSession',
            'reportedAt',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
