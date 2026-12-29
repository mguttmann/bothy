// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_seen_session.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSeenSession extends CloudSeenSession {
  @override
  final String id;
  @override
  final DateTime stateSince;

  factory _$CloudSeenSession([
    void Function(CloudSeenSessionBuilder)? updates,
  ]) => (CloudSeenSessionBuilder()..update(updates))._build();

  _$CloudSeenSession._({required this.id, required this.stateSince})
    : super._();
  @override
  CloudSeenSession rebuild(void Function(CloudSeenSessionBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudSeenSessionBuilder toBuilder() =>
      CloudSeenSessionBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSeenSession &&
        id == other.id &&
        stateSince == other.stateSince;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, stateSince.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudSeenSession')
          ..add('id', id)
          ..add('stateSince', stateSince))
        .toString();
  }
}

class CloudSeenSessionBuilder
    implements Builder<CloudSeenSession, CloudSeenSessionBuilder> {
  _$CloudSeenSession? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  DateTime? _stateSince;
  DateTime? get stateSince => _$this._stateSince;
  set stateSince(DateTime? stateSince) => _$this._stateSince = stateSince;

  CloudSeenSessionBuilder() {
    CloudSeenSession._defaults(this);
  }

  CloudSeenSessionBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _stateSince = $v.stateSince;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSeenSession other) {
    _$v = other as _$CloudSeenSession;
  }

  @override
  void update(void Function(CloudSeenSessionBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSeenSession build() => _build();

  _$CloudSeenSession _build() {
    final _$result =
        _$v ??
        _$CloudSeenSession._(
          id: BuiltValueNullFieldError.checkNotNull(
            id,
            r'CloudSeenSession',
            'id',
          ),
          stateSince: BuiltValueNullFieldError.checkNotNull(
            stateSince,
            r'CloudSeenSession',
            'stateSince',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
