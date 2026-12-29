// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccount extends CloudAccount {
  @override
  final String id;
  @override
  final String label;
  @override
  final CloudAccountUse use;
  @override
  final bool activeLocal;
  @override
  final bool paused;
  @override
  final CloudUsage? usage;
  @override
  final DateTime? loginExpiresAt;
  @override
  final DateTime reportedAt;

  factory _$CloudAccount([void Function(CloudAccountBuilder)? updates]) =>
      (CloudAccountBuilder()..update(updates))._build();

  _$CloudAccount._({
    required this.id,
    required this.label,
    required this.use,
    required this.activeLocal,
    required this.paused,
    this.usage,
    this.loginExpiresAt,
    required this.reportedAt,
  }) : super._();
  @override
  CloudAccount rebuild(void Function(CloudAccountBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudAccountBuilder toBuilder() => CloudAccountBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccount &&
        id == other.id &&
        label == other.label &&
        use == other.use &&
        activeLocal == other.activeLocal &&
        paused == other.paused &&
        usage == other.usage &&
        loginExpiresAt == other.loginExpiresAt &&
        reportedAt == other.reportedAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, label.hashCode);
    _$hash = $jc(_$hash, use.hashCode);
    _$hash = $jc(_$hash, activeLocal.hashCode);
    _$hash = $jc(_$hash, paused.hashCode);
    _$hash = $jc(_$hash, usage.hashCode);
    _$hash = $jc(_$hash, loginExpiresAt.hashCode);
    _$hash = $jc(_$hash, reportedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudAccount')
          ..add('id', id)
          ..add('label', label)
          ..add('use', use)
          ..add('activeLocal', activeLocal)
          ..add('paused', paused)
          ..add('usage', usage)
          ..add('loginExpiresAt', loginExpiresAt)
          ..add('reportedAt', reportedAt))
        .toString();
  }
}

class CloudAccountBuilder
    implements Builder<CloudAccount, CloudAccountBuilder> {
  _$CloudAccount? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  String? _label;
  String? get label => _$this._label;
  set label(String? label) => _$this._label = label;

  CloudAccountUse? _use;
  CloudAccountUse? get use => _$this._use;
  set use(CloudAccountUse? use) => _$this._use = use;

  bool? _activeLocal;
  bool? get activeLocal => _$this._activeLocal;
  set activeLocal(bool? activeLocal) => _$this._activeLocal = activeLocal;

  bool? _paused;
  bool? get paused => _$this._paused;
  set paused(bool? paused) => _$this._paused = paused;

  CloudUsageBuilder? _usage;
  CloudUsageBuilder get usage => _$this._usage ??= CloudUsageBuilder();
  set usage(CloudUsageBuilder? usage) => _$this._usage = usage;

  DateTime? _loginExpiresAt;
  DateTime? get loginExpiresAt => _$this._loginExpiresAt;
  set loginExpiresAt(DateTime? loginExpiresAt) =>
      _$this._loginExpiresAt = loginExpiresAt;

  DateTime? _reportedAt;
  DateTime? get reportedAt => _$this._reportedAt;
  set reportedAt(DateTime? reportedAt) => _$this._reportedAt = reportedAt;

  CloudAccountBuilder() {
    CloudAccount._defaults(this);
  }

  CloudAccountBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _label = $v.label;
      _use = $v.use;
      _activeLocal = $v.activeLocal;
      _paused = $v.paused;
      _usage = $v.usage?.toBuilder();
      _loginExpiresAt = $v.loginExpiresAt;
      _reportedAt = $v.reportedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccount other) {
    _$v = other as _$CloudAccount;
  }

  @override
  void update(void Function(CloudAccountBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccount build() => _build();

  _$CloudAccount _build() {
    _$CloudAccount _$result;
    try {
      _$result =
          _$v ??
          _$CloudAccount._(
            id: BuiltValueNullFieldError.checkNotNull(
              id,
              r'CloudAccount',
              'id',
            ),
            label: BuiltValueNullFieldError.checkNotNull(
              label,
              r'CloudAccount',
              'label',
            ),
            use: BuiltValueNullFieldError.checkNotNull(
              use,
              r'CloudAccount',
              'use',
            ),
            activeLocal: BuiltValueNullFieldError.checkNotNull(
              activeLocal,
              r'CloudAccount',
              'activeLocal',
            ),
            paused: BuiltValueNullFieldError.checkNotNull(
              paused,
              r'CloudAccount',
              'paused',
            ),
            usage: _usage?.build(),
            loginExpiresAt: loginExpiresAt,
            reportedAt: BuiltValueNullFieldError.checkNotNull(
              reportedAt,
              r'CloudAccount',
              'reportedAt',
            ),
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'usage';
        _usage?.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudAccount',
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
