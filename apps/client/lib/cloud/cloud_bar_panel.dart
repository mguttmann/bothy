// SPDX-License-Identifier: Apache-2.0

/// The panel under the item in the menu bar or the notification area: all accounts at one
/// glance (docs/spec/28-cloud-agents.md 18.9). It runs in an engine of its own and has only the
/// view the main app sends (docs/decisions.d/CA-25.md D-CA-25-3).
library;

import 'dart:async';
import 'dart:math' as math;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart' show RenderProxyBox;
import 'package:flutter/services.dart';
import 'package:l10n/l10n.dart';

import '../desktop/tray_panel.dart';
import 'cloud_bar.dart';
import 'cloud_bar_view.dart';
import 'cloud_usage_chart.dart' show CloudSparkline;
import 'cloud_widgets.dart' show CloudCard, CloudNote;

/// The app of the panel: the look and the language of the main app around [CloudBarPanel].
class CloudBarPanelApp extends StatefulWidget {
  /// Creates the app over [host].
  const CloudBarPanelApp({super.key, required this.host});

  /// The channel to the main app.
  final TrayPanelHost host;

  @override
  State<CloudBarPanelApp> createState() => _CloudBarPanelAppState();
}

class _CloudBarPanelAppState extends State<CloudBarPanelApp> {
  /// With more accounts the panel scrolls, so it stays below the item on a small screen.
  static const double _maxHeight = 720;

  CloudBarView? _view;

  @override
  void initState() {
    super.initState();
    unawaited(
      widget.host.listen((text) {
        if (mounted) setState(() => _view = CloudBarView.decode(text));
      }),
    );
  }

  @override
  Widget build(BuildContext context) {
    final view = _view;
    if (view == null) return const SizedBox.shrink();
    final ds = DsContext(
      theme: view.look.dark ? DsThemeMode.dark : DsThemeMode.light,
      density: DsDensityMode.comfortable,
      motion: view.look.reducedMotion
          ? DsMotionMode.reduced
          : DsMotionMode.full,
      accent: view.look.accent,
    );
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      locale: Locale(view.look.locale),
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      supportedLocales: AppLocalizations.supportedLocales,
      theme: buildDsTheme(ds),
      home: DsThemeScope(
        dsContext: ds,
        child: DsFocusRing(
          child: CallbackShortcuts(
            bindings: {
              const SingleActivator(LogicalKeyboardKey.escape): () =>
                  unawaited(widget.host.close()),
            },
            child: Focus(
              autofocus: true,
              child: Scaffold(
                body: CloudBarPanel(
                  view: view,
                  onAction: (a) => unawaited(widget.host.act(a.encode())),
                  onHeight: (h) =>
                      unawaited(widget.host.height(math.min(h, _maxHeight))),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// The content of the panel: the accounts, which scroll when there are many, and below them the
/// buttons, which always stay in sight.
class CloudBarPanel extends StatefulWidget {
  /// Creates the content of [view].
  const CloudBarPanel({
    super.key,
    required this.view,
    required this.onAction,
    this.onHeight,
  });

  /// What to show.
  final CloudBarView view;

  /// Sends what the person pressed.
  final void Function(CloudBarAction action) onAction;

  /// Gets the height that shows everything without scrolling, after each change.
  final void Function(double height)? onHeight;

  /// With more accounts all but the active one are shown shorter.
  static const int _full = 4;

  @override
  State<CloudBarPanel> createState() => _CloudBarPanelState();
}

class _CloudBarPanelState extends State<CloudBarPanel> {
  double? _list;
  double? _buttons;

  void _measured() {
    if ((_list, _buttons) case (final list?, final buttons?)) {
      widget.onHeight?.call(list + buttons);
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    mainAxisSize: MainAxisSize.min,
    children: [
      Flexible(
        child: SingleChildScrollView(
          child: _Measured(
            onHeight: (h) {
              _list = h;
              _measured();
            },
            child: _content(context),
          ),
        ),
      ),
      _Measured(
        onHeight: (h) {
          _buttons = h;
          _measured();
        },
        child: _actions(context),
      ),
    ],
  );

  Widget _content(BuildContext context) {
    final CloudBarPanel(:view, :onAction) = widget;
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final failure = view.failure;
    return Padding(
      padding: const EdgeInsets.fromLTRB(
        DsSpace.s12,
        DsSpace.s12,
        DsSpace.s12,
        0,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          if (failure != null)
            Padding(
              key: const ValueKey('cloudBar.failure'),
              padding: const EdgeInsets.only(bottom: DsSpace.s8),
              child: DsBanner(
                tone: DsTone.warning,
                text: failure,
                liveRegion: true,
              ),
            ),
          if (view.alerts.isNotEmpty) _Alerts(view.alerts),
          if (view.startsPaused)
            Padding(
              key: const ValueKey('cloudBar.startsPaused'),
              padding: const EdgeInsets.only(bottom: DsSpace.s8),
              child: CloudNote(l.cloudPausedBanner, color: colors.warningFg),
            ),
          if (view.loading)
            const Padding(
              padding: EdgeInsets.all(DsSpace.s24),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (view.rows.isEmpty && failure == null)
            Padding(
              padding: const EdgeInsets.only(bottom: DsSpace.s8),
              child: CloudNote(l.cloudNoAccounts),
            ),
          if (view.rows.isNotEmpty && !view.rows.first.active)
            Padding(
              padding: const EdgeInsets.only(bottom: DsSpace.s8),
              child: CloudNote(l.cloudBarNoActive),
            ),
          for (final row in view.rows)
            _Account(
              key: ValueKey('cloudBar.account.${row.id}'),
              row: row,
              short: view.rows.length > CloudBarPanel._full && !row.active,
              onAction: onAction,
            ),
        ],
      ),
    );
  }

  Widget _actions(BuildContext context) {
    final CloudBarPanel(:view, :onAction) = widget;
    final l = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(
        DsSpace.s12,
        DsSpace.s8,
        DsSpace.s12,
        DsSpace.s12,
      ),
      child: Wrap(
        spacing: DsSpace.s8,
        runSpacing: DsSpace.s8,
        children: [
          DsButton(
            key: const ValueKey('cloudBar.open'),
            label: l.cloudBarOpenCloud,
            style: DsButtonStyle.primary,
            onPressed: () => onAction(const CloudBarOpenCloud()),
          ),
          if (!view.loading && view.rows.isNotEmpty)
            DsButton(
              key: const ValueKey('cloudBar.starts'),
              label: view.startsPaused ? l.cloudResumeStarts : l.cloudSetPause,
              onPressed: () =>
                  onAction(CloudBarPauseStarts(paused: !view.startsPaused)),
            ),
          DsButton(
            key: const ValueKey('cloudBar.refresh'),
            label: l.cloudRefresh,
            onPressed: () => onAction(const CloudBarRefresh()),
          ),
        ],
      ),
    );
  }
}

/// What needs the owner, in plain words.
class _Alerts extends StatelessWidget {
  const _Alerts(this.alerts);

  final List<String> alerts;

  @override
  Widget build(BuildContext context) {
    final colors = context.dsColors;
    return Container(
      key: const ValueKey('cloudBar.alerts'),
      margin: const EdgeInsets.only(bottom: DsSpace.s8),
      padding: const EdgeInsets.all(DsSpace.s12),
      decoration: BoxDecoration(
        color: colors.attentionSubtle,
        borderRadius: BorderRadius.circular(DsRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (final (i, text) in alerts.indexed)
            Padding(
              padding: EdgeInsets.only(top: i == 0 ? 0 : DsSpace.s4),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  DsIcon(
                    DsIcons.runWaiting,
                    size: DsIconSizeRole.sm,
                    color: colors.attentionFg,
                    decorative: true,
                  ),
                  const SizedBox(width: DsSpace.s8),
                  Expanded(
                    child: Text(
                      text,
                      style: dsTextStyle(DsType.bodySm)
                          .copyWith(color: colors.textPrimary),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// One account: name, both windows, trend, state and the time of the reading.
class _Account extends StatelessWidget {
  const _Account({
    super.key,
    required this.row,
    required this.short,
    required this.onAction,
  });

  final CloudBarRow row;

  /// Without the line over seven days; the reading and the trend stand beside the
  /// name.
  final bool short;
  final void Function(CloudBarAction action) onAction;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final accent = context.dsAccent;
    final read = row.read;
    final trend = row.trend;
    final reading = CloudNote(
      [
        if (read == null)
          l.cloudNoReading
        else
          row.readOld ? l.cloudBarOld(read) : read,
        if (short) ?trend,
      ].join(' · '),
      color: row.readOld ? colors.warningFg : null,
    );
    return CloudCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Wrap(
                  spacing: DsSpace.s8,
                  runSpacing: DsSpace.s4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(
                      dsIsolate(row.name),
                      style: dsTextStyle(DsType.bodyStrong)
                          .copyWith(color: colors.textPrimary),
                    ),
                    if (row.active)
                      DsBadge(
                        text: l.cloudBarActive,
                        background: accent.accentSubtle,
                        foreground: accent.accentFg,
                      ),
                    if (row.next)
                      DsBadge(
                        text: l.cloudBarNext,
                        background: colors.surfaceSunken,
                        foreground: colors.textPrimary,
                      ),
                    if (short) reading,
                  ],
                ),
              ),
              if (row.canPause)
                DsButton(
                  key: const ValueKey('cloudBar.account.pause'),
                  label: row.paused ? l.cloudBarResume : l.cloudBarPause,
                  onPressed: () => onAction(
                    CloudBarPauseAccount(row.id, paused: !row.paused),
                  ),
                ),
            ],
          ),
          if (read != null)
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: _Window(name: l.cloudWindowFive, window: row.five),
                ),
                const SizedBox(width: DsSpace.s16),
                Expanded(
                  child: _Window(name: l.cloudWindowSeven, window: row.seven),
                ),
              ],
            ),
          if (row.points.isNotEmpty && !short)
            Padding(
              padding: const EdgeInsets.only(top: DsSpace.s8),
              child: Row(
                children: [
                  Expanded(
                    child: ExcludeSemantics(
                      child: SizedBox(
                        height: DsSpace.s24,
                        child: CloudSparkline(points: row.points),
                      ),
                    ),
                  ),
                  if (trend != null) ...[
                    const SizedBox(width: DsSpace.s12),
                    CloudNote(trend),
                  ],
                ],
              ),
            ),
          for (final s in row.states)
            Padding(
              padding: const EdgeInsets.only(top: DsSpace.s4),
              child: CloudNote(s.text, color: s.warn ? colors.warningFg : null),
            ),
          if (!short)
            Padding(
              padding: const EdgeInsets.only(top: DsSpace.s4),
              child: reading,
            ),
          if (row.canActivate || row.canSignIn)
            Padding(
              padding: const EdgeInsets.only(top: DsSpace.s8),
              child: Wrap(
                spacing: DsSpace.s8,
                runSpacing: DsSpace.s8,
                children: [
                  if (row.canActivate)
                    DsButton(
                      key: const ValueKey('cloudBar.account.activate'),
                      label: l.cloudActivate,
                      onPressed: () =>
                          onAction(CloudBarAccountTask(row.id, signIn: false)),
                    ),
                  if (row.canSignIn)
                    DsButton(
                      key: const ValueKey('cloudBar.account.signIn'),
                      label: l.cloudSignIn,
                      onPressed: () =>
                          onAction(CloudBarAccountTask(row.id, signIn: true)),
                    ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// One window: its share as text and bar, and when it starts anew.
class _Window extends StatelessWidget {
  const _Window({required this.name, required this.window});

  final String name;
  final CloudBarWindow window;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final percent = window.percent;
    final reset = window.reset;
    final (color, sign) = switch (window.level) {
      CloudBarLevel.limit => (colors.dangerFg, DsIcons.stateError),
      CloudBarLevel.near => (colors.warningFg, DsIcons.stateWarning),
      _ => (context.dsAccent.accentBg, null),
    };
    return MergeSemantics(
      child: Padding(
        padding: const EdgeInsets.only(top: DsSpace.s8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                if (sign != null) ...[
                  DsIcon(
                    sign,
                    size: DsIconSizeRole.sm,
                    color: color,
                    decorative: true,
                  ),
                  const SizedBox(width: DsSpace.s4),
                ],
                Expanded(
                  child: Text(
                    l.cloudWindowOf(name, window.text ?? l.cloudNoReading),
                    style: dsTextStyle(DsType.label).copyWith(
                      color: percent == null
                          ? colors.textSecondary
                          : colors.textPrimary,
                    ),
                  ),
                ),
              ],
            ),
            if (percent != null)
              Padding(
                padding: const EdgeInsets.only(top: DsSpace.s4),
                child: ExcludeSemantics(
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(DsRadius.pill),
                    child: LinearProgressIndicator(
                      value: percent.clamp(0, 100) / 100,
                      minHeight: DsSpace.s6,
                      color: color,
                      backgroundColor: colors.surfaceSunken,
                    ),
                  ),
                ),
              ),
            if (reset != null)
              Padding(
                padding: const EdgeInsets.only(top: DsSpace.s4),
                child: Text(
                  reset,
                  style: dsTextStyle(DsType.caption)
                      .copyWith(color: colors.textSecondary),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// Reports the height of [child] after a layout that changed it.
class _Measured extends SingleChildRenderObjectWidget {
  const _Measured({required this.onHeight, required super.child});

  final void Function(double height) onHeight;

  @override
  _MeasuredBox createRenderObject(BuildContext context) =>
      _MeasuredBox(onHeight);

  @override
  void updateRenderObject(BuildContext context, _MeasuredBox box) =>
      box.onHeight = onHeight;
}

class _MeasuredBox extends RenderProxyBox {
  _MeasuredBox(this.onHeight);

  void Function(double height) onHeight;
  double? _last;

  @override
  void performLayout() {
    super.performLayout();
    final height = size.height;
    if (height == _last) return;
    _last = height;
    WidgetsBinding.instance.addPostFrameCallback((_) => onHeight(height));
  }
}
