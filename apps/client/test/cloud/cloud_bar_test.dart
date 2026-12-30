// SPDX-License-Identifier: Apache-2.0

// CA-25: the display in the menu bar and the notification area while it runs (28 21.9): only when
// turned on, for an owner with the area Cloud on a desktop; it reads with the window closed,
// does what the panel asks for, and leaves the app as before when it ends.

import 'dart:async';
import 'dart:io';

import 'package:api_client/api_client.dart' show CloudSessionState;
import 'package:client/app/providers/ports.dart';
import 'package:client/cloud/cloud_bar.dart';
import 'package:client/cloud/cloud_bar_view.dart';
import 'package:client/cloud/providers.dart';
import 'package:client/desktop/providers.dart';
import 'package:client/desktop/tray.dart';
import 'package:client/desktop/window_behavior.dart';
import 'package:client/settings/settings_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/desktop_fakes.dart';
import '../support/fakes.dart';
import 'support.dart';

/// The stored switch without a login.
class _Setting extends CloudBarSetting {
  _Setting(this.on);

  final bool on;

  @override
  Future<bool> build() async => on;

  @override
  Future<void> set(bool on) async => state = AsyncData(on);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  late FakeWindow window;
  late FakeTray tray;
  late FakeTrayPanel panel;
  late MemoryCloud cloud;
  late ProviderContainer c;

  /// Lets the drawing of the icon, which is real work, and everything after it finish.
  Future<void> settle() async {
    for (var i = 0; i < 10; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 5));
      await pumpEventQueue();
    }
  }

  Future<void> start({
    String platform = 'macos',
    bool on = true,
    bool available = true,
    Object? trayFailure,
  }) async {
    window = FakeWindow();
    tray = FakeTray()..failure = trayFailure;
    panel = FakeTrayPanel();
    cloud = busyCloud()
      ..sessionList = [session(1, CloudSessionState.working, thread: chatA)];
    c = ProviderContainer(
      overrides: [
        appPortsProvider.overrideWithValue(
          testPorts(
            dataRoot: Directory.systemTemp,
            clock: TestClock(cloudNow),
            platform: platform,
            window: window,
            tray: tray,
            trayPanel: panel,
          ),
        ),
        personTimeZoneProvider.overrideWithValue('UTC'),
        cloudPortProvider.overrideWithValue(cloud),
        cloudAvailableProvider.overrideWith((ref) async => available),
        cloudBarSettingProvider.overrideWith(() => _Setting(on)),
      ],
    );
    addTearDown(c.dispose);
    c.listen(cloudBarProvider, (_, _) {});
    await c.read(desktopShellProvider.future);
    await settle();
  }

  CloudBarView shown() => CloudBarView.decode(panel.views.last);

  test(
    'macOS: the item with name and percentages, and the close hides',
    () async {
      await start();
      final status = tray.statuses.last!;
      expect(status.title, 'Account A 42% 81%');
      expect(status.icon, isNotEmpty);
      expect(c.read(cloudBarProvider)!.view!.level, CloudBarLevel.near);
      expect(window.calls.last, 'start preventClose=true');
      window.send(DesktopWindowEvent.close);
      await settle();
      expect(window.calls, contains('hide'));
      c.dispose();
      await settle();
    },
  );

  test('Windows: the number is in the icon, not beside it', () async {
    await start(platform: 'windows');
    expect(tray.statuses.last!.title, isNull);
    expect(tray.statuses.last!.tooltip, startsWith('Account A\n'));
    c.dispose();
    await settle();
    expect(
      window.calls.where((x) => x == 'start preventClose=false'),
      isEmpty,
      reason: 'Windows hides on close with and without the display',
    );
  });

  for (final (name, platform, on, available) in [
    ('turned off', 'macos', false, true),
    ('no owner or no area Cloud', 'macos', true, false),
    ('a phone', 'ios', true, true),
  ]) {
    // CA-T132
    test('$name: the app behaves as before', () async {
      await start(platform: platform, on: on, available: available);
      expect(c.read(cloudBarProvider), isNull);
      expect(tray.statuses, isEmpty);
      expect(tray.shown, isEmpty);
      expect(cloud.reads, isEmpty);
      expect(window.calls, ['start preventClose=false']);
    });
  }

  // CA-T133
  test(
    'turned off while the window is hidden, the window comes back',
    () async {
      await start();
      window.send(DesktopWindowEvent.close);
      await settle();
      await c.read(cloudBarSettingProvider.notifier).set(false);
      await settle();
      expect(c.read(cloudBarProvider), isNull);
      expect(tray.statuses.last, isNull);
      expect(tray.shown.last, 'hide');
      expect(panel.calls, contains('destroy'));
      expect(window.calls.sublist(window.calls.length - 2), [
        'start preventClose=false',
        'show',
      ]);
    },
  );

  test('a click opens the panel with fresh data and the trend', () async {
    await start();
    expect(panel.calls, isEmpty);
    final reads = cloud.reads['accounts']!;
    tray.click(TrayAction.panel);
    await settle();
    expect(panel.calls.first, 'open');
    expect(cloud.reads['accounts'], reads + 1);
    expect(shown().rows.map((r) => r.name), ['Account A', 'Account B']);
    expect(shown().rows.first.trend, isNotNull);
  });

  test(
    'it goes on reading with the window hidden, slower on failures',
    () async {
      await start();
      window.send(DesktopWindowEvent.close);
      final before = cloud.reads['accounts']!;
      // The interval of the reader is longer than a test, so the test calls it.
      final bar = c.read(cloudBarProvider)!;
      cloud.failure = offline();
      await bar.read();
      expect(cloud.reads['accounts'], before + 1);
      expect(bar.view!.failure, isNotNull);
      expect(
        bar.view!.title,
        'Account A 42% 81%',
        reason: 'the last data stay',
      );
      cloud.failure = null;
      await bar.read();
      expect(bar.view!.failure, isNull);
    },
  );

  test('the panel pauses an account and the starts', () async {
    await start();
    tray.click(TrayAction.panel);
    await settle();
    panel.press(CloudBarPauseAccount(accountA, paused: true).encode());
    await settle();
    expect(cloud.accountList.first.paused, isTrue);
    expect(shown().rows.first.paused, isTrue);
    panel.press(const CloudBarPauseStarts(paused: true).encode());
    await settle();
    expect(cloud.current.startsPaused, isTrue);
    expect(shown().startsPaused, isTrue);
    // A refusal shows in the panel and is gone after the next action.
    cloud.failure = refusal(503, 'unavailable');
    panel.press(const CloudBarPauseStarts(paused: false).encode());
    await settle();
    expect(shown().failure, isNotNull);
    cloud.failure = null;
    panel.press(const CloudBarRefresh().encode());
    await settle();
    expect(shown().failure, isNull);
  });

  test(
    'an item that cannot be shown at first comes with a later read',
    () async {
      await start(trayFailure: StateError('no icon'));
      expect(cloud.reads['accounts'], 1);
      expect(
        window.calls,
        isNot(contains('start preventClose=true')),
        reason: 'without the item nothing could bring a hidden window back',
      );
      tray.failure = null;
      await c.read(cloudBarProvider)!.read();
      expect(tray.statuses.last!.title, 'Account A 42% 81%');
      expect(window.calls.last, 'start preventClose=true');
    },
  );

  test('turned off during a read and a pause that then fail', () async {
    await start();
    final gate = cloud.gate = Completer<void>();
    final reading = c.read(cloudBarProvider)!.read();
    panel.press(CloudBarPauseAccount(accountA, paused: true).encode());
    await settle();
    await c.read(cloudBarSettingProvider.notifier).set(false);
    c.dispose();
    await settle();
    cloud.failure = offline();
    gate.complete();
    // An error after the end would fail the test as an unhandled one.
    await reading;
    await settle();
    expect(tray.statuses.last, isNull);
  });

  // CA-T141
  test('an account pressed in the panel goes to the window, where the '
      'confirmation can show', () async {
    await start();
    tray.click(TrayAction.panel);
    await settle();
    panel.press(CloudBarAccountTask(accountB, signIn: false).encode());
    await settle();
    expect(panel.calls.last, 'close');
    expect(cloud.asked, isEmpty);
    expect(c.read(cloudWishProvider), (
      accountId: accountB,
      signIn: false,
      at: cloudNow,
    ));
  });

  test('Open Cloud from the panel and from the menu', () async {
    await start();
    var opened = 0;
    c.listen(cloudBarOpenedProvider, (_, _) => opened++);
    panel.press(const CloudBarOpenCloud().encode());
    await settle();
    expect(panel.calls, contains('close'));
    expect(opened, 1);
    tray.click(TrayAction.openCloud);
    await settle();
    expect(opened, 2);
  });
}
