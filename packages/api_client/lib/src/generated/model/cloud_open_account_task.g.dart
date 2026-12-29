// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_open_account_task.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudOpenAccountTask extends CloudOpenAccountTask {
  @override
  final String id;
  @override
  final CloudAccountTaskKind kind;
  @override
  final String? accountId;
  @override
  final String? label;
  @override
  final CloudAccountTaskState state;
  @override
  final bool answerReady;
  @override
  final DateTime createdAt;
  @override
  final DateTime expiresAt;

  factory _$CloudOpenAccountTask([
    void Function(CloudOpenAccountTaskBuilder)? updates,
  ]) => (CloudOpenAccountTaskBuilder()..update(updates))._build();

  _$CloudOpenAccountTask._({
    required this.id,
    required this.kind,
    this.accountId,
    this.label,
    required this.state,
    required this.answerReady,
    required this.createdAt,
    required this.expiresAt,
  }) : super._();
  @override
  CloudOpenAccountTask rebuild(
    void Function(CloudOpenAccountTaskBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudOpenAccountTaskBuilder toBuilder() =>
      CloudOpenAccountTaskBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudOpenAccountTask &&
        id == other.id &&
        kind == other.kind &&
        accountId == other.accountId &&
        label == other.label &&
        state == other.state &&
        answerReady == other.answerReady &&
        createdAt == other.createdAt &&
        expiresAt == other.expiresAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, kind.hashCode);
    _$hash = $jc(_$hash, accountId.hashCode);
    _$hash = $jc(_$hash, label.hashCode);
    _$hash = $jc(_$hash, state.hashCode);
    _$hash = $jc(_$hash, answerReady.hashCode);
    _$hash = $jc(_$hash, createdAt.hashCode);
    _$hash = $jc(_$hash, expiresAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudOpenAccountTask')
          ..add('id', id)
          ..add('kind', kind)
          ..add('accountId', accountId)
          ..add('label', label)
          ..add('state', state)
          ..add('answerReady', answerReady)
          ..add('createdAt', createdAt)
          ..add('expiresAt', expiresAt))
        .toString();
  }
}

class CloudOpenAccountTaskBuilder
    implements Builder<CloudOpenAccountTask, CloudOpenAccountTaskBuilder> {
  _$CloudOpenAccountTask? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  CloudAccountTaskKind? _kind;
  CloudAccountTaskKind? get kind => _$this._kind;
  set kind(CloudAccountTaskKind? kind) => _$this._kind = kind;

  String? _accountId;
  String? get accountId => _$this._accountId;
  set accountId(String? accountId) => _$this._accountId = accountId;

  String? _label;
  String? get label => _$this._label;
  set label(String? label) => _$this._label = label;

  CloudAccountTaskState? _state;
  CloudAccountTaskState? get state => _$this._state;
  set state(CloudAccountTaskState? state) => _$this._state = state;

  bool? _answerReady;
  bool? get answerReady => _$this._answerReady;
  set answerReady(bool? answerReady) => _$this._answerReady = answerReady;

  DateTime? _createdAt;
  DateTime? get createdAt => _$this._createdAt;
  set createdAt(DateTime? createdAt) => _$this._createdAt = createdAt;

  DateTime? _expiresAt;
  DateTime? get expiresAt => _$this._expiresAt;
  set expiresAt(DateTime? expiresAt) => _$this._expiresAt = expiresAt;

  CloudOpenAccountTaskBuilder() {
    CloudOpenAccountTask._defaults(this);
  }

  CloudOpenAccountTaskBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _kind = $v.kind;
      _accountId = $v.accountId;
      _label = $v.label;
      _state = $v.state;
      _answerReady = $v.answerReady;
      _createdAt = $v.createdAt;
      _expiresAt = $v.expiresAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudOpenAccountTask other) {
    _$v = other as _$CloudOpenAccountTask;
  }

  @override
  void update(void Function(CloudOpenAccountTaskBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudOpenAccountTask build() => _build();

  _$CloudOpenAccountTask _build() {
    final _$result =
        _$v ??
        _$CloudOpenAccountTask._(
          id: BuiltValueNullFieldError.checkNotNull(
            id,
            r'CloudOpenAccountTask',
            'id',
          ),
          kind: BuiltValueNullFieldError.checkNotNull(
            kind,
            r'CloudOpenAccountTask',
            'kind',
          ),
          accountId: accountId,
          label: label,
          state: BuiltValueNullFieldError.checkNotNull(
            state,
            r'CloudOpenAccountTask',
            'state',
          ),
          answerReady: BuiltValueNullFieldError.checkNotNull(
            answerReady,
            r'CloudOpenAccountTask',
            'answerReady',
          ),
          createdAt: BuiltValueNullFieldError.checkNotNull(
            createdAt,
            r'CloudOpenAccountTask',
            'createdAt',
          ),
          expiresAt: BuiltValueNullFieldError.checkNotNull(
            expiresAt,
            r'CloudOpenAccountTask',
            'expiresAt',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
