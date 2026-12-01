// SPDX-License-Identifier: Apache-2.0

// Package wake holds the rules of wake-ups and autonomous inputs (09 section 5.8, stage AR) and of
// team channels (09 3.9): CheckWakeRequest checks a requested wake-up against its limits, the condition
// and note rules decide what a wake-up waits for and how its note reads, Autonomy bounds the chain
// of autonomous inputs, and the team rules check handles, find the handles a reply mentions and
// apply the safety brake.
//
// It builds only on the package field; it has no I/O, no clock and no context.
package wake
