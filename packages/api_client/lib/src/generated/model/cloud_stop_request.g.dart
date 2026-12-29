// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_stop_request.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudStopRequest extends CloudStopRequest {
  @override
  final String sessionId;
  @override
  final DateTime requestedAt;

  factory _$CloudStopRequest([
    void Function(CloudStopRequestBuilder)? updates,
  ]) => (CloudStopRequestBuilder()..update(updates))._build();

  _$CloudStopRequest._({required this.sessionId, required this.requestedAt})
    : super._();
  @override
  CloudStopRequest rebuild(void Function(CloudStopRequestBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudStopRequestBuilder toBuilder() =>
      CloudStopRequestBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudStopRequest &&
        sessionId == other.sessionId &&
        requestedAt == other.requestedAt;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, sessionId.hashCode);
    _$hash = $jc(_$hash, requestedAt.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudStopRequest')
          ..add('sessionId', sessionId)
          ..add('requestedAt', requestedAt))
        .toString();
  }
}

class CloudStopRequestBuilder
    implements Builder<CloudStopRequest, CloudStopRequestBuilder> {
  _$CloudStopRequest? _$v;

  String? _sessionId;
  String? get sessionId => _$this._sessionId;
  set sessionId(String? sessionId) => _$this._sessionId = sessionId;

  DateTime? _requestedAt;
  DateTime? get requestedAt => _$this._requestedAt;
  set requestedAt(DateTime? requestedAt) => _$this._requestedAt = requestedAt;

  CloudStopRequestBuilder() {
    CloudStopRequest._defaults(this);
  }

  CloudStopRequestBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _sessionId = $v.sessionId;
      _requestedAt = $v.requestedAt;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudStopRequest other) {
    _$v = other as _$CloudStopRequest;
  }

  @override
  void update(void Function(CloudStopRequestBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudStopRequest build() => _build();

  _$CloudStopRequest _build() {
    final _$result =
        _$v ??
        _$CloudStopRequest._(
          sessionId: BuiltValueNullFieldError.checkNotNull(
            sessionId,
            r'CloudStopRequest',
            'sessionId',
          ),
          requestedAt: BuiltValueNullFieldError.checkNotNull(
            requestedAt,
            r'CloudStopRequest',
            'requestedAt',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
