// SPDX-License-Identifier: Apache-2.0

/// The settings of the area Cloud (docs/spec/28-cloud-agents.md 17.4, 18.7): pause the starts,
/// the default place and the limits, stored with the version of the settings as `If-Match`.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide ConsumerState;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import '../app/app_platform.dart';
import '../app/providers/ports.dart';
import 'cloud_api.dart';
import 'cloud_bar.dart' show cloudBarSettingProvider;
import 'cloud_place_dialog.dart' show cloudPlaceLabel;
import 'cloud_polled.dart';
import 'cloud_widgets.dart';

/// Whether [error] is the refusal of an old version (`412 version_conflict`).
bool cloudVersionConflict(Object error) =>
    apiFailureOf(error)?.code == 'version_conflict';

/// Pauses or resumes the starts and leaves every other wish as the server has it. Returns the
/// sentence of the failure, or null.
///
/// It reads the settings first, so it changes the switch alone; when they change in between it
/// reads them once more.
Future<String?> cloudPauseStarts(
  AppLocalizations l,
  CloudPort port, {
  required bool paused,
}) async {
  Future<void> put() async {
    final now = await port.settings();
    await port.putSettings(
      _put(now, (b) => b..startsPaused = paused),
      now.version,
    );
  }

  try {
    try {
      await put();
    } on Object catch (e) {
      if (!cloudVersionConflict(e)) rethrow;
      await put();
    }
    return null;
  } on Object catch (e) {
    return apiFailureText(l, apiFailureOrInternal(e));
  }
}

CloudSettingsPut _put(
  CloudSettings from,
  void Function(CloudSettingsPutBuilder b) change,
) => CloudSettingsPut((b) {
  b
    ..startsPaused = from.startsPaused
    ..defaultPlace = from.defaultPlace
    ..maxSessions = from.maxSessions
    ..maxSessionsPerAccount = from.maxSessionsPerAccount
    ..maxOrdersPerRun = from.maxOrdersPerRun
    ..maxOrdersPerDay = from.maxOrdersPerDay;
  change(b);
});

/// The settings over [port].
class CloudSettingsView extends StatelessWidget {
  /// Creates the view.
  const CloudSettingsView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  @override
  Widget build(BuildContext context) => CloudPolled<CloudSettings>(
    load: port.settings,
    builder: (context, settings, refresh) =>
        _SettingsForm(port: port, settings: settings, refresh: refresh),
  );
}

/// The switch of the accounts in the menu bar or the notification area on this device
/// (28 18.9); nothing on a phone.
class _BarSwitch extends StatelessWidget {
  const _BarSwitch();

  @override
  Widget build(BuildContext context) => Consumer(
    builder: (context, ref, _) {
      final l = AppLocalizations.of(context);
      final platform = ref.watch(appPortsProvider).platform;
      final macos = platform == AppPlatform.macos;
      if (!macos && platform != AppPlatform.windows) {
        return const SizedBox.shrink();
      }
      final on = ref.watch(cloudBarSettingProvider);
      return SwitchListTile(
        key: const ValueKey('cloud.settings.bar'),
        contentPadding: EdgeInsets.zero,
        title: Text(macos ? l.cloudSetMenuBar : l.cloudSetNotificationArea),
        subtitle: Text(
          on.hasError
              ? l.cloudSetBarFailed
              : macos
              ? l.cloudSetMenuBarHint
              : l.cloudSetNotificationAreaHint,
        ),
        value: on.value ?? false,
        onChanged: on.isLoading
            ? null
            : (v) =>
                  unawaited(ref.read(cloudBarSettingProvider.notifier).set(v)),
      );
    },
  );
}

/// The four limits in their order.
enum _Limit { sessions, perAccount, perRun, perDay }

class _SettingsForm extends StatefulWidget {
  const _SettingsForm({
    required this.port,
    required this.settings,
    required this.refresh,
  });

  final CloudPort port;
  final CloudSettings settings;
  final Future<void> Function() refresh;

  @override
  State<_SettingsForm> createState() => _SettingsFormState();
}

class _SettingsFormState extends State<_SettingsForm> {
  /// The limits of `CloudSettingsPut` (openapi.yaml).
  static const int _min = 1;
  static const int _max = 10000;

  final Map<_Limit, TextEditingController> _limits = {
    for (final limit in _Limit.values) limit: TextEditingController(),
  };

  /// The settings the entries started from; their version goes into `If-Match`.
  late CloudSettings _base;
  late CloudPlaceValue _place;
  bool? _pausing;
  bool _saving = false;
  bool _saved = false;
  String? _failure;

  static int? _limitOf(CloudSettings s, _Limit limit) => switch (limit) {
    _Limit.sessions => s.maxSessions,
    _Limit.perAccount => s.maxSessionsPerAccount,
    _Limit.perRun => s.maxOrdersPerRun,
    _Limit.perDay => s.maxOrdersPerDay,
  };

  bool get _dirty =>
      _place != _base.defaultPlace ||
      _Limit.values.any(
        (limit) => _limits[limit]!.text.trim() != _text(_base, limit),
      );

  static String _text(CloudSettings s, _Limit limit) =>
      _limitOf(s, limit)?.toString() ?? '';

  @override
  void initState() {
    super.initState();
    _adopt(widget.settings);
  }

  @override
  void didUpdateWidget(_SettingsForm old) {
    super.didUpdateWidget(old);
    final next = widget.settings;
    if (next.version == _base.version || _saving) return;
    // The switch above the form changes the version too; it is no conflict for the form.
    final sameForm =
        next.defaultPlace == _base.defaultPlace &&
        _Limit.values.every((x) => _limitOf(next, x) == _limitOf(_base, x));
    if (!_dirty) {
      _adopt(next);
    } else if (sameForm) {
      _base = next;
    }
  }

  @override
  void dispose() {
    for (final c in _limits.values) {
      c.dispose();
    }
    super.dispose();
  }

  void _adopt(CloudSettings settings) {
    _base = settings;
    _place = settings.defaultPlace;
    for (final limit in _Limit.values) {
      _limits[limit]!.text = _text(settings, limit);
    }
  }

  /// The number in the field of [limit]: null for an empty field, [ok] false for anything the
  /// server would refuse.
  ({bool ok, int? value}) _value(_Limit limit) {
    final text = _limits[limit]!.text.trim();
    if (text.isEmpty) return (ok: true, value: null);
    final value = int.tryParse(text);
    return (ok: value != null && value >= _min && value <= _max, value: value);
  }

  Future<void> _pause(bool paused) async {
    final l = AppLocalizations.of(context);
    setState(() {
      _pausing = paused;
      _failure = null;
      _saved = false;
    });
    final failure = await cloudPauseStarts(l, widget.port, paused: paused);
    await widget.refresh();
    if (!mounted) return;
    setState(() {
      _pausing = null;
      _failure = failure;
    });
  }

  Future<void> _save() async {
    final l = AppLocalizations.of(context);
    setState(() {
      _saving = true;
      _saved = false;
      _failure = null;
    });
    CloudSettings? next;
    String? failure;
    try {
      next = await widget.port.putSettings(
        _put(
          _base,
          (b) => b
            ..defaultPlace = _place
            ..maxSessions = _value(_Limit.sessions).value
            ..maxSessionsPerAccount = _value(_Limit.perAccount).value
            ..maxOrdersPerRun = _value(_Limit.perRun).value
            ..maxOrdersPerDay = _value(_Limit.perDay).value,
        ),
        _base.version,
      );
    } on Object catch (e) {
      if (cloudVersionConflict(e)) {
        failure = l.cloudSetConflict;
        // The entries stay; the next save applies them to what the server has now.
        try {
          final now = await widget.port.settings();
          if (mounted) _base = now;
        } on Object catch (e) {
          failure = apiFailureText(l, apiFailureOrInternal(e));
        }
      } else {
        failure = apiFailureText(l, apiFailureOrInternal(e));
      }
    }
    if (!mounted) return;
    setState(() {
      _saving = false;
      _failure = failure;
      _saved = failure == null;
      if (next != null) _adopt(next);
    });
    await widget.refresh();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final format = dsFormat(context);
    final failure = _failure;
    final valid = _Limit.values.every((x) => _value(x).ok);
    Widget field(_Limit limit, String label) => Padding(
      padding: const EdgeInsets.only(bottom: DsSpace.s12),
      child: TextField(
        key: ValueKey('cloud.limit.${limit.name}'),
        controller: _limits[limit],
        enabled: !_saving,
        keyboardType: TextInputType.number,
        inputFormatters: [FilteringTextInputFormatter.digitsOnly],
        onChanged: (_) => setState(() => _saved = false),
        decoration: InputDecoration(
          labelText: label,
          errorMaxLines: 3,
          errorText: _value(limit).ok
              ? null
              : l.cloudSetInvalid(format.count(_min), format.count(_max)),
        ),
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SwitchListTile(
          key: const ValueKey('cloud.settings.pause'),
          contentPadding: EdgeInsets.zero,
          title: Text(l.cloudSetPause),
          subtitle: Text(l.cloudSetPauseHint),
          value: _pausing ?? widget.settings.startsPaused,
          onChanged: _pausing != null || _saving
              ? null
              : (v) => unawaited(_pause(v)),
        ),
        const _BarSwitch(),
        CloudHeading(l.cloudSetDefault),
        CloudNote(l.cloudSetDefaultHint),
        RadioGroup<CloudPlaceValue>(
          groupValue: _place,
          onChanged: (v) {
            if (v == null || _saving) return;
            setState(() {
              _place = v;
              _saved = false;
            });
          },
          child: Column(
            children: [
              for (final place in [
                CloudPlaceValue.cloud,
                CloudPlaceValue.local,
              ])
                RadioListTile<CloudPlaceValue>(
                  key: ValueKey('cloud.default.${place.name}'),
                  contentPadding: EdgeInsets.zero,
                  value: place,
                  title: Text(cloudPlaceLabel(l, place)),
                ),
            ],
          ),
        ),
        CloudHeading(l.cloudSetLimits),
        CloudNote(l.cloudSetLimitsHint),
        const SizedBox(height: DsSpace.s12),
        field(_Limit.sessions, l.cloudSetMaxSessions),
        field(_Limit.perAccount, l.cloudSetMaxPerAccount),
        field(_Limit.perRun, l.cloudSetMaxPerRun),
        field(_Limit.perDay, l.cloudSetMaxPerDay),
        if (failure != null)
          Padding(
            key: const ValueKey('cloud.settings.failure'),
            padding: const EdgeInsets.only(bottom: DsSpace.s12),
            child: DsBanner(
              tone: DsTone.warning,
              text: failure,
              liveRegion: true,
            ),
          ),
        Wrap(
          spacing: DsSpace.s12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            DsButton(
              key: const ValueKey('cloud.settings.save'),
              label: l.cloudSave,
              style: DsButtonStyle.primary,
              loading: _saving,
              onPressed: _saving || !_dirty || !valid
                  ? null
                  : () => unawaited(_save()),
            ),
            if (_saved)
              Semantics(
                liveRegion: true,
                child: CloudNote(l.cloudSetSaved, color: colors.successFg),
              ),
          ],
        ),
      ],
    );
  }
}
