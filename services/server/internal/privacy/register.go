// SPDX-License-Identifier: Apache-2.0

package privacy

import "github.com/OWNER/bothy/services/server/internal/kernel/authorize"

// Register declares what the privacy module emits (M1-25, docs/spec/05-actions.md section 6): the
// durable events gdpr.request_updated of a privacy request and gdpr.request_due of the owner
// reminder (R-AZ-35). internal/wire lists it in moduleRegistrations, so the catalogue check at
// start (07 AZ-P2) and the register check of gate G9 see them.
func Register(r *authorize.Registry) {
	r.Event("privacy", authorize.EventGdprRequestUpdated)
	r.Event("privacy", authorize.EventGdprRequestDue)
}
