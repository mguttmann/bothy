// SPDX-License-Identifier: Apache-2.0

/// The one mapping of the agent enums to the keys of their ICU `select` messages (audit finding
/// admin-ui-agents-apps-hosts-14): a renamed enum value cannot fall silently to `other`,
/// because each switch is exhaustive and a test checks every key against the messages.
library;

import '../data/agents_repository.dart' show AgentBillingMode;
import 'new_agent/agent_edit_changes.dart' show DefinitionChangeKind;
import 'new_agent/new_agent_draft.dart' show DraftOrigin;
import 'new_agent/new_agent_flow.dart' show NewAgentStepState, PersonalOffer;

/// The key of [mode] in `newAgentStepBilling` (`personal`, else `other`).
String billingStepKey(AgentBillingMode mode) => switch (mode) {
  AgentBillingMode.personal => 'personal',
  AgentBillingMode.organization => 'other',
  AgentBillingMode.unknown => 'other',
};

/// The key of [offer] in `newAgentPersonalNot` (`notSupported` and `offered` are `other`).
String personalOfferKey(PersonalOffer offer) => switch (offer) {
  PersonalOffer.notOnlyOwner => 'notOnlyOwner',
  PersonalOffer.runnerNotPersonal => 'runnerNotPersonal',
  PersonalOffer.notHolder => 'notHolder',
  PersonalOffer.contextUnknown => 'contextUnknown',
  PersonalOffer.notSupported => 'other',
  PersonalOffer.offered => 'other',
};

/// The key of [state] in `newAgentStepState` (`failed` is `other`).
String stepStateKey(NewAgentStepState state) => switch (state) {
  NewAgentStepState.waiting => 'waiting',
  NewAgentStepState.running => 'running',
  NewAgentStepState.done => 'finished',
  NewAgentStepState.failed => 'other',
};

/// The key of [kind] in `agentEditChange` (`toolClass` is `other`).
String definitionChangeKey(DefinitionChangeKind kind) => switch (kind) {
  DefinitionChangeKind.instructions => 'instructions',
  DefinitionChangeKind.skillAdded => 'skillAdded',
  DefinitionChangeKind.skillRemoved => 'skillRemoved',
  DefinitionChangeKind.skillChanged => 'skillChanged',
  DefinitionChangeKind.serverAdded => 'serverAdded',
  DefinitionChangeKind.serverRemoved => 'serverRemoved',
  DefinitionChangeKind.serverChanged => 'serverChanged',
  DefinitionChangeKind.setting => 'setting',
  DefinitionChangeKind.origin => 'origin',
  DefinitionChangeKind.toolClass => 'other',
};

/// The key of [origin] in `agentVersionLine` (`manual` is `other`).
String draftOriginKey(DraftOrigin origin) => switch (origin) {
  DraftOrigin.template => 'template',
  DraftOrigin.interview => 'interview',
  DraftOrigin.manual => 'other',
};
