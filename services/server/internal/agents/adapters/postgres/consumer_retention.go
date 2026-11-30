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

// RetainedLog is the port of sync the participant reads the oldest retained event through
// (03 principle 12: agents does not read event_log itself).
type RetainedLog interface {
	// MinRetainedSeq returns min(seq) of event_log, 0 for an empty log.
	MinRetainedSeq(ctx context.Context) (int64, error)
}

// ConsumerRetention is the participant of agents in the job retention.security for
// agent_consumer_cursors (AUD-PKG-Q12-server-gateway-notify-terminal, 03 agent_consumer_cursors,
// 20 section 4.1): it deletes the cursors of consumers not written for the period it is registered
// with, sync.event_retention, whose next event has left the event log. It is safe for concurrent
// use.
type ConsumerRetention struct {
	pool *pg.Pool
	log  RetainedLog
}

// Compile-time check.
var _ retention.Participant = (*ConsumerRetention)(nil)

// NewConsumerRetention returns the participant over pool that reads the oldest retained event
// through log.
func NewConsumerRetention(pool *pg.Pool, log RetainedLog) *ConsumerRetention {
	return &ConsumerRetention{pool: pool, log: log}
}

// Class returns retention.ClassSecurity, the class of agent_consumer_cursors (20 section 4.1).
func (*ConsumerRetention) Class() retention.Class { return retention.ClassSecurity }

// Tables returns agent_consumer_cursors.
func (*ConsumerRetention) Tables() []string { return []string{"agent_consumer_cursors"} }

// Purge implements retention.Participant: it deletes at most batch cursors whose updated_at lies
// before cutoff and whose acked_seq lies before min_retained_seq - 1, in one statement. The log
// drops only whole partitions and never the head partition, so an idle cursor often still points
// into the log; such a row stays and its consumer catches up from acked_seq as before. A deleted
// row's events are gone, so a fresh row at the head is where a resync would lead anyway. An empty
// log deletes nothing. The minimum only grows, so reading it before the statement errs on the side
// of keeping a row. A held cursor is written at least every sync.resume_window and never reaches
// the cutoff. Errors: those of the storage.
func (r *ConsumerRetention) Purge(ctx context.Context, cutoff time.Time, batch int) (int, bool, error) {
	minRetained, err := r.log.MinRetainedSeq(ctx)
	if err != nil || minRetained == 0 {
		return 0, false, err
	}
	n, err := sqlcgen.New(r.pool).DeleteIdleConsumers(ctx, sqlcgen.DeleteIdleConsumersParams{
		Cutoff: pgtype.Timestamptz{Time: cutoff, Valid: true}, MinRetained: minRetained, Batch: pg.Limit(batch),
	})
	if err != nil {
		return 0, false, err
	}
	return int(n), int(n) >= batch && n > 0, nil
}
