// SPDX-License-Identifier: Apache-2.0

/// The accounts in the menu bar of macOS and the notification area of Windows
/// (docs/spec/28-cloud-agents.md 21.9; docs/decisions.d/CA-25.md): the switch on this device, and
/// the reader that keeps the item and its panel up to date while the window may be closed.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:api_client/api_client.dart' show CloudUsageHour;
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show AppConfigValues;
import 'package:flutter/widgets.dart';
import 'package:l10n/l10n.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';

import '../app/api_failure.dart';
import '../app/app_platform.dart';
import '../app/providers/ports.dart';
import '../app/providers/session.dart';
import '../app/providers/settings.dart';
import '../desktop/providers.dart';
import '../desktop/tray.dart';
import '../desktop/tray_panel.dart';
import '../desktop/window_behavior.dart';
import '../settings/settings_providers.dart' show personTimeZoneProvider;
import 'cloud_api.dart';
import 'cloud_bar_icon.dart';
import 'cloud_bar_view.dart';
import 'cloud_data.dart';
import 'cloud_facts.dart' show cloudSevenDays;
import 'cloud_polled.dart' show cloudPollPause;
import 'cloud_settings_page.dart' show cloudPauseStarts;
import 'providers.dart';

part 'cloud_bar.g.dart';

/// Whether the owner turned the display on for this device (D-CA-25-1, D-CA-25-8); off until
/// then.
@Riverpod(keepAlive: true)
class CloudBarSetting extends _$CloudBarSetting {
  /// The key in the secrets of the instance.
  static const String key = 'cloud_bar/enabled';

  @override
  Future<bool> build() async =>
      await ref.watch(signedInServicesProvider)?.secrets.read(key) == 'true';

  /// Turns the display [on] or off and stores it.
  Future<void> set(bool on) async {
    final secrets = ref.read(signedInServicesProvider)?.secrets;
    if (secrets == null) return;
    state = await AsyncValue.guard(() async {
      await secrets.write(key, on ? 'true' : 'false');
      return on;
    });
  }
}

/// The display while it runs: turned on, on a desktop, for an owner whose server has the area
/// Cloud; otherwise null, and the app behaves as without it.
@Riverpod(keepAlive: true)
CloudBar? cloudBar(Ref ref) {
  final tray = ref.watch(desktopTrayProvider);
  if (tray == null) return null;
  if (!(ref.watch(cloudBarSettingProvider).value ?? false)) return null;
  if (!(ref.watch(cloudAvailableProvider).value ?? false)) return null;
  final port = ref.watch(cloudPortProvider);
  if (port == null) return null;
  final ports = ref.watch(appPortsProvider);
  final bar = CloudBar(
    ref: ref,
    port: port,
    tray: tray,
    panel: ports.trayPanel,
    window: ref.watch(windowBehaviorProvider),
    windows: ports.platform == AppPlatform.windows,
  );
  ref.onDispose(() => unawaited(bar.dispose()));
  unawaited(bar.start());
  return bar;
}

/// A press on "Open Cloud": one more each time. The app shows the window and the area.
@Riverpod(keepAlive: true)
class CloudBarOpened extends _$CloudBarOpened {
  @override
  int build() => 0;

  /// Counts one press.
  void press() => state++;
}

/// A press at an account in the panel: sign it in again, or make it active.
typedef CloudAccountWish = ({String accountId, bool signIn, DateTime at});

/// What the owner pressed at an account in the panel, until the page of the accounts takes it. It
/// lives in memory only.
@Riverpod(keepAlive: true)
class CloudWish extends _$CloudWish {
  @override
  CloudAccountWish? build() => null;

  /// Keeps [wish] and shows the window with the page of the accounts.
  void set(CloudAccountWish wish) => state = wish;

  /// Returns the wish once.
  CloudAccountWish? take() {
    final wish = state;
    if (wish != null) state = null;
    return wish;
  }
}

/// Reads the data every `client.cloud_poll_interval`, shows it in the item and its panel, and
/// does what the person presses there.
///
/// While reads fail the pause doubles up to `client.cloud_poll_backoff_max` and the last data
/// stays; its reading grows old on its own, which the icon then says. The hours for the trend are
/// read when the panel opens.
final class CloudBar {
  /// Creates the display; [start] shows it.
  CloudBar({
    required this._ref,
    required this._port,
    required this._tray,
    required this._panel,
    required this._window,
    required this._windows,
  });

  final Ref _ref;
  final CloudPort _port;
  final DesktopTray _tray;
  final TrayPanelPort _panel;
  final WindowBehavior _window;
  final bool _windows;

  StreamSubscription<String>? _actions;
  Timer? _timer;
  int _run = 0;
  int _failures = 0;
  bool _disposed = false;
  bool _opened = false;

  CloudData? _data;
  final Map<String, List<CloudUsageHour>> _usage = {};
  String? _readFailure;
  String? _actionFailure;

  CloudBarView? _shown;
  String? _sent;
  (CloudBarLevel, String?)? _iconOf;
  Uint8List? _icon;

  /// What the item and the panel show now.
  CloudBarView? get view => _shown;

  AppLocalizations get _l => desktopTexts(_ref);

  /// Shows the item, keeps the app running without its window and starts reading.
  Future<void> start() async {
    _actions = _panel.actions.listen((a) => unawaited(_act(a)));
    await _show();
    if (!_disposed) await read();
  }

  /// Reads the data now and again after the pause.
  Future<void> read() async {
    _timer?.cancel();
    final run = ++_run;
    Object? error;
    CloudData? data;
    try {
      data = await loadCloudData(_port);
    } on Object catch (e) {
      error = e;
    }
    // First: after the end the texts are gone too.
    if (_disposed || run != _run) return;
    final failure = error == null
        ? null
        : apiFailureText(_l, apiFailureOrInternal(error));
    _data = data ?? _data;
    _readFailure = failure;
    _failures = failure == null ? 0 : _failures + 1;
    final config = _ref.read(appConfigProvider);
    _timer = Timer(
      cloudPollPause(
        _failures,
        config.cloudPollInterval,
        config.cloudPollBackoffMax,
      ),
      () => unawaited(read()),
    );
    await _show();
  }

  Future<void> _readUsage() async {
    final now = _ref.read(appPortsProvider).clock.now();
    await Future.wait([
      for (final a in _data?.accounts ?? const <CloudAccountInfo>[])
        () async {
          try {
            _usage[a.id] = await _port.usage(
              a.id,
              from: now.subtract(cloudSevenDays),
              to: now,
            );
          } on Object {
            // The trend is an extra; the account shows without it.
          }
        }(),
    ]);
    if (!_disposed) await _show();
  }

  CloudBarView _view() {
    final l = _l;
    final dispatcher = WidgetsBinding.instance.platformDispatcher;
    final look = _ref.read(
      appearanceProvider(
        dispatcher.platformBrightness,
        dispatcher.accessibilityFeatures.disableAnimations,
      ),
    );
    final config = _ref.read(appConfigProvider);
    final readFailure = _readFailure;
    return cloudBarView(
      l: l,
      format: L10nFormat(Locale(l.localeName)),
      timeZone: _ref.read(personTimeZoneProvider),
      now: _ref.read(appPortsProvider).clock.now(),
      look: (
        dark: look.theme == DsThemeMode.dark,
        reducedMotion: look.motion == DsMotionMode.reduced,
        accent: look.accent,
        locale: l.localeName,
      ),
      data: _data,
      usage: _usage,
      nearPercent: config.cloudUsageNear,
      readingOld: config.cloudReadingOld,
      loginWarning: config.cloudLoginWarning,
      mac: !_windows,
      failure:
          _actionFailure ??
          (readFailure == null || _data == null
              ? readFailure
              : l.cloudStale(readFailure)),
    );
  }

  Future<void> _show() async {
    final view = _shown = _view();
    final icon = await _iconFor(view);
    if (_disposed || !identical(view, _shown)) return;
    final l = _l;
    try {
      await _tray.setStatus(
        TrayStatus(
          title: _windows ? null : view.title,
          tooltip: view.tooltip,
          icon: icon,
          cloudLabel: l.cloudBarOpenCloud,
        ),
        onPanel: () => unawaited(_openPanel()),
        onCloud: _openCloud,
      );
    } on Object {
      // The system refused the item; the next read shows it again.
      return;
    }
    if (_disposed) return;
    // Only now: without the item nothing could bring a hidden window back.
    await _window.setHideOnClose(true);
    final text = view.encode();
    if (_disposed || !_opened || text == _sent) return;
    _sent = text;
    await _panel.update(text);
  }

  /// The icon of [view], or null when it cannot be drawn: the runner then keeps the app's icon.
  Future<Uint8List?> _iconFor(CloudBarView view) async {
    final of = (view.level, _windows ? view.iconText : null);
    if (_iconOf == of) return _icon;
    try {
      final icon = await cloudBarIcon(
        view.level,
        size: _windows ? 32 : 36,
        text: of.$2,
      );
      _iconOf = of;
      return _icon = icon;
    } on Object {
      return null;
    }
  }

  Future<void> _openPanel() async {
    _actionFailure = null;
    _opened = true;
    final text = _sent = (_shown = _view()).encode();
    await _panel.open(text);
    if (_disposed) return;
    unawaited(_readUsage());
    await read();
  }

  void _openCloud() => _ref.read(cloudBarOpenedProvider.notifier).press();

  Future<void> _act(String text) async {
    final action = CloudBarAction.decode(text);
    _actionFailure = null;
    switch (action) {
      case CloudBarOpenCloud():
        await _panel.close();
        if (!_disposed) _openCloud();
        return;
      case CloudBarAccountTask(:final id, :final signIn):
        // The confirmation needs the window, so the page of the accounts does it (21.9).
        await _panel.close();
        if (!_disposed) {
          _ref.read(cloudWishProvider.notifier).set((
            accountId: id,
            signIn: signIn,
            at: _ref.read(appPortsProvider).clock.now(),
          ));
        }
        return;
      case CloudBarPauseStarts(:final paused):
        _actionFailure = await cloudPauseStarts(_l, _port, paused: paused);
      case CloudBarPauseAccount(:final id, :final paused):
        try {
          await _port.pauseAccount(id, paused: paused);
        } on Object catch (e) {
          if (_disposed) return;
          _actionFailure = apiFailureText(_l, apiFailureOrInternal(e));
        }
      case CloudBarRefresh():
      case null:
        break;
    }
    if (!_disposed) await read();
  }

  /// Ends the display: the app behaves as without it, and a hidden window comes back.
  Future<void> dispose() async {
    _disposed = true;
    _run++;
    _timer?.cancel();
    await _actions?.cancel();
    await _window.setHideOnClose(_windows);
    await _panel.destroy();
    await _tray.setStatus(null);
  }
}

/// What the person pressed in the panel.
sealed class CloudBarAction {
  const CloudBarAction();

  /// Reads [encode]; null for something this app does not know.
  static CloudBarAction? decode(String text) {
    final m = jsonDecode(text) as Map<String, Object?>;
    return switch (m) {
      {'do': 'open_cloud'} => const CloudBarOpenCloud(),
      {
        'do': 'account_task',
        'account': final String id,
        'sign_in': final bool signIn,
      } =>
        CloudBarAccountTask(id, signIn: signIn),
      {'do': 'refresh'} => const CloudBarRefresh(),
      {'do': 'pause_starts', 'paused': final bool paused} =>
        CloudBarPauseStarts(paused: paused),
      {
        'do': 'pause_account',
        'account': final String id,
        'paused': final bool paused,
      } =>
        CloudBarPauseAccount(id, paused: paused),
      _ => null,
    };
  }

  /// The action as a string for the main app.
  String encode() => jsonEncode(switch (this) {
    CloudBarOpenCloud() => {'do': 'open_cloud'},
    CloudBarRefresh() => {'do': 'refresh'},
    CloudBarAccountTask(:final id, :final signIn) => {
      'do': 'account_task',
      'account': id,
      'sign_in': signIn,
    },
    CloudBarPauseStarts(:final paused) => {
      'do': 'pause_starts',
      'paused': paused,
    },
    CloudBarPauseAccount(:final id, :final paused) => {
      'do': 'pause_account',
      'account': id,
      'paused': paused,
    },
  });
}

/// Show the window with the area Cloud.
final class CloudBarOpenCloud extends CloudBarAction {
  /// Creates the action.
  const CloudBarOpenCloud();
}

/// Read again now.
final class CloudBarRefresh extends CloudBarAction {
  /// Creates the action.
  const CloudBarRefresh();
}

/// Make an account active on the computers of the owner, or sign it in again.
final class CloudBarAccountTask extends CloudBarAction {
  /// Creates the action.
  const CloudBarAccountTask(this.id, {required this.signIn});

  /// The account.
  final String id;

  /// Whether to sign in again instead of making it active.
  final bool signIn;
}

/// Pause or resume the starts of cloud sessions.
final class CloudBarPauseStarts extends CloudBarAction {
  /// Creates the action.
  const CloudBarPauseStarts({required this.paused});

  /// Whether to pause.
  final bool paused;
}

/// Pause or resume one account for new cloud sessions.
final class CloudBarPauseAccount extends CloudBarAction {
  /// Creates the action.
  const CloudBarPauseAccount(this.id, {required this.paused});

  /// The account.
  final String id;

  /// Whether to pause.
  final bool paused;
}
