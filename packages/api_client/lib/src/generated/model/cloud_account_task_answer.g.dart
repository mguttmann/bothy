// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task_answer.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountTaskAnswer extends CloudAccountTaskAnswer {
  @override
  final String answer;

  factory _$CloudAccountTaskAnswer([
    void Function(CloudAccountTaskAnswerBuilder)? updates,
  ]) => (CloudAccountTaskAnswerBuilder()..update(updates))._build();

  _$CloudAccountTaskAnswer._({required this.answer}) : super._();
  @override
  CloudAccountTaskAnswer rebuild(
    void Function(CloudAccountTaskAnswerBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudAccountTaskAnswerBuilder toBuilder() =>
      CloudAccountTaskAnswerBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountTaskAnswer && answer == other.answer;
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
      r'CloudAccountTaskAnswer',
    )..add('answer', answer)).toString();
  }
}

class CloudAccountTaskAnswerBuilder
    implements Builder<CloudAccountTaskAnswer, CloudAccountTaskAnswerBuilder> {
  _$CloudAccountTaskAnswer? _$v;

  String? _answer;
  String? get answer => _$this._answer;
  set answer(String? answer) => _$this._answer = answer;

  CloudAccountTaskAnswerBuilder() {
    CloudAccountTaskAnswer._defaults(this);
  }

  CloudAccountTaskAnswerBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _answer = $v.answer;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountTaskAnswer other) {
    _$v = other as _$CloudAccountTaskAnswer;
  }

  @override
  void update(void Function(CloudAccountTaskAnswerBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountTaskAnswer build() => _build();

  _$CloudAccountTaskAnswer _build() {
    final _$result =
        _$v ??
        _$CloudAccountTaskAnswer._(
          answer: BuiltValueNullFieldError.checkNotNull(
            answer,
            r'CloudAccountTaskAnswer',
            'answer',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
