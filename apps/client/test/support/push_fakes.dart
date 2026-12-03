// SPDX-License-Identifier: Apache-2.0

// Fakes of push (briefs M5-04 and M5-05): the Pigeon hosts of the iOS, macOS and Android
// runners and the REST operations of a push registration.

// The fake implements the generated host API, whose fields carry Pigeon's names.
// ignore_for_file: non_constant_identifier_names

import 'package:client/platform/push_android.dart';
import 'package:client/platform/push_apple.dart';
import 'package:flutter/services.dart';

/// The instance of the push tests.
const String instance = '0192a000-0000-7000-8000-00000000c0de';

/// The runner's push host in memory: the shared keychain, the App Group values and the
/// permission the test sets.
class FakePushHost implements PushAppleHostApi {
  bool available = true;
  bool authorized = false;
  bool grant = true;
  String token = 'aa11';
  int permissionRequests = 0;

  /// How often the app read the APNs token (once per registration attempt).
  int tokenReads = 0;
  final Map<String, PushRegistrationRecord> keychain = {};
  final List<String> settings = [];
  PushDisplayCounters counters = PushDisplayCounters(
    bucketBounds: [0.5, 1, 10],
    bucketCounts: [0, 0, 0],
    placeholders: 0,
  );
  List<PushTap> pending = [];

  @override
  BinaryMessenger? get pigeonVar_binaryMessenger => null;

  @override
  String get pigeonVar_messageChannelSuffix => '';

  @override
  Future<bool> isAvailable() async => available;

  @override
  Future<String> environment() async => 'sandbox';

  @override
  Future<String> appId() async => 'com.example.chat';

  @override
  Future<bool> isAuthorized() async => authorized;

  @override
  Future<bool> requestAuthorization() async {
    permissionRequests++;
    authorized = grant;
    return grant;
  }

  @override
  Future<String> deviceToken() async {
    tokenReads++;
    return token;
  }

  @override
  Future<void> saveRegistration(PushRegistrationRecord record) async =>
      keychain[record.instanceId] = record;

  @override
  Future<String?> registrationId(String instanceId) async =>
      keychain[instanceId]?.registrationId;

  @override
  Future<void> deleteRegistration(String instanceId) async {
    keychain.remove(instanceId);
    settings.add('deleted $instanceId');
  }

  @override
  Future<void> writeSettings(
    String instanceId,
    String previewMode,
    int fetchTimeoutMillis,
  ) async => settings.add('$instanceId $previewMode $fetchTimeoutMillis');

  @override
  Future<PushDisplayCounters> takeDisplayCounters() async {
    final taken = counters;
    counters = PushDisplayCounters(
      bucketBounds: taken.bucketBounds,
      bucketCounts: [0, 0, 0],
      placeholders: 0,
    );
    return taken;
  }

  @override
  Future<List<PushTap>> takePendingTaps() async {
    final taken = pending;
    pending = [];
    return taken;
  }

  /// The nids of the hints the app reported as shown (13 4.7).
  final List<String> shownHints = [];

  @override
  Future<void> hintShown(String nid) async => shownHints.add(nid);
}

/// `registerPush` and `unregisterPush` that record their calls, and the server's state of each
/// registration (active unless the test sets another).
class FakeRegistrations implements PushRegistrations {
  final List<String> calls = [];
  int next = 0;

  /// What `registerPush` throws when set.
  Object? failure;

  /// The server's state of a registration ID; an ID not in it is active.
  final Map<String, PushRegistrationState> states = {};

  /// The registration IDs whose state was read, in order.
  final List<String> stateReads = [];

  @override
  Future<PushRegistrationState> state(String registrationId) async {
    stateReads.add(registrationId);
    return states[registrationId] ?? const PushRegistrationState.active();
  }

  @override
  Future<RegisteredPush> register({
    required String provider,
    required String token,
    required String appId,
    String? environment,
  }) async {
    final failure = this.failure;
    if (failure != null) throw failure;
    next++;
    calls.add(
      provider == 'apns'
          ? 'register $token $environment $appId'
          : 'register $provider $token $appId',
    );
    return RegisteredPush(
      id: 'reg-$next',
      previewToken: 'bothy_pvw_EXAMPLE$next',
    );
  }

  @override
  Future<void> unregister(String registrationId) async =>
      calls.add('unregister $registrationId');
}

/// The Android runner's push host in memory: the encrypted store of the push service, the
/// settings it reads and the permission the test sets.
class FakeAndroidPushHost implements PushAndroidHostApi {
  bool available = true;
  bool authorized = false;
  bool grant = true;
  String fcmToken = 'fcm-token-1';
  int permissionRequests = 0;
  final Map<String, AndroidPushRegistration> store = {};
  final List<String> settings = [];
  AndroidPushCounters counters = AndroidPushCounters(
    bucketBounds: [0.5, 1, 10],
    bucketCounts: [0, 0, 0],
    placeholders: 0,
  );
  List<AndroidPushTap> pending = [];

  @override
  BinaryMessenger? get pigeonVar_binaryMessenger => null;

  @override
  String get pigeonVar_messageChannelSuffix => '';

  @override
  Future<bool> isAvailable() async => available;

  @override
  Future<String> appId() async => 'com.example.chat';

  @override
  Future<bool> isAuthorized() async => authorized;

  @override
  Future<bool> requestAuthorization() async {
    permissionRequests++;
    authorized = grant;
    return grant;
  }

  @override
  Future<String> token() async => fcmToken;

  @override
  Future<void> saveRegistration(AndroidPushRegistration registration) async =>
      store[registration.instanceId] = registration;

  @override
  Future<String?> registrationId(String instanceId) async =>
      store[instanceId]?.registrationId;

  @override
  Future<void> deleteRegistration(String instanceId) async {
    store.remove(instanceId);
    settings.add('deleted $instanceId');
  }

  @override
  Future<void> writeSettings(
    String instanceId,
    String previewMode,
    int fetchTimeoutMillis,
  ) async => settings.add('$instanceId $previewMode $fetchTimeoutMillis');

  @override
  Future<AndroidPushCounters> takeDisplayCounters() async {
    final taken = counters;
    counters = AndroidPushCounters(
      bucketBounds: taken.bucketBounds,
      bucketCounts: [0, 0, 0],
      placeholders: 0,
    );
    return taken;
  }

  @override
  Future<List<AndroidPushTap>> takePendingTaps() async {
    final taken = pending;
    pending = [];
    return taken;
  }

  /// The nids of the hints the app reported as shown (13 4.7).
  final List<String> shownHints = [];

  @override
  Future<void> hintShown(String nid) async => shownHints.add(nid);
}
