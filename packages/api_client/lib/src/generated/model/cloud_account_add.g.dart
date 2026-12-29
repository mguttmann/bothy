// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_add.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountAdd extends CloudAccountAdd {
  @override
  final String label;

  factory _$CloudAccountAdd([void Function(CloudAccountAddBuilder)? updates]) =>
      (CloudAccountAddBuilder()..update(updates))._build();

  _$CloudAccountAdd._({required this.label}) : super._();
  @override
  CloudAccountAdd rebuild(void Function(CloudAccountAddBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudAccountAddBuilder toBuilder() => CloudAccountAddBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountAdd && label == other.label;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, label.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'CloudAccountAdd',
    )..add('label', label)).toString();
  }
}

class CloudAccountAddBuilder
    implements Builder<CloudAccountAdd, CloudAccountAddBuilder> {
  _$CloudAccountAdd? _$v;

  String? _label;
  String? get label => _$this._label;
  set label(String? label) => _$this._label = label;

  CloudAccountAddBuilder() {
    CloudAccountAdd._defaults(this);
  }

  CloudAccountAddBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _label = $v.label;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountAdd other) {
    _$v = other as _$CloudAccountAdd;
  }

  @override
  void update(void Function(CloudAccountAddBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountAdd build() => _build();

  _$CloudAccountAdd _build() {
    final _$result =
        _$v ??
        _$CloudAccountAdd._(
          label: BuiltValueNullFieldError.checkNotNull(
            label,
            r'CloudAccountAdd',
            'label',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
