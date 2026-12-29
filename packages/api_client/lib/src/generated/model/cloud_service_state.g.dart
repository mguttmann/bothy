// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_service_state.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudServiceState extends CloudServiceState {
  @override
  final String id;
  @override
  final String? version;
  @override
  final int? reportIntervalSeconds;
  @override
  final DateTime reportedAt;
  @override
  final BuiltList<CloudAlert> alerts;

  factory _$CloudServiceState([
    void Function(CloudServiceStateBuilder)? updates,
  ]) => (CloudServiceStateBuilder()..update(updates))._build();

  _$CloudServiceState._({
    required this.id,
    this.version,
    this.reportIntervalSeconds,
    required this.reportedAt,
    required this.alerts,
  }) : super._();
  @override
  CloudServiceState rebuild(void Function(CloudServiceStateBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudServiceStateBuilder toBuilder() =>
      CloudServiceStateBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudServiceState &&
        id == other.id &&
        version == other.version &&
        reportIntervalSeconds == other.reportIntervalSeconds &&
        reportedAt == other.reportedAt &&
        alerts == other.alerts;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, version.hashCode);
    _$hash = $jc(_$hash, reportIntervalSeconds.hashCode);
    _$hash = $jc(_$hash, reportedAt.hashCode);
    _$hash = $jc(_$hash, alerts.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudServiceState')
          ..add('id', id)
          ..add('version', version)
          ..add('reportIntervalSeconds', reportIntervalSeconds)
          ..add('reportedAt', reportedAt)
          ..add('alerts', alerts))
        .toString();
  }
}

class CloudServiceStateBuilder
    implements Builder<CloudServiceState, CloudServiceStateBuilder> {
  _$CloudServiceState? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  String? _version;
  String? get version => _$this._version;
  set version(String? version) => _$this._version = version;

  int? _reportIntervalSeconds;
  int? get reportIntervalSeconds => _$this._reportIntervalSeconds;
  set reportIntervalSeconds(int? reportIntervalSeconds) =>
      _$this._reportIntervalSeconds = reportIntervalSeconds;

  DateTime? _reportedAt;
  DateTime? get reportedAt => _$this._reportedAt;
  set reportedAt(DateTime? reportedAt) => _$this._reportedAt = reportedAt;

  ListBuilder<CloudAlert>? _alerts;
  ListBuilder<CloudAlert> get alerts =>
      _$this._alerts ??= ListBuilder<CloudAlert>();
  set alerts(ListBuilder<CloudAlert>? alerts) => _$this._alerts = alerts;

  CloudServiceStateBuilder() {
    CloudServiceState._defaults(this);
  }

  CloudServiceStateBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _version = $v.version;
      _reportIntervalSeconds = $v.reportIntervalSeconds;
      _reportedAt = $v.reportedAt;
      _alerts = $v.alerts.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudServiceState other) {
    _$v = other as _$CloudServiceState;
  }

  @override
  void update(void Function(CloudServiceStateBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudServiceState build() => _build();

  _$CloudServiceState _build() {
    _$CloudServiceState _$result;
    try {
      _$result =
          _$v ??
          _$CloudServiceState._(
            id: BuiltValueNullFieldError.checkNotNull(
              id,
              r'CloudServiceState',
              'id',
            ),
            version: version,
            reportIntervalSeconds: reportIntervalSeconds,
            reportedAt: BuiltValueNullFieldError.checkNotNull(
              reportedAt,
              r'CloudServiceState',
              'reportedAt',
            ),
            alerts: alerts.build(),
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'alerts';
        alerts.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudServiceState',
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
