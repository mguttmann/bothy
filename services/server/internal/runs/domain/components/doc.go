// SPDX-License-Identifier: Apache-2.0

// Package components holds the rules of cards, interactions and commands (09 sections 10, 11 and
// 21):
//
//   - CheckCard and CheckDefinition check component.v1 with the configured limits, CheckValues and
//     SameValues the values of an interaction against the definition.
//   - EffectiveState, StateTransition and RouteInteraction decide what an interaction does, and the
//     payload builders write interaction.created.
//   - ValidateOptionValues and the payloads of command.invoked are the command execution; the
//     autocomplete rules validate a query and an answer; the app owner rules map the outcome of an
//     app to the next interaction state.
//
// It builds on the packages trigger, lifecycle, token and field; it has no I/O, no clock and no
// context.
package components
