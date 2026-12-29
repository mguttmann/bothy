// SPDX-License-Identifier: Apache-2.0

// The platform adapters of M4-30 over their method channels (brief M4-30 Scope, 15 10.3): the
// window and the tray icon over the runner's channels `bothy/desktop_window` and `bothy/tray`
// (V3-APP-BUILD replaced the packages window_manager and tray_manager with them), the macOS
// login item over the runner channel and the fallbacks without a platform part.

import 'package:client/desktop/start_at_login.dart';
import 'package:client/desktop/tray.dart';
import 'package:client/desktop/tray_panel.dart';
import 'package:client/desktop/window_behavior.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

/// Records the calls on [channel] and answers with [answers] by method name.
List<MethodCall> record(
  String channel, [
  Map<String, Object?> answers = const {},
]) {
  final calls = <MethodCall>[];
  TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
      .setMockMethodCallHandler(MethodChannel(channel), (call) async {
        calls.add(call);
        final answer = answers[call.method];
        if (answer is Exception) throw answer;
        return answer;
      });
  addTearDown(
    () => TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(MethodChannel(channel), null),
  );
  return calls;
}

List<String> methods(List<MethodCall> calls) => [
  for (final c in calls) c.method,
];

/// Sends [method] with [arguments] from the runner to the Dart side of [channel].
Future<void> fromRunner(
  String channel,
  String method, [
  Object? arguments,
]) async {
  const codec = StandardMethodCodec();
  await TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
      .handlePlatformMessage(
        channel,
        codec.encodeMethodCall(MethodCall(method, arguments)),
        (_) {},
      );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('ChannelDesktopWindow', () {
    const channel = 'bothy/desktop_window';

    test('start prevents the close and forwards the window events', () async {
      final calls = record(channel);
      final window = ChannelDesktopWindow();
      final events = <DesktopWindowEvent>[];
      final sub = window.events.listen(events.add);
      await window.start(preventClose: true);
      expect(methods(calls), ['start']);
      expect(calls.last.arguments, {'preventClose': true});

      for (final name in [
        'close',
        'focus',
        'blur',
        'minimize',
        'restore',
        'hide',
        'show',
        // An event the app does not know is dropped.
        'resize',
      ]) {
        await fromRunner(channel, 'event', name);
      }
      await fromRunner(channel, 'other', 'close');
      await pumpEventQueue();
      expect(events, [
        DesktopWindowEvent.close,
        DesktopWindowEvent.focus,
        DesktopWindowEvent.blur,
        DesktopWindowEvent.minimize,
        DesktopWindowEvent.restore,
        DesktopWindowEvent.hide,
        DesktopWindowEvent.show,
      ]);

      calls.clear();
      await window.show();
      await window.hide();
      await window.destroy();
      expect(methods(calls), ['show', 'hide', 'destroy']);
      await sub.cancel();
    });

    test('the no-op window does nothing', () async {
      const w = NoDesktopWindow();
      await w.start(preventClose: true);
      await w.hide();
      await w.show();
      await w.destroy();
      expect(await w.events.isEmpty, isTrue);
    });
  });

  group('ChannelTray', () {
    const channel = 'bothy/tray';

    test('shows tooltip and menu; clicks become actions', () async {
      final calls = record(channel);
      final tray = ChannelTray();
      final actions = <TrayAction>[];
      final sub = tray.actions.listen(actions.add);
      await tray.show(
        tooltip: 'ExampleChat',
        openLabel: 'Open',
        quitLabel: 'Quit',
      );
      expect(methods(calls), ['show']);
      expect(calls.single.arguments, {
        'tooltip': 'ExampleChat',
        'items': [
          {'key': 'open', 'label': 'Open'},
          {'separator': true},
          {'key': 'quit', 'label': 'Quit'},
        ],
      });

      calls.clear();
      await fromRunner(channel, 'iconClick');
      await fromRunner(channel, 'itemClick', 'open');
      await fromRunner(channel, 'itemClick', 'quit');
      await fromRunner(channel, 'itemClick', 'other');
      await fromRunner(channel, 'iconRightClick');
      await pumpEventQueue();
      expect(actions, [TrayAction.open, TrayAction.open, TrayAction.quit]);
      expect(methods(calls), ['popUpMenu']);

      await sub.cancel();
      await tray.dispose();
      expect(methods(calls).last, 'destroy');
    });

    test(
      'macOS: a click opens the menu with the computer entry (CU-07)',
      () async {
        final calls = record(channel);
        final tray = ChannelTray(menuOnClick: true);
        final actions = <TrayAction>[];
        final sub = tray.actions.listen(actions.add);
        await tray.show(
          tooltip: 'ExampleChat',
          openLabel: 'Open',
          quitLabel: 'Quit',
        );
        await tray.setComputerEntry('Stop computer control (Desk)');
        expect(
          (calls.last.arguments as Map)['items'],
          containsAllInOrder([
            {'key': 'stop_computer', 'label': 'Stop computer control (Desk)'},
            {'separator': true},
            {'key': 'open', 'label': 'Open'},
          ]),
        );
        calls.clear();
        await fromRunner(channel, 'iconClick');
        await pumpEventQueue();
        expect(actions, isEmpty);
        expect(methods(calls), ['popUpMenu']);
        await fromRunner(channel, 'itemClick', 'stop_computer');
        await pumpEventQueue();
        expect(actions, [TrayAction.stopComputer]);
        calls.clear();
        await tray.hide();
        expect(methods(calls), ['destroy']);
        await sub.cancel();
        await tray.dispose();
      },
    );

    test('the accounts in the item: text, icon, and a click opens the panel '
        '(CA-25)', () async {
      final calls = record(channel);
      final tray = ChannelTray(menuOnClick: true);
      final actions = <TrayAction>[];
      final sub = tray.actions.listen(actions.add);
      await tray.show(
        tooltip: 'ExampleChat',
        openLabel: 'Open',
        quitLabel: 'Quit',
      );
      await tray.setStatus(
        TrayStatus(
          title: 'Account A 53% 8%',
          tooltip: 'Account A',
          icon: Uint8List.fromList([1, 2]),
          cloudLabel: 'Open Cloud',
        ),
      );
      expect(calls.last.arguments, {
        'tooltip': 'Account A',
        'title': 'Account A 53% 8%',
        'icon': [1, 2],
        'items': [
          {'key': 'open', 'label': 'Open'},
          {'key': 'open_cloud', 'label': 'Open Cloud'},
          {'separator': true},
          {'key': 'quit', 'label': 'Quit'},
        ],
      });
      calls.clear();
      await fromRunner(channel, 'iconClick');
      await fromRunner(channel, 'itemClick', 'open_cloud');
      await pumpEventQueue();
      expect(actions, [TrayAction.panel, TrayAction.openCloud]);
      expect(calls, isEmpty);
      await tray.setStatus(null);
      expect(
        (calls.last.arguments as Map).keys,
        unorderedEquals(['tooltip', 'items']),
      );
      await sub.cancel();
      await tray.dispose();
    });

    test('the no-op tray does nothing', () async {
      const t = NoTray();
      await t.show(
        tooltip: 'ExampleChat',
        openLabel: 'Open',
        quitLabel: 'Quit',
      );
      expect(await t.actions.isEmpty, isTrue);
      await t.dispose();
    });
  });

  group('ChannelTrayPanel', () {
    const channel = 'bothy/tray_panel';

    test('passes the content on and reports what was pressed', () async {
      final calls = record(channel);
      final panel = ChannelTrayPanel();
      final actions = <String>[];
      final sub = panel.actions.listen(actions.add);
      await panel.open('one');
      await panel.update('two');
      await panel.close();
      await panel.destroy();
      expect(methods(calls), ['open', 'update', 'close', 'destroy']);
      expect(calls.first.arguments, 'one');
      expect(calls[1].arguments, 'two');
      await fromRunner(channel, 'action', 'pressed');
      await fromRunner(channel, 'closed');
      await pumpEventQueue();
      expect(actions, ['pressed']);
      await sub.cancel();
    });
  });

  group('MacLoginItem', () {
    const channel = 'bothy/start_at_login';

    test('reads and writes the login item over the runner channel', () async {
      final calls = record(channel, {'isSupported': true, 'isEnabled': true});
      final item = await MacLoginItem.open();
      expect(item.supported, isTrue);
      expect(await item.isEnabled(), isTrue);
      await item.setEnabled(false);
      expect(methods(calls), ['isSupported', 'isEnabled', 'setEnabled']);
      expect(calls.last.arguments, false);
      await item.setHidden(true);
      expect(calls.last.method, 'setHidden');
      expect(calls.last.arguments, true);
      expect(await item.isHidden(), isFalse, reason: 'the runner said nothing');
    });

    test('a runner without the channel or an error offers none', () async {
      final missing = await MacLoginItem.open(
        channel: const MethodChannel('bothy/start_at_login_missing'),
      );
      expect(missing.supported, isFalse);
      expect(await missing.isEnabled(), isFalse);
      await expectLater(missing.setEnabled(true), throwsStateError);

      record(channel, {'isSupported': PlatformException(code: 'old_macos')});
      final failing = await MacLoginItem.open();
      expect(failing.supported, isFalse);
    });

    test('without a login start on the system nothing is written', () async {
      const none = NoStartAtLogin();
      expect(none.supported, isFalse);
      expect(await none.isEnabled(), isFalse);
      await expectLater(none.setEnabled(true), throwsStateError);
    });
  });
}
