// SPDX-License-Identifier: Apache-2.0

// Package patch holds the live-box patch of a run document (09 section 5.3, ADR 0025): ParseOps
// checks RFC 6902 operations on the paths a run may change, Apply applies them to the stored state
// and returns the changes to write, the steps summary merges older finished steps into one summary
// step above run.max_steps_persisted, and the cut functions bound the texts and details a patch
// stores.
//
// It builds on the packages wake (the last autonomy state of a run) and field; it has no I/O, no
// clock and no context.
package patch
