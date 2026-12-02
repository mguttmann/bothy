// SPDX-License-Identifier: Apache-2.0

// Package builtin holds the built-in agents of the agents module (stage A1,
// docs/spec/26-builtin-agents.md): the versions of their definitions (Definitions,
// agents.Definitions, A1-02), the template catalogue (TemplateService, agents.Templates, A1-06) and
// the interview of "New agent" (Interviewer, agents.Interviewer, A1-07). The definitions write the
// agents row through the port Records (package records), which raises its version with
// agent.updated; the hosting of built-in agents stays with the records, whose own changes check its
// rules in the same unit of work.
//
// Example:
//
//	defs, err := builtin.NewDefinitions(cfg, builtin.DefinitionsDeps{Records: recordsService, Store: repo,
//		UoW: uow, Events: appender, Cursors: cursors})
//	v, err := defs.PutDefinition(ctx, owner, agentID, agents.PutDefinitionCmd{...})
package builtin
