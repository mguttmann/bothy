// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_wishes.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$CloudWishes extends CloudWishes {
  @override
  final CloudSettings settings;
  @override
  final BuiltList<String> pausedAccountIds;
  @override
  final BuiltList<String> stopSessionIds;
  @override
  final BuiltList<CloudStopRequest> stopRequests;
  @override
  final BuiltList<CloudMessageAnswer> messageAnswers;
  @override
  final BuiltList<CloudOpenAccountTask> accountTasks;
  @override
  final BuiltList<FieldError> skipped;

  factory _$CloudWishes([void Function(CloudWishesBuilder)? updates]) =>
      (CloudWishesBuilder()..update(updates))._build();

  _$CloudWishes._({
    required this.settings,
    required this.pausedAccountIds,
    required this.stopSessionIds,
    required this.stopRequests,
    required this.messageAnswers,
    required this.accountTasks,
    required this.skipped,
  }) : super._();
  @override
  CloudWishes rebuild(void Function(CloudWishesBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  CloudWishesBuilder toBuilder() => CloudWishesBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is CloudWishes &&
        settings == other.settings &&
        pausedAccountIds == other.pausedAccountIds &&
        stopSessionIds == other.stopSessionIds &&
        stopRequests == other.stopRequests &&
        messageAnswers == other.messageAnswers &&
        accountTasks == other.accountTasks &&
        skipped == other.skipped;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, settings.hashCode);
    _$hash = $jc(_$hash, pausedAccountIds.hashCode);
    _$hash = $jc(_$hash, stopSessionIds.hashCode);
    _$hash = $jc(_$hash, stopRequests.hashCode);
    _$hash = $jc(_$hash, messageAnswers.hashCode);
    _$hash = $jc(_$hash, accountTasks.hashCode);
    _$hash = $jc(_$hash, skipped.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(r'CloudWishes')
          ..add('settings', settings)
          ..add('pausedAccountIds', pausedAccountIds)
          ..add('stopSessionIds', stopSessionIds)
          ..add('stopRequests', stopRequests)
          ..add('messageAnswers', messageAnswers)
          ..add('accountTasks', accountTasks)
          ..add('skipped', skipped))
        .toString();
  }
}

class CloudWishesBuilder implements Builder<CloudWishes, CloudWishesBuilder> {
  _$CloudWishes? _$v;

  CloudSettingsBuilder? _settings;
  CloudSettingsBuilder get settings =>
      _$this._settings ??= CloudSettingsBuilder();
  set settings(CloudSettingsBuilder? settings) => _$this._settings = settings;

  ListBuilder<String>? _pausedAccountIds;
  ListBuilder<String> get pausedAccountIds =>
      _$this._pausedAccountIds ??= ListBuilder<String>();
  set pausedAccountIds(ListBuilder<String>? pausedAccountIds) =>
      _$this._pausedAccountIds = pausedAccountIds;

  ListBuilder<String>? _stopSessionIds;
  ListBuilder<String> get stopSessionIds =>
      _$this._stopSessionIds ??= ListBuilder<String>();
  set stopSessionIds(ListBuilder<String>? stopSessionIds) =>
      _$this._stopSessionIds = stopSessionIds;

  ListBuilder<CloudStopRequest>? _stopRequests;
  ListBuilder<CloudStopRequest> get stopRequests =>
      _$this._stopRequests ??= ListBuilder<CloudStopRequest>();
  set stopRequests(ListBuilder<CloudStopRequest>? stopRequests) =>
      _$this._stopRequests = stopRequests;

  ListBuilder<CloudMessageAnswer>? _messageAnswers;
  ListBuilder<CloudMessageAnswer> get messageAnswers =>
      _$this._messageAnswers ??= ListBuilder<CloudMessageAnswer>();
  set messageAnswers(ListBuilder<CloudMessageAnswer>? messageAnswers) =>
      _$this._messageAnswers = messageAnswers;

  ListBuilder<CloudOpenAccountTask>? _accountTasks;
  ListBuilder<CloudOpenAccountTask> get accountTasks =>
      _$this._accountTasks ??= ListBuilder<CloudOpenAccountTask>();
  set accountTasks(ListBuilder<CloudOpenAccountTask>? accountTasks) =>
      _$this._accountTasks = accountTasks;

  ListBuilder<FieldError>? _skipped;
  ListBuilder<FieldError> get skipped =>
      _$this._skipped ??= ListBuilder<FieldError>();
  set skipped(ListBuilder<FieldError>? skipped) => _$this._skipped = skipped;

  CloudWishesBuilder() {
    CloudWishes._defaults(this);
  }

  CloudWishesBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _settings = $v.settings.toBuilder();
      _pausedAccountIds = $v.pausedAccountIds.toBuilder();
      _stopSessionIds = $v.stopSessionIds.toBuilder();
      _stopRequests = $v.stopRequests.toBuilder();
      _messageAnswers = $v.messageAnswers.toBuilder();
      _accountTasks = $v.accountTasks.toBuilder();
      _skipped = $v.skipped.toBuilder();
      _$v = null;
    }
    return this;
  }

  @override
  void replace(CloudWishes other) {
    _$v = other as _$CloudWishes;
  }

  @override
  void update(void Function(CloudWishesBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  CloudWishes build() => _build();

  _$CloudWishes _build() {
    _$CloudWishes _$result;
    try {
      _$result =
          _$v ??
          _$CloudWishes._(
            settings: settings.build(),
            pausedAccountIds: pausedAccountIds.build(),
            stopSessionIds: stopSessionIds.build(),
            stopRequests: stopRequests.build(),
            messageAnswers: messageAnswers.build(),
            accountTasks: accountTasks.build(),
            skipped: skipped.build(),
          );
    } catch (_) {
      late String _$failedField;
      try {
        _$failedField = 'settings';
        settings.build();
        _$failedField = 'pausedAccountIds';
        pausedAccountIds.build();
        _$failedField = 'stopSessionIds';
        stopSessionIds.build();
        _$failedField = 'stopRequests';
        stopRequests.build();
        _$failedField = 'messageAnswers';
        messageAnswers.build();
        _$failedField = 'accountTasks';
        accountTasks.build();
        _$failedField = 'skipped';
        skipped.build();
      } catch (e) {
        throw BuiltValueNestedFieldError(
          r'CloudWishes',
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
