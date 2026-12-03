// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/apps/adapters/postgres"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// TestCardsCutoff_Errors (V3-RUNS-BOUNDS/8): raising and clearing the cards cutoff of an app
// refuse to run outside a unit of work, and a failed statement is internal_error.
func TestCardsCutoff_Errors(t *testing.T) {
	t.Parallel()
	db := pgtest.New(t)
	pool := db.Pool(t, pg.RoleApp)
	reg := txn.NewRegistry()
	reg.Seal()
	uow := pg.NewUnitOfWork(pool, pg.UnitConfig{StatementTimeout: 30 * time.Second, LockTimeout: 10 * time.Second, IdleInTxTimeout: 60 * time.Second}, reg)
	repo := postgres.NewRepository(pool)
	app, cutoff := ids.New(), ids.New()
	writes := map[string]func(ctx context.Context) error{
		"RaiseCardsCutoff": func(ctx context.Context) error { return repo.RaiseCardsCutoff(ctx, app, cutoff) },
		"ClearCardsCutoff": func(ctx context.Context) error { return repo.ClearCardsCutoff(ctx, app, cutoff) },
	}
	for name, f := range writes {
		if err := f(context.Background()); errs.KindOf(err) != errs.KindInternal {
			t.Errorf("%s outside a unit of work: %v", name, err)
		}
		var got error
		// The unit's own statements fail too once its context is cancelled; only the method's
		// error counts here.
		_ = uow.Do(context.Background(), func(ctx context.Context) error {
			ctx, cancel := context.WithCancel(ctx)
			cancel()
			got = f(ctx)
			return got
		})
		if errs.KindOf(got) != errs.KindInternal {
			t.Errorf("%s with a failed statement: %v, want internal_error", name, got)
		}
	}
}
