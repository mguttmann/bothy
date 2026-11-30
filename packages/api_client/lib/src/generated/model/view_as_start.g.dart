// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'view_as_start.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

class _$ViewAsStart extends ViewAsStart {
  @override
  final String userId;

  factory _$ViewAsStart([void Function(ViewAsStartBuilder)? updates]) =>
      (ViewAsStartBuilder()..update(updates))._build();

  _$ViewAsStart._({required this.userId}) : super._();
  @override
  ViewAsStart rebuild(void Function(ViewAsStartBuilder) updates) =>
      (toBuilder()..update(updates)).build();

  @override
  ViewAsStartBuilder toBuilder() => ViewAsStartBuilder()..replace(this);

  @override
  bool operator ==(Object other) {
    if (identical(other, this)) return true;
    return other is ViewAsStart && userId == other.userId;
  }

  @override
  int get hashCode {
    var _$hash = 0;
    _$hash = $jc(_$hash, userId.hashCode);
    _$hash = $jf(_$hash);
    return _$hash;
  }

  @override
  String toString() {
    return (newBuiltValueToStringHelper(
      r'ViewAsStart',
    )..add('userId', userId)).toString();
  }
}

class ViewAsStartBuilder implements Builder<ViewAsStart, ViewAsStartBuilder> {
  _$ViewAsStart? _$v;

  String? _userId;
  String? get userId => _$this._userId;
  set userId(String? userId) => _$this._userId = userId;

  ViewAsStartBuilder() {
    ViewAsStart._defaults(this);
  }

  ViewAsStartBuilder get _$this {
    final $v = _$v;
    if ($v != null) {
      _userId = $v.userId;
      _$v = null;
    }
    return this;
  }

  @override
  void replace(ViewAsStart other) {
    _$v = other as _$ViewAsStart;
  }

  @override
  void update(void Function(ViewAsStartBuilder)? updates) {
    if (updates != null) updates(this);
  }

  @override
  ViewAsStart build() => _build();

  _$ViewAsStart _build() {
    final _$result =
        _$v ??
        _$ViewAsStart._(
          userId: BuiltValueNullFieldError.checkNotNull(
            userId,
            r'ViewAsStart',
            'userId',
          ),
        );
    replace(_$result);
    return _$result;
  }
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
