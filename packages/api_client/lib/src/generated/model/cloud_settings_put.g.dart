// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_settings_put.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSettingsPut extends CloudSettingsPut {
  @override
  final bool startsPaused;
  @override
  final CloudPlaceValue defaultPlace;
  @override
  final int? maxSessions;
  @override
  final int? maxSessionsPerAccount;
  @override
  final int? maxOrdersPerRun;
  @override
  final int? maxOrdersPerDay;

  factory _$CloudSettingsPut([
    void Function(CloudSettingsPutBuilder)? updates,
  ]) => (CloudSettingsPutBuilder()..update(updates))._build();

  _$CloudSettingsPut._({
    required this.startsPaused,
    required this.defaultPlace,
    this.maxSessions,
    this.maxSessionsPerAccount,
    this.maxOrdersPerRun,
    this.maxOrdersPerDay,
  }) : super._();
  @override
  CloudSettingsPut rebuild(void Function(CloudSettingsPutBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudSettingsPutBuilder toBuilder() =>
      CloudSettingsPutBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSettingsPut &&
        startsPaused == other.startsPaused &&
        defaultPlace == other.defaultPlace &&
        maxSessions == other.maxSessions &&
        maxSessionsPerAccount == other.maxSessionsPerAccount &&
        maxOrdersPerRun == other.maxOrdersPerRun &&
        maxOrdersPerDay == other.maxOrdersPerDay;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, startsPaused.hashCode);
    _$hash = $jc(_$hash, defaultPlace.hashCode);
    _$hash = $jc(_$hash, maxSessions.hashCode);
    _$hash = $jc(_$hash, maxSessionsPerAccount.hashCode);
    _$hash = $jc(_$hash, maxOrdersPerRun.hashCode);
    _$hash = $jc(_$hash, maxOrdersPerDay.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudSettingsPut')
          ..add('startsPaused', startsPaused)
          ..add('defaultPlace', defaultPlace)
          ..add('maxSessions', maxSessions)
          ..add('maxSessionsPerAccount', maxSessionsPerAccount)
          ..add('maxOrdersPerRun', maxOrdersPerRun)
          ..add('maxOrdersPerDay', maxOrdersPerDay))
        .toString();
  }
}

class CloudSettingsPutBuilder
    implements Builder<CloudSettingsPut, CloudSettingsPutBuilder> {
  _$CloudSettingsPut? _$v;

  bool? _startsPaused;
  bool? get startsPaused => _$this._startsPaused;
  set startsPaused(bool? startsPaused) => _$this._startsPaused = startsPaused;

  CloudPlaceValue? _defaultPlace;
  CloudPlaceValue? get defaultPlace => _$this._defaultPlace;
  set defaultPlace(CloudPlaceValue? defaultPlace) =>
      _$this._defaultPlace = defaultPlace;

  int? _maxSessions;
  int? get maxSessions => _$this._maxSessions;
  set maxSessions(int? maxSessions) => _$this._maxSessions = maxSessions;

  int? _maxSessionsPerAccount;
  int? get maxSessionsPerAccount => _$this._maxSessionsPerAccount;
  set maxSessionsPerAccount(int? maxSessionsPerAccount) =>
      _$this._maxSessionsPerAccount = maxSessionsPerAccount;

  int? _maxOrdersPerRun;
  int? get maxOrdersPerRun => _$this._maxOrdersPerRun;
  set maxOrdersPerRun(int? maxOrdersPerRun) =>
      _$this._maxOrdersPerRun = maxOrdersPerRun;

  int? _maxOrdersPerDay;
  int? get maxOrdersPerDay => _$this._maxOrdersPerDay;
  set maxOrdersPerDay(int? maxOrdersPerDay) =>
      _$this._maxOrdersPerDay = maxOrdersPerDay;

  CloudSettingsPutBuilder() {
    CloudSettingsPut._defaults(this);
  }

  CloudSettingsPutBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _startsPaused = $v.startsPaused;
      _defaultPlace = $v.defaultPlace;
      _maxSessions = $v.maxSessions;
      _maxSessionsPerAccount = $v.maxSessionsPerAccount;
      _maxOrdersPerRun = $v.maxOrdersPerRun;
      _maxOrdersPerDay = $v.maxOrdersPerDay;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSettingsPut other) {
    _$v = other as _$CloudSettingsPut;
  }

  @override
  void update(void Function(CloudSettingsPutBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSettingsPut build() => _build();

  _$CloudSettingsPut _build() {
    final _$result =
        _$v ??
        _$CloudSettingsPut._(
          startsPaused: BuiltValueNullFieldError.checkNotNull(
            startsPaused,
            r'CloudSettingsPut',
            'startsPaused',
          ),
          defaultPlace: BuiltValueNullFieldError.checkNotNull(
            defaultPlace,
            r'CloudSettingsPut',
            'defaultPlace',
          ),
          maxSessions: maxSessions,
          maxSessionsPerAccount: maxSessionsPerAccount,
          maxOrdersPerRun: maxOrdersPerRun,
          maxOrdersPerDay: maxOrdersPerDay,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
