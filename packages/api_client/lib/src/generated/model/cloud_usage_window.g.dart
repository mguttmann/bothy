// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_usage_window.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudUsageWindow extends CloudUsageWindow {
  @override
  final int usedPercent;
  @override
  final DateTime? resetsAt;

  factory _$CloudUsageWindow([
    void Function(CloudUsageWindowBuilder)? updates,
  ]) => (CloudUsageWindowBuilder()..update(updates))._build();

  _$CloudUsageWindow._({required this.usedPercent, this.resetsAt}) : super._();
  @override
  CloudUsageWindow rebuild(void Function(CloudUsageWindowBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudUsageWindowBuilder toBuilder() =>
      CloudUsageWindowBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudUsageWindow &&
        usedPercent == other.usedPercent &&
        resetsAt == other.resetsAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, usedPercent.hashCode);
    _$hash = $jc(_$hash, resetsAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudUsageWindow')
          ..add('usedPercent', usedPercent)
          ..add('resetsAt', resetsAt))
        .toString();
  }
}

class CloudUsageWindowBuilder
    implements Builder<CloudUsageWindow, CloudUsageWindowBuilder> {
  _$CloudUsageWindow? _$v;

  int? _usedPercent;
  int? get usedPercent => _$this._usedPercent;
  set usedPercent(int? usedPercent) => _$this._usedPercent = usedPercent;

  DateTime? _resetsAt;
  DateTime? get resetsAt => _$this._resetsAt;
  set resetsAt(DateTime? resetsAt) => _$this._resetsAt = resetsAt;

  CloudUsageWindowBuilder() {
    CloudUsageWindow._defaults(this);
  }

  CloudUsageWindowBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _usedPercent = $v.usedPercent;
      _resetsAt = $v.resetsAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudUsageWindow other) {
    _$v = other as _$CloudUsageWindow;
  }

  @override
  void update(void Function(CloudUsageWindowBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudUsageWindow build() => _build();

  _$CloudUsageWindow _build() {
    final _$result =
        _$v ??
        _$CloudUsageWindow._(
          usedPercent: BuiltValueNullFieldError.checkNotNull(
            usedPercent,
            r'CloudUsageWindow',
            'usedPercent',
          ),
          resetsAt: resetsAt,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
