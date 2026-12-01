// SPDX-License-Identifier: Apache-2.0

/// Secrets of the app in the secure storage of the platform (docs/spec/15-client-architecture.md
/// 9; docs/DECISIONS.md D-M4-18-1): the refresh token, the device ID and the database key of
/// each instance, and the remembered server address.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:developer' as developer;
import 'dart:io'
    show
        File,
        FileSystemEntity,
        FileSystemEntityType,
        FileSystemException,
        PathNotFoundException;
import 'dart:math';

import 'package:auth/auth.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show MethodChannel, PlatformException;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:local_store/local_store.dart';

part 'secure_store_legacy.dart';

/// The raw key-value store under [InstanceSecrets] and [AppPreferences].
///
/// [FlutterSecureBackend] is the platform store; tests use an in-memory map.
abstract interface class SecureBackend {
  /// The value under [key], or null.
  Future<String?> read(String key);

  /// Stores [value] under [key]; durable when the future completes.
  Future<void> write(String key, String value);

  /// Removes [key]; a missing key is no error.
  Future<void> delete(String key);

  /// Every key the app stored.
  Future<Set<String>> keys();
}

/// [SecureBackend] on `flutter_secure_storage` (publisher steenbakker.dev).
///
/// macOS: the Data Protection keychain in a release build, not synchronized, accessible after
/// the first unlock on this device only; a debug or profile build keeps its items in the login
/// keychain, which has no access group: every app of the person reaches its items, and an app
/// signed differently from the writer gets a keychain access prompt. Windows: the package
/// default (a DPAPI-encrypted file in the support folder of the app, readable by every process
/// of the person). iOS (15 9 row iOS; brief M5-02 fixed requirement 17): the keychain of this
/// device only, never synchronized; the tokens after the first unlock, the database key only
/// while the device is unlocked ([iosOptionsFor]). Android (15 9 row Android; brief M5-03
/// Design note 3): an AES-GCM store whose key the Android Keystore wraps ([androidOptions]),
/// in the app's private shared preferences, which the backup rules exclude (15 6.3). The
/// package finds an item under every accessibility, so reads, deletes and the wipe need no
/// per-key options.
///
/// The app scope (docs/decisions.d/FIX-app-logout.md): the secrets belong to one app identity,
/// [appId] (the bundle identifier, on Android the application ID). On iOS and macOS they sit
/// under the keychain service [serviceFor] of it, elsewhere under the key prefix `<appId>/`.
/// A build with another identity therefore never reads, lists or deletes them, also not where
/// the platform store is shared (the login keychain, the Windows file).
///
/// The update from a build before the scope (docs/decisions.d/FIX-secure-store-migration.md):
/// before the first call the secrets of the old place (service `flutter_secure_storage_service`,
/// keys without prefix) are copied into the scope, per instance and only for an instance without
/// a session (a refresh token) in the scope yet; an old value replaces what a failed earlier
/// move left there. Where only this app reaches the old store (iOS, Android,
/// the Data Protection keychain) every instance is its own; in a shared store (the login
/// keychain, Windows) only the instances with a folder under this app's data root
/// ([localInstances]), and the app keys only when the remembered instance (`app/instance`, or
/// in the login keychain the instance with an old session under the remembered server) is one
/// of them, so a new identity never takes another app's session and, without an instance
/// of its own, never reads the old store (no access prompt). In a shared store the copy also
/// records the instance's device key scope as the `instance_id`, the scope the old build's keys
/// have ([deviceKeyScopeKey]). The old items stay until the first successful refresh of their
/// instance (a write of its refresh token, [legacyPendingKey]) and are deleted then; a failed
/// copy is logged, leaves the old items alone and is tried again at the next start, and the app
/// starts without them (enrollment). The marker [scopeMarkerKey] (the app identity) records a
/// move that read every old item; it ends the move only while the scope holds a session.
///
/// The login keychain cannot list its items with their data: `readAll` fails with -50
/// (`errSecParam`). There the backend keeps the list of its keys in the item [indexKey] and
/// finds the old secrets by their names, only those the build before the scope read at every
/// start ([legacyReadAppKeys], [legacyInstanceKeys], [legacyAuthKeys] under the origin of the
/// remembered server address).
///
/// No read of the old place ever shows a dialog or blocks the start
/// (docs/decisions.d/FIX-macos-legacy-keychain-prompt.md). An item of the macOS login keychain
/// whose access list trusts another app (a build signed with another bundle identifier) makes
/// `SecItemCopyMatching` show a keychain access dialog and wait for it, also with
/// `kSecUseAuthenticationUI`; so the old items of the login keychain are read and deleted by
/// [LegacyKeychain], which turns the user interaction of the keychain off for the call and gets
/// `errSecAuthFailed` instead of a dialog. Every other old read (iOS, the Data Protection
/// keychain) carries `kSecUseAuthenticationUI` = skip ([noAuthenticationUI]). An old item the
/// store does not give out is never final (docs/decisions.d/FIX-macos-migration-denied.md): it
/// stays at the old place, its instance is not copied (no half session), the copy of the other
/// instances goes on, the refusal is logged, no marker is written, and the next start tries
/// again.
/// The copy has [legacyDeadline]; one that does not finish in time is abandoned (it writes
/// nothing more) and the app starts without it. The copy and the removal live in
/// `secure_store_legacy.dart` and end with the release [legacyMigrationEndsWith]
/// (client-shell-8). Every call of the backend has [callDeadline], so no start waits for the
/// keychain without an end.
///
/// A macOS release build without the keychain entitlements (an ad-hoc signature, no team and no
/// provisioning profile) cannot use the Data Protection keychain: every write fails with
/// `errSecMissingEntitlement` (-34018) and every read finds nothing. Before its first call the
/// backend tries one write there; on -34018 it keeps the secrets in the login keychain for the
/// rest of the process, logs the downgrade once and reports it in [downgraded]
/// (docs/decisions.d/FIX-macos-keychain.md). A signed build keeps the Data Protection keychain.
final class FlutterSecureBackend implements SecureBackend {
  /// Creates the backend of the app identity [appId]; [storage] replaces the platform store in
  /// tests, [platform] the platform, [keychainOptions] the macOS options of this build,
  /// [localInstances] the instance IDs with a folder under this app's data root (none: no
  /// instance), [legacyKeychain] the reader of the old items in the macOS login keychain and
  /// [log] the developer log.
  FlutterSecureBackend({
    required this.appId,
    FlutterSecureStorage? storage,
    TargetPlatform? platform,
    MacOsOptions keychainOptions = FlutterSecureBackend.macOsOptions,
    this.localInstances,
    this.legacyKeychain = const MethodChannelLegacyKeychain(),
    this.legacyDeadline = const Duration(seconds: 5),
    this.callDeadline = const Duration(seconds: 15),
    void Function(String line)? log,
  }) : _storage =
           storage ??
           FlutterSecureStorage(
             mOptions: keychainOptions,
             iOptions: iosOptions,
             aOptions: androidOptions,
           ),
       _platform = platform ?? (kIsWeb ? null : defaultTargetPlatform),
       _keychainOptions = keychainOptions,
       _log = log ?? _developerLog;

  /// The app identity whose secrets this backend keeps.
  final String appId;

  /// The instance IDs that have a folder under this app's data root; null counts as none.
  final Future<Set<String>> Function()? localInstances;

  /// The reader of the old items in the macOS login keychain, never with a dialog.
  final LegacyKeychain legacyKeychain;

  /// How long the start waits for the copy of the old secrets; then it goes on without them.
  final Duration legacyDeadline;

  /// How long one call ([read], [write], [delete], [keys]) may wait for the platform store;
  /// then it fails with a [TimeoutException] instead of holding the start.
  final Duration callDeadline;

  /// The value of `kSecUseAuthenticationUI` on every old read of iOS and the Data Protection
  /// keychain: `kSecUseAuthenticationUISkip` (`u_AuthUIS`), so an item that needs the person is
  /// skipped instead of asked for (pinned by macos/LegacyKeychainTests).
  static const String noAuthenticationUI = 'u_AuthUIS';

  /// The options of the Android store: the data in AES-GCM, its key wrapped by an RSA key of
  /// the Android Keystore, no biometric prompt (the device keys of M5-01 carry the step-up).
  static const AndroidOptions androidOptions = AndroidOptions();

  /// The options of the iOS keychain for tokens and IDs: `AfterFirstUnlockThisDeviceOnly`.
  static const IOSOptions iosOptions = IOSOptions(
    accessibility: KeychainAccessibility.first_unlock_this_device,
    synchronizable: false,
  );

  /// The options of the iOS keychain for the database key: `WhenUnlockedThisDeviceOnly`.
  static const IOSOptions iosDatabaseKeyOptions = IOSOptions(
    accessibility: KeychainAccessibility.unlocked_this_device,
    synchronizable: false,
  );

  /// The iOS options of the secret [key]: [iosDatabaseKeyOptions] for the database key of an
  /// instance ([SecureDatabaseKeySource.keyName]), [iosOptions] for every other key.
  ///
  /// Example: `iosOptionsFor('instance/<id>/database_key')` is [iosDatabaseKeyOptions].
  static IOSOptions iosOptionsFor(String key) =>
      key.endsWith('/${SecureDatabaseKeySource.keyName}')
      ? iosDatabaseKeyOptions
      : iosOptions;

  /// The options of the macOS keychain.
  static const MacOsOptions macOsOptions = MacOsOptions(
    accessibility: KeychainAccessibility.first_unlock_this_device,
    synchronizable: false,
    usesDataProtectionKeychain: kReleaseMode,
  );

  /// The keychain service of the secrets of [appId] on iOS and macOS.
  ///
  /// Example: `serviceFor('com.example.chat')` is `com.example.chat.secrets`.
  static String serviceFor(String appId) => '$appId.secrets';

  /// The key of the item that tries the Data Protection keychain; it never holds a secret.
  static const String probeKey = 'app/keychain_probe';

  /// The key of the item in the app scope that records the copy of the old secrets (its value
  /// is the app identity); never a secret and never listed by [keys].
  static const String scopeMarkerKey = 'app/secret_scope';

  /// The key of the item in the app scope that lists the keys of the scope where the store
  /// cannot list them (the login keychain); never listed by [keys].
  static const String indexKey = 'app/secret_index';

  /// The key of the item in the app scope that names the old items still waiting for the first
  /// refresh of their instance: a JSON object from the `instance_id` to the old keys, the old
  /// app keys under ""; never listed by [keys].
  static const String legacyPendingKey = 'app/legacy_pending';

  /// The name of the stored device key scope in an instance's secrets ([DeviceKeyScopes]).
  static const String deviceKeyScopeKey = 'device_key_scope';

  /// The key prefixes of the secrets a build before the app scope wrote.
  static const List<String> legacyPrefixes = ['app/', 'instance/'];

  /// The app keys the move reads by name in the login keychain: the ones a build before the app
  /// scope read at every start, so the keychain gives them to this app as it gave them to that
  /// build; frozen with that build. Not `app/instance`: that build wrote it after each discovery
  /// and read it only when discovery failed, so its item may still trust only the app of an
  /// older bundle identifier and the keychain refuses it
  /// (docs/decisions.d/FIX-macos-migration-denied.md).
  static const List<String> legacyReadAppKeys = [
    'app/server_address',
    'app/update_notice_dismissed',
  ];

  /// The instance keys (after `instance/<instance_id>/`) a build before the app scope wrote,
  /// besides [legacyAuthKeys]; frozen with that build.
  static const Set<String> legacyInstanceKeys = {
    'database_key',
    'app_lock/enabled',
    'push/apns_token',
    'push/fcm_token',
    'onboarding/pending_device',
  };

  /// The keys of a server session (after `instance/<instance_id>/auth/<origin>/`) a build
  /// before the app scope wrote; frozen with that build.
  static const List<String> legacyAuthKeys = ['refresh_token', 'device_id'];

  static const Set<String> _internalKeys = {
    scopeMarkerKey,
    indexKey,
    legacyPendingKey,
    probeKey,
  };

  /// The refresh token of a session under an instance prefix, by the names the session writes
  /// ([SessionSecretKeys]); group 1 is the instance ID.
  static final RegExp _refreshTokenKey = RegExp(
    '^instance/([^/]+)/${RegExp.escape(SessionSecretKeys.root)}/.+/'
    '${RegExp.escape(SessionSecretKeys.refreshTokenName)}\$',
  );

  /// The client release (SemVer) that no longer copies the secrets of a build before the app
  /// scope; docs/spec/15-client-architecture.md 9 names it (client-shell-8).
  static const String legacyMigrationEndsWith = _LegacySecretMigration.endsWith;

  /// The status `errSecMissingEntitlement` of the Security framework.
  static const int missingEntitlementStatus = -34018;

  final FlutterSecureStorage _storage;
  final TargetPlatform? _platform;
  final MacOsOptions _keychainOptions;
  final void Function(String line) _log;
  Future<MacOsOptions>? _chosen;
  bool _downgraded = false;
  late final _KeyIndex _index = _KeyIndex(this);
  late final _LegacySecretMigration _legacy = _LegacySecretMigration(this);
  Future<void> _serial = Future<void>.value();

  bool get _macOS => _platform == TargetPlatform.macOS;
  bool get _apple => _macOS || _platform == TargetPlatform.iOS;

  static void _developerLog(String line) =>
      developer.log(line, name: 'secure_store');

  /// Whether [error] is the answer of the keychain to a process without the keychain
  /// entitlements: `flutter_secure_storage` puts the `OSStatus` into `details`.
  static bool isMissingEntitlement(Object error) =>
      error is PlatformException && error.details == missingEntitlementStatus;

  /// Whether the secrets went to the login keychain because the Data Protection keychain is not
  /// available to this build; false on every other platform.
  Future<bool> get downgraded async {
    await _ready();
    return _downgraded;
  }

  /// Whether the secrets lie in a store every app of the person reaches: the Windows file, the
  /// macOS login keychain (a debug or profile build, or a build without keychain entitlements).
  Future<bool> get sharedStore async => _shared(await _ready());

  bool _shared(MacOsOptions mac) =>
      _platform == TargetPlatform.windows ||
      (_macOS && !mac.usesDataProtectionKeychain);

  /// Whether the store cannot list its items (the login keychain), so [indexKey] lists them.
  bool _indexed(MacOsOptions mac) => _macOS && !mac.usesDataProtectionKeychain;

  /// The macOS options of every call, chosen once before the first call, after the old secrets
  /// were copied into the app scope. A failed choice is not kept, so the next call tries
  /// again; a failed copy is logged and does not fail the call.
  Future<MacOsOptions> _ready() {
    final chosen = _chosen;
    if (chosen != null) return chosen;
    final choice = _choose().then((options) async {
      final adoption = _Adoption();
      try {
        await _legacy.adopt(options, adoption).timeout(legacyDeadline);
      } on TimeoutException {
        adoption.abandoned = true;
        _log(
          'the copy of the secrets of the build before the app scope did not finish '
          'within ${legacyDeadline.inSeconds} s: the app starts without them, the next '
          'start tries again',
        );
      }
      return options;
    });
    _chosen = choice;
    return choice.catchError((Object error) {
      if (identical(_chosen, choice)) _chosen = null;
      throw error;
    });
  }

  Future<MacOsOptions> _choose() async {
    final options = _scoped(_keychainOptions);
    if (!_macOS || !options.usesDataProtectionKeychain) return options;
    try {
      await _storage.write(key: probeKey, value: '1', mOptions: options);
    } on PlatformException catch (error) {
      if (!isMissingEntitlement(error)) rethrow;
      _downgraded = true;
      _log(
        'the Data Protection keychain is not available to this build '
        '(errSecMissingEntitlement, no keychain entitlements): the secrets are kept '
        'in the login keychain',
      );
      return _macOptions(options, options.accountName, dp: false);
    }
    await _storage.delete(key: probeKey, mOptions: options);
    return options;
  }

  MacOsOptions _scoped(MacOsOptions options) => _macOptions(
    options,
    serviceFor(appId),
    dp: options.usesDataProtectionKeychain,
  );

  static MacOsOptions _macOptions(
    MacOsOptions options,
    String? service, {
    required bool dp,
    String? authenticationUI,
  }) => MacOsOptions(
    accountName: service,
    accessibility: options.accessibility,
    synchronizable: options.synchronizable,
    usesDataProtectionKeychain: dp,
    authenticationUIBehavior: authenticationUI,
  );

  /// The iOS options of [key] under [service].
  static IOSOptions _iosOptions(
    String key,
    String service, {
    String? authenticationUI,
  }) {
    final options = iosOptionsFor(key);
    return IOSOptions(
      accountName: service,
      accessibility: options.accessibility,
      synchronizable: options.synchronizable,
      authenticationUIBehavior: authenticationUI,
    );
  }

  String get _prefix => _apple ? '' : '$appId/';

  /// Runs [step] after every earlier one, so the read-modify-write of [indexKey] and
  /// [legacyPendingKey] never interleaves.
  Future<T> _serialized<T>(Future<T> Function() step) {
    final result = _serial.then((_) => step());
    _serial = result.then<void>((_) {}, onError: (Object _) {});
    return result;
  }

  /// Whether [key] of the backend is the refresh token of a session of an instance.
  @visibleForTesting
  static bool isRefreshToken(String key) => _refreshTokenKey.hasMatch(key);

  Future<String?> _read(String key, MacOsOptions mac) => _storage.read(
    key: '$_prefix$key',
    iOptions: _iosOptions(key, serviceFor(appId)),
    mOptions: mac,
  );

  Future<void> _write(String key, String value, MacOsOptions mac) =>
      _storage.write(
        key: '$_prefix$key',
        value: value,
        iOptions: _iosOptions(key, serviceFor(appId)),
        mOptions: mac,
      );

  Future<void> _remove(String key, MacOsOptions mac) => _storage.delete(
    key: '$_prefix$key',
    iOptions: _iosOptions(key, serviceFor(appId)),
    mOptions: mac,
  );

  /// Writes [key] and lists it in [indexKey] where the store needs the index.
  Future<void> _put(String key, String value, MacOsOptions mac) async {
    await _write(key, value, mac);
    if (!_indexed(mac) || _internalKeys.contains(key)) return;
    await _index.add(key, mac);
  }

  /// Every key of the app scope without the prefix and without the internal items.
  Future<Set<String>> _scopedKeys(MacOsOptions mac) async {
    if (_indexed(mac)) return _index.keys(mac);
    final all = await _storage.readAll(
      iOptions: _iosOptions('', serviceFor(appId)),
      mOptions: mac,
    );
    final prefix = _prefix;
    return {
      for (final key in all.keys)
        if (key.startsWith(prefix)) key.substring(prefix.length),
    }..removeAll(_internalKeys);
  }

  /// Runs [call] with [callDeadline]; a call the platform store does not answer in time fails
  /// with a [TimeoutException] and is logged.
  Future<T> _bounded<T>(
    String what,
    Future<T> Function() call,
  ) => call().timeout(
    callDeadline,
    onTimeout: () {
      _log(
        'the keychain did not answer $what within ${callDeadline.inSeconds} s: '
        'the call fails instead of holding the app',
      );
      throw TimeoutException('secure store $what', callDeadline);
    },
  );

  @override
  Future<String?> read(String key) =>
      _bounded('read', () async => _read(key, await _ready()));

  @override
  Future<void> write(String key, String value) => _bounded('write', () async {
    final mac = await _ready();
    await _put(key, value, mac);
    final refreshed = _refreshTokenKey.firstMatch(key)?.group(1);
    if (refreshed != null) await _legacy.retire(refreshed, mac);
  });

  @override
  Future<void> delete(String key) => _bounded('delete', () async {
    final mac = await _ready();
    await _remove(key, mac);
    if (_indexed(mac)) await _index.remove(key, mac);
  });

  @override
  Future<Set<String>> keys() =>
      _bounded('keys', () async => _scopedKeys(await _ready()));
}

/// The list of the keys of the app scope in the item [FlutterSecureBackend.indexKey], for the
/// store that cannot list its items (the login keychain): loaded once, then kept in memory; each
/// change is written back at once, after every earlier change of the backend
/// ([FlutterSecureBackend._serialized]).
final class _KeyIndex {
  _KeyIndex(this._store);

  final FlutterSecureBackend _store;
  Set<String>? _keys;

  /// A copy of the listed keys.
  Future<Set<String>> keys(MacOsOptions mac) =>
      _store._serialized(() async => {...await _load(mac)});

  /// Lists [key].
  Future<void> add(String key, MacOsOptions mac) =>
      _store._serialized(() async {
        final keys = await _load(mac);
        if (keys.add(key)) await _save(keys, mac);
      });

  /// Drops [key] from the list.
  Future<void> remove(String key, MacOsOptions mac) =>
      _store._serialized(() async {
        final keys = await _load(mac);
        if (keys.remove(key)) await _save(keys, mac);
      });

  Future<Set<String>> _load(MacOsOptions mac) async {
    final known = _keys;
    if (known != null) return known;
    final raw = await _store._read(FlutterSecureBackend.indexKey, mac);
    final decoded = raw == null ? null : jsonDecode(raw);
    return _keys = {if (decoded is List) ...decoded.whereType<String>()};
  }

  Future<void> _save(Set<String> keys, MacOsOptions mac) => _store._write(
    FlutterSecureBackend.indexKey,
    jsonEncode(keys.toList()..sort()),
    mac,
  );
}

/// The answer of [LegacyKeychain.read]: the `OSStatus` of the Security framework and the value
/// (only with [LegacyKeychain.success]).
typedef LegacyKeychainRead = ({int status, String? value});

/// The old items of the macOS login keychain, read and deleted without any user interaction
/// (docs/decisions.d/FIX-macos-legacy-keychain-prompt.md).
///
/// The login keychain guards each item with an access list of the apps it trusts; a read by any
/// other app shows a dialog and waits for it, and `kSecUseAuthenticationUI` does not stop that
/// dialog (measured, macos/LegacyKeychainTests). The runner's `LegacyKeychain` turns the user
/// interaction of the keychain off around the call (`SecKeychainSetUserInteractionAllowed`), so
/// such an item answers `errSecAuthFailed` (-25293) at once.
abstract interface class LegacyKeychain {
  /// `errSecSuccess`.
  static const int success = 0;

  /// `errSecItemNotFound`.
  static const int itemNotFound = -25300;

  /// `errSecInteractionNotAllowed`: also the answer of a locked keychain or a locked device,
  /// so the move tries again at the next start instead of marking the old secrets lost.
  static const int interactionNotAllowed = -25308;

  /// The answers of an item the keychain does not give out without the person:
  /// `errSecAuthFailed` (an access list without this app, user interaction off),
  /// `errSecInteractionNotAllowed`, `errSecNoAccessForItem`, `errSecUserCanceled`,
  /// `errSecInvalidOwnerEdit` (a delete the access list refuses).
  static const Set<int> deniedStatuses = {
    -25293,
    interactionNotAllowed,
    -25243,
    -128,
    -25244,
  };

  /// Reads the item [account] of the generic password service [service].
  Future<LegacyKeychainRead> read(String service, String account);

  /// Deletes the item [account] of [service]; the `OSStatus`.
  Future<int> delete(String service, String account);
}

/// [LegacyKeychain] over the channel `bothy/legacy_keychain` of the macOS runner
/// (macos/Runner/LegacyKeychain.swift).
final class MethodChannelLegacyKeychain implements LegacyKeychain {
  /// Creates the reader on the runner's channel.
  const MethodChannelLegacyKeychain();

  static const MethodChannel _channel = MethodChannel('bothy/legacy_keychain');

  @override
  Future<LegacyKeychainRead> read(String service, String account) async {
    final answer = await _channel.invokeMapMethod<String, Object?>('read', {
      'service': service,
      'account': account,
    });
    return (
      status: answer?['status'] as int? ?? LegacyKeychain.itemNotFound,
      value: answer?['value'] as String?,
    );
  }

  @override
  Future<int> delete(String service, String account) async =>
      await _channel.invokeMethod<int>('delete', {
        'service': service,
        'account': account,
      }) ??
      LegacyKeychain.itemNotFound;
}

/// The [SecretStore] of one instance: every key is prefixed with the instance ID, so the
/// secrets of an instance can be deleted together ([deleteAll]) and two instances never share
/// a key.
///
/// [deleteAll] ends the store: the account ended on the device, and a [write] after it stores
/// nothing. The services of an account hold one store, so the answer of a request that was
/// under way when the account ended (a profile, a refreshed token) cannot put an item back
/// (R-SY-14). The next login composes its services, and with them its store, anew.
///
/// Example:
/// ```dart
/// final secrets = InstanceSecrets(backend, instanceId);
/// await secrets.write('device_id', id); // stored as '<instanceId>/device_id'
/// ```
final class InstanceSecrets implements SecretStore {
  /// Creates the store of [instanceId] on [backend].
  InstanceSecrets(this._backend, this.instanceId);

  final SecureBackend _backend;

  /// The `instance_id` of discovery.
  final String instanceId;

  /// Whether [deleteAll] began.
  bool _ended = false;

  /// The writes the backend has not answered yet.
  final Set<Future<void>> _writing = {};

  String get _prefix => 'instance/$instanceId/';

  @override
  Future<String?> read(String key) => _backend.read('$_prefix$key');

  /// Stores [value] under [key]; nothing once [deleteAll] began.
  @override
  Future<void> write(String key, String value) async {
    if (_ended) return;
    final writing = _backend.write('$_prefix$key', value);
    _writing.add(writing);
    try {
      await writing;
    } finally {
      _writing.remove(writing);
    }
  }

  @override
  Future<void> delete(String key) => _backend.delete('$_prefix$key');

  /// Whether this instance has no secret yet.
  Future<bool> isEmpty() async =>
      !(await _backend.keys()).any((key) => key.startsWith(_prefix));

  /// Deletes every secret of this instance: tokens, device ID and database key (R-SY-14).
  /// From this call on [write] stores nothing; a write the backend has not answered yet is
  /// waited for, so its item is deleted with the others.
  Future<void> deleteAll() => deleteAllExcept((_) => false);

  /// [deleteAll] that keeps the secrets whose key (without the instance prefix) [keep] names:
  /// after an expired session the device ID and the record of the device keys stay, so the
  /// next login is the same device (AUD-PKG-R2-owner-server).
  Future<void> deleteAllExcept(bool Function(String key) keep) async {
    _ended = true;
    for (final writing in _writing.toList()) {
      try {
        await writing;
      } on Object {
        // The caller of the write gets its failure.
      }
    }
    for (final key in await _backend.keys()) {
      if (key.startsWith(_prefix) && !keep(key.substring(_prefix.length))) {
        await _backend.delete(key);
      }
    }
  }
}

/// The [DatabaseKeySource] of an instance: 32 random bytes from `Random.secure()`, created at
/// the first start and kept in the secret store (15 6.3).
///
/// The key is created only while the database file [database] does not exist
/// (docs/decisions.d/FIX-client-db-key.md): a stored file was encrypted with a key that a new
/// one never replaces, so a missing key then throws [LocalStoreKeyError] with
/// [LocalStoreKeyReason.keyMissing] and stores nothing. A read the secret store refuses (the
/// iOS keychain of a locked device answers `errSecInteractionNotAllowed`, a timeout) is thrown
/// as it is and never read as "not found". Every path logs a fixed reason code, never the key.
final class SecureDatabaseKeySource implements DatabaseKeySource {
  /// Creates the source over [secrets] for the database file [database]; [random] replaces
  /// the secure source in tests, [log] the developer log.
  SecureDatabaseKeySource(
    this._secrets, {
    required this.database,
    Random? random,
    void Function(String line)? log,
  }) : _random = random ?? Random.secure(),
       _log = log ?? _developerLog;

  /// The key name of the database key in the instance's secrets.
  static const String keyName = 'database_key';

  /// The database file the key belongs to.
  final File database;

  final SecretStore _secrets;
  final Random _random;
  final void Function(String line) _log;

  static void _developerLog(String line) =>
      developer.log(line, name: 'database_key');

  @override
  Future<Uint8List> obtainKey() async {
    final String? stored;
    try {
      stored = await _secrets.read(keyName);
    } on Object catch (error) {
      // The type and a numeric keychain status only (`errSecInteractionNotAllowed` is -25308);
      // Android puts a stack trace into `details`, which stays out of the log.
      final details = error is PlatformException ? error.details : null;
      final status = details is int ? ' $details' : '';
      _log('db_key.read_failed: ${error.runtimeType}$status');
      rethrow;
    }
    if (stored != null) return base64Decode(stored);
    if (await _databaseExists()) {
      _log('db_key.missing_with_database: no new key is created');
      throw const LocalStoreKeyError(LocalStoreKeyReason.keyMissing);
    }
    final key = Uint8List.fromList(
      List<int>.generate(databaseKeyBytes, (_) => _random.nextInt(256)),
    );
    await _secrets.write(keyName, base64Encode(key));
    _log('db_key.created');
    return key;
  }

  /// Whether anything lies at the path of [database] or its `-wal` and `-shm` files. A failed
  /// `stat` also answers "not found", so absence is only taken from a listing of the folder;
  /// a folder that cannot be listed throws (a [FileSystemException]) instead of answering
  /// "absent". A missing folder holds no database.
  Future<bool> _databaseExists() async {
    final names = {
      for (final suffix in ['', '-wal', '-shm']) '${database.path}$suffix',
    };
    for (final path in names) {
      final type = await FileSystemEntity.type(path, followLinks: false);
      if (type != FileSystemEntityType.notFound) return true;
    }
    try {
      await for (final entry in database.parent.list(followLinks: false)) {
        if (names.contains(entry.path)) return true;
      }
    } on PathNotFoundException {
      return false;
    }
    return false;
  }
}

/// What the app remembers outside every instance: the server address (01 5.6, B13), the
/// public description of its instance (name, accent, login methods), the dismissed update
/// notice, a version refusal and the entry of an unfinished wipe; no secret.
final class AppPreferences {
  /// Creates the preferences on [backend].
  AppPreferences(this._backend);

  static const String _serverAddressKey = 'app/server_address';

  final SecureBackend _backend;

  /// The address of the last instance E1 connected to, or null.
  Future<Uri?> serverAddress() async {
    final value = await _backend.read(_serverAddressKey);
    return value == null ? null : Uri.tryParse(value);
  }

  /// Remembers [address].
  Future<void> setServerAddress(Uri address) =>
      _backend.write(_serverAddressKey, address.toString());

  static const String _instanceKey = 'app/instance';

  /// The public description of the last instance discovery found, as JSON, or null: lets a
  /// signed-in app start without network (docs/DECISIONS.md D-M4-18-13).
  Future<String?> instanceJson() => _backend.read(_instanceKey);

  /// Remembers the description of the instance.
  Future<void> setInstanceJson(String json) =>
      _backend.write(_instanceKey, json);

  static const String _refusedMinVersionKey = 'app/refused_min_version';

  /// The minimum version an instance required when it last refused this build as too old
  /// (18 9 item 2), or null. While it is set the app asks the instance before it opens a
  /// stored session at its start.
  Future<String?> refusedMinVersion() => _backend.read(_refusedMinVersionKey);

  /// Remembers [minVersion] of a refusal, or forgets it for null.
  Future<void> setRefusedMinVersion(String? minVersion) => minVersion == null
      ? _backend.delete(_refusedMinVersionKey)
      : _backend.write(_refusedMinVersionKey, minVersion);

  static const String _unfinishedWipeKey = 'app/unfinished_wipe';

  /// What an incomplete wipe left to delete, as JSON (`UnfinishedWipe` of the app), or null.
  /// Not an instance secret, so the wipe itself never deletes it (R-SY-14).
  Future<String?> unfinishedWipe() => _backend.read(_unfinishedWipeKey);

  /// Remembers [json] as the unfinished wipe, or forgets the entry for null.
  Future<void> setUnfinishedWipe(String? json) => json == null
      ? _backend.delete(_unfinishedWipeKey)
      : _backend.write(_unfinishedWipeKey, json);

  static const String _updateNoticeKey = 'app/update_notice_dismissed';

  /// The recommended version whose notice the person dismissed, or null (brief M7-13
  /// requirement 14: once per version).
  Future<String?> dismissedUpdateNotice() => _backend.read(_updateNoticeKey);

  /// Remembers that the notice for [version] was dismissed.
  Future<void> setDismissedUpdateNotice(String version) =>
      _backend.write(_updateNoticeKey, version);
}
