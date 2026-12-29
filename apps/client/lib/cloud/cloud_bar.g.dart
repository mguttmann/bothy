// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'cloud_bar.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// Whether the owner turned the display on for this device (D-CA-25-1, D-CA-25-8); off until
/// then.

@ProviderFor(CloudBarSetting)
final cloudBarSettingProvider = CloudBarSettingProvider._();

/// Whether the owner turned the display on for this device (D-CA-25-1, D-CA-25-8); off until
/// then.
final class CloudBarSettingProvider
    extends $AsyncNotifierProvider<CloudBarSetting, bool> {
  /// Whether the owner turned the display on for this device (D-CA-25-1, D-CA-25-8); off until
  /// then.
  CloudBarSettingProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'cloudBarSettingProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$cloudBarSettingHash();

  @$internal
  @override
  CloudBarSetting create() => CloudBarSetting();
}

String _$cloudBarSettingHash() => r'23fc746cc18852e2615c4c767660a7f66bae6132';

/// Whether the owner turned the display on for this device (D-CA-25-1, D-CA-25-8); off until
/// then.

abstract class _$CloudBarSetting extends $AsyncNotifier<bool> {
  FutureOr<bool> build();
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<AsyncValue<bool>, bool>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<AsyncValue<bool>, bool>,
              AsyncValue<bool>,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, build);
  }
}

/// The display while it runs: turned on, on a desktop, for an owner whose server has the area
/// Cloud; otherwise null, and the app behaves as without it.

@ProviderFor(cloudBar)
final cloudBarProvider = CloudBarProvider._();

/// The display while it runs: turned on, on a desktop, for an owner whose server has the area
/// Cloud; otherwise null, and the app behaves as without it.

final class CloudBarProvider
    extends $FunctionalProvider<CloudBar?, CloudBar?, CloudBar?>
    with $Provider<CloudBar?> {
  /// The display while it runs: turned on, on a desktop, for an owner whose server has the area
  /// Cloud; otherwise null, and the app behaves as without it.
  CloudBarProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'cloudBarProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$cloudBarHash();

  @$internal
  @override
  $ProviderElement<CloudBar?> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  CloudBar? create(Ref ref) {
    return cloudBar(ref);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(CloudBar? value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<CloudBar?>(value),
    );
  }
}

String _$cloudBarHash() => r'8d7df5af2be5a4608d7c492515ef585914bb5d6b';

/// A press on "Open Cloud": one more each time. The app shows the window and the area.

@ProviderFor(CloudBarOpened)
final cloudBarOpenedProvider = CloudBarOpenedProvider._();

/// A press on "Open Cloud": one more each time. The app shows the window and the area.
final class CloudBarOpenedProvider
    extends $NotifierProvider<CloudBarOpened, int> {
  /// A press on "Open Cloud": one more each time. The app shows the window and the area.
  CloudBarOpenedProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'cloudBarOpenedProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$cloudBarOpenedHash();

  @$internal
  @override
  CloudBarOpened create() => CloudBarOpened();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(int value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<int>(value),
    );
  }
}

String _$cloudBarOpenedHash() => r'a9702113cf4b041f80cf2c9bab510101d0176339';

/// A press on "Open Cloud": one more each time. The app shows the window and the area.

abstract class _$CloudBarOpened extends $Notifier<int> {
  int build();
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<int, int>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<int, int>,
              int,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, build);
  }
}

/// What the owner pressed at an account in the panel, until the page of the accounts takes it. It
/// lives in memory only.

@ProviderFor(CloudWish)
final cloudWishProvider = CloudWishProvider._();

/// What the owner pressed at an account in the panel, until the page of the accounts takes it. It
/// lives in memory only.
final class CloudWishProvider
    extends $NotifierProvider<CloudWish, CloudAccountWish?> {
  /// What the owner pressed at an account in the panel, until the page of the accounts takes it. It
  /// lives in memory only.
  CloudWishProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'cloudWishProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$cloudWishHash();

  @$internal
  @override
  CloudWish create() => CloudWish();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(CloudAccountWish? value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<CloudAccountWish?>(value),
    );
  }
}

String _$cloudWishHash() => r'acefe55d274838a138e0a39f7aa8a9c6984fa7b2';

/// What the owner pressed at an account in the panel, until the page of the accounts takes it. It
/// lives in memory only.

abstract class _$CloudWish extends $Notifier<CloudAccountWish?> {
  CloudAccountWish? build();
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<CloudAccountWish?, CloudAccountWish?>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<CloudAccountWish?, CloudAccountWish?>,
              CloudAccountWish?,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, build);
  }
}
