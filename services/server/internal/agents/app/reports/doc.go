// SPDX-License-Identifier: Apache-2.0

// Package reports applies the members of a heartbeat that belong to the projects of a runner or
// to another module (V3-74): project readiness and the folder moves of deleted forums through chat
// (M2-03, D-DEL-11), the reported project folders (M4-44) and the wait reasons of the queued runs
// through runs (F-WARTESCHLANGE-GRUND); and it answers listAgentProjectFolders
// (agents.ProjectFolderList). The presence tracker calls Apply in every heartbeat. The readiness
// port of chat and the wait port of runs exist only after the agents step, so internal/wire binds
// them later and the start fails while one is unbound (CheckBound).
//
// Example:
//
//	rp, err := reports.New(reports.Config{PersistInterval: cfg.PersistInterval}, reports.Deps{Store: repo, UoW: uow, Authorizer: az})
//	rp.BindReadiness(chatService)
//	trash, err := rp.Apply(ctx, agentID, report, now)
package reports
