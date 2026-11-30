// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"testing"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

// recordingDB records the arguments of the last call.
type recordingDB struct{ args []any }

func (d *recordingDB) Exec(_ context.Context, _ string, args ...any) (pgconn.CommandTag, error) {
	d.args = args
	return pgconn.CommandTag{}, nil
}

func (d *recordingDB) Query(_ context.Context, _ string, args ...any) (pgx.Rows, error) {
	d.args = args
	return nil, nil
}

func (d *recordingDB) QueryRow(_ context.Context, _ string, args ...any) pgx.Row {
	d.args = args
	return nil
}

// TestCustomPlans (AUD-PKG-Q05-server-chat-messaging-search, finding srv-stats-status-6): every
// statement of the statistics reads runs as an unnamed statement, which PostgreSQL plans with the
// thread set of the call, and keeps its own arguments in order. perf/stats_queries measures the
// effect: with ten thousand threads per channel a read over stats.max_range on the generic plan
// of the statement cache ran into database.statement_timeout.
func TestCustomPlans(t *testing.T) {
	t.Parallel()
	ctx := context.Background()
	db := &recordingDB{}
	c := customPlans{db: db}
	check := func(what string) {
		t.Helper()
		if len(db.args) != 3 || db.args[0] != pgx.QueryExecModeDescribeExec || db.args[1] != 1 || db.args[2] != "two" {
			t.Fatalf("%s passed %v, want the exec mode DescribeExec, then 1 and two", what, db.args)
		}
	}
	if _, err := c.Exec(ctx, "SELECT", 1, "two"); err != nil {
		t.Fatal(err)
	}
	check("Exec")
	if _, err := c.Query(ctx, "SELECT", 1, "two"); err != nil {
		t.Fatal(err)
	}
	check("Query")
	c.QueryRow(ctx, "SELECT", 1, "two")
	check("QueryRow")
}
