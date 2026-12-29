// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_alert.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAlert extends CloudAlert {
  @override
  final String code;
  @override
  final String? accountId;
  @override
  final DateTime since;

  factory _$CloudAlert([void Function(CloudAlertBuilder)? updates]) =>
      (CloudAlertBuilder()..update(updates))._build();

  _$CloudAlert._({required this.code, this.accountId, required this.since})
    : super._();
  @override
  CloudAlert rebuild(void Function(CloudAlertBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudAlertBuilder toBuilder() => CloudAlertBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAlert &&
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
    return (newBuiltValueToStringHelper(r'CloudAlert')
          ..add('code', code)
          ..add('accountId', accountId)
          ..add('since', since))
        .toString();
  }
}

class CloudAlertBuilder implements Builder<CloudAlert, CloudAlertBuilder> {
  _$CloudAlert? _$v;

  String? _code;
  String? get code => _$this._code;
  set code(String? code) => _$this._code = code;

  String? _accountId;
  String? get accountId => _$this._accountId;
  set accountId(String? accountId) => _$this._accountId = accountId;

  DateTime? _since;
  DateTime? get since => _$this._since;
  set since(DateTime? since) => _$this._since = since;

  CloudAlertBuilder() {
    CloudAlert._defaults(this);
  }

  CloudAlertBuilder get _$this {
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
  void replace(CloudAlert other) {
    _$v = other as _$CloudAlert;
  }

  @override
  void update(void Function(CloudAlertBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAlert build() => _build();

  _$CloudAlert _build() {
    final _$result =
        _$v ??
        _$CloudAlert._(
          code: BuiltValueNullFieldError.checkNotNull(
            code,
            r'CloudAlert',
            'code',
          ),
          accountId: accountId,
          since: BuiltValueNullFieldError.checkNotNull(
            since,
            r'CloudAlert',
            'since',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
