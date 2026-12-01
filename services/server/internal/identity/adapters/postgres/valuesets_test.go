// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"regexp"
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/identity/domain"
	"github.com/OWNER/bothy/services/server/internal/identity/domain/device"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// quoted finds the literals of a CHECK definition.
var quoted = regexp.MustCompile(`'([a-z_]+)'`)

// checkValues returns the sorted literals of the one-column CHECK on table.column of the migrated
// schema.
func checkValues(t *testing.T, pool *pg.Pool, table, column string) []string {
	t.Helper()
	var def string
	err := pool.QueryRow(context.Background(), `
		SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c
		JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
		WHERE c.conrelid = $1::regclass AND c.contype = 'c' AND cardinality(c.conkey) = 1 AND a.attname = $2`,
		table, column).Scan(&def)
	if err != nil {
		t.Fatalf("CHECK of %s.%s: %v", table, column, err)
	}
	var out []string
	for _, m := range quoted.FindAllStringSubmatch(def, -1) {
		out = append(out, m[1])
	}
	slices.Sort(out)
	return out
}

// sorted returns the values of list as sorted strings.
func sorted[T ~string](list []T) []string {
	out := make([]string, 0, len(list))
	for _, v := range list {
		out = append(out, string(v))
	}
	slices.Sort(out)
	return out
}

// subset reports whether every value of part is in whole.
func subset[T ~string](part []T, whole []string) bool {
	for _, v := range part {
		if !slices.Contains(whole, string(v)) {
			return false
		}
	}
	return true
}

// TestRevokeReasons_OneValueSet holds the full value set of each enumerated device and session
// column in the root port against the CHECK of the migrations and the constants of the domain,
// which may name a subset (AUD-PKG-Q17-server-identity-authz-audit, #994).
func TestRevokeReasons_OneValueSet(t *testing.T) {
	t.Parallel()
	pool := pgtest.New(t).Pool(t, pg.RoleOwner)
	cases := []struct {
		table, column string
		port          []string
		domain        bool
	}{
		{"devices", "revoke_reason", sorted(identity.DeviceRevokeReasons()), subset([]domain.DeviceRevokeReason{
			domain.DeviceRevokedBySelf, domain.DeviceRevokedByOwner, domain.DeviceRevokeUserDisabled, domain.DeviceRevokeInactive,
		}, sorted(identity.DeviceRevokeReasons()))},
		{"auth_sessions", "revoke_reason", sorted(identity.SessionRevokeReasons()), subset([]domain.SessionRevokeReason{
			domain.SessionRevokeLogout, domain.SessionRevokeAdmin, domain.SessionRevokeDeviceRevoked, domain.SessionRevokeUserDisabled,
			domain.SessionRevokeInactive,
		}, sorted(identity.SessionRevokeReasons()))},
		{"devices", "state", sorted(identity.DeviceStates()), slices.Equal(sorted([]device.State{
			device.StatePending, device.StateActive, device.StateRevoked,
		}), sorted(identity.DeviceStates()))},
		{"devices", "platform", sorted(identity.Platforms()), slices.Equal(sorted([]device.Platform{
			device.PlatformIOS, device.PlatformAndroid, device.PlatformMacOS, device.PlatformWindows, device.PlatformWeb, device.PlatformCLI,
		}), sorted(identity.Platforms()))},
		{"device_keys", "purpose", sorted(identity.KeyPurposes()), slices.Equal(sorted([]device.Purpose{
			device.PurposeDPoP, device.PurposeStepUp,
		}), sorted(identity.KeyPurposes()))},
	}
	for _, c := range cases {
		if got := checkValues(t, pool, c.table, c.column); !slices.Equal(got, c.port) {
			t.Errorf("%s.%s: CHECK %v, port %v", c.table, c.column, got, c.port)
		}
		if !c.domain {
			t.Errorf("%s.%s: the domain names a value outside the port", c.table, c.column)
		}
	}
	for _, r := range identity.DeviceRevokeReasons() {
		if !r.Valid() {
			t.Errorf("DeviceRevokeReason %q not valid", r)
		}
	}
	if identity.DeviceRevokeReason("lost").Valid() {
		t.Error("an unknown device reason is valid")
	}
}
