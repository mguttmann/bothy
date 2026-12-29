// SPDX-License-Identifier: Apache-2.0

package migrations_test

import (
	"context"
	"os"
	"regexp"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/pressly/goose/v3"

	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
	"github.com/OWNER/bothy/services/server/migrations"
)

// Migration 00141 of the cloud agents (CA-17, CA-18, R-DM-66, docs/spec/28-cloud-agents.md).

// beforeCloud is the last version before the cloud tables.
const beforeCloud = 140

var cloudTables = []string{"cloud_settings", "cloud_places", "cloud_accounts", "cloud_account_usage", "cloud_sessions", "cloud_log_entries",
	"cloud_account_tasks", "cloud_services"}

// chapterColumns reads the column names of a table heading of docs/spec/03-data-model.md section 4.
func chapterColumns(t *testing.T, table string) []string {
	t.Helper()
	raw, err := os.ReadFile("../../../docs/spec/03-data-model.md")
	if err != nil {
		t.Fatal(err)
	}
	_, rest, ok := strings.Cut(string(raw), "\n#### `"+table+"`\n")
	if !ok {
		t.Fatalf("docs/spec/03-data-model.md has no table %s", table)
	}
	section, _, _ := strings.Cut(rest, "\n#### ")
	section, _, _ = strings.Cut(section, "\n## ")
	var out []string
	for _, m := range regexp.MustCompile("(?m)^\\| `([a-z_]+)` \\|").FindAllStringSubmatch(section, -1) {
		out = append(out, m[1])
	}
	return out
}

// TestMigration_CloudColumns holds the columns of the cloud tables against the chapter.
func TestMigration_CloudColumns(t *testing.T) {
	t.Parallel()
	conn := pgtest.New(t).SuperConn(t)
	for _, table := range cloudTables {
		var got []string
		for _, c := range principalColumns(t, conn, table) {
			got = append(got, c.Name)
		}
		if want := chapterColumns(t, table); !slices.Equal(got, want) {
			t.Errorf("%s columns\n got %v\nwant %v", table, got, want)
		}
	}
}

// TestMigration_CloudRules shows the rules of the cloud tables as bothy_app.
func TestMigration_CloudRules(t *testing.T) {
	t.Parallel()
	app := pgtest.New(t).Pool(t, pg.RoleApp)
	w := seedWakeWorld(t, app)
	const id1, id2 = "0192a3b4-c5d6-7e8f-9a0b-1c2d3e4f8101", "0192a3b4-c5d6-7e8f-9a0b-1c2d3e4f8102"

	wantCheckViolation(t, exec(app, `UPDATE cloud_settings SET default_place = 'inherit'`), "an unknown default")
	wantCheckViolation(t, exec(app, `UPDATE cloud_settings SET max_sessions = 0`), "a limit of 0")

	place := `INSERT INTO cloud_places (id, channel_id, thread_id, place, reason) VALUES ($1, $2, $3, $4, $5)`
	mustExec(t, app, place, id1, w.channel, nil, "cloud", nil)
	wantState(t, exec(app, place, id2, w.channel, nil, "local", nil), "23505", "a second switch of one channel")
	wantCheckViolation(t, exec(app, place, id2, w.channel, w.thread, "local", nil), "a switch of two targets")
	wantCheckViolation(t, exec(app, place, id2, nil, nil, "local", nil), "a switch of nothing")
	wantCheckViolation(t, exec(app, place, id2, nil, w.thread, "inherit", nil), "a stored inherit")
	wantCheckViolation(t, exec(app, place, id2, nil, w.thread, "local", strings.Repeat("x", 201)), "a long reason")

	account := `INSERT INTO cloud_accounts (id, label, cloud_enabled, local_login, local_login_since, usage_read_at, five_hour_percent)
		VALUES ($1, $2, true, $3, now(), $4, $5)`
	mustExec(t, app, account, id1, "Example account", "active", time.Now(), 40)
	wantCheckViolation(t, exec(app, account, id2, "alex@example.com", "none", nil, nil), "an email address as a label")
	wantCheckViolation(t, exec(app, account, id2, "Second", "both", nil, nil), "an unknown login state")
	wantState(t, exec(app, account, id2, "Second", "active", nil, nil), "23505", "a second active login")
	wantCheckViolation(t, exec(app, `UPDATE cloud_accounts SET removed_at = now(), local_login = 'none' WHERE id = $1`, id1), "a removed account without a pause")
	wantCheckViolation(t, exec(app, account, id2, "Second", "none", time.Now(), 101), "more than all")
	wantCheckViolation(t, exec(app, account, id2, "Second", "none", nil, 40), "a share without its time")
	mustExec(t, app, `INSERT INTO cloud_account_usage (id, account_id, hour, five_hour_percent) VALUES ($1, $2, date_trunc('hour', now()), 40)`, id2, id1)
	mustExec(t, app, `DELETE FROM cloud_accounts WHERE id = $1`, id1)
	wantState(t, exec(app, `INSERT INTO cloud_account_usage (id, account_id, hour) VALUES ($1, $1, now())`, id2), "23503", "usage without an account")

	session := `INSERT INTO cloud_sessions (id, state, state_since, changed_at, session_ref) VALUES ($1, $2, now(), now(), $3)`
	mustExec(t, app, session, id1, "working", "session_EXAMPLE0001")
	wantCheckViolation(t, exec(app, session, id2, "dreaming", nil), "an unknown state")
	wantCheckViolation(t, exec(app, session, id2, "working", "https://example.com"), "a reference that is no session ID")
	wantCheckViolation(t, exec(app, `UPDATE cloud_sessions SET branch = E'work/a\nb' WHERE id = $1`, id1), "a newline in a branch")
	mustExec(t, app, `UPDATE cloud_sessions SET branch = 'fix/#12+café' WHERE id = $1`, id1)
	wantCheckViolation(t, exec(app, `UPDATE cloud_sessions SET unclear_message_id = repeat('a', 32) WHERE id = $1`, id1), "a message in doubt while the session works")
	wantCheckViolation(t, exec(app, `UPDATE cloud_sessions SET send_again = true WHERE id = $1`, id1), "an answer without a question")

	entry := `INSERT INTO cloud_log_entries (id, occurred_at, action, subject, subject_id, code) VALUES ($1, now(), $2, $3, $4, $5)`
	mustExec(t, app, entry, id1, "started", "session", id1, "session_launched")
	wantCheckViolation(t, exec(app, entry, id2, "read", "session", id1, "x"), "an unknown action")
	wantCheckViolation(t, exec(app, entry, id2, "started", "service", id1, "x"), "a service with an ID")
	wantCheckViolation(t, exec(app, entry, id2, "started", "session", nil, "x"), "a session without an ID")
	wantCheckViolation(t, exec(app, entry, id2, "started", "service", nil, "Free text."), "free text")

	task := `INSERT INTO cloud_account_tasks (id, kind, account_id, label, created_at, expires_at, updated_at) VALUES ($1, $2, $3, $4, now(), now(), now())`
	mustExec(t, app, task, id1, "sign_in", id1, nil)
	wantCheckViolation(t, exec(app, task, id2, "sign_in", nil, nil), "a sign-in of nothing")
	wantCheckViolation(t, exec(app, task, id2, "remove", id1, "Name"), "a removal with a label")
	wantCheckViolation(t, exec(app, task, id2, "add", nil, "alex@example.com"), "an email address as a label")
	wantCheckViolation(t, exec(app, `UPDATE cloud_account_tasks SET state = 'link' WHERE id = $1`, id1), "the state link without one")
	wantCheckViolation(t, exec(app, `UPDATE cloud_account_tasks SET state = 'link', link = 'http://example.com', link_expires_at = now() WHERE id = $1`, id1), "a link without https")
	mustExec(t, app, `UPDATE cloud_account_tasks SET state = 'link', link = 'https://example.com', link_expires_at = now() WHERE id = $1`, id1)
	wantCheckViolation(t, exec(app, `UPDATE cloud_account_tasks SET state = 'done' WHERE id = $1`, id1), "a link after the end")
	wantCheckViolation(t, exec(app, `UPDATE cloud_account_tasks SET state = 'refused', link = NULL, link_expires_at = NULL WHERE id = $1`, id1), "a refusal without a code")
	mustExec(t, app, `INSERT INTO cloud_services (id, updated_at) VALUES ($1, now())`, id1)
	wantCheckViolation(t, exec(app, `UPDATE cloud_services SET version = 'Free text.' WHERE id = $1`, id1), "free text as a version")
}

// TestMigration_CloudOnFilledDatabase (CA-T18): a filled database of the version before keeps every channel,
// thread, run and agent session through the migration, everything stays local afterwards, and the
// way down and up again works with rows in the new tables.
func TestMigration_CloudOnFilledDatabase(t *testing.T) {
	t.Parallel()
	ctx := context.Background()
	db := pgtest.New(t)
	sqlDB := db.OpenPool(t, db.Config(pg.RoleOwner).ForMigrate(5*time.Second)).OpenSQL()
	t.Cleanup(func() { _ = sqlDB.Close() })
	provider, err := goose.NewProvider(goose.DialectPostgres, sqlDB, migrations.FS, goose.WithDisableGlobalRegistry(true))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := provider.DownTo(ctx, beforeCloud); err != nil {
		t.Fatalf("down: %v", err)
	}
	app := db.Pool(t, pg.RoleApp)
	w := seedWakeWorld(t, app)
	mustExec(t, app, `INSERT INTO agent_sessions (id, thread_id, agent_id, external_session_ref, is_current)
		VALUES ('0192a3b4-c5d6-7e8f-9a0b-1c2d3e4f8111', $1, $2, 'ref-local', true)`, w.thread, w.agent)
	snapshot := func() (s string) {
		t.Helper()
		if err := sqlDB.QueryRowContext(ctx, `SELECT concat((SELECT json_agg(c ORDER BY id) FROM channels c), (SELECT json_agg(t ORDER BY id) FROM threads t),
			(SELECT json_agg(r ORDER BY id) FROM runs r), (SELECT json_agg(a ORDER BY id) FROM agent_sessions a))`).Scan(&s); err != nil {
			t.Fatal(err)
		}
		return s
	}
	before := snapshot()
	if _, err := provider.Up(ctx); err != nil {
		t.Fatalf("up: %v", err)
	}
	if after := snapshot(); after != before || !strings.Contains(before, "ref-local") {
		t.Errorf("the migration changed rows:\n%s\n-> %s", before, after)
	}
	var place string
	var paused bool
	var places int
	if err := sqlDB.QueryRowContext(ctx, `SELECT default_place, starts_paused, (SELECT count(*) FROM cloud_places) FROM cloud_settings`).
		Scan(&place, &paused, &places); err != nil || place != "local" || paused || places != 0 {
		t.Errorf("after the migration: default %q, paused %v, %d switches, %v", place, paused, places, err)
	}
	mustExec(t, app, `INSERT INTO cloud_places (id, thread_id, place) VALUES ('0192a3b4-c5d6-7e8f-9a0b-1c2d3e4f8112', $1, 'cloud')`, w.thread)
	if _, err := provider.DownTo(ctx, beforeCloud); err != nil {
		t.Fatalf("down with rows: %v", err)
	}
	if _, err := provider.Up(ctx); err != nil {
		t.Fatalf("up again: %v", err)
	}
	if after := snapshot(); after != before {
		t.Error("down and up changed rows")
	}
}
