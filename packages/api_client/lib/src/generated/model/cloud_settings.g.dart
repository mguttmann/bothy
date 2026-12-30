// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_settings.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudSettings extends CloudSettings {
  @override
  final bool startsPaused;
  @override
  final CloudPlaceValue defaultPlace;
  @override
  final int? maxSessions;
  @override
  final int maxSessionsPerAccount;
  @override
  final int? maxOrdersPerRun;
  @override
  final int? maxOrdersPerDay;
  @override
  final int version;
  @override
  final DateTime updatedAt;

  factory _$CloudSettings([void Function(CloudSettingsBuilder)? updates]) =>
      (CloudSettingsBuilder()..update(updates))._build();

  _$CloudSettings._({
    required this.startsPaused,
    required this.defaultPlace,
    this.maxSessions,
    required this.maxSessionsPerAccount,
    this.maxOrdersPerRun,
    this.maxOrdersPerDay,
    required this.version,
    required this.updatedAt,
  }) : super._();
  @override
  CloudSettings rebuild(void Function(CloudSettingsBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudSettingsBuilder toBuilder() => CloudSettingsBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudSettings &&
        startsPaused == other.startsPaused &&
        defaultPlace == other.defaultPlace &&
        maxSessions == other.maxSessions &&
        maxSessionsPerAccount == other.maxSessionsPerAccount &&
        maxOrdersPerRun == other.maxOrdersPerRun &&
        maxOrdersPerDay == other.maxOrdersPerDay &&
        version == other.version &&
        updatedAt == other.updatedAt;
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
    _$hash = $jc(_$hash, version.hashCode);
    _$hash = $jc(_$hash, updatedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudSettings')
          ..add('startsPaused', startsPaused)
          ..add('defaultPlace', defaultPlace)
          ..add('maxSessions', maxSessions)
          ..add('maxSessionsPerAccount', maxSessionsPerAccount)
          ..add('maxOrdersPerRun', maxOrdersPerRun)
          ..add('maxOrdersPerDay', maxOrdersPerDay)
          ..add('version', version)
          ..add('updatedAt', updatedAt))
        .toString();
  }
}

class CloudSettingsBuilder
    implements Builder<CloudSettings, CloudSettingsBuilder> {
  _$CloudSettings? _$v;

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

  int? _version;
  int? get version => _$this._version;
  set version(int? version) => _$this._version = version;

  DateTime? _updatedAt;
  DateTime? get updatedAt => _$this._updatedAt;
  set updatedAt(DateTime? updatedAt) => _$this._updatedAt = updatedAt;

  CloudSettingsBuilder() {
    CloudSettings._defaults(this);
  }

  CloudSettingsBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _startsPaused = $v.startsPaused;
      _defaultPlace = $v.defaultPlace;
      _maxSessions = $v.maxSessions;
      _maxSessionsPerAccount = $v.maxSessionsPerAccount;
      _maxOrdersPerRun = $v.maxOrdersPerRun;
      _maxOrdersPerDay = $v.maxOrdersPerDay;
      _version = $v.version;
      _updatedAt = $v.updatedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudSettings other) {
    _$v = other as _$CloudSettings;
  }

  @override
  void update(void Function(CloudSettingsBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudSettings build() => _build();

  _$CloudSettings _build() {
    final _$result =
        _$v ??
        _$CloudSettings._(
          startsPaused: BuiltValueNullFieldError.checkNotNull(
            startsPaused,
            r'CloudSettings',
            'startsPaused',
          ),
          defaultPlace: BuiltValueNullFieldError.checkNotNull(
            defaultPlace,
            r'CloudSettings',
            'defaultPlace',
          ),
          maxSessions: maxSessions,
          maxSessionsPerAccount: BuiltValueNullFieldError.checkNotNull(
            maxSessionsPerAccount,
            r'CloudSettings',
            'maxSessionsPerAccount',
          ),
          maxOrdersPerRun: maxOrdersPerRun,
          maxOrdersPerDay: maxOrdersPerDay,
          version: BuiltValueNullFieldError.checkNotNull(
            version,
            r'CloudSettings',
            'version',
          ),
          updatedAt: BuiltValueNullFieldError.checkNotNull(
            updatedAt,
            r'CloudSettings',
            'updatedAt',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
