// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"time"

	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/cloud/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/kernel/retention"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// Retention is the participant of the cloud module in the job retention.ops with the period
// retention.cloud (docs/spec/20-privacy.md 2): readings by their hour, cloud sessions by their last
// report, log entries by their time, account tasks by their start and services by their last report.
type Retention struct{ pool *pg.Pool }

// Compile-time check: Retention is a participant of kernel/retention.
var _ retention.Participant = (*Retention)(nil)

// NewRetention returns the participant over pool.
func NewRetention(pool *pg.Pool) *Retention { return &Retention{pool: pool} }

// Class returns retention.ClassOps.
func (*Retention) Class() retention.Class { return retention.ClassOps }

// Tables returns the tables in the order Purge deletes from them.
func (*Retention) Tables() []string {
	return []string{"cloud_account_usage", "cloud_sessions", "cloud_log_entries", "cloud_account_tasks", "cloud_services"}
}

// Purge implements retention.Participant: one batch of at most batch rows per table. Errors: those
// of the storage.
func (r *Retention) Purge(ctx context.Context, cutoff time.Time, batch int) (deleted int, more bool, err error) {
	c, limit := pg.Timestamptz(cutoff), pg.Limit(batch)
	steps := []struct {
		expired func(ctx context.Context, q *sqlcgen.Queries) ([]pgtype.UUID, error)
		del     func(ctx context.Context, q *sqlcgen.Queries, id pgtype.UUID) (int64, error)
	}{
		{func(ctx context.Context, q *sqlcgen.Queries) ([]pgtype.UUID, error) {
			return q.ExpiredUsage(ctx, sqlcgen.ExpiredUsageParams{Cutoff: c, RowLimit: limit})
		}, func(ctx context.Context, q *sqlcgen.Queries, id pgtype.UUID) (int64, error) {
			return q.DeleteExpiredUsage(ctx, sqlcgen.DeleteExpiredUsageParams{ID: id, Cutoff: c})
		}},
		{func(ctx context.Context, q *sqlcgen.Queries) ([]pgtype.UUID, error) {
			return q.ExpiredSessions(ctx, sqlcgen.ExpiredSessionsParams{Cutoff: c, RowLimit: limit})
		}, func(ctx context.Context, q *sqlcgen.Queries, id pgtype.UUID) (int64, error) {
			return q.DeleteExpiredSession(ctx, sqlcgen.DeleteExpiredSessionParams{ID: id, Cutoff: c})
		}},
		{func(ctx context.Context, q *sqlcgen.Queries) ([]pgtype.UUID, error) {
			return q.ExpiredLogEntries(ctx, sqlcgen.ExpiredLogEntriesParams{Cutoff: c, RowLimit: limit})
		}, func(ctx context.Context, q *sqlcgen.Queries, id pgtype.UUID) (int64, error) {
			return q.DeleteExpiredLogEntry(ctx, sqlcgen.DeleteExpiredLogEntryParams{ID: id, Cutoff: c})
		}},
		{func(ctx context.Context, q *sqlcgen.Queries) ([]pgtype.UUID, error) {
			return q.ExpiredAccountTasks(ctx, sqlcgen.ExpiredAccountTasksParams{Cutoff: c, RowLimit: limit})
		}, func(ctx context.Context, q *sqlcgen.Queries, id pgtype.UUID) (int64, error) {
			return q.DeleteExpiredAccountTask(ctx, sqlcgen.DeleteExpiredAccountTaskParams{ID: id, Cutoff: c})
		}},
		{func(ctx context.Context, q *sqlcgen.Queries) ([]pgtype.UUID, error) {
			return q.ExpiredServices(ctx, sqlcgen.ExpiredServicesParams{Cutoff: c, RowLimit: limit})
		}, func(ctx context.Context, q *sqlcgen.Queries, id pgtype.UUID) (int64, error) {
			return q.DeleteExpiredService(ctx, sqlcgen.DeleteExpiredServiceParams{ID: id, Cutoff: c})
		}},
	}
	for _, st := range steps {
		n, m, err := pg.PurgeStep(ctx, r.pool, batch,
			func(ctx context.Context, q pg.DBTX) ([]pgtype.UUID, error) { return st.expired(ctx, sqlcgen.New(q)) },
			func(ctx context.Context, q pg.DBTX, id pgtype.UUID) (int64, error) {
				return st.del(ctx, sqlcgen.New(q), id)
			})
		deleted, more = deleted+n, more || m
		if err != nil {
			return deleted, false, err
		}
	}
	return deleted, more, nil
}
