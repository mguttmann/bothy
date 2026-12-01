// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'push_provider.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// Whether the build receives pushes on this device; null where it has no push platform
/// (Windows, tests). D9 says so when it is false (brief M5-05 Design note 4).

@ProviderFor(pushAvailable)
final pushAvailableProvider = PushAvailableProvider._();

/// Whether the build receives pushes on this device; null where it has no push platform
/// (Windows, tests). D9 says so when it is false (brief M5-05 Design note 4).

final class PushAvailableProvider
    extends $FunctionalProvider<AsyncValue<bool?>, bool?, FutureOr<bool?>>
    with $FutureModifier<bool?>, $FutureProvider<bool?> {
  /// Whether the build receives pushes on this device; null where it has no push platform
  /// (Windows, tests). D9 says so when it is false (brief M5-05 Design note 4).
  PushAvailableProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'pushAvailableProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$pushAvailableHash();

  @$internal
  @override
  $FutureProviderElement<bool?> $createElement($ProviderPointer pointer) =>
      $FutureProviderElement(pointer);

  @override
  FutureOr<bool?> create(Ref ref) {
    return pushAvailable(ref);
  }
}

String _$pushAvailableHash() => r'bfbce18387bfdb81b38045d7f69ba1ea4e7c0613';

/// What D9 shows about push on this device (permission, registration, last failure), read
/// when D9 opens; null where the build has no push platform (Windows, tests).

@ProviderFor(pushStatus)
final pushStatusProvider = PushStatusProvider._();

/// What D9 shows about push on this device (permission, registration, last failure), read
/// when D9 opens; null where the build has no push platform (Windows, tests).

final class PushStatusProvider
    extends
        $FunctionalProvider<
          AsyncValue<PushStatus?>,
          PushStatus?,
          FutureOr<PushStatus?>
        >
    with $FutureModifier<PushStatus?>, $FutureProvider<PushStatus?> {
  /// What D9 shows about push on this device (permission, registration, last failure), read
  /// when D9 opens; null where the build has no push platform (Windows, tests).
  PushStatusProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'pushStatusProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$pushStatusHash();

  @$internal
  @override
  $FutureProviderElement<PushStatus?> $createElement(
    $ProviderPointer pointer,
  ) => $FutureProviderElement(pointer);

  @override
  FutureOr<PushStatus?> create(Ref ref) {
    return pushStatus(ref);
  }
}

String _$pushStatusHash() => r'31d0c50177e8dfa35fff4f2990e2720bd5339ff2';

/// The [PushPlatform] of the build kept in step with the signed-in account, or null where the
/// build has none (Windows, tests).
///
/// The account is handed over once per signed-in services and only after the personal
/// settings are read, so the extension or the push service never sees the default preview mode
/// of a person who chose `none`; later changes of `notify.preview_mode` follow. Every return of
/// the app to the foreground lets the platform check its registration (13 13).

@ProviderFor(pushPlatform)
final pushPlatformProvider = PushPlatformProvider._();

/// The [PushPlatform] of the build kept in step with the signed-in account, or null where the
/// build has none (Windows, tests).
///
/// The account is handed over once per signed-in services and only after the personal
/// settings are read, so the extension or the push service never sees the default preview mode
/// of a person who chose `none`; later changes of `notify.preview_mode` follow. Every return of
/// the app to the foreground lets the platform check its registration (13 13).

final class PushPlatformProvider
    extends $FunctionalProvider<PushPlatform?, PushPlatform?, PushPlatform?>
    with $Provider<PushPlatform?> {
  /// The [PushPlatform] of the build kept in step with the signed-in account, or null where the
  /// build has none (Windows, tests).
  ///
  /// The account is handed over once per signed-in services and only after the personal
  /// settings are read, so the extension or the push service never sees the default preview mode
  /// of a person who chose `none`; later changes of `notify.preview_mode` follow. Every return of
  /// the app to the foreground lets the platform check its registration (13 13).
  PushPlatformProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'pushPlatformProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$pushPlatformHash();

  @$internal
  @override
  $ProviderElement<PushPlatform?> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  PushPlatform? create(Ref ref) {
    return pushPlatform(ref);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(PushPlatform? value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<PushPlatform?>(value),
    );
  }
}

String _$pushPlatformHash() => r'82efe5f40e6fd815b6d8474e17a2adb1aa7cfe5f';
