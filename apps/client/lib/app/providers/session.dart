// SPDX-License-Identifier: Apache-2.0

/// Login, store, engine and connection state as providers (docs/spec/15-client-architecture.md
/// 4: "connection, sync state, login" are `Notifier`s over `sync_engine` and `auth`).
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:local_store/local_store.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';
import 'package:sync_engine/sync_engine.dart';

import '../../onboarding/onboarding_controller.dart';
import '../bootstrap.dart';
import '../discovery.dart';

part 'session.g.dart';

/// The services of the signed-in instance, or null before the login and from the moment their
/// end begins ([InstanceServices.ending]: a logout, a revoked device, a close).
///
/// The end closes the database while the main view still shows, so this provider goes to null
/// first and recomputes [localDatabaseProvider] and [syncEngineProvider] in the same call:
/// their dependents drop their subscriptions at once, not at the next frame, and one that is
/// built again finds no database (docs/decisions.d/FIX-LOGOUT-DB-ORDER.md).
@Riverpod(keepAlive: true)
InstanceServices? signedInServices(Ref ref) {
  // Only the services: a change of another field, such as the busy state of a logout, would
  // drop the listener below until somebody reads this provider again.
  final services = ref.watch(
    onboardingControllerProvider.select(
      (s) => s.step == OnboardingStep.signedIn ? s.services : null,
    ),
  );
  if (services == null || services.ending.value) return null;
  final container = ref.container;
  void letGo() {
    ref.invalidateSelf();
    container
      ..read(localDatabaseProvider)
      ..read(syncEngineProvider);
  }

  services.ending.addListener(letGo);
  ref.onDispose(() => services.ending.removeListener(letGo));
  return services;
}

/// The instance whose branding the app shows (01 5.6: before the login only name, logo and
/// accent), or null before E1 succeeded.
@Riverpod(keepAlive: true)
InstanceInfo? currentInstance(Ref ref) =>
    ref.watch(onboardingControllerProvider).instance;

/// The local database of the signed-in instance.
@Riverpod(keepAlive: true)
LocalDatabase? localDatabase(Ref ref) =>
    ref.watch(signedInServicesProvider)?.database;

/// The sync engine of the signed-in instance.
@Riverpod(keepAlive: true)
SyncEngine? syncEngine(Ref ref) => ref.watch(signedInServicesProvider)?.engine;

/// The connection state of the engine (15 7.2); offline while no engine runs.
@Riverpod(keepAlive: true)
Stream<ConnectionState> connectionState(Ref ref) async* {
  final engine = ref.watch(syncEngineProvider);
  if (engine == null) {
    yield const ConnectionState(ConnectionPhase.offline);
    return;
  }
  yield engine.state;
  yield* engine.states;
}
