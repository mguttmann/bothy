// SPDX-License-Identifier: Apache-2.0

package notify

import "github.com/OWNER/bothy/services/server/internal/kernel/authorize"

// Register declares what the notify module emits (M1-25, docs/spec/05-actions.md section 6): the
// durable events notification_pref.updated and quiet_hours.updated of the preferences (M3-18)
// and the ephemeral event notification.created of the in-app hint (13 section 6.3), and the client
// op notification.ack that acknowledges such a hint (13 4.7; the gateway runs its handler over
// app.Push.Acknowledge). internal/wire
// lists it in moduleRegistrations, so the catalogue check at start (07 AZ-P2) and the register
// check of gate G9 see them.
func Register(r *authorize.Registry) {
	r.Event("notify", authorize.EventNotificationPrefUpdated)
	r.Event("notify", authorize.EventQuietHoursUpdated)
	r.Event("notify", authorize.EventNotificationCreated)
	r.Op("notify", authorize.OpNotificationAck)
}
