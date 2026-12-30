// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task_code.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountTaskCode extends CloudAccountTaskCode {
  @override
  final String answer;

  factory _$CloudAccountTaskCode([
    void Function(CloudAccountTaskCodeBuilder)? updates,
  ]) => (CloudAccountTaskCodeBuilder()..update(updates))._build();

  _$CloudAccountTaskCode._({required this.answer}) : super._();
  @override
  CloudAccountTaskCode rebuild(
    void Function(CloudAccountTaskCodeBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudAccountTaskCodeBuilder toBuilder() =>
      CloudAccountTaskCodeBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountTaskCode && answer == other.answer;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, answer.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'CloudAccountTaskCode',
    )..add('answer', answer)).toString();
  }
}

class CloudAccountTaskCodeBuilder
    implements Builder<CloudAccountTaskCode, CloudAccountTaskCodeBuilder> {
  _$CloudAccountTaskCode? _$v;

  String? _answer;
  String? get answer => _$this._answer;
  set answer(String? answer) => _$this._answer = answer;

  CloudAccountTaskCodeBuilder() {
    CloudAccountTaskCode._defaults(this);
  }

  CloudAccountTaskCodeBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _answer = $v.answer;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountTaskCode other) {
    _$v = other as _$CloudAccountTaskCode;
  }

  @override
  void update(void Function(CloudAccountTaskCodeBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountTaskCode build() => _build();

  _$CloudAccountTaskCode _build() {
    final _$result =
        _$v ??
        _$CloudAccountTaskCode._(
          answer: BuiltValueNullFieldError.checkNotNull(
            answer,
            r'CloudAccountTaskCode',
            'answer',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
