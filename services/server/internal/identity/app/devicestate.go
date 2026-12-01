// SPDX-License-Identifier: Apache-2.0

package app

import (
	"time"

	"github.com/OWNER/bothy/services/server/internal/identity"
)

// The effective device state: the two windows that make a device count as revoked or inactive
// before the jobs act (08 sections 5.2 and 5.4) are decided here only, for the authenticator, the
// session actor, the refresh and the logins (AUD-PKG-Q17-server-identity-authz-audit).

// pendingPast reports a pending device whose window auth.device_pending_ttl has passed at now: it
// counts as revoked everywhere, also before the job revokes it (08 section 5.2).
func pendingPast(state identity.DeviceState, created, now time.Time, ttl time.Duration) bool {
	return state == identity.DeviceStatePending && !now.Before(created.Add(ttl))
}

// pendingExpired is pendingPast for the device d.
func pendingExpired(d identity.Device, now time.Time, ttl time.Duration) bool {
	return pendingPast(d.State, d.CreatedAt, now, ttl)
}

// activeInactive reports an active device without contact (last_seen_at, else approved_at) for
// after, auth.device_inactive_revoke_after: authentication and refresh treat it as inactive before
// the job revokes it (08 section 5.4, M1-45). Zero switches the check off.
func activeInactive(state identity.DeviceState, lastSeen, approved, now time.Time, after time.Duration) bool {
	return after > 0 && state == identity.DeviceStateActive && inactiveSince(lastSeen, approved, time.Time{}, now.Add(-after))
}
