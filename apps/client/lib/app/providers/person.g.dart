// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'person.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// Whether the signed-in person is an owner (`getMe`, `is_owner`): only owners see
/// `notify.admin_enabled` (13 3.3) and the owner's entries of other features. False while
/// unknown or offline; a read that failed is asked again when the connection is live again
/// ([askAgainWhenLive]), so an owner who started the app without a network gets the owner's
/// entries once the server answers.

@ProviderFor(isOwner)
final isOwnerProvider = IsOwnerProvider._();

/// Whether the signed-in person is an owner (`getMe`, `is_owner`): only owners see
/// `notify.admin_enabled` (13 3.3) and the owner's entries of other features. False while
/// unknown or offline; a read that failed is asked again when the connection is live again
/// ([askAgainWhenLive]), so an owner who started the app without a network gets the owner's
/// entries once the server answers.

final class IsOwnerProvider
    extends $FunctionalProvider<AsyncValue<bool>, bool, FutureOr<bool>>
    with $FutureModifier<bool>, $FutureProvider<bool> {
  /// Whether the signed-in person is an owner (`getMe`, `is_owner`): only owners see
  /// `notify.admin_enabled` (13 3.3) and the owner's entries of other features. False while
  /// unknown or offline; a read that failed is asked again when the connection is live again
  /// ([askAgainWhenLive]), so an owner who started the app without a network gets the owner's
  /// entries once the server answers.
  IsOwnerProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'isOwnerProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$isOwnerHash();

  @$internal
  @override
  $FutureProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $FutureProviderElement(pointer);

  @override
  FutureOr<bool> create(Ref ref) {
    return isOwner(ref);
  }
}

String _$isOwnerHash() => r'f3bca4c2ab25d29484cec20538bca2faa781bf0e';

/// Whether the personal settings of the signed-in person are read from the local database.
/// Before that `personalSettingsProvider` holds the defaults, which would start crash reports
/// and send metrics of a person who turned them off (D-M4-31-5), and push would hand over the
/// default instead of the person's choice.

@ProviderFor(personalSettingsLoaded)
final personalSettingsLoadedProvider = PersonalSettingsLoadedProvider._();

/// Whether the personal settings of the signed-in person are read from the local database.
/// Before that `personalSettingsProvider` holds the defaults, which would start crash reports
/// and send metrics of a person who turned them off (D-M4-31-5), and push would hand over the
/// default instead of the person's choice.

final class PersonalSettingsLoadedProvider
    extends $FunctionalProvider<bool, bool, bool>
    with $Provider<bool> {
  /// Whether the personal settings of the signed-in person are read from the local database.
  /// Before that `personalSettingsProvider` holds the defaults, which would start crash reports
  /// and send metrics of a person who turned them off (D-M4-31-5), and push would hand over the
  /// default instead of the person's choice.
  PersonalSettingsLoadedProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'personalSettingsLoadedProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$personalSettingsLoadedHash();

  @$internal
  @override
  $ProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  bool create(Ref ref) {
    return personalSettingsLoaded(ref);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(bool value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<bool>(value),
    );
  }
}

String _$personalSettingsLoadedHash() =>
    r'edd77cc8b2bf833f336e727a1ad174b162321e14';
