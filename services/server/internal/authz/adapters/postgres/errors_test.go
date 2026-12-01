// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"testing"
	"time"

	"github.com/jackc/pgx/v5"

	"github.com/OWNER/bothy/services/server/internal/authz/adapters/postgres"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/txn"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// wantUnavailable checks that err is the unavailable error of the store with cause.
func wantUnavailable(t *testing.T, err error, cause string) {
	t.Helper()
	wantError(t, err, errs.KindUnavailable, errs.CodeUnavailable, "")
	if e, _ := errs.As(err); e.Cause != cause {
		t.Fatalf("error %v: cause %q, want %q", err, e.Cause, cause)
	}
}

// TestStoreErrors_UnavailableNotInternal (AUD-PKG-Q17-server-identity-authz-audit): a read whose
// context ended, a statement PostgreSQL canceled at statement_timeout and a connection the
// server ended are unavailable (503), not internal errors, so a permission check that fails on
// them counts as dependency_unavailable in bothy.authz.errors.
func TestStoreErrors_UnavailableNotInternal(t *testing.T) {
	t.Parallel()
	db := pgtest.New(t)
	pool, owner, super := db.Pool(t, pg.RoleApp), db.Pool(t, pg.RoleOwner), db.SuperConn(t)
	reg := txn.NewRegistry()
	reg.Seal()
	uow := pg.NewUnitOfWork(pool, pg.UnitConfig{StatementTimeout: 30 * time.Second, LockTimeout: 10 * time.Second, IdleInTxTimeout: 60 * time.Second}, reg)
	repo := postgres.NewRepository(pool)

	t.Run("canceled context", func(t *testing.T) {
		ctx, cancel := context.WithCancel(context.Background())
		cancel()
		_, _, err := repo.GetGroup(ctx, ids.New())
		wantUnavailable(t, err, errs.CauseDeadlineExceeded)
	})

	t.Run("statement timeout", func(t *testing.T) {
		lock, err := owner.Begin(context.Background(), pgx.TxOptions{})
		if err != nil {
			t.Fatal(err)
		}
		defer func() { _ = lock.Rollback(context.Background()) }()
		if _, err := lock.Exec(context.Background(), `LOCK TABLE groups IN ACCESS EXCLUSIVE MODE`); err != nil {
			t.Fatal(err)
		}
		err = uow.Do(context.Background(), func(ctx context.Context) error {
			tx, err := pg.Tx(ctx)
			if err != nil {
				return err
			}
			if _, err := tx.Exec(ctx, `SET LOCAL statement_timeout = '100ms'`); err != nil {
				return err
			}
			_, _, err = repo.GetGroup(ctx, ids.New())
			return err
		})
		wantUnavailable(t, err, errs.CauseDeadlineExceeded)
	})

	t.Run("connection ended by the server", func(t *testing.T) {
		err := uow.Do(context.Background(), func(ctx context.Context) error {
			tx, err := pg.Tx(ctx)
			if err != nil {
				return err
			}
			var pid int32
			if err := tx.QueryRow(ctx, `SELECT pg_backend_pid()`).Scan(&pid); err != nil {
				return err
			}
			if _, err := super.Exec(context.Background(), `SELECT pg_terminate_backend($1)`, pid); err != nil {
				return err
			}
			_, _, err = repo.GetGroup(ctx, ids.New())
			return err
		})
		wantUnavailable(t, err, errs.CauseDependencyUnavailable)
	})
}
