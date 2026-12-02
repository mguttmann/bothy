// SPDX-License-Identifier: Apache-2.0

// Package commands holds the slash command register of the agents module (M2-16, M2-25): the use
// cases of agents.Commands and agents.OwnedCommands over the table commands, the scope and
// visibility rules and command.changed. The outgoing ports are Store (adapters/postgres),
// PrincipalLocker (identity) and the channel facts of chat.
//
// Example:
//
//	svc, err := commands.New(cfg, commands.Deps{Store: repo, UoW: uow, Authorizer: az, Audit: rec,
//		Events: appender, Principals: principals, Channels: chatService})
//	cmd, err := svc.Register(ctx, agents.RegisterCommand{...})
package commands
