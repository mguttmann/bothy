// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"log/slog"
	"slices"
	"testing"

	"github.com/jackc/pgx/v5"

	authzpg "github.com/OWNER/bothy/services/server/internal/authz/adapters/postgres"
	"github.com/OWNER/bothy/services/server/internal/authz/app"
	"github.com/OWNER/bothy/services/server/internal/authz/domain"
	instancepg "github.com/OWNER/bothy/services/server/internal/instance/adapters/postgres"
	instanceapp "github.com/OWNER/bothy/services/server/internal/instance/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// grantStore is the real store whose GetGrant answers with get.
type grantStore struct {
	*authzpg.Repository
	get func(ctx context.Context, id ids.ID) (domain.Grant, bool, error)
}

// GetGrant implements app.Store.
func (s grantStore) GetGrant(ctx context.Context, id ids.ID) (domain.Grant, bool, error) {
	return s.get(ctx, id)
}

// TestAuthzMetrics_StoreTroubleNotInternal (AUD-PKG-Q17-server-identity-authz-audit): a check
// whose grant read PostgreSQL canceled at statement_timeout counts as dependency_unavailable in
// bothy.authz.errors, as does a source error that carries the end of the request's context
// (canceled or past its deadline); neither counts as internal, which pages (BothyAuthzError).
func TestAuthzMetrics_StoreTroubleNotInternal(t *testing.T) {
	t.Parallel()
	w := newPGWorld(t)
	owner := w.db.Pool(t, pg.RoleOwner)
	// timedOut reads the grant while another transaction locks the table, so the read ends at
	// its statement_timeout.
	timedOut := func(_ context.Context, id ids.ID) (g domain.Grant, ok bool, err error) {
		lock, err := owner.Begin(context.Background(), pgx.TxOptions{})
		if err != nil {
			return g, ok, err
		}
		defer func() { _ = lock.Rollback(context.Background()) }()
		if _, err := lock.Exec(context.Background(), `LOCK TABLE grants IN ACCESS EXCLUSIVE MODE`); err != nil {
			return g, ok, err
		}
		err = w.uow.Do(context.Background(), func(ctx context.Context) error {
			if err := txSQL(ctx, `SET LOCAL statement_timeout = '100ms'`); err != nil {
				return err
			}
			var err error
			g, ok, err = w.store.GetGrant(ctx, id)
			return err
		})
		return g, ok, err
	}
	canceled := func(context.Context, ids.ID) (domain.Grant, bool, error) {
		return domain.Grant{}, false, errs.Wrap(errs.CodeInternalError, context.Canceled, "a source read failed")
	}
	for _, get := range []func(context.Context, ids.ID) (domain.Grant, bool, error){timedOut, canceled} {
		m := newFakeMetrics()
		az, err := app.NewAuthorizer(w.cfg, app.AuthorizerDeps{
			Catalog: app.NewCatalog(slog.New(slog.DiscardHandler)), Store: grantStore{Repository: w.store, get: get},
			Principals: w.principals, Credentials: w.creds, Structure: w.structure, Policies: w.policies,
			Versions: instanceapp.NewVersions(instancepg.NewRepository(w.pool)), Recorder: w.rec, Clock: w.clk,
			Log: slog.New(slog.DiscardHandler), Metrics: m,
		})
		if err != nil {
			t.Fatal(err)
		}
		if _, err := az.Authorize(ctxOf(w.user(w.owner)), w.user(w.owner), authorize.ActionGrantRevoke,
			authorize.Resource{Kind: authorize.ResourceGrant, ID: w.g1}); err == nil {
			t.Fatal("a failed grant read was decided")
		}
		if got, _, _, _ := m.counts(); !slices.Equal(got, []string{app.ErrorReasonDependencyUnavailable}) {
			t.Errorf("errors %v, want %s", got, app.ErrorReasonDependencyUnavailable)
		}
	}
}
