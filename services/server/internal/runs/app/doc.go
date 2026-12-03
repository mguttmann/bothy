// SPDX-License-Identifier: Apache-2.0

// Package app holds the use cases of the runs module. Service composes sub-services along the
// themes of the module (docs/design/runs-structure.md): acceptance (the trigger decision and the
// acceptance of a triggering message, the hold of an invocation, retrigger and retry), runLifecycle
// (Open and Transition, the compare-and-swap of 03 runs on state and version, start, wait, finish,
// cancel, the stall check and the patch), delivery (the check before every hand-over and its
// invocation token), cards (components, interactions, commands, autocompletion and the app
// dispatch), reads (the reads, the run history, the live box, the run context and the gauge
// bothy.run.active), Followups, wakeOps and teamOps. Each sub-service holds the collaborators it
// uses in its own dependency struct and names the sub-services it calls; New requires every field
// of Deps. Acceptor is the in-transaction subscriber of the events of other modules. The tables are
// reached through Repository and the other store ports (adapters/postgres); the lock order is the
// one of the README section "Concepts".
//
// Example:
//
//	svc, err := app.New(cfg, app.Deps{Repo: repo, UoW: uow, Authorizer: az, ...}) // every field set
package app
