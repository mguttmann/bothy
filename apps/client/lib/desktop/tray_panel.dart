// SPDX-License-Identifier: Apache-2.0

/// The channel `bothy/tray_panel` of the panel under the tray icon
/// (docs/decisions.d/CA-25.md D-CA-25-3): the side of the main app and the side of the panel,
/// which runs in an engine of its own. The runner between them (`TrayPanel` in the macOS runner,
/// `tray_panel.h` in the Windows runner) only passes strings on.
library;

import 'dart:async';

import 'package:flutter/services.dart';

/// The panel as the main app drives it.
abstract interface class TrayPanelPort {
  /// Opens the panel at the icon with the content [view], or leaves it closed when the same
  /// click just closed it.
  Future<void> open(String view);

  /// Shows [view] in the panel from now on.
  Future<void> update(String view);

  /// Closes the panel.
  Future<void> close();

  /// Closes the panel and ends its engine; the port stays usable.
  Future<void> destroy();

  /// What the person pressed in the panel.
  Stream<String> get actions;
}

/// A panel without a platform behind it: phones and tests.
final class NoTrayPanel implements TrayPanelPort {
  /// Creates the panel.
  const NoTrayPanel();

  @override
  Future<void> open(String view) async {}

  @override
  Future<void> update(String view) async {}

  @override
  Future<void> close() async {}

  @override
  Future<void> destroy() async {}

  @override
  Stream<String> get actions => const Stream.empty();
}

/// [TrayPanelPort] over the channel of the runner.
///
/// Example: `await ChannelTrayPanel().open(view.encode());`
final class ChannelTrayPanel implements TrayPanelPort {
  /// Creates the port on the channel `bothy/tray_panel`.
  ChannelTrayPanel({this._channel = const MethodChannel('bothy/tray_panel')});

  final MethodChannel _channel;
  late final StreamController<String> _actions =
      StreamController<String>.broadcast(
        onListen: () => _channel.setMethodCallHandler(_onCall),
        onCancel: () => _channel.setMethodCallHandler(null),
      );

  Future<void> _onCall(MethodCall call) async {
    if (call.method == 'action' && call.arguments is String) {
      _actions.add(call.arguments as String);
    }
  }

  @override
  Future<void> open(String view) => _channel.invokeMethod<void>('open', view);

  @override
  Future<void> update(String view) =>
      _channel.invokeMethod<void>('update', view);

  @override
  Future<void> close() => _channel.invokeMethod<void>('close');

  @override
  Future<void> destroy() => _channel.invokeMethod<void>('destroy');

  @override
  Stream<String> get actions => _actions.stream;
}

/// The side of the panel: it gets the content and sends what the person pressed.
final class TrayPanelHost {
  /// Creates the side of the panel on the channel `bothy/tray_panel`.
  TrayPanelHost({this._channel = const MethodChannel('bothy/tray_panel')});

  final MethodChannel _channel;

  /// Calls [onView] with the content now and after every change.
  Future<void> listen(void Function(String view) onView) async {
    _channel.setMethodCallHandler((call) async {
      if (call.method == 'view' && call.arguments is String) {
        onView(call.arguments as String);
      }
    });
    final now = await _channel.invokeMethod<String>('ready');
    if (now != null) onView(now);
  }

  /// Sends what the person pressed to the main app.
  Future<void> act(String action) =>
      _channel.invokeMethod<void>('action', action);

  /// Sets the height of the panel in logical pixels.
  Future<void> height(double height) =>
      _channel.invokeMethod<void>('height', height);

  /// Closes the panel.
  Future<void> close() => _channel.invokeMethod<void>('close');
}
