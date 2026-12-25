// SPDX-License-Identifier: Apache-2.0

/// The one sign-out path of the app (R-SY-14; brief M4-18 Design note 2; docs/DECISIONS.md
/// D-M4-18-2).
library;

import 'dart:io';

import 'package:auth/auth.dart' show SessionSecretKeys;
import 'package:domain/domain.dart' show canonicalUuid;

import '../platform/device_key_signer.dart';
import '../platform/secure_store.dart';

/// Why the account of this device ended; E7 shows the matching text (01 5.6).
enum SignOutCause {
  /// The person logged out, or cancelled E4.
  loggedOut,

  /// Another device of the person revoked this one (`revoked_by_self`).
  revokedBySelf,

  /// The owner revoked this device (`revoked_by_owner`).
  revokedByOwner,

  /// The person was disabled (`user_disabled`); E7 shows no login button.
  userDisabled,

  /// The device was not used for too long (`inactive`).
  inactive,

  /// The confirmation in E4 was rejected (`verification_failed`).
  rejected,

  /// E4 expired (`pending_expired`).
  pendingExpired,

  /// The server ended the session (`4012`, `session.revoked`, `401 session_revoked`).
  sessionRevoked,

  /// The server no longer accepts the refresh token (`auth.session_max_age`).
  sessionExpired,

  /// A device key of the registration is gone, was replaced or no longer signs (08 5.4): the
  /// session cannot be used any more, and the next login registers this device anew
  /// ([RegisteredDeviceKeys]).
  deviceKeyLost;

  /// The cause of a `devices.revoke_reason` code, or [sessionRevoked] for an unknown one.
  static SignOutCause ofRevokeReason(String? reason) => switch (reason) {
    'revoked_by_self' => revokedBySelf,
    'revoked_by_owner' => revokedByOwner,
    'user_disabled' => userDisabled,
    'inactive' => inactive,
    'verification_failed' => rejected,
    'pending_expired' => pendingExpired,
    _ => sessionRevoked,
  };
}

/// What an incomplete wipe left to delete: the instance and the scope of its device keys. The
/// app keeps it outside the instance's secrets ([AppPreferences.unfinishedWipe]) and deletes
/// the rest at its next start (R-SY-14; docs/decisions.d/AUD-client-onboarding-01.md).
final class UnfinishedWipe {
  /// Creates the entry.
  const UnfinishedWipe({
    required this.instanceId,
    required this.keyScope,
    this.keyTries,
  });

  /// The instance whose account ended.
  final String instanceId;

  /// The scope of its device keys ([AccountWiper.keyScope]).
  final String keyScope;

  /// How often the deletion of the device keys failed since everything else was deleted, or
  /// null while more than the keys is left. The keys sign nothing the server accepts without
  /// the deleted tokens, and no login offers them again
  /// ([RegisteredDeviceKeys.forLogin]), so the wipe ends after [maxKeyTries]
  /// (docs/decisions.d/FIX-WIN-KEY-WIPE.md).
  final int? keyTries;

  /// The failed tries after which the app stops deleting leftover device keys.
  static const int maxKeyTries = 5;

  /// The entry after one more failed deletion of the keys, or null when it was the last.
  UnfinishedWipe? afterKeyFailure() {
    final tries = (keyTries ?? 0) + 1;
    return tries >= maxKeyTries
        ? null
        : UnfinishedWipe(
            instanceId: instanceId,
            keyScope: keyScope,
            keyTries: tries,
          );
  }

  /// The stored form. With only the device keys left, another session of the instance may
  /// exist, so the ID has another name then: a build from before [keyTries] reads no entry,
  /// where it would wipe that session's data.
  Map<String, Object?> toJson() => {
    keyTries == null ? 'instance_id' : 'keys_of_instance': instanceId,
    'key_scope': keyScope,
    'key_tries': ?keyTries,
  };

  /// Reads [toJson]; null for anything else. The ID names the folder the wipe deletes, so
  /// anything but a UUID is no entry (D-M4-18-20).
  static UnfinishedWipe? fromJson(Object? json) {
    if (json is! Map) return null;
    final scope = json['key_scope'];
    final tries = json['key_tries'];
    final id = json[tries is int ? 'keys_of_instance' : 'instance_id'];
    if (id is! String || scope is! String) return null;
    try {
      return UnfinishedWipe(
        instanceId: canonicalUuid(id, 'instance ID'),
        keyScope: scope,
        keyTries: tries is int ? tries : null,
      );
    } on FormatException {
      return null;
    }
  }
}

/// A wipe whose [steps] failed; every other step ran.
final class WipeIncomplete extends StateError {
  /// Creates the error for the failed [steps] with the types of their [failures].
  WipeIncomplete(this.steps, List<Object> failures)
    : super(
        'wipe incomplete: '
        '${[for (final (i, f) in failures.indexed) '${steps[i]} (${f.runtimeType})'].join(', ')}',
      );

  /// The step that deletes the device keys.
  static const String deviceKeysStep = 'device_keys';

  /// The names of the failed steps, fixed words for the diagnostic log.
  final List<String> steps;

  /// Whether only the device keys are left.
  bool get onlyDeviceKeys =>
      steps.length == 1 && steps.single == deviceKeysStep;
}

/// Deletes every local datum of one instance's account, for every sign-out cause: logout, E4
/// "Cancel", a rejected or expired device, `4012`, `session.revoked` and `401 session_revoked`
/// (R-SY-14, 04 8.5).
///
/// [wipe] stops the engine ([stop]), closes and deletes the local database ([wipeDatabase]),
/// deletes the instance's folder with the database files and the file cache, deletes both
/// device keys, deletes the push items of the shared keychain ([forgetPush], M5-04), the child
/// session of the Share Extension and the shared data of sharing ([forgetShare], M5-06) and
/// deletes every secret of the instance (tokens, database key, device ID).
/// Only the server address stays, which is not an instance secret ([AppPreferences]); after an
/// expired session the device keys and the device ID stay too ([wipe] with `keepDevice`). Each
/// step runs even when an earlier one failed, so a broken database never keeps a key alive.
///
/// [wipe] throws a [WipeIncomplete] that names the failed steps; the caller keeps an
/// [UnfinishedWipe] then.
///
/// Example: `await wiper.wipe(); showSignedOut(cause);`
final class AccountWiper {
  /// Creates the wiper of one instance.
  AccountWiper({
    required this.instanceId,
    required this.folder,
    required this._stop,
    required this._wipeDatabase,
    required this._keys,
    String? keyScope,
    required this._secrets,
    this._forgetPush,
    this._forgetShare,
  }) : keyScope = keyScope ?? instanceId;

  /// The instance whose data goes.
  final String instanceId;

  /// The folder of the instance: database files and file cache.
  final Directory folder;

  final Future<void> Function() _stop;
  final Future<void> Function() _wipeDatabase;
  final DeviceKeyStore _keys;

  /// The scope of the instance's device keys ([DeviceKeyScopes]); the instance ID by default.
  final String keyScope;
  final InstanceSecrets _secrets;
  final Future<void> Function(String instanceId)? _forgetPush;
  final Future<void> Function(String instanceId)? _forgetShare;
  Future<void>? _running;

  /// Deletes everything; a second call waits for the first and does nothing more.
  ///
  /// With [keepDevice] (an expired session, `refreshRejected`, AUD-PKG-R2-owner-server) the
  /// device keys, the device ID and the record of the keys stay, so the next login registers
  /// the same device, which the server takes back as active (08 5.1); everything else goes as
  /// for every other cause. Only a revocation deletes the device itself.
  Future<void> wipe({bool keepDevice = false}) =>
      _running ??= _wipe(keepDevice);

  /// Whether the secret [key] of the instance belongs to the device that [wipe] keeps with
  /// `keepDevice`: the device ID of the session, the record of the device keys and their scope,
  /// without which the next login would not find them.
  static bool isDeviceSecret(String key) =>
      key == RegisteredDeviceKeys.keyName ||
      key == DeviceKeyScopes.keyName ||
      (key.startsWith('${SessionSecretKeys.root}/') &&
          key.endsWith('/${SessionSecretKeys.deviceIdName}'));

  Future<void> _wipe(bool keepDevice) async {
    final steps = <String>[];
    final failures = <Object>[];
    Future<void> step(String name, Future<void> Function() body) async {
      try {
        await body();
      } on Object catch (e) {
        steps.add(name);
        failures.add(e);
      }
    }

    await step('engine', _stop);
    await step('database', _wipeDatabase);
    await step('folder', () async {
      if (await folder.exists()) await folder.delete(recursive: true);
    });
    if (!keepDevice) {
      await step(WipeIncomplete.deviceKeysStep, () => _keys.delete(keyScope));
    }
    final forgetPush = _forgetPush;
    if (forgetPush != null) await step('push', () => forgetPush(instanceId));
    final forgetShare = _forgetShare;
    if (forgetShare != null) await step('share', () => forgetShare(instanceId));
    await step(
      'secrets',
      keepDevice
          ? () => _secrets.deleteAllExcept(isDeviceSecret)
          : _secrets.deleteAll,
    );
    if (steps.isNotEmpty) throw WipeIncomplete(steps, failures);
  }
}
