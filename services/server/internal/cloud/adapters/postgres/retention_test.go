// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud/adapters/postgres"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// TestPurgeOnlyExpired (CA-T19): readings, sessions and log entries before the cutoff go, also with the
// smallest batch; those at the cutoff stay, and so do the account and the switches of any age.
func TestPurgeOnlyExpired(t *testing.T) {
	t.Parallel()
	ctx := context.Background()
	db := pgtest.New(t)
	app := db.Pool(t, pg.RoleApp)
	cutoff := time.Date(2026, 10, 1, 12, 0, 0, 0, time.UTC)
	exec := func(sql string, args ...any) {
		t.Helper()
		if _, err := app.Exec(ctx, sql, args...); err != nil {
			t.Fatalf("%s: %v", sql, err)
		}
	}
	account := ids.New()
	exec(`INSERT INTO cloud_accounts (id, label, cloud_enabled, local_login, local_login_since, updated_at) VALUES ($1, 'Example account', true, 'none', '2020-01-01Z', '2020-01-01Z')`, account)
	for _, at := range []time.Time{cutoff.Add(-48 * time.Hour), cutoff.Add(-time.Hour), cutoff} {
		exec(`INSERT INTO cloud_account_usage (id, account_id, hour, five_hour_percent) VALUES ($1, $2, $3, 1)`, ids.New(), account, at)
		exec(`INSERT INTO cloud_sessions (id, state, state_since, changed_at, updated_at) VALUES ($1, 'finished', $2, $2, $2)`, ids.New(), at)
		exec(`INSERT INTO cloud_log_entries (id, occurred_at, action, subject, code) VALUES ($1, $2, 'changed', 'service', 'service_ready')`, ids.New(), at)
		exec(`INSERT INTO cloud_account_tasks (id, kind, account_id, created_at, expires_at, updated_at) VALUES ($1, 'remove', $2, $3, $3, $3)`, ids.New(), account, at)
		exec(`INSERT INTO cloud_services (id, updated_at) VALUES ($1, $2)`, ids.New(), at)
	}
	p, total := postgres.NewRetention(app), 0
	for more := true; more; {
		var n int
		var err error
		if n, more, err = p.Purge(ctx, cutoff, 1); err != nil {
			t.Fatal(err)
		}
		total += n
	}
	if total != 10 {
		t.Errorf("%d rows purged, want 10", total)
	}
	for _, table := range append(p.Tables(), "cloud_accounts") {
		var n int
		if err := app.QueryRow(ctx, "SELECT count(*) FROM "+table).Scan(&n); err != nil || n != 1 {
			t.Errorf("%s: %d rows left, want 1 (%v)", table, n, err)
		}
	}
}
