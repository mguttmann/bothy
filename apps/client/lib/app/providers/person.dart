// SPDX-License-Identifier: Apache-2.0

/// What the session knows of the signed-in person and that many features read (#1289): whether
/// the person is an owner and whether the personal settings are loaded. They lived in the
/// feature folders `notifications_settings` and `telemetry`.
library;

import 'dart:async';

import 'package:riverpod_annotation/riverpod_annotation.dart';
import 'package:sync_engine/sync_engine.dart';

import 'session.dart';
import 'settings.dart';

part 'person.g.dart';

/// Runs [load] for a provider that asks the server once per session, and has the provider of
/// [ref] built again when the connection of [engine] is live again after [load] failed
/// (docs/decisions.d/AUD-client-misc-01.md, ruling AUD-CM01/4), so a start without a network
/// does not leave the answer missing until the app starts again. Returns whether [load]
/// succeeded.
///
/// "Live again" is the next change of the connection to live after the failure: the read retry
/// of the session has given up by then, and a connection that stayed live brings nothing new.
Future<bool> askAgainWhenLive(
  Ref ref,
  SyncEngine engine,
  Future<void> Function() load,
) async {
  try {
    await load();
    return true;
  } on Object {
    // Built again or disposed meanwhile: that build asks for itself.
    if (!ref.mounted) return false;
    var live = engine.state.phase == ConnectionPhase.live;
    final states = engine.states.listen((state) {
      final now = state.phase == ConnectionPhase.live;
      if (now && !live) ref.invalidateSelf();
      live = now;
    });
    ref.onDispose(() => unawaited(states.cancel()));
    return false;
  }
}

/// Whether the signed-in person is an owner (`getMe`, `is_owner`): only owners see
/// `notify.admin_enabled` (13 3.3) and the owner's entries of other features. False while
/// unknown or offline; a read that failed is asked again when the connection is live again
/// ([askAgainWhenLive]), so an owner who started the app without a network gets the owner's
/// entries once the server answers.
@Riverpod(keepAlive: true)
Future<bool> isOwner(Ref ref) async {
  final services = ref.watch(signedInServicesProvider);
  if (services == null) return false;
  var owner = false;
  await askAgainWhenLive(ref, services.engine, () async {
    owner = (await services.auth.api.getMeApi().getMe()).data?.isOwner ?? false;
  });
  return owner;
}

/// Whether the personal settings of the signed-in person are read from the local database.
/// Before that `personalSettingsProvider` holds the defaults, which would start crash reports
/// and send metrics of a person who turned them off (D-M4-31-5), and push would hand over the
/// default instead of the person's choice.
@Riverpod(keepAlive: true)
bool personalSettingsLoaded(Ref ref) {
  if (ref.watch(localDatabaseProvider) == null) return false;
  final stored = ref.watch(userSettingsProvider);
  return stored.hasValue && !stored.isLoading;
}
