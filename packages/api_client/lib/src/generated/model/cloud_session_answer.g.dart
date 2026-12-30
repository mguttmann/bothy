// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_session_answer.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSessionAnswer extends CloudSessionAnswer {
  @override
  final String messageId;
  @override
  final bool sendAgain;

  factory _$CloudSessionAnswer([
    void Function(CloudSessionAnswerBuilder)? updates,
  ]) => (CloudSessionAnswerBuilder()..update(updates))._build();

  _$CloudSessionAnswer._({required this.messageId, required this.sendAgain})
    : super._();
  @override
  CloudSessionAnswer rebuild(
    void Function(CloudSessionAnswerBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudSessionAnswerBuilder toBuilder() =>
      CloudSessionAnswerBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSessionAnswer &&
        messageId == other.messageId &&
        sendAgain == other.sendAgain;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, messageId.hashCode);
    _$hash = $jc(_$hash, sendAgain.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudSessionAnswer')
          ..add('messageId', messageId)
          ..add('sendAgain', sendAgain))
        .toString();
  }
}

class CloudSessionAnswerBuilder
    implements Builder<CloudSessionAnswer, CloudSessionAnswerBuilder> {
  _$CloudSessionAnswer? _$v;

  String? _messageId;
  String? get messageId => _$this._messageId;
  set messageId(String? messageId) => _$this._messageId = messageId;

  bool? _sendAgain;
  bool? get sendAgain => _$this._sendAgain;
  set sendAgain(bool? sendAgain) => _$this._sendAgain = sendAgain;

  CloudSessionAnswerBuilder() {
    CloudSessionAnswer._defaults(this);
  }

  CloudSessionAnswerBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _messageId = $v.messageId;
      _sendAgain = $v.sendAgain;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSessionAnswer other) {
    _$v = other as _$CloudSessionAnswer;
  }

  @override
  void update(void Function(CloudSessionAnswerBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSessionAnswer build() => _build();

  _$CloudSessionAnswer _build() {
    final _$result =
        _$v ??
        _$CloudSessionAnswer._(
          messageId: BuiltValueNullFieldError.checkNotNull(
            messageId,
            r'CloudSessionAnswer',
            'messageId',
          ),
          sendAgain: BuiltValueNullFieldError.checkNotNull(
            sendAgain,
            r'CloudSessionAnswer',
            'sendAgain',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
