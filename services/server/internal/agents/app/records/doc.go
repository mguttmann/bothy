// SPDX-License-Identifier: Apache-2.0

// Package records holds the agent records of the agents module (M1-51, A1-03): the use cases of
// agents.Agents and agents.Hosting on the table agents (create, update, disable, enable, the
// backend policy, the tool class, the guided switch of M2-21 and the hosting of built-in agents,
// whose rules every change of a record checks in the same unit of work), the reads of other
// modules (Facts: agents.Facts, agents.BackendSource, identity.HostedAgents) and the trigger set of
// getAgentTriggerers (TriggerSet). Each use case loads its resource, calls authorize with the
// action of docs/spec/05-actions.md section 4.10, runs its writes in one unit of work of
// kernel/txn with the allow audit entry and agent.updated, and declares the rights change where
// the column "Permissions" says yes, so the rights hook of authz raises permission_version and
// checks I1 before the commit. The outgoing ports are Store (the table agents), DefinitionStore,
// Cursors, PresenceView (package presence) and the ports of identity (PrincipalWriter, Directory,
// the token revocation).
//
// Example:
//
//	svc, err := records.New(records.Config{PageSizeDefault: 50, PageSizeMax: 200, ReasonMaxChars: 500}, records.Deps{...})
//	agent, err := svc.SetBillingMode(ctx, caller, agentID, agents.BillingModeCmd{
//		BillingMode: agents.BillingOrganization, Reason: "Switch to the company key",
//		IfMatch: agents.Precondition{Present: true, Valid: true, Version: 3},
//	})
package records
