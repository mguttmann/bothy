// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'device_proof.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// True after a refresh of the open session failed with `invalid_dpop_proof` even on its repeat
/// with the server's time (`RefreshFailed.proofRejected`): the device key no longer matches the
/// session, or the app uses another address than the instance's public one. The session stays
/// (the server revokes nothing for a proof error); the offline banner of both shells names the
/// cause and the way out instead of "Offline". False again once a refresh succeeds or fails for
/// another reason, and for a new session.
///
/// Example: `final rejected = ref.watch(deviceProofRejectedProvider).value ?? false;`

@ProviderFor(deviceProofRejected)
final deviceProofRejectedProvider = DeviceProofRejectedProvider._();

/// True after a refresh of the open session failed with `invalid_dpop_proof` even on its repeat
/// with the server's time (`RefreshFailed.proofRejected`): the device key no longer matches the
/// session, or the app uses another address than the instance's public one. The session stays
/// (the server revokes nothing for a proof error); the offline banner of both shells names the
/// cause and the way out instead of "Offline". False again once a refresh succeeds or fails for
/// another reason, and for a new session.
///
/// Example: `final rejected = ref.watch(deviceProofRejectedProvider).value ?? false;`

final class DeviceProofRejectedProvider
    extends $FunctionalProvider<AsyncValue<bool>, bool, Stream<bool>>
    with $FutureModifier<bool>, $StreamProvider<bool> {
  /// True after a refresh of the open session failed with `invalid_dpop_proof` even on its repeat
  /// with the server's time (`RefreshFailed.proofRejected`): the device key no longer matches the
  /// session, or the app uses another address than the instance's public one. The session stays
  /// (the server revokes nothing for a proof error); the offline banner of both shells names the
  /// cause and the way out instead of "Offline". False again once a refresh succeeds or fails for
  /// another reason, and for a new session.
  ///
  /// Example: `final rejected = ref.watch(deviceProofRejectedProvider).value ?? false;`
  DeviceProofRejectedProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'deviceProofRejectedProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$deviceProofRejectedHash();

  @$internal
  @override
  $StreamProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<bool> create(Ref ref) {
    return deviceProofRejected(ref);
  }
}

String _$deviceProofRejectedHash() =>
    r'9d0760836d54e788970e393505b3c8960c21046e';
