// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_message_answer.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudMessageAnswer extends CloudMessageAnswer {
  @override
  final String sessionId;
  @override
  final String messageId;
  @override
  final bool sendAgain;

  factory _$CloudMessageAnswer([
    void Function(CloudMessageAnswerBuilder)? updates,
  ]) => (CloudMessageAnswerBuilder()..update(updates))._build();

  _$CloudMessageAnswer._({
    required this.sessionId,
    required this.messageId,
    required this.sendAgain,
  }) : super._();
  @override
  CloudMessageAnswer rebuild(
    void Function(CloudMessageAnswerBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudMessageAnswerBuilder toBuilder() =>
      CloudMessageAnswerBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudMessageAnswer &&
        sessionId == other.sessionId &&
        messageId == other.messageId &&
        sendAgain == other.sendAgain;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, sessionId.hashCode);
    _$hash = $jc(_$hash, messageId.hashCode);
    _$hash = $jc(_$hash, sendAgain.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudMessageAnswer')
          ..add('sessionId', sessionId)
          ..add('messageId', messageId)
          ..add('sendAgain', sendAgain))
        .toString();
  }
}

class CloudMessageAnswerBuilder
    implements Builder<CloudMessageAnswer, CloudMessageAnswerBuilder> {
  _$CloudMessageAnswer? _$v;

  String? _sessionId;
  String? get sessionId => _$this._sessionId;
  set sessionId(String? sessionId) => _$this._sessionId = sessionId;

  String? _messageId;
  String? get messageId => _$this._messageId;
  set messageId(String? messageId) => _$this._messageId = messageId;

  bool? _sendAgain;
  bool? get sendAgain => _$this._sendAgain;
  set sendAgain(bool? sendAgain) => _$this._sendAgain = sendAgain;

  CloudMessageAnswerBuilder() {
    CloudMessageAnswer._defaults(this);
  }

  CloudMessageAnswerBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _sessionId = $v.sessionId;
      _messageId = $v.messageId;
      _sendAgain = $v.sendAgain;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudMessageAnswer other) {
    _$v = other as _$CloudMessageAnswer;
  }

  @override
  void update(void Function(CloudMessageAnswerBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudMessageAnswer build() => _build();

  _$CloudMessageAnswer _build() {
    final _$result =
        _$v ??
        _$CloudMessageAnswer._(
          sessionId: BuiltValueNullFieldError.checkNotNull(
            sessionId,
            r'CloudMessageAnswer',
            'sessionId',
          ),
          messageId: BuiltValueNullFieldError.checkNotNull(
            messageId,
            r'CloudMessageAnswer',
            'messageId',
          ),
          sendAgain: BuiltValueNullFieldError.checkNotNull(
            sendAgain,
            r'CloudMessageAnswer',
            'sendAgain',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
