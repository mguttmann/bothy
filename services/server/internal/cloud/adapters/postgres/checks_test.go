// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"strings"
	"testing"
	"unicode/utf8"

	"github.com/jackc/pgx/v5"

	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// TestChecks_SameCharactersInGoAndSQL (CA-T17): a value that the Go check lets through and the check
// of the table refuses would fail a whole report. So for every character of Unicode both say the
// same, with the condition read from the migrated table.
func TestChecks_SameCharactersInGoAndSQL(t *testing.T) {
	t.Parallel()
	app := pgtest.New(t).Pool(t, pg.RoleApp)
	for _, c := range []struct {
		constraint, column, before string
		valid                      func(string) bool
	}{
		{"cloud_sessions_branch_check", "branch", "work/a", domain.ValidBranch},
		{"cloud_sessions_session_ref_check", "session_ref", "session_a", domain.ValidSessionRef},
		{"cloud_sessions_unclear_message_id_check", "unclear_message_id", strings.Repeat("0", 31), domain.ValidMessageID},
		{"cloud_log_entries_code_check", "code", "a", domain.ValidCode},
		{"cloud_services_version_check", "version", "1", domain.ValidVersion},
	} {
		var condition string
		if err := app.QueryRow(t.Context(), `SELECT pg_get_expr(conbin, conrelid) FROM pg_constraint WHERE conname = $1`, c.constraint).Scan(&condition); err != nil {
			t.Fatalf("%s: %v", c.constraint, err)
		}
		all := make([]string, 0, utf8.MaxRune)
		for r := rune(1); r <= utf8.MaxRune; r++ {
			if utf8.ValidRune(r) {
				all = append(all, c.before+string(r))
			}
		}
		rows, err := app.Query(t.Context(), `SELECT `+c.column+` FROM unnest($1::text[]) AS v(`+c.column+`), (SELECT 'message_unclear' AS state) s WHERE `+condition, all)
		if err != nil {
			t.Fatal(err)
		}
		got, err := pgx.CollectRows(rows, pgx.RowTo[string])
		if err != nil {
			t.Fatal(err)
		}
		inSQL := make(map[string]bool, len(got))
		for _, s := range got {
			inSQL[s] = true
		}
		differ := 0
		for _, s := range all {
			if c.valid(s) != inSQL[s] {
				if differ++; differ <= 5 {
					t.Errorf("%s: %+q: Go %v, SQL %v", c.constraint, s, c.valid(s), inSQL[s])
				}
			}
		}
		if len(got) == 0 || differ > 5 {
			t.Errorf("%s: %d characters allowed, %d differ", c.constraint, len(got), differ)
		}
	}
}
