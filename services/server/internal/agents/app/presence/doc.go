// SPDX-License-Identifier: Apache-2.0

// Package presence holds the presence of the agents module (M2-20, M7-17): the process-wide
// Tracker of agents.Presence (heartbeat, deadline, mismatch times, the flush of the stored
// presence and the presence gauges), the reader of the stored heartbeats for the stall check of
// runs (HeartbeatReader, agents.Heartbeats) and the stored presence of the status page
// (StatusSource, agents.StatusAgents). The members of a heartbeat that belong to the projects of
// the runner or to another module are applied by the port Reports (package reports, V3-74); the
// outgoing port over the reported columns of agents is Store (adapters/postgres).
//
// Example:
//
//	tr, err := presence.New(cfg, presence.Deps{Store: repo, Principals: dir, UoW: uow, Authorizer: az,
//		Audit: rec, Reports: reportsService})
//	st, err := tr.Heartbeat(ctx, body)
package presence
