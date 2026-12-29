// SPDX-License-Identifier: Apache-2.0

/// What the owner can decide about a cloud session (docs/spec/28-cloud-agents.md 17.2, 18.3):
/// stop it, say whether an uncertain message is sent again, and mark an end as done.
library;

import 'dart:async';

import 'package:api_client/api_client.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import 'cloud_api.dart';
import 'cloud_states.dart';
import 'cloud_widgets.dart' show CloudNote;

/// Whether [session] waits for the answer about a message. Without the ID of the message the
/// server takes no answer.
bool cloudAsksToSendAgain(CloudSession session) =>
    session.state == CloudSessionState.messageUnclear &&
    session.unclearMessageId != null &&
    session.sendAgain == null &&
    !cloudStopStands(session);

/// Whether [session] ended and needs the owner until it is marked as done.
bool cloudAsksForDone(CloudSession session) =>
    !cloudSessionOpen(session) &&
    cloudStateOf(session).actor == CloudActor.owner;

/// The buttons that fit the state of [session], or nothing.
class CloudSessionActions extends StatefulWidget {
  /// Creates the buttons; [withStop] adds "Stop" while the session is open.
  const CloudSessionActions({
    super.key,
    required this.port,
    required this.session,
    required this.refresh,
    this.withStop = false,
    this.onLate,
  });

  /// The server.
  final CloudPort port;

  /// The session.
  final CloudSession session;

  /// Reads the page again.
  final Future<void> Function() refresh;

  /// Whether to offer "Stop".
  final bool withStop;

  /// Takes the sentence for an answer that came too late, and null when a new wish starts, where
  /// these buttons may be gone after the refresh. Without it the sentence stands here.
  final ValueChanged<String?>? onLate;

  @override
  State<CloudSessionActions> createState() => _CloudSessionActionsState();
}

class _CloudSessionActionsState extends State<CloudSessionActions> {
  bool _busy = false;
  String? _message;

  Future<void> _run(Future<void> Function() wish) async {
    final l = AppLocalizations.of(context);
    final onLate = widget.onLate;
    setState(() {
      _busy = true;
      _message = null;
    });
    onLate?.call(null);
    String? message;
    try {
      await wish();
    } on Object catch (e) {
      final failure = apiFailureOrInternal(e);
      final late = switch (failure.reason) {
        'message_not_unclear' => l.cloudAnswerLate,
        'state_changed' || 'session_open' => l.cloudDoneLate,
        _ => null,
      };
      if (late == null) {
        message = apiFailureText(l, failure);
      } else if (onLate != null) {
        onLate(late);
      } else {
        message = late;
      }
    }
    await widget.refresh();
    if (!mounted) return;
    setState(() {
      _busy = false;
      _message = message;
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final CloudSessionActions(:port, :session, :withStop) = widget;
    final message = _message;
    final asks = cloudAsksToSendAgain(session);
    // Also after a stop: another one holds for work that began since (28 17.2).
    final stop = withStop && cloudSessionOpen(session);
    final done = cloudAsksForDone(session);
    Widget button(
      String key,
      String label,
      Future<void> Function() wish, {
      DsButtonStyle style = DsButtonStyle.secondary,
    }) => DsButton(
      key: ValueKey('cloud.session.$key'),
      label: label,
      style: style,
      onPressed: _busy ? null : () => unawaited(_run(wish)),
    );
    Future<void> answer({required bool sendAgain}) => port.answerSession(
      session.id,
      messageId: session.unclearMessageId!,
      sendAgain: sendAgain,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (asks || stop || done)
          Wrap(
            spacing: DsSpace.s8,
            runSpacing: DsSpace.s8,
            children: [
              if (asks) ...[
                button(
                  'sendAgain',
                  l.cloudSendAgain,
                  () => answer(sendAgain: true),
                  style: DsButtonStyle.primary,
                ),
                button(
                  'sendNot',
                  l.cloudSendNot,
                  () => answer(sendAgain: false),
                ),
              ],
              if (stop)
                button('stop', l.cloudStop, () => port.stopSession(session.id)),
              if (done)
                button('done', l.cloudDone, () => port.dismissSession(session)),
            ],
          ),
        if (message != null)
          Semantics(
            liveRegion: true,
            child: CloudNote(message, color: context.dsColors.dangerFg),
          ),
      ],
    );
  }
}
