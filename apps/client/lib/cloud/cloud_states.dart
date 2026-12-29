// SPDX-License-Identifier: Apache-2.0

/// The one table of the states of a cloud session in the apps (docs/spec/28-cloud-agents.md 10):
/// who has to act and the sentence for the owner, in both languages. A test compares it with
/// the table of the chapter, so no state can miss an actor or a sentence.
library;

import 'package:api_client/api_client.dart'
    show CloudActor, CloudRunState, CloudSession, CloudSessionState;
import 'package:l10n/l10n.dart';

/// What the apps say about one state.
final class CloudStateInfo {
  /// Creates the entry.
  const CloudStateInfo(this.runState, this.actor, this.sentence);

  /// The state of the run that belongs to it.
  final CloudRunState runState;

  /// Who has to act.
  final CloudActor actor;

  /// The sentence for the owner.
  final String Function(AppLocalizations l) sentence;
}

/// Every state the apps know, in the order of the chapter.
final Map<CloudSessionState, CloudStateInfo> cloudStates = {
  CloudSessionState.waitingPlace: CloudStateInfo(
    CloudRunState.queued,
    CloudActor.nobody,
    (l) => l.cloudStateWaitingPlace,
  ),
  CloudSessionState.waitingAccount: CloudStateInfo(
    CloudRunState.queued,
    CloudActor.nobody,
    (l) => l.cloudStateWaitingAccount,
  ),
  CloudSessionState.startsPaused: CloudStateInfo(
    CloudRunState.queued,
    CloudActor.owner,
    (l) => l.cloudStateStartsPaused,
  ),
  CloudSessionState.launching: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateLaunching,
  ),
  CloudSessionState.launchFailed: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateLaunchFailed,
  ),
  CloudSessionState.unknownDialog: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateUnknownDialog,
  ),
  CloudSessionState.starting: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateStarting,
  ),
  CloudSessionState.working: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateWorking,
  ),
  CloudSessionState.sending: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateSending,
  ),
  CloudSessionState.messageUnclear: CloudStateInfo(
    CloudRunState.running,
    CloudActor.owner,
    (l) => l.cloudStateMessageUnclear,
  ),
  CloudSessionState.unreadable: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateUnreadable,
  ),
  CloudSessionState.settling: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateSettling,
  ),
  CloudSessionState.limitReached: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateLimitReached,
  ),
  CloudSessionState.loginExpired: CloudStateInfo(
    CloudRunState.running,
    CloudActor.owner,
    (l) => l.cloudStateLoginExpired,
  ),
  CloudSessionState.machineLost: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateMachineLost,
  ),
  CloudSessionState.finished: CloudStateInfo(
    CloudRunState.completed,
    CloudActor.nobody,
    (l) => l.cloudStateFinished,
  ),
  CloudSessionState.finishedWithoutMarker: CloudStateInfo(
    CloudRunState.completed,
    CloudActor.nobody,
    (l) => l.cloudStateFinishedWithoutMarker,
  ),
  CloudSessionState.stopping: CloudStateInfo(
    CloudRunState.cancelled,
    CloudActor.nobody,
    (l) => l.cloudStateStopping,
  ),
  CloudSessionState.stopped: CloudStateInfo(
    CloudRunState.cancelled,
    CloudActor.nobody,
    (l) => l.cloudStateStopped,
  ),
  CloudSessionState.outOfTime: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateOutOfTime,
  ),
};

/// What the apps say about [session]: the entry of its state, or for a state of a newer server
/// the neutral sentence with the run state and the actor the server names.
///
/// Example: `cloudStateOf(session).sentence(l)`.
CloudStateInfo cloudStateOf(CloudSession session) =>
    cloudStates[session.state] ??
    CloudStateInfo(session.runState, session.actor, (l) => l.cloudStateUnknown);
