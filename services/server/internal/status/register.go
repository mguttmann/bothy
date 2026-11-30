// SPDX-License-Identifier: Apache-2.0

package status

import "github.com/OWNER/bothy/services/server/internal/kernel/authorize"

// Register declares what the status module emits (M1-25, docs/spec/05-actions.md section 6): the
// durable event status.updated of the status page. internal/wire lists it in
// moduleRegistrations, so the catalogue check at start (07 AZ-P2) and the register check of gate
// G9 see it.
func Register(r *authorize.Registry) {
	r.Event("status", authorize.EventStatusUpdated)
}
