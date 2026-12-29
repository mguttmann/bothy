// SPDX-License-Identifier: Apache-2.0

/// The switch cloud, local or inherited of a channel and of a chat (docs/spec/
/// 28-cloud-agents.md 16, 18.5): an entry of the channel menu and of the chat menu for owners
/// that opens a dialog with the three choices, the reason, and what applies now and why.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide Channel, ChannelKind, Space;
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show Channel, ChannelKind, ThreadId;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import 'cloud_api.dart';
import 'cloud_widgets.dart';
import 'providers.dart';

/// The name of [place].
String cloudPlaceLabel(AppLocalizations l, CloudPlaceValue place) =>
    switch (place) {
      CloudPlaceValue.cloud => l.cloudPlaceCloud,
      CloudPlaceValue.local => l.cloudPlaceLocal,
      _ => l.cloudPlaceUnknown,
    };

/// Where a place comes from.
String cloudSourceLabel(AppLocalizations l, CloudPlaceSource source) =>
    switch (source) {
      CloudPlaceSource.thread => l.cloudSourceThread,
      CloudPlaceSource.channel => l.cloudSourceChannel,
      _ => l.cloudSourceDefault,
    };

/// "Cloud or local..." of the menu of [channel], or with [thread] of the menu of that chat; none
/// for a person the area Cloud is not for, for a direct message, which has no switch (28 16.1),
/// and for the main history of a text channel, whose switch is the one of the channel.
List<Widget> cloudPlaceMenuItems(
  BuildContext context,
  WidgetRef ref,
  Channel channel, {
  ThreadId? thread,
}) {
  if (channel.kind == ChannelKind.dm ||
      (thread != null && thread == channel.mainThreadId)) {
    return const [];
  }
  final port = ref.watch(cloudPortProvider);
  if (port == null || !(ref.watch(cloudAvailableProvider).value ?? false)) {
    return const [];
  }
  return [
    DsMenuItem(
      key: const ValueKey('menu.cloudPlace'),
      onPressed: () => unawaited(
        showCloudPlaceDialog(
          context,
          port,
          thread == null ? CloudPlaceTarget.channel : CloudPlaceTarget.thread,
          thread?.value ?? channel.id.value,
        ),
      ),
      child: Text(AppLocalizations.of(context).cloudPlaceMenu),
    ),
  ];
}

/// Opens the dialog of the switch of [target] [id]; completes with whether it was changed.
Future<bool> showCloudPlaceDialog(
  BuildContext context,
  CloudPort port,
  CloudPlaceTarget target,
  String id,
) async =>
    await showDialog<bool>(
      context: context,
      builder: (_) => CloudPlaceDialog(port: port, target: target, id: id),
    ) ??
    false;

/// The dialog.
class CloudPlaceDialog extends StatefulWidget {
  /// Creates the dialog.
  const CloudPlaceDialog({
    super.key,
    required this.port,
    required this.target,
    required this.id,
  });

  /// The server.
  final CloudPort port;

  /// Channel or chat.
  final CloudPlaceTarget target;

  /// The ID of the channel or chat.
  final String id;

  @override
  State<CloudPlaceDialog> createState() => _CloudPlaceDialogState();
}

class _CloudPlaceDialogState extends State<CloudPlaceDialog> {
  final TextEditingController _reason = TextEditingController();
  CloudPlace? _current;
  CloudPlaceChoice? _choice;
  bool _busy = true;
  String? _failure;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final place = await widget.port.place(widget.target, widget.id);
      if (!mounted) return;
      setState(() {
        _busy = false;
        _current = place;
        _choice = place.place;
        _reason.text = place.reason ?? '';
      });
    } on Object catch (e) {
      _failed(e);
    }
  }

  void _failed(Object error) {
    if (!mounted) return;
    final l = AppLocalizations.of(context);
    final failure = apiFailureOrInternal(error);
    setState(() {
      _busy = false;
      // The reason is the only free text, so an invalid input is about it (28 18.5).
      _failure = failure.code == 'validation_failed'
          ? l.cloudPlaceReasonRefused
          : apiFailureText(l, failure);
    });
  }

  Future<void> _save() async {
    final choice = _choice!;
    final reason = _reason.text.trim();
    setState(() {
      _busy = true;
      _failure = null;
    });
    try {
      await widget.port.setPlace(
        widget.target,
        widget.id,
        CloudPlacePut(
          (b) => b
            ..place = choice
            ..reason = choice == CloudPlaceChoice.inherit || reason.isEmpty
                ? null
                : reason,
        ),
      );
    } on Object catch (e) {
      return _failed(e);
    }
    if (mounted) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final current = _current;
    final failure = _failure;
    final own = _choice != null && _choice != CloudPlaceChoice.inherit;
    Widget choice(CloudPlaceChoice value, String label, String hint) =>
        RadioListTile<CloudPlaceChoice>(
          key: ValueKey('cloudPlace.${value.name}'),
          contentPadding: EdgeInsets.zero,
          value: value,
          title: Text(label),
          subtitle: Text(hint),
        );
    return AlertDialog(
      title: Text(l.cloudPlaceTitle),
      scrollable: true,
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (current == null && failure == null)
            const Center(child: CircularProgressIndicator()),
          if (current != null) ...[
            Text(
              l.cloudPlaceApplies(
                cloudPlaceLabel(l, current.effective),
                cloudSourceLabel(l, current.source_),
              ),
              key: const ValueKey('cloudPlace.applies'),
              style: dsTextStyle(DsType.bodyStrong)
                  .copyWith(color: context.dsColors.textPrimary),
            ),
            RadioGroup<CloudPlaceChoice>(
              groupValue: _choice,
              onChanged: (v) {
                if (!_busy) setState(() => _choice = v);
              },
              child: Column(
                children: [
                  choice(
                    CloudPlaceChoice.inherit,
                    l.cloudPlaceInherit,
                    widget.target == CloudPlaceTarget.channel
                        ? l.cloudPlaceInheritChannelHint
                        : l.cloudPlaceInheritThreadHint,
                  ),
                  choice(
                    CloudPlaceChoice.cloud,
                    l.cloudPlaceCloud,
                    l.cloudPlaceCloudHint,
                  ),
                  choice(
                    CloudPlaceChoice.local,
                    l.cloudPlaceLocal,
                    l.cloudPlaceLocalHint,
                  ),
                ],
              ),
            ),
            if (own)
              TextField(
                key: const ValueKey('cloudPlace.reason'),
                controller: _reason,
                enabled: !_busy,
                maxLength: _reasonMax,
                decoration: InputDecoration(labelText: l.cloudPlaceReason),
              ),
            const SizedBox(height: DsSpace.s8),
            CloudNote(l.cloudPlaceFromNext),
          ],
          if (failure != null) ...[
            const SizedBox(height: DsSpace.s8),
            CloudNote(failure, color: context.dsColors.dangerFg),
          ],
        ],
      ),
      actions: [
        DsButton(
          key: const ValueKey('cloudPlace.cancel'),
          label: l.cloudCancel,
          onPressed: () => Navigator.of(context).pop(false),
        ),
        DsButton(
          key: const ValueKey('cloudPlace.save'),
          label: l.cloudSave,
          style: DsButtonStyle.primary,
          loading: _busy && current != null,
          onPressed: _busy || current == null ? null : () => unawaited(_save()),
        ),
      ],
    );
  }
}

/// `CloudPlacePut.reason` takes this many characters (openapi.yaml).
const int _reasonMax = 200;
