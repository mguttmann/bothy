// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_session_dismissal.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSessionDismissal extends CloudSessionDismissal {
  @override
  final DateTime stateSince;

  factory _$CloudSessionDismissal([
    void Function(CloudSessionDismissalBuilder)? updates,
  ]) => (CloudSessionDismissalBuilder()..update(updates))._build();

  _$CloudSessionDismissal._({required this.stateSince}) : super._();
  @override
  CloudSessionDismissal rebuild(
    void Function(CloudSessionDismissalBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudSessionDismissalBuilder toBuilder() =>
      CloudSessionDismissalBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSessionDismissal && stateSince == other.stateSince;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, stateSince.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'CloudSessionDismissal',
    )..add('stateSince', stateSince)).toString();
  }
}

class CloudSessionDismissalBuilder
    implements Builder<CloudSessionDismissal, CloudSessionDismissalBuilder> {
  _$CloudSessionDismissal? _$v;

  DateTime? _stateSince;
  DateTime? get stateSince => _$this._stateSince;
  set stateSince(DateTime? stateSince) => _$this._stateSince = stateSince;

  CloudSessionDismissalBuilder() {
    CloudSessionDismissal._defaults(this);
  }

  CloudSessionDismissalBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _stateSince = $v.stateSince;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSessionDismissal other) {
    _$v = other as _$CloudSessionDismissal;
  }

  @override
  void update(void Function(CloudSessionDismissalBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSessionDismissal build() => _build();

  _$CloudSessionDismissal _build() {
    final _$result =
        _$v ??
        _$CloudSessionDismissal._(
          stateSince: BuiltValueNullFieldError.checkNotNull(
            stateSince,
            r'CloudSessionDismissal',
            'stateSince',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
