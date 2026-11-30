// SPDX-License-Identifier: Apache-2.0

/// Changing an outgoing webhook subscription: its address and event types
/// (`updateWebhookSubscription`, docs/api/webhooks.md; audit finding fn-extensions-sdks-9).
library;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../common/problem_banner.dart';
import '../data/admin_repository.dart';
import '../data/apps_repository.dart';

/// The form "Change subscription" of [subscription]: the address (`https`) and the event types
/// out of [events] (the installation's granted events) and the ones the subscription has. It
/// sends only the members that changed and runs the call itself, so a refusal (for example a
/// host outside `webhook.allowed_hosts`) is shown in the form; pops the answer on success,
/// null for "Cancel".
///
/// Keys: `subs.editForm`, `subs.editUrl`, `subs.editEvent.<type>`, `subs.editSubmit`,
/// `subs.editCancel`, `subs.editFailure`.
///
/// Example: `SubscriptionEditDialog.show(context, repository: r, subscription: s, events: e)`.
class SubscriptionEditDialog extends StatefulWidget {
  /// Creates the form.
  const SubscriptionEditDialog({
    super.key,
    required this.repository,
    required this.subscription,
    required this.events,
  });

  /// The administration's calls.
  final AdminRepository repository;

  /// The subscription to change.
  final AppSubscription subscription;

  /// The event types the installation granted.
  final List<String> events;

  /// Shows the form over [context]; returns the server's answer or null.
  static Future<SubscriptionSaved?> show(
    BuildContext context, {
    required AdminRepository repository,
    required AppSubscription subscription,
    required List<String> events,
  }) => showDialog<SubscriptionSaved>(
    context: context,
    barrierDismissible: false,
    builder: (_) => SubscriptionEditDialog(
      repository: repository,
      subscription: subscription,
      events: events,
    ),
  );

  @override
  State<SubscriptionEditDialog> createState() => _SubscriptionEditDialogState();
}

class _SubscriptionEditDialogState extends State<SubscriptionEditDialog> {
  late final TextEditingController _url = TextEditingController(
    text: widget.subscription.url,
  );
  late final Set<String> _events = {...widget.subscription.eventTypes};
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _url.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  List<String> get _offered => [
    ...widget.events,
    for (final e in widget.subscription.eventTypes)
      if (!widget.events.contains(e)) e,
  ];

  bool get _https {
    final uri = Uri.tryParse(_url.text.trim());
    return uri != null && uri.scheme == 'https' && uri.host.isNotEmpty;
  }

  List<String> get _chosen => [
    for (final e in _offered)
      if (_events.contains(e)) e,
  ];

  bool get _urlChanged => _url.text.trim() != widget.subscription.url;

  bool get _eventsChanged {
    final before = widget.subscription.eventTypes.toSet();
    return before.length != _events.length || !before.containsAll(_events);
  }

  Future<void> _submit() async {
    final l = AppLocalizations.of(context);
    final s = widget.subscription;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final saved = await widget.repository.updateSubscription(
        s.id,
        url: _urlChanged ? _url.text.trim() : null,
        eventTypes: _eventsChanged ? _chosen : null,
        purpose: l.adminHookPurposeChange(s.url),
      );
      if (mounted) Navigator.of(context).pop(saved);
    } on Object catch (e) {
      // A cancelled step-up says nothing; the form stays as it was.
      final failure = adminFailure(l, e);
      if (mounted) setState(() => _error = failure?.text);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final typed = _url.text.trim();
    final canSubmit =
        !_busy &&
        _https &&
        _events.isNotEmpty &&
        (_urlChanged || _eventsChanged);
    return AlertDialog(
      key: const ValueKey('subs.editForm'),
      backgroundColor: colors.surfaceRaised,
      title: Text(
        l.adminHookEditTitle(widget.subscription.url),
        style: dsTextStyle(DsType.title).copyWith(color: colors.textPrimary),
      ),
      content: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: DsLayout.overlayWidth),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (_error case final error?) ...[
                DsBanner(
                  key: const ValueKey('subs.editFailure'),
                  tone: DsTone.danger,
                  text: error,
                  liveRegion: true,
                ),
                const SizedBox(height: DsSpace.s8),
              ],
              TextField(
                key: const ValueKey('subs.editUrl'),
                controller: _url,
                enabled: !_busy,
                keyboardType: TextInputType.url,
                decoration: InputDecoration(
                  labelText: l.adminHookUrl,
                  errorText: typed.isEmpty || _https
                      ? null
                      : l.adminHookUrlHttps,
                ),
              ),
              const SizedBox(height: DsSpace.s16),
              Text(
                l.adminHookEventTypes,
                style: dsTextStyle(DsType.bodyStrong)
                    .copyWith(color: colors.textPrimary),
              ),
              for (final e in _offered)
                CheckboxListTile(
                  key: ValueKey('subs.editEvent.$e'),
                  contentPadding: EdgeInsets.zero,
                  controlAffinity: ListTileControlAffinity.leading,
                  value: _events.contains(e),
                  onChanged: _busy
                      ? null
                      : (v) => setState(
                          () => v == true ? _events.add(e) : _events.remove(e),
                        ),
                  title: Text(e),
                ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          key: const ValueKey('subs.editCancel'),
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: Text(l.selfCancel),
        ),
        FilledButton(
          key: const ValueKey('subs.editSubmit'),
          onPressed: canSubmit ? _submit : null,
          child: Text(l.adminHookEditSubmit),
        ),
      ],
    );
  }
}
