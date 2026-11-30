// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"time"

	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/agents/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/kernel/retention"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// ConsumerRetention is the participant of agents in the job retention.security for
// agent_consumer_cursors (AUD-PKG-Q12-server-gateway-notify-terminal, 03 agent_consumer_cursors,
// 20 section 4.1): it deletes the cursors of consumers not written for the period it is registered
// with, sync.event_retention. It is safe for concurrent use.
type ConsumerRetention struct {
	pool *pg.Pool
}

// Compile-time check.
var _ retention.Participant = (*ConsumerRetention)(nil)

// NewConsumerRetention returns the participant over pool.
func NewConsumerRetention(pool *pg.Pool) *ConsumerRetention { return &ConsumerRetention{pool: pool} }

// Class returns retention.ClassSecurity, the class of agent_consumer_cursors (20 section 4.1).
func (*ConsumerRetention) Class() retention.Class { return retention.ClassSecurity }

// Tables returns agent_consumer_cursors.
func (*ConsumerRetention) Tables() []string { return []string{"agent_consumer_cursors"} }

// Purge implements retention.Participant: it deletes at most batch cursors whose updated_at lies
// before cutoff in one statement. Such a position lies before the retention of the event log, so
// the consumer would restart at the head anyway; the gateway writes a held cursor at least every
// sync.resume_window, so a connected consumer never reaches the cutoff. Errors: those of the
// storage.
func (r *ConsumerRetention) Purge(ctx context.Context, cutoff time.Time, batch int) (int, bool, error) {
	n, err := sqlcgen.New(r.pool).DeleteIdleConsumers(ctx, sqlcgen.DeleteIdleConsumersParams{
		Cutoff: pgtype.Timestamptz{Time: cutoff, Valid: true}, Batch: pg.Limit(batch),
	})
	if err != nil {
		return 0, false, err
	}
	return int(n), int(n) >= batch && n > 0, nil
}
