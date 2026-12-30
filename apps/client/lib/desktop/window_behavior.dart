// SPDX-License-Identifier: Apache-2.0

/// The desktop window in the notification area (brief M4-30; docs/spec/15-client-architecture.md
/// 10 and 10.3): closing hides the window on Windows while the app keeps its gateway
/// connection, Quit ends the connection and the app, and the window state decides `idle`.
library;

import 'dart:async';

import 'package:flutter/services.dart';

import 'tray.dart' show TrayWindow;

/// What the window reports (the events of the runner's channel `bothy/desktop_window`).
enum DesktopWindowEvent {
  /// The person asked to close the window (only reported while closing is prevented).
  close,

  /// The window was hidden.
  hide,

  /// The window was shown.
  show,

  /// The window was minimized.
  minimize,

  /// The window came back from minimized.
  restore,

  /// The window became the foreground window of the system.
  focus,

  /// Another window became the foreground window.
  blur,
}

/// The window of the app, the port [WindowBehavior] drives.
abstract interface class DesktopWindow {
  /// Prepares the window; with [preventClose] a close only reports [DesktopWindowEvent.close].
  /// Returns false when the app started without showing it (D-CA-25-12).
  Future<bool> start({required bool preventClose});

  /// The events of the window.
  Stream<DesktopWindowEvent> get events;

  /// Hides the window; the app keeps running.
  Future<void> hide();

  /// Shows the window and brings it to the front.
  Future<void> show();

  /// Ends the window and with it the app.
  Future<void> destroy();
}

/// A window without a platform behind it: tests and phones.
final class NoDesktopWindow implements DesktopWindow {
  /// Creates the window.
  const NoDesktopWindow();

  @override
  Future<bool> start({required bool preventClose}) async => true;

  @override
  Stream<DesktopWindowEvent> get events => const Stream.empty();

  @override
  Future<void> hide() async {}

  @override
  Future<void> show() async {}

  @override
  Future<void> destroy() async {}
}

/// [DesktopWindow] over the runner's channel `bothy/desktop_window` (brief M4-30, 15 10.3; the
/// Windows runner's `desktop_shell.h`, `DesktopShell` of the macOS runner; V3-APP-BUILD, which
/// replaced the package window_manager).
///
/// Example: `final window = ChannelDesktopWindow(); await window.start(preventClose: true);`
final class ChannelDesktopWindow implements DesktopWindow {
  /// Creates the window on the channel `bothy/desktop_window`.
  ChannelDesktopWindow({
    this._channel = const MethodChannel('bothy/desktop_window'),
  });

  final MethodChannel _channel;
  final StreamController<DesktopWindowEvent> _events =
      StreamController<DesktopWindowEvent>.broadcast();

  @override
  Future<bool> start({required bool preventClose}) async {
    _channel.setMethodCallHandler(_onCall);
    return await _channel.invokeMethod<bool>('start', {
          'preventClose': preventClose,
        }) ??
        true;
  }

  @override
  Stream<DesktopWindowEvent> get events => _events.stream;

  @override
  Future<void> hide() => _channel.invokeMethod<void>('hide');

  @override
  Future<void> show() => _channel.invokeMethod<void>('show');

  @override
  Future<void> destroy() async {
    _channel.setMethodCallHandler(null);
    await _channel.invokeMethod<void>('destroy');
  }

  Future<void> _onCall(MethodCall call) async {
    if (call.method != 'event') return;
    final event = DesktopWindowEvent.values.asNameMap()[call.arguments];
    if (event != null && !_events.isClosed) _events.add(event);
  }
}

/// Close, Open and Quit of the desktop window, and whether the window is active.
///
/// With [hideOnClose] (Windows, 15 10.3; macOS with the accounts in the menu bar) a close hides the window and nothing else happens:
/// the sync engine stays connected in the background. Without it (macOS) a close is
/// left to the system. [quit] runs [shutdown] (the engine and the database close, so the
/// device has no gateway connection any more and the server creates no notification for it,
/// 13 4.6 item 3), then ends the window.
///
/// [active] is the window part of `idle` (D-M4-30-3): the window is active while it is shown,
/// not minimized and the foreground window of the system; hidden to the notification area,
/// minimized or behind another window it is not, and the app reports `idle: true`.
///
/// Example:
/// ```dart
/// final behavior = WindowBehavior(window: window, hideOnClose: true, shutdown: services.close);
/// await behavior.start();
/// behavior.activeChanges.listen((active) => focus.setVisible(threads, idle: !active));
/// ```
final class WindowBehavior implements TrayWindow {
  /// Creates the behavior of [window].
  WindowBehavior({
    required this.window,
    required this._hideOnClose,
    required this._shutdown,
  });

  /// The window.
  final DesktopWindow window;

  /// Whether a close hides the window instead of ending the app.
  bool get hideOnClose => _hideOnClose;
  bool _hideOnClose;
  bool _started = false;

  final Future<void> Function() _shutdown;
  final StreamController<bool> _changes = StreamController<bool>.broadcast();
  StreamSubscription<DesktopWindowEvent>? _sub;
  bool _visible = true;
  bool _minimized = false;
  bool _focused = true;
  Future<void>? _quit;

  /// Whether the window is shown, not minimized and in the foreground.
  bool get active => _visible && !_minimized && _focused;

  /// Every change of [active].
  Stream<bool> get activeChanges => _changes.stream;

  /// Starts listening to the window and prevents the close where it hides.
  Future<void> start() async {
    _sub ??= window.events.listen(_on);
    _started = true;
    final shown = await window.start(preventClose: hideOnClose);
    if (!shown) _on(DesktopWindowEvent.hide);
  }

  /// Changes [hideOnClose] while the app runs: on macOS the accounts in the menu bar turn it on
  /// (D-CA-25-2). A hidden window comes back when it ends, because nothing else would show it.
  Future<void> setHideOnClose(bool hide) async {
    if (hide == _hideOnClose) return;
    _hideOnClose = hide;
    if (!_started || _quit != null) return;
    await window.start(preventClose: hide);
    if (!hide && !_visible) await window.show();
  }

  void _on(DesktopWindowEvent e) {
    final before = active;
    switch (e) {
      case DesktopWindowEvent.close:
        if (hideOnClose && _quit == null) unawaited(window.hide());
      case DesktopWindowEvent.hide:
        _visible = false;
      case DesktopWindowEvent.show:
        _visible = true;
      case DesktopWindowEvent.minimize:
        _minimized = true;
      case DesktopWindowEvent.restore:
        _minimized = false;
      case DesktopWindowEvent.focus:
        // A window that receives the focus is shown and not minimized.
        _visible = true;
        _minimized = false;
        _focused = true;
      case DesktopWindowEvent.blur:
        _focused = false;
    }
    if (active != before && !_changes.isClosed) _changes.add(active);
  }

  /// Shows the window from the notification area and brings it to the front.
  @override
  Future<void> open() => window.show();

  /// Ends the connection and the app; a second call waits for the first.
  @override
  Future<void> quit() => _quit ??= () async {
    try {
      await _shutdown();
    } finally {
      await window.destroy();
    }
  }();

  /// Stops listening.
  Future<void> dispose() async {
    await _sub?.cancel();
    await _changes.close();
  }
}
