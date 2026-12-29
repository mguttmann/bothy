// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_sessions_dismissal.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSessionsDismissal extends CloudSessionsDismissal {
  @override
  final BuiltList<CloudSeenSession> sessions;

  factory _$CloudSessionsDismissal([
    void Function(CloudSessionsDismissalBuilder)? updates,
  ]) => (CloudSessionsDismissalBuilder()..update(updates))._build();

  _$CloudSessionsDismissal._({required this.sessions}) : super._();
  @override
  CloudSessionsDismissal rebuild(
    void Function(CloudSessionsDismissalBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudSessionsDismissalBuilder toBuilder() =>
      CloudSessionsDismissalBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSessionsDismissal && sessions == other.sessions;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, sessions.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'CloudSessionsDismissal',
    )..add('sessions', sessions)).toString();
  }
}

class CloudSessionsDismissalBuilder
    implements Builder<CloudSessionsDismissal, CloudSessionsDismissalBuilder> {
  _$CloudSessionsDismissal? _$v;

  ListBuilder<CloudSeenSession>? _sessions;
  ListBuilder<CloudSeenSession> get sessions =>
      _$this._sessions ??= ListBuilder<CloudSeenSession>();
  set sessions(ListBuilder<CloudSeenSession>? sessions) =>
      _$this._sessions = sessions;

  CloudSessionsDismissalBuilder() {
    CloudSessionsDismissal._defaults(this);
  }

  CloudSessionsDismissalBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _sessions = $v.sessions.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSessionsDismissal other) {
    _$v = other as _$CloudSessionsDismissal;
  }

  @override
  void update(void Function(CloudSessionsDismissalBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSessionsDismissal build() => _build();

  _$CloudSessionsDismissal _build() {
    _$CloudSessionsDismissal _$result;
    try {
      _$result = _$v ?? _$CloudSessionsDismissal._(sessions: sessions.build());
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'sessions';
        sessions.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudSessionsDismissal',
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
