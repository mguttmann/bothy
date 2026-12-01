// SPDX-License-Identifier: Apache-2.0

/// Whether the server rejects the proof of this device for good (issue 856;
/// docs/spec/15-client-architecture.md 8).
library;

import 'package:auth/auth.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';

import 'onboarding_controller.dart';

part 'device_proof.g.dart';

/// True after a refresh of the open session failed with `invalid_dpop_proof` even on its repeat
/// with the server's time (`RefreshFailed.proofRejected`): the device key no longer matches the
/// session, or the app uses another address than the instance's public one. The session stays
/// (the server revokes nothing for a proof error); the offline banner of both shells names the
/// cause and the way out instead of "Offline". False again once a refresh succeeds or fails for
/// another reason, and for a new session.
///
/// Example: `final rejected = ref.watch(deviceProofRejectedProvider).value ?? false;`
@riverpod
Stream<bool> deviceProofRejected(Ref ref) {
  final services = ref.watch(
    onboardingControllerProvider.select((s) => s.services),
  );
  if (services == null) return Stream.value(false);
  return services.auth.events
      .where((e) => e is RefreshFailed || e is TokensRenewed || e is SignedIn)
      .map((e) => e is RefreshFailed && e.proofRejected);
}
