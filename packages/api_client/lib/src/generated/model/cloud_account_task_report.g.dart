// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_account_task_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudAccountTaskReport extends CloudAccountTaskReport {
  @override
  final String id;
  @override
  final String state;
  @override
  final String? code;
  @override
  final String? link;
  @override
  final DateTime? linkExpiresAt;
  @override
  final String? accountId;

  factory _$CloudAccountTaskReport([
    void Function(CloudAccountTaskReportBuilder)? updates,
  ]) => (CloudAccountTaskReportBuilder()..update(updates))._build();

  _$CloudAccountTaskReport._({
    required this.id,
    required this.state,
    this.code,
    this.link,
    this.linkExpiresAt,
    this.accountId,
  }) : super._();
  @override
  CloudAccountTaskReport rebuild(
    void Function(CloudAccountTaskReportBuilder) updates,
  ) => (toBuilder()..update(updates)).build();

  @override
  CloudAccountTaskReportBuilder toBuilder() =>
      CloudAccountTaskReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudAccountTaskReport &&
        id == other.id &&
        state == other.state &&
        code == other.code &&
        link == other.link &&
        linkExpiresAt == other.linkExpiresAt &&
        accountId == other.accountId;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, state.hashCode);
    _$hash = $jc(_$hash, code.hashCode);
    _$hash = $jc(_$hash, link.hashCode);
    _$hash = $jc(_$hash, linkExpiresAt.hashCode);
    _$hash = $jc(_$hash, accountId.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudAccountTaskReport')
          ..add('id', id)
          ..add('state', state)
          ..add('code', code)
          ..add('link', link)
          ..add('linkExpiresAt', linkExpiresAt)
          ..add('accountId', accountId))
        .toString();
  }
}

class CloudAccountTaskReportBuilder
    implements Builder<CloudAccountTaskReport, CloudAccountTaskReportBuilder> {
  _$CloudAccountTaskReport? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  String? _state;
  String? get state => _$this._state;
  set state(String? state) => _$this._state = state;

  String? _code;
  String? get code => _$this._code;
  set code(String? code) => _$this._code = code;

  String? _link;
  String? get link => _$this._link;
  set link(String? link) => _$this._link = link;

  DateTime? _linkExpiresAt;
  DateTime? get linkExpiresAt => _$this._linkExpiresAt;
  set linkExpiresAt(DateTime? linkExpiresAt) =>
      _$this._linkExpiresAt = linkExpiresAt;

  String? _accountId;
  String? get accountId => _$this._accountId;
  set accountId(String? accountId) => _$this._accountId = accountId;

  CloudAccountTaskReportBuilder() {
    CloudAccountTaskReport._defaults(this);
  }

  CloudAccountTaskReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _state = $v.state;
      _code = $v.code;
      _link = $v.link;
      _linkExpiresAt = $v.linkExpiresAt;
      _accountId = $v.accountId;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudAccountTaskReport other) {
    _$v = other as _$CloudAccountTaskReport;
  }

  @override
  void update(void Function(CloudAccountTaskReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudAccountTaskReport build() => _build();

  _$CloudAccountTaskReport _build() {
    final _$result =
        _$v ??
        _$CloudAccountTaskReport._(
          id: BuiltValueNullFieldError.checkNotNull(
            id,
            r'CloudAccountTaskReport',
            'id',
          ),
          state: BuiltValueNullFieldError.checkNotNull(
            state,
            r'CloudAccountTaskReport',
            'state',
          ),
          code: code,
          link: link,
          linkExpiresAt: linkExpiresAt,
          accountId: accountId,
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
