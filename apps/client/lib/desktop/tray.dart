// SPDX-License-Identifier: Apache-2.0

/// The icon of the app in the Windows notification area with the menu Open and Quit (brief
/// M4-30; docs/spec/15-client-architecture.md 10.3), and the entry "Stop computer control"
/// while a computer session of the owner is live, on Windows and macOS (brief CU-07; docs/spec/
/// 27-computer-use.md 11 item 4; ruling D-CU-07-4).
library;

import 'dart:async';

import 'package:flutter/services.dart';

/// The entries of the tray menu.
enum TrayAction {
  /// Show the window.
  open,

  /// End the connection and the app.
  quit,

  /// Stop the live computer sessions of the owner (27 8.3 `stopped_by_user`).
  stopComputer,

  /// Open the panel with the accounts (28 18.9).
  panel,

  /// Show the area Cloud in the window (28 18.9).
  openCloud,
}

/// The accounts in the item (28 18.9): the icon, the text next to it where the platform shows
/// one, the text on hovering and the menu entry [cloudLabel].
final class TrayStatus {
  /// Creates the status.
  const TrayStatus({
    required this.tooltip,
    required this.cloudLabel,
    this.title,
    this.icon,
  });

  /// The text next to the icon, or null for none.
  final String? title;

  /// The text on hovering, also the name for screen readers.
  final String tooltip;

  /// The icon as a PNG, or null for the icon of the app.
  final Uint8List? icon;

  /// The text of the menu entry that opens the area Cloud.
  final String cloudLabel;
}

/// The window the tray drives: `WindowBehavior` of the app.
abstract interface class TrayWindow {
  /// Shows the window.
  Future<void> open();

  /// Ends the connection and the app.
  Future<void> quit();
}

/// The tray icon of the platform, the port [DesktopTray] drives.
abstract interface class TrayPort {
  /// Shows the icon of the app with [tooltip] and the menu entries [openLabel] and
  /// [quitLabel].
  Future<void> show({
    required String tooltip,
    required String openLabel,
    required String quitLabel,
  });

  /// Adds the entry [label] ([TrayAction.stopComputer]) to the menu, or removes it with null.
  Future<void> setComputerEntry(String? label);

  /// Shows [status] in the item: a click on it then counts as [TrayAction.panel] and the menu
  /// has [TrayAction.openCloud]. Null restores the item of before.
  Future<void> setStatus(TrayStatus? status);

  /// Removes the icon until the next [show]; the port stays usable.
  Future<void> hide();

  /// The chosen entries; a click on the icon itself counts as [TrayAction.open].
  Stream<TrayAction> get actions;

  /// Removes the icon.
  Future<void> dispose();
}

/// A tray without a platform behind it: macOS (D-M4-30-5) and tests.
final class NoTray implements TrayPort {
  /// Creates the tray.
  const NoTray();

  @override
  Future<void> show({
    required String tooltip,
    required String openLabel,
    required String quitLabel,
  }) async {}

  @override
  Future<void> setComputerEntry(String? label) async {}

  @override
  Future<void> setStatus(TrayStatus? status) async {}

  @override
  Future<void> hide() async {}

  @override
  Stream<TrayAction> get actions => const Stream.empty();

  @override
  Future<void> dispose() async {}
}

/// [TrayPort] over the runner's channel `bothy/tray` (brief M4-30, 15 10.3): the icon of the
/// app in the Windows notification area or the macOS menu bar with its menu (the Windows runner's
/// `desktop_shell.h`, `DesktopShell` of the macOS runner; V3-APP-BUILD, which replaced the
/// package tray_manager).
///
/// Example: `await ChannelTray().show(tooltip: 'ExampleChat', openLabel: 'Open', ...);`
final class ChannelTray implements TrayPort {
  /// Creates the tray on the channel `bothy/tray`; with [menuOnClick] a click on the icon opens the menu
  /// instead of the window (macOS, where the icon exists only for the computer entry,
  /// D-CU-07-4).
  ChannelTray({
    this._channel = const MethodChannel('bothy/tray'),
    this.menuOnClick = false,
  });

  final MethodChannel _channel;

  /// Whether a click on the icon opens the menu.
  final bool menuOnClick;
  final StreamController<TrayAction> _actions =
      StreamController<TrayAction>.broadcast();

  bool _listening = false;

  /// The labels of the last [show] and the computer entry, so either change rebuilds the menu.
  String _tooltip = '';
  String _openLabel = '';
  String _quitLabel = '';
  String? _computerLabel;
  TrayStatus? _status;

  static const String _open = 'open';
  static const String _openCloud = 'open_cloud';
  static const String _quit = 'quit';
  static const String _stopComputer = 'stop_computer';

  @override
  Future<void> show({
    required String tooltip,
    required String openLabel,
    required String quitLabel,
  }) async {
    // A second call only changes the texts (the language changed); one handler stays.
    if (!_listening) {
      _channel.setMethodCallHandler(_onCall);
      _listening = true;
    }
    _tooltip = tooltip;
    _openLabel = openLabel;
    _quitLabel = quitLabel;
    await _show();
  }

  @override
  Future<void> setComputerEntry(String? label) async {
    _computerLabel = label;
    if (_listening) await _show();
  }

  @override
  Future<void> setStatus(TrayStatus? status) async {
    _status = status;
    if (_listening) await _show();
  }

  @override
  Future<void> hide() => _channel.invokeMethod<void>('destroy');

  Future<void> _show() => _channel.invokeMethod<void>('show', {
    'tooltip': _status?.tooltip ?? _tooltip,
    'title': ?_status?.title,
    'icon': ?_status?.icon,
    'items': [
      if (_computerLabel case final stop?) ...[
        {'key': _stopComputer, 'label': stop},
        {'separator': true},
      ],
      {'key': _open, 'label': _openLabel},
      if (_status case final status?)
        {'key': _openCloud, 'label': status.cloudLabel},
      {'separator': true},
      {'key': _quit, 'label': _quitLabel},
    ],
  });

  @override
  Stream<TrayAction> get actions => _actions.stream;

  void _add(TrayAction a) {
    if (!_actions.isClosed) _actions.add(a);
  }

  Future<void> _onCall(MethodCall call) async {
    switch (call.method) {
      case 'iconClick':
        if (_status != null) {
          _add(TrayAction.panel);
        } else if (menuOnClick) {
          await _channel.invokeMethod<void>('popUpMenu');
        } else {
          _add(TrayAction.open);
        }
      case 'iconRightClick':
        await _channel.invokeMethod<void>('popUpMenu');
      case 'itemClick':
        switch (call.arguments) {
          case _open:
            _add(TrayAction.open);
          case _openCloud:
            _add(TrayAction.openCloud);
          case _quit:
            _add(TrayAction.quit);
          case _stopComputer:
            _add(TrayAction.stopComputer);
        }
    }
  }

  @override
  Future<void> dispose() async {
    if (_listening) _channel.setMethodCallHandler(null);
    _listening = false;
    await _channel.invokeMethod<void>('destroy');
    await _actions.close();
  }
}

/// Connects the tray menu to the window: Open shows it, Quit ends the app, and the computer
/// entry stops the owner's live computer sessions.
///
/// A [persistent] tray (Windows) shows its icon from [start] on; a tray that is not (macOS,
/// D-CU-07-4, D-CA-25-2) shows the icon only while the computer entry or the status with the
/// accounts is set.
///
/// Example:
/// ```dart
/// final tray = DesktopTray(port: ChannelTray(), behavior: behavior);
/// await tray.start(tooltip: 'ExampleChat', openLabel: l.trayOpen, quitLabel: l.trayQuit);
/// await tray.setComputerEntry(l.trayComputerStop('Desk'), onStop: stopAll);
/// ```
final class DesktopTray {
  /// Creates the tray of [behavior] on [port].
  DesktopTray({
    required this.port,
    required this.behavior,
    this.persistent = true,
  });

  /// The platform tray.
  final TrayPort port;

  /// The window it drives.
  final TrayWindow behavior;

  /// Whether the icon stays while no computer session is live.
  final bool persistent;

  StreamSubscription<TrayAction>? _sub;
  ({String tooltip, String openLabel, String quitLabel})? _labels;
  String? _computerLabel;
  void Function()? _onStop;
  TrayStatus? _status;
  void Function()? _onPanel;
  void Function()? _onCloud;
  bool _shown = false;

  /// Sets the icon's [tooltip] and the menu [openLabel] and [quitLabel], and shows the icon
  /// when the tray is [persistent] or the computer entry is set; a later call changes the
  /// texts (the language of the app changed).
  Future<void> start({
    required String tooltip,
    required String openLabel,
    required String quitLabel,
  }) async {
    _sub ??= port.actions.listen((a) {
      switch (a) {
        case TrayAction.open:
          unawaited(behavior.open());
        case TrayAction.quit:
          unawaited(behavior.quit());
        case TrayAction.stopComputer:
          // A click that raced the removal of the entry stops nothing.
          if (_computerLabel != null) _onStop?.call();
        case TrayAction.panel:
          _onPanel?.call();
        case TrayAction.openCloud:
          _onCloud?.call();
      }
    });
    _labels = (tooltip: tooltip, openLabel: openLabel, quitLabel: quitLabel);
    if (_wanted) await _show();
  }

  /// Sets the computer entry [label] with [onStop], or removes it with null; a tray that is
  /// not [persistent] shows its icon with the entry and hides it without.
  Future<void> setComputerEntry(
    String? label, {
    void Function()? onStop,
  }) async {
    _computerLabel = label;
    _onStop = label == null ? null : onStop;
    if (label != null && !_shown && _labels != null) await _show();
    if (_shown) await port.setComputerEntry(label);
    await _hideUnwanted();
  }

  /// Shows [status] with the accounts in the item, or removes it with null. A click on the item
  /// calls [onPanel], the menu entry [onCloud].
  Future<void> setStatus(
    TrayStatus? status, {
    void Function()? onPanel,
    void Function()? onCloud,
  }) async {
    _status = status;
    _onPanel = status == null ? null : onPanel;
    _onCloud = status == null ? null : onCloud;
    if (status != null && !_shown && _labels != null) await _show();
    if (_shown) await port.setStatus(status);
    await _hideUnwanted();
  }

  /// Whether anything asks for the icon.
  bool get _wanted => persistent || _computerLabel != null || _status != null;

  Future<void> _hideUnwanted() async {
    if (_wanted || !_shown) return;
    _shown = false;
    await port.hide();
  }

  Future<void> _show() async {
    final labels = _labels!;
    _shown = true;
    await port.show(
      tooltip: labels.tooltip,
      openLabel: labels.openLabel,
      quitLabel: labels.quitLabel,
    );
  }

  /// Removes the icon and stops listening.
  Future<void> dispose() async {
    await _sub?.cancel();
    await port.dispose();
  }
}
