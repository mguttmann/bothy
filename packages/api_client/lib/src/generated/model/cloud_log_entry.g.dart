// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_log_entry.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudLogEntry extends CloudLogEntry {
  @override
  final String id;
  @override
  final DateTime occurredAt;
  @override
  final CloudLogAction action;
  @override
  final CloudLogSubject subject;
  @override
  final String? subjectId;
  @override
  final String code;

  factory _$CloudLogEntry([void Function(CloudLogEntryBuilder)? updates]) =>
      (CloudLogEntryBuilder()..update(updates))._build();

  _$CloudLogEntry._({
    required this.id,
    required this.occurredAt,
    required this.action,
    required this.subject,
    this.subjectId,
    required this.code,
  }) : super._();
  @override
  CloudLogEntry rebuild(void Function(CloudLogEntryBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudLogEntryBuilder toBuilder() => CloudLogEntryBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudLogEntry &&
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
    return (newBuiltValueToStringHelper(r'CloudLogEntry')
          ..add('id', id)
          ..add('occurredAt', occurredAt)
          ..add('action', action)
          ..add('subject', subject)
          ..add('subjectId', subjectId)
          ..add('code', code))
        .toString();
  }
}

class CloudLogEntryBuilder
    implements Builder<CloudLogEntry, CloudLogEntryBuilder> {
  _$CloudLogEntry? _$v;

  String? _id;
  String? get id => _$this._id;
  set id(String? id) => _$this._id = id;

  DateTime? _occurredAt;
  DateTime? get occurredAt => _$this._occurredAt;
  set occurredAt(DateTime? occurredAt) => _$this._occurredAt = occurredAt;

  CloudLogAction? _action;
  CloudLogAction? get action => _$this._action;
  set action(CloudLogAction? action) => _$this._action = action;

  CloudLogSubject? _subject;
  CloudLogSubject? get subject => _$this._subject;
  set subject(CloudLogSubject? subject) => _$this._subject = subject;

  String? _subjectId;
  String? get subjectId => _$this._subjectId;
  set subjectId(String? subjectId) => _$this._subjectId = subjectId;

  String? _code;
  String? get code => _$this._code;
  set code(String? code) => _$this._code = code;

  CloudLogEntryBuilder() {
    CloudLogEntry._defaults(this);
  }

  CloudLogEntryBuilder get _$this {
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
  void replace(CloudLogEntry other) {
    _$v = other as _$CloudLogEntry;
  }

  @override
  void update(void Function(CloudLogEntryBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudLogEntry build() => _build();

  _$CloudLogEntry _build() {
    final _$result =
        _$v ??
        _$CloudLogEntry._(
          id: BuiltValueNullFieldError.checkNotNull(id, r'CloudLogEntry', 'id'),
          occurredAt: BuiltValueNullFieldError.checkNotNull(
            occurredAt,
            r'CloudLogEntry',
            'occurredAt',
          ),
          action: BuiltValueNullFieldError.checkNotNull(
            action,
            r'CloudLogEntry',
            'action',
          ),
          subject: BuiltValueNullFieldError.checkNotNull(
            subject,
            r'CloudLogEntry',
            'subject',
          ),
          subjectId: subjectId,
          code: BuiltValueNullFieldError.checkNotNull(
            code,
            r'CloudLogEntry',
            'code',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
