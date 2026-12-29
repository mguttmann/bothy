// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_log_report.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudLogReport extends CloudLogReport {
  @override
  final String id;
  @override
  final DateTime occurredAt;
  @override
  final String action;
  @override
  final String subject;
  @override
  final String? subjectId;
  @override
  final String code;

  factory _$CloudLogReport([void Function(CloudLogReportBuilder)? updates]) =>
      (CloudLogReportBuilder()..update(updates))._build();

  _$CloudLogReport._({
    required this.id,
    required this.occurredAt,
    required this.action,
    required this.subject,
    this.subjectId,
    required this.code,
  }) : super._();
  @override
  CloudLogReport rebuild(void Function(CloudLogReportBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudLogReportBuilder toBuilder() => CloudLogReportBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudLogReport &&
        id == other.id &&
        occurredAt == other.occurredAt &&
        action == other.action &&
        subject == other.subject &&
        subjectId == other.subjectId &&
        code == other.code;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, id.hashCode);
    _$hash = $jc(_$hash, occurredAt.hashCode);
    _$hash = $jc(_$hash, action.hashCode);
    _$hash = $jc(_$hash, subject.hashCode);
    _$hash = $jc(_$hash, subjectId.hashCode);
    _$hash = $jc(_$hash, code.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudLogReport')
          ..add('id', id)
          ..add('occurredAt', occurredAt)
          ..add('action', action)
          ..add('subject', subject)
          ..add('subjectId', subjectId)
          ..add('code', code))
        .toString();
  }
}

class CloudLogReportBuilder
    implements Builder<CloudLogReport, CloudLogReportBuilder> {
  _$CloudLogReport? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  DateTime? _occurredAt;
  DateTime? get occurredAt => _$this._occurredAt;
  set occurredAt(DateTime? occurredAt) => _$this._occurredAt = occurredAt;

  String? _action;
  String? get action => _$this._action;
  set action(String? action) => _$this._action = action;

  String? _subject;
  String? get subject => _$this._subject;
  set subject(String? subject) => _$this._subject = subject;

  String? _subjectId;
  String? get subjectId => _$this._subjectId;
  set subjectId(String? subjectId) => _$this._subjectId = subjectId;

  String? _code;
  String? get code => _$this._code;
  set code(String? code) => _$this._code = code;

  CloudLogReportBuilder() {
    CloudLogReport._defaults(this);
  }

  CloudLogReportBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _id = $v.id;
      _occurredAt = $v.occurredAt;
      _action = $v.action;
      _subject = $v.subject;
      _subjectId = $v.subjectId;
      _code = $v.code;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudLogReport other) {
    _$v = other as _$CloudLogReport;
  }

  @override
  void update(void Function(CloudLogReportBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudLogReport build() => _build();

  _$CloudLogReport _build() {
    final _$result =
        _$v ??
        _$CloudLogReport._(
          id: BuiltValueNullFieldError.checkNotNull(
            id,
            r'CloudLogReport',
            'id',
          ),
          occurredAt: BuiltValueNullFieldError.checkNotNull(
            occurredAt,
            r'CloudLogReport',
            'occurredAt',
          ),
          action: BuiltValueNullFieldError.checkNotNull(
            action,
            r'CloudLogReport',
            'action',
          ),
          subject: BuiltValueNullFieldError.checkNotNull(
            subject,
            r'CloudLogReport',
            'subject',
          ),
          subjectId: subjectId,
          code: BuiltValueNullFieldError.checkNotNull(
            code,
            r'CloudLogReport',
            'code',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
