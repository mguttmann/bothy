// SPDX-License-Identifier: Apache-2.0

package search

import "github.com/OWNER/bothy/services/server/internal/kernel/authorize"

// Register declares what the search module emits (M1-25, docs/spec/05-actions.md section 6): the
// ephemeral event search.assist_requested to the assistant agent (14 section 4.10). internal/wire
// lists it in moduleRegistrations, so the catalogue check at start (07 AZ-P2) and the register
// check of gate G9 see it.
func Register(r *authorize.Registry) {
	r.Event("search", authorize.EventSearchAssistRequested)
}
