// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'providers.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// The port of the signed-in instance, or null before the login; tests override it.

@ProviderFor(cloudPort)
final cloudPortProvider = CloudPortProvider._();

/// The port of the signed-in instance, or null before the login; tests override it.

final class CloudPortProvider
    extends $FunctionalProvider<CloudPort?, CloudPort?, CloudPort?>
    with $Provider<CloudPort?> {
  /// The port of the signed-in instance, or null before the login; tests override it.
  CloudPortProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'cloudPortProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$cloudPortHash();

  @$internal
  @override
  $ProviderElement<CloudPort?> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  CloudPort? create(Ref ref) {
    return cloudPort(ref);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(CloudPort? value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<CloudPort?>(value),
    );
  }
}

String _$cloudPortHash() => r'e91dc12337743bd72290a184800b5be03cd34149';

/// Whether the signed-in person gets the area Cloud: an owner whose server answers
/// `getCloudSettings`. A person who is no owner sends no request; a server before stage CA
/// answers `404` and the area stays away without an error. A read that failed is asked again
/// when the connection is live again ([askAgainWhenLive]).

@ProviderFor(cloudAvailable)
final cloudAvailableProvider = CloudAvailableProvider._();

/// Whether the signed-in person gets the area Cloud: an owner whose server answers
/// `getCloudSettings`. A person who is no owner sends no request; a server before stage CA
/// answers `404` and the area stays away without an error. A read that failed is asked again
/// when the connection is live again ([askAgainWhenLive]).

final class CloudAvailableProvider
    extends $FunctionalProvider<AsyncValue<bool>, bool, FutureOr<bool>>
    with $FutureModifier<bool>, $FutureProvider<bool> {
  /// Whether the signed-in person gets the area Cloud: an owner whose server answers
  /// `getCloudSettings`. A person who is no owner sends no request; a server before stage CA
  /// answers `404` and the area stays away without an error. A read that failed is asked again
  /// when the connection is live again ([askAgainWhenLive]).
  CloudAvailableProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'cloudAvailableProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$cloudAvailableHash();

  @$internal
  @override
  $FutureProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $FutureProviderElement(pointer);

  @override
  FutureOr<bool> create(Ref ref) {
    return cloudAvailable(ref);
  }
}

String _$cloudAvailableHash() => r'bc2f5248228259b8b95ccc3d8f2f1b923ef06397';

/// The title of the chat [threadId]: from this device, else from the server; null when the
/// person cannot read it or the server did not answer.

@ProviderFor(cloudChatTitle)
final cloudChatTitleProvider = CloudChatTitleFamily._();

/// The title of the chat [threadId]: from this device, else from the server; null when the
/// person cannot read it or the server did not answer.

final class CloudChatTitleProvider
    extends $FunctionalProvider<AsyncValue<String?>, String?, FutureOr<String?>>
    with $FutureModifier<String?>, $FutureProvider<String?> {
  /// The title of the chat [threadId]: from this device, else from the server; null when the
  /// person cannot read it or the server did not answer.
  CloudChatTitleProvider._({
    required CloudChatTitleFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'cloudChatTitleProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$cloudChatTitleHash();

  @override
  String toString() {
    return r'cloudChatTitleProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $FutureProviderElement<String?> $createElement($ProviderPointer pointer) =>
      $FutureProviderElement(pointer);

  @override
  FutureOr<String?> create(Ref ref) {
    final argument = this.argument as String;
    return cloudChatTitle(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is CloudChatTitleProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$cloudChatTitleHash() => r'dc5ee00171200cd9536cac83437438a6e2892a05';

/// The title of the chat [threadId]: from this device, else from the server; null when the
/// person cannot read it or the server did not answer.

final class CloudChatTitleFamily extends $Family
    with $FunctionalFamilyOverride<FutureOr<String?>, String> {
  CloudChatTitleFamily._()
    : super(
        retry: null,
        name: r'cloudChatTitleProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The title of the chat [threadId]: from this device, else from the server; null when the
  /// person cannot read it or the server did not answer.

  CloudChatTitleProvider call(String threadId) =>
      CloudChatTitleProvider._(argument: threadId, from: this);

  @override
  String toString() => r'cloudChatTitleProvider';
}
