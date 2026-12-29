// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_run_check.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudRunCheck extends CloudRunCheck {
  @override
  final String runId;
  @override
  final bool active;
  @override
  final String threadId;
  @override
  final String channelId;

  factory _$CloudRunCheck([void Function(CloudRunCheckBuilder)? updates]) =>
      (CloudRunCheckBuilder()..update(updates))._build();

  _$CloudRunCheck._({
    required this.runId,
    required this.active,
    required this.threadId,
    required this.channelId,
  }) : super._();
  @override
  CloudRunCheck rebuild(void Function(CloudRunCheckBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudRunCheckBuilder toBuilder() => CloudRunCheckBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudRunCheck &&
        runId == other.runId &&
        active == other.active &&
        threadId == other.threadId &&
        channelId == other.channelId;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, runId.hashCode);
    _$hash = $jc(_$hash, active.hashCode);
    _$hash = $jc(_$hash, threadId.hashCode);
    _$hash = $jc(_$hash, channelId.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudRunCheck')
          ..add('runId', runId)
          ..add('active', active)
          ..add('threadId', threadId)
          ..add('channelId', channelId))
        .toString();
  }
}

class CloudRunCheckBuilder
    implements Builder<CloudRunCheck, CloudRunCheckBuilder> {
  _$CloudRunCheck? _$v;

  String? _runId;
  String? get runId => _$this._runId;
  set runId(String? runId) => _$this._runId = runId;

  bool? _active;
  bool? get active => _$this._active;
  set active(bool? active) => _$this._active = active;

  String? _threadId;
  String? get threadId => _$this._threadId;
  set threadId(String? threadId) => _$this._threadId = threadId;

  String? _channelId;
  String? get channelId => _$this._channelId;
  set channelId(String? channelId) => _$this._channelId = channelId;

  CloudRunCheckBuilder() {
    CloudRunCheck._defaults(this);
  }

  CloudRunCheckBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _runId = $v.runId;
      _active = $v.active;
      _threadId = $v.threadId;
      _channelId = $v.channelId;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudRunCheck other) {
    _$v = other as _$CloudRunCheck;
  }

  @override
  void update(void Function(CloudRunCheckBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudRunCheck build() => _build();

  _$CloudRunCheck _build() {
    final _$result =
        _$v ??
        _$CloudRunCheck._(
          runId: BuiltValueNullFieldError.checkNotNull(
            runId,
            r'CloudRunCheck',
            'runId',
          ),
          active: BuiltValueNullFieldError.checkNotNull(
            active,
            r'CloudRunCheck',
            'active',
          ),
          threadId: BuiltValueNullFieldError.checkNotNull(
            threadId,
            r'CloudRunCheck',
            'threadId',
          ),
          channelId: BuiltValueNullFieldError.checkNotNull(
            channelId,
            r'CloudRunCheck',
            'channelId',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
