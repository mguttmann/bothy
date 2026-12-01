// SPDX-License-Identifier: Apache-2.0

part of 'secure_store.dart';

/// The copy of the secrets of a build before the app scope into it, and the removal of the old
/// items after the first refresh of their instance (docs/decisions.d/
/// FIX-secure-store-migration.md, FIX-macos-legacy-keychain-prompt.md,
/// FIX-macos-migration-denied.md; the rules are in the comment of [FlutterSecureBackend]).
///
/// It has a fixed end (client-shell-8): the builds before the app scope were builds before the
/// first release, so the client release [endsWith] no longer carries this class. That release
/// deletes this file, its calls in [FlutterSecureBackend] (`_ready` and `write`), the legacy
/// constants of the backend, [LegacyKeychain] with the `bothy/legacy_keychain` channel of the
/// macOS runner, and their tests; a build before the scope that updates straight to it signs in
/// again through enrollment.
final class _LegacySecretMigration {
  _LegacySecretMigration(this._store);

  /// The client version (SemVer) from which the migration is dropped.
  static const String endsWith = '1.0.0';

  final FlutterSecureBackend _store;

  /// Whether [FlutterSecureBackend.legacyPendingKey] was found empty, so no refresh needs to
  /// look again.
  bool _pendingChecked = false;

  /// The macOS options of the old place: the old service in the keychain of this build, never
  /// with a dialog.
  MacOsOptions _legacyMac(MacOsOptions scoped) =>
      FlutterSecureBackend._macOptions(
        scoped,
        AppleOptions.defaultAccountName,
        dp: scoped.usesDataProtectionKeychain,
        authenticationUI: FlutterSecureBackend.noAuthenticationUI,
      );

  /// The iOS options of the old item [key]: the old service, never with a dialog.
  static IOSOptions _legacyIos(String key) => FlutterSecureBackend._iosOptions(
    key,
    AppleOptions.defaultAccountName,
    authenticationUI: FlutterSecureBackend.noAuthenticationUI,
  );

  /// Copies the secrets of a build before the app scope into it (see [FlutterSecureBackend]);
  /// never throws. Writes nothing once [adoption] is abandoned.
  ///
  /// The marker [FlutterSecureBackend.scopeMarkerKey] ends the move only while the scope holds
  /// a session; a marker without one (a move that took nothing, a person who signed out) does
  /// not stop a retry (docs/decisions.d/FIX-macos-migration-denied.md). In a shared store the
  /// move is done per own instance: one whose session is not in the scope yet is still tried,
  /// marker or not.
  Future<void> adopt(MacOsOptions scoped, _Adoption adoption) async {
    try {
      final marked =
          await _store._read(FlutterSecureBackend.scopeMarkerKey, scoped) !=
          null;
      final current = await _store._scopedKeys(scoped);
      final shared = _store._shared(scoped);
      if (marked &&
          !shared &&
          current.any(FlutterSecureBackend.isRefreshToken)) {
        return;
      }
      final Set<String>? own = shared
          ? await (_store.localInstances?.call() ?? Future.value(<String>{}))
          : null;
      final refused = own == null || own.isNotEmpty
          ? await _copyLegacy(scoped, own, current, adoption)
          : const <String, int>{};
      if (refused.isNotEmpty) {
        _store._log(
          'the keychain refuses ${refused.length} old secrets without a dialog '
          '(${[for (final MapEntry(:key, :value) in refused.entries) '$key: status $value'].join(', ')}); '
          'they stay at the old place, an instance with a refused secret starts without '
          'its old secrets, the next start tries again',
        );
        return;
      }
      if (adoption.abandoned || marked) return;
      await _store._write(
        FlutterSecureBackend.scopeMarkerKey,
        _store.appId,
        scoped,
      );
    } on Object catch (error) {
      _store._log(
        'the secrets of the build before the app scope were not copied ($error): '
        'the app starts without them, the next start tries again',
      );
    }
  }

  /// Whether the scope keys [current] hold a session of [instanceId] (a refresh token).
  static bool _settled(String instanceId, Set<String> current) => current.any(
    (key) =>
        FlutterSecureBackend._refreshTokenKey.firstMatch(key)?.group(1) ==
        instanceId,
  );

  /// Copies the old secrets of the instances in [own] (null: every instance) that have no
  /// session in the scope ([current]) yet; an old value replaces what a failed earlier move left
  /// in the scope. An instance with a refused old item is not copied at all (no half session).
  /// Returns the refused items with their status; empty when nothing was refused.
  Future<Map<String, int>> _copyLegacy(
    MacOsOptions scoped,
    Set<String>? own,
    Set<String> current,
    _Adoption adoption,
  ) async {
    final open = own?.where((id) => !_settled(id, current)).toSet();
    if (open != null && open.isEmpty) return const {};
    final (:items, :refused) = await _legacyItems(_legacyMac(scoped), open);
    if (items.isEmpty || adoption.abandoned) return refused;
    final blocked = {for (final key in refused.keys) _instanceOf(key)};
    final pending = <String, List<String>>{};
    for (final key in items.keys) {
      final id = _instanceOf(key);
      if (id == null || blocked.contains(id)) continue;
      if (own != null && !own.contains(id)) continue;
      if (_settled(id, current)) continue;
      (pending[id] ??= []).add(key);
    }
    final appKeys = [
      for (final key in items.keys)
        if (key.startsWith('app/') &&
            !FlutterSecureBackend._internalKeys.contains(key))
          key,
    ];
    final remembered =
        _instanceIdOf(items['app/instance']) ??
        _sessionUnder(items, items['app/server_address']);
    if (own == null || (remembered != null && own.contains(remembered))) {
      // With the session of the remembered instance its server goes along; otherwise only what
      // the scope does not have yet.
      final withSession = remembered != null && pending.containsKey(remembered);
      final take = [
        for (final key in appKeys)
          if (withSession || !current.contains(key)) key,
      ];
      if (take.isNotEmpty) pending[''] = take;
    }
    if (pending.isEmpty) return refused;
    var copied = 0;
    for (final key in pending.values.expand((keys) => keys)) {
      if (adoption.abandoned) return refused;
      await _store._put(key, items[key]!, scoped);
      copied++;
    }
    if (_store._shared(scoped)) {
      for (final id in pending.keys.where((id) => id.isNotEmpty)) {
        if (adoption.abandoned) return refused;
        await _store._put(
          'instance/$id/${FlutterSecureBackend.deviceKeyScopeKey}',
          id,
          scoped,
        );
      }
    }
    if (adoption.abandoned) return refused;
    final earlier =
        _jsonMap(
          await _store._read(FlutterSecureBackend.legacyPendingKey, scoped),
        ) ??
        {};
    await _store._write(
      FlutterSecureBackend.legacyPendingKey,
      jsonEncode({...earlier, ...pending}),
      scoped,
    );
    _store._log(
      'copied $copied secrets of the build before the app scope into the scope of '
      '${_store.appId} (instances ${pending.keys.where((id) => id.isNotEmpty).join(', ')}); '
      'the old items stay until the first refresh',
    );
    return refused;
  }

  /// The instance with an old session under the origin of [address] in [items], or null: the
  /// owner of the remembered server where `app/instance` was not read.
  static String? _sessionUnder(Map<String, String> items, String? address) {
    final uri = address == null ? null : Uri.tryParse(address);
    if (uri == null || !uri.hasAuthority) return null;
    final origin = uri.origin;
    for (final key in items.keys) {
      final match = FlutterSecureBackend._refreshTokenKey.firstMatch(key);
      if (match != null && key.contains('/auth/$origin/')) {
        return match.group(1);
      }
    }
    return null;
  }

  /// The secrets a build before the app scope left, under
  /// [FlutterSecureBackend.legacyPrefixes], and the items the store refused with their status:
  /// listed where the store can list them, else read by their names for the instances in
  /// [own].
  Future<({Map<String, String> items, Map<String, int> refused})> _legacyItems(
    MacOsOptions legacyMac,
    Set<String>? own,
  ) async {
    if (_store._indexed(legacyMac)) return _legacyByName(own ?? const {});
    final Map<String, String> all;
    try {
      all = await _store._storage.readAll(
        iOptions: _store._apple ? _legacyIos('') : null,
        mOptions: legacyMac,
      );
    } on PlatformException catch (error) {
      final status = error.details;
      if (status is int && LegacyKeychain.deniedStatuses.contains(status)) {
        return (items: <String, String>{}, refused: {'the old items': status});
      }
      rethrow;
    }
    return (
      items: {
        for (final MapEntry(:key, :value) in all.entries)
          if (FlutterSecureBackend.legacyPrefixes.any(key.startsWith) &&
              !FlutterSecureBackend._internalKeys.contains(key))
            key: value,
      },
      refused: const <String, int>{},
    );
  }

  /// The old secrets of the instances [ids] in the login keychain, read by their names without
  /// a dialog ([LegacyKeychain]) and only those the build before the scope read at every start:
  /// [FlutterSecureBackend.legacyReadAppKeys], the instance keys and the session keys under the
  /// origin of the remembered server address. An item the keychain does not give out is
  /// returned in `refused` with its status, never thrown.
  Future<({Map<String, String> items, Map<String, int> refused})> _legacyByName(
    Set<String> ids,
  ) async {
    final found = <String, String>{};
    final refused = <String, int>{};
    Future<void> take(String key) async {
      final (:status, :value) = await _store.legacyKeychain.read(
        AppleOptions.defaultAccountName,
        key,
      );
      if (status == LegacyKeychain.itemNotFound) return;
      if (status == LegacyKeychain.success && value != null) {
        found[key] = value;
      } else {
        refused[key] = status;
      }
    }

    for (final key in FlutterSecureBackend.legacyReadAppKeys) {
      await take(key);
    }
    final address = found['app/server_address'];
    final uri = address == null ? null : Uri.tryParse(address);
    final origin = uri != null && uri.hasAuthority ? uri.origin : null;
    for (final id in ids) {
      for (final name in FlutterSecureBackend.legacyInstanceKeys) {
        await take('instance/$id/$name');
      }
      if (origin == null) continue;
      for (final name in FlutterSecureBackend.legacyAuthKeys) {
        await take('instance/$id/auth/$origin/$name');
      }
    }
    return (items: found, refused: refused);
  }

  static String? _instanceOf(String key) {
    if (!key.startsWith('instance/')) return null;
    final rest = key.substring('instance/'.length);
    final slash = rest.indexOf('/');
    return slash <= 0 ? null : rest.substring(0, slash);
  }

  static Map<Object?, Object?>? _jsonMap(String? json) {
    if (json == null) return null;
    try {
      final decoded = jsonDecode(json);
      return decoded is Map ? decoded : null;
    } on FormatException {
      return null;
    }
  }

  static String? _instanceIdOf(String? instanceJson) {
    final id = _jsonMap(instanceJson)?['instance_id'];
    return id is String ? id : null;
  }

  /// Deletes the old items of [instanceId] after its first successful refresh (see
  /// [FlutterSecureBackend]), and the old app keys with the last instance; never throws.
  Future<void> retire(
    String instanceId,
    MacOsOptions scoped,
  ) => _store._serialized(() async {
    if (_pendingChecked) return;
    try {
      final pending = _jsonMap(
        await _store._read(FlutterSecureBackend.legacyPendingKey, scoped),
      );
      if (pending == null) {
        _pendingChecked = true;
        return;
      }
      final keys = pending.remove(instanceId);
      if (keys is! List) return;
      final last = !pending.keys.any((id) => id != '');
      final appKeys = last ? pending.remove('') : null;
      final drop = [...keys, if (appKeys is List) ...appKeys];
      final legacyMac = _legacyMac(scoped);
      for (final key in drop.whereType<String>()) {
        if (_store._indexed(legacyMac)) {
          final status = await _store.legacyKeychain.delete(
            AppleOptions.defaultAccountName,
            key,
          );
          if (status != LegacyKeychain.success &&
              status != LegacyKeychain.itemNotFound) {
            throw StateError('the old item $key answered status $status');
          }
          continue;
        }
        await _store._storage.delete(
          key: key,
          iOptions: _store._apple ? _legacyIos(key) : null,
          mOptions: legacyMac,
        );
      }
      if (pending.isEmpty) {
        await _store._remove(FlutterSecureBackend.legacyPendingKey, scoped);
        _pendingChecked = true;
      } else {
        await _store._write(
          FlutterSecureBackend.legacyPendingKey,
          jsonEncode(pending),
          scoped,
        );
      }
      _store._log(
        'removed ${drop.length} old secrets of instance $instanceId after its '
        'first refresh',
      );
    } on Object catch (error) {
      _store._log(
        'the old secrets of instance $instanceId were not removed ($error): '
        'the next refresh tries again',
      );
    }
  });
}

/// One copy of the old secrets; [abandoned] once the start stopped waiting for it.
final class _Adoption {
  bool abandoned = false;
}
