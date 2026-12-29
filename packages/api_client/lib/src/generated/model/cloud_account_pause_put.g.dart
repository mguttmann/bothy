// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_pause_put.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountPausePut extends CloudAccountPausePut {
  @override
  final bool paused;

  factory _$CloudAccountPausePut([
    void Function(CloudAccountPausePutBuilder)? updates,
  ]) => (CloudAccountPausePutBuilder()..update(updates))._build();

  _$CloudAccountPausePut._({required this.paused}) : super._();
  @override
  CloudAccountPausePut rebuild(
    void Function(CloudAccountPausePutBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudAccountPausePutBuilder toBuilder() =>
      CloudAccountPausePutBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountPausePut && paused == other.paused;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, paused.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'CloudAccountPausePut',
    )..add('paused', paused)).toString();
  }
}

class CloudAccountPausePutBuilder
    implements Builder<CloudAccountPausePut, CloudAccountPausePutBuilder> {
  _$CloudAccountPausePut? _$v;

  bool? _paused;
  bool? get paused => _$this._paused;
  set paused(bool? paused) => _$this._paused = paused;

  CloudAccountPausePutBuilder() {
    CloudAccountPausePut._defaults(this);
  }

  CloudAccountPausePutBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _paused = $v.paused;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountPausePut other) {
    _$v = other as _$CloudAccountPausePut;
  }

  @override
  void update(void Function(CloudAccountPausePutBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountPausePut build() => _build();

  _$CloudAccountPausePut _build() {
    final _$result =
        _$v ??
        _$CloudAccountPausePut._(
          paused: BuiltValueNullFieldError.checkNotNull(
            paused,
            r'CloudAccountPausePut',
            'paused',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
