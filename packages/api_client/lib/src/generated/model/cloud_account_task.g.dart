// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountTask extends CloudAccountTask {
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
  final String? serviceId;
  @override
  final String? code;
  @override
  final String? link;
  @override
  final DateTime? linkExpiresAt;
  @override
  final bool answerReady;
  @override
  final DateTime createdAt;
  @override
  final DateTime expiresAt;
  @override
  final DateTime updatedAt;

  factory _$CloudAccountTask([
    void Function(CloudAccountTaskBuilder)? updates,
  ]) => (CloudAccountTaskBuilder()..update(updates))._build();

  _$CloudAccountTask._({
    required this.id,
    required this.kind,
    this.accountId,
    this.label,
    required this.state,
    this.serviceId,
    this.code,
    this.link,
    this.linkExpiresAt,
    required this.answerReady,
    required this.createdAt,
    required this.expiresAt,
    required this.updatedAt,
  }) : super._();
  @override
  CloudAccountTask rebuild(void Function(CloudAccountTaskBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudAccountTaskBuilder toBuilder() =>
      CloudAccountTaskBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountTask &&
        id == other.id &&
        kind == other.kind &&
        accountId == other.accountId &&
        label == other.label &&
        state == other.state &&
        serviceId == other.serviceId &&
        code == other.code &&
        link == other.link &&
        linkExpiresAt == other.linkExpiresAt &&
        answerReady == other.answerReady &&
        createdAt == other.createdAt &&
        expiresAt == other.expiresAt &&
        updatedAt == other.updatedAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, kind.hashCode);
    _$hash = $jc(_$hash, accountId.hashCode);
    _$hash = $jc(_$hash, label.hashCode);
    _$hash = $jc(_$hash, state.hashCode);
    _$hash = $jc(_$hash, serviceId.hashCode);
    _$hash = $jc(_$hash, code.hashCode);
    _$hash = $jc(_$hash, link.hashCode);
    _$hash = $jc(_$hash, linkExpiresAt.hashCode);
    _$hash = $jc(_$hash, answerReady.hashCode);
    _$hash = $jc(_$hash, createdAt.hashCode);
    _$hash = $jc(_$hash, expiresAt.hashCode);
    _$hash = $jc(_$hash, updatedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudAccountTask')
          ..add('id', id)
          ..add('kind', kind)
          ..add('accountId', accountId)
          ..add('label', label)
          ..add('state', state)
          ..add('serviceId', serviceId)
          ..add('code', code)
          ..add('link', link)
          ..add('linkExpiresAt', linkExpiresAt)
          ..add('answerReady', answerReady)
          ..add('createdAt', createdAt)
          ..add('expiresAt', expiresAt)
          ..add('updatedAt', updatedAt))
        .toString();
  }
}

class CloudAccountTaskBuilder
    implements Builder<CloudAccountTask, CloudAccountTaskBuilder> {
  _$CloudAccountTask? _$v;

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

  String? _serviceId;
  String? get serviceId => _$this._serviceId;
  set serviceId(String? serviceId) => _$this._serviceId = serviceId;

  String? _code;
  String? get code => _$this._code;
  set code(String? code) => _$this._code = code;

  String? _link;
  String? get link => _$this._link;
  set link(String? link) => _$this._link = link;

  DateTime? _linkExpiresAt;
  DateTime? get linkExpiresAt => _$this._linkExpiresAt;
  set linkExpiresAt(DateTime? linkExpiresAt) =>
      _$this._linkExpiresAt = linkExpiresAt;

  bool? _answerReady;
  bool? get answerReady => _$this._answerReady;
  set answerReady(bool? answerReady) => _$this._answerReady = answerReady;

  DateTime? _createdAt;
  DateTime? get createdAt => _$this._createdAt;
  set createdAt(DateTime? createdAt) => _$this._createdAt = createdAt;

  DateTime? _expiresAt;
  DateTime? get expiresAt => _$this._expiresAt;
  set expiresAt(DateTime? expiresAt) => _$this._expiresAt = expiresAt;

  DateTime? _updatedAt;
  DateTime? get updatedAt => _$this._updatedAt;
  set updatedAt(DateTime? updatedAt) => _$this._updatedAt = updatedAt;

  CloudAccountTaskBuilder() {
    CloudAccountTask._defaults(this);
  }

  CloudAccountTaskBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _kind = $v.kind;
      _accountId = $v.accountId;
      _label = $v.label;
      _state = $v.state;
      _serviceId = $v.serviceId;
      _code = $v.code;
      _link = $v.link;
      _linkExpiresAt = $v.linkExpiresAt;
      _answerReady = $v.answerReady;
      _createdAt = $v.createdAt;
      _expiresAt = $v.expiresAt;
      _updatedAt = $v.updatedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountTask other) {
    _$v = other as _$CloudAccountTask;
  }

  @override
  void update(void Function(CloudAccountTaskBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountTask build() => _build();

  _$CloudAccountTask _build() {
    final _$result =
        _$v ??
        _$CloudAccountTask._(
          id: BuiltValueNullFieldError.checkNotNull(
            id,
            r'CloudAccountTask',
            'id',
          ),
          kind: BuiltValueNullFieldError.checkNotNull(
            kind,
            r'CloudAccountTask',
            'kind',
          ),
          accountId: accountId,
          label: label,
          state: BuiltValueNullFieldError.checkNotNull(
            state,
            r'CloudAccountTask',
            'state',
          ),
          serviceId: serviceId,
          code: code,
          link: link,
          linkExpiresAt: linkExpiresAt,
          answerReady: BuiltValueNullFieldError.checkNotNull(
            answerReady,
            r'CloudAccountTask',
            'answerReady',
          ),
          createdAt: BuiltValueNullFieldError.checkNotNull(
            createdAt,
            r'CloudAccountTask',
            'createdAt',
          ),
          expiresAt: BuiltValueNullFieldError.checkNotNull(
            expiresAt,
            r'CloudAccountTask',
            'expiresAt',
          ),
          updatedAt: BuiltValueNullFieldError.checkNotNull(
            updatedAt,
            r'CloudAccountTask',
            'updatedAt',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
