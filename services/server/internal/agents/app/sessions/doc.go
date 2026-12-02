// SPDX-License-Identifier: Apache-2.0

// Package sessions holds the agent sessions of the agents module (M2-12, M2-13, M2-22): the use
// cases of agents.Sessions, agents.RunSessions and agents.ImportedSessions over the table
// agent_sessions, the import binding, the session cost sums and agent_session.changed. The outgoing
// ports are Store (adapters/postgres), ThreadInfos (chat) and the declared source agents.RunSource
// (runs).
//
// Example:
//
//	svc, err := sessions.New(cfg, sessions.Deps{...})
//	list, err := svc.List(ctx, caller, threadID)
package sessions
