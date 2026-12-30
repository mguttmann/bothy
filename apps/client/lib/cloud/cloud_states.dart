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
  CloudSessionState.accountBlocked: CloudStateInfo(
    CloudRunState.queued,
    CloudActor.owner,
    (l) => l.cloudStateAccountBlocked,
  ),
  CloudSessionState.clockUnknown: CloudStateInfo(
    CloudRunState.queued,
    CloudActor.owner,
    (l) => l.cloudStateClockUnknown,
  ),
  CloudSessionState.startsPaused: CloudStateInfo(
    CloudRunState.queued,
    CloudActor.owner,
    (l) => l.cloudStateStartsPaused,
  ),
  CloudSessionState.notPrepared: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateNotPrepared,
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
  CloudSessionState.importing: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateImporting,
  ),
  CloudSessionState.waitingAgent: CloudStateInfo(
    CloudRunState.running,
    CloudActor.nobody,
    (l) => l.cloudStateWaitingAgent,
  ),
  CloudSessionState.clientMissing: CloudStateInfo(
    CloudRunState.running,
    CloudActor.owner,
    (l) => l.cloudStateClientMissing,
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
  CloudSessionState.paidUsageOn: CloudStateInfo(
    CloudRunState.running,
    CloudActor.owner,
    (l) => l.cloudStatePaidUsageOn,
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
  CloudSessionState.importFailed: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateImportFailed,
  ),
  CloudSessionState.limitTooLong: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateLimitTooLong,
  ),
  CloudSessionState.recordsBroken: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateRecordsBroken,
  ),
  CloudSessionState.resultRefused: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateResultRefused,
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
  CloudSessionState.platformTools: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStatePlatformTools,
  ),
  CloudSessionState.outOfTime: CloudStateInfo(
    CloudRunState.failed,
    CloudActor.owner,
    (l) => l.cloudStateOutOfTime,
  ),
};

/// Whether the run of [session] is queued or running.
bool cloudSessionOpen(CloudSession session) =>
    switch (cloudStates[session.state]?.runState ?? session.runState) {
      CloudRunState.queued || CloudRunState.running => true,
      _ => false,
    };

/// Whether the owner's wish to stop [session] is still about what it does now.
///
/// The server may keep a wish on a session that ended (28 17.2), and work can begin again there. So
/// a state that waits for the owner counts again when it came after the wish.
bool cloudStopStands(CloudSession session) {
  final wish = session.stopRequestedAt;
  if (wish == null || !cloudSessionOpen(session)) return false;
  final actor = cloudStates[session.state]?.actor ?? session.actor;
  return actor != CloudActor.owner || !session.stateSince.isAfter(wish);
}

/// What the apps say about [session]: the entry of its state, or, once the owner decided, what
/// happens next; until the service reports it, nobody has to act any more. For a state of a
/// newer service or server it is a neutral sentence with the run state and the actor the server
/// names.
///
/// Example: `cloudStateOf(session).sentence(l)`.
CloudStateInfo cloudStateOf(CloudSession session) {
  CloudStateInfo decided(String Function(AppLocalizations l) sentence) =>
      CloudStateInfo(session.runState, CloudActor.nobody, sentence);
  if (cloudStopStands(session)) return decided((l) => l.cloudStopAsked);
  final known = cloudStates[session.state];
  // The owner marked the end as done (28 17.2): what happened stays, nobody has to act.
  if (known != null && session.dismissedAt != null) {
    return CloudStateInfo(known.runState, CloudActor.nobody, known.sentence);
  }
  if (session.state == CloudSessionState.messageUnclear) {
    switch (session.sendAgain) {
      case true:
        return decided((l) => l.cloudAnswerSend);
      case false:
        return decided((l) => l.cloudAnswerLeave);
      case null:
    }
  }
  return known ??
      CloudStateInfo(
        session.runState,
        session.actor,
        session.state == CloudSessionState.unknown
            ? (l) => l.cloudStateServiceUnknown
            : (l) => l.cloudStateUnknown,
      );
}
