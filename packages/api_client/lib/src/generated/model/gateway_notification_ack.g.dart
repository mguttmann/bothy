// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'gateway_notification_ack.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$GatewayNotificationAck extends GatewayNotificationAck {
  @override
  final String nid;

  factory _$GatewayNotificationAck([
    void Function(GatewayNotificationAckBuilder)? updates,
  ]) => (GatewayNotificationAckBuilder()..update(updates))._build();

  _$GatewayNotificationAck._({required this.nid}) : super._();
  @override
  GatewayNotificationAck rebuild(
    void Function(GatewayNotificationAckBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  GatewayNotificationAckBuilder toBuilder() =>
      GatewayNotificationAckBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is GatewayNotificationAck && nid == other.nid;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, nid.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'GatewayNotificationAck',
    )..add('nid', nid)).toString();
  }
}

class GatewayNotificationAckBuilder
    implements Builder<GatewayNotificationAck, GatewayNotificationAckBuilder> {
  _$GatewayNotificationAck? _$v;

  String? _nid;
  String? get nid => _$this._nid;
  set nid(String? nid) => _$this._nid = nid;

  GatewayNotificationAckBuilder() {
    GatewayNotificationAck._defaults(this);
  }

  GatewayNotificationAckBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _nid = $v.nid;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(GatewayNotificationAck other) {
    _$v = other as _$GatewayNotificationAck;
  }

  @override
  void update(void Function(GatewayNotificationAckBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  GatewayNotificationAck build() => _build();

  _$GatewayNotificationAck _build() {
    final _$result =
        _$v ??
        _$GatewayNotificationAck._(
          nid: BuiltValueNullFieldError.checkNotNull(
            nid,
            r'GatewayNotificationAck',
            'nid',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
