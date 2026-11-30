// SPDX-License-Identifier: Apache-2.0

package jobs

import (
	"context"
	"fmt"
	"log/slog"
	"maps"
	"slices"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"
	"go.opentelemetry.io/otel/metric"

	"github.com/OWNER/bothy/services/server/internal/platform/otel/attr"
	"github.com/OWNER/bothy/services/server/internal/platform/otel/metrics"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// queueStates are the River job states bothy.job.queue counts, the jobs that wait to run
// (signals.md 4.4), as an SQL list of River's enum literals.
const queueStates = "('available', 'scheduled', 'retryable')"

// jobMetrics are bothy.job.duration, bothy.job.queue and bothy.job.discarded of the runtime,
// declared in the metric registry; bothy.job.kind takes its values from the kinds registered at
// startup.
type jobMetrics struct {
	duration  *metrics.Histogram
	queue     *metrics.ObservableGauge
	discarded *metrics.Counter
	kinds     []string
}

// newJobMetrics creates the instruments on mp (nil means the global provider) for kinds.
func newJobMetrics(mp metric.MeterProvider, kinds []string) (*jobMetrics, error) {
	v := metrics.Values{metrics.SourceJobKinds: kinds}
	d, err := metrics.NewHistogram(mp, metrics.JobDuration, v)
	if err != nil {
		return nil, fmt.Errorf("jobs: %w", err)
	}
	q, err := metrics.NewObservableGauge(mp, metrics.JobQueue, v)
	if err != nil {
		return nil, fmt.Errorf("jobs: %w", err)
	}
	c, err := metrics.NewCounter(mp, metrics.JobDiscarded, v)
	if err != nil {
		return nil, fmt.Errorf("jobs: %w", err)
	}
	// Every series of bothy.job.discarded starts at 0, so the first discarded job is an increase
	// that BothyJobFinallyFailed sees.
	for _, k := range kinds {
		c.Add(context.Background(), 0, k)
	}
	return &jobMetrics{duration: d, queue: q, discarded: c, kinds: kinds}, nil
}

// discardedJob counts one job of kind whose last attempt failed.
func (m *jobMetrics) discardedJob(ctx context.Context, kind string) {
	m.discarded.Add(context.WithoutCancel(ctx), 1, kind)
}

// observed records one attempt of kind that ran for d with outcome.
func (m *jobMetrics) observed(ctx context.Context, kind, outcome string, d time.Duration) {
	m.duration.RecordDuration(context.WithoutCancel(ctx), d, kind, outcome)
}

// msgQueueCountFailed is the constant log line of a failed count of bothy.job.queue.
const msgQueueCountFailed = "job queue count failed"

// queueCounter counts River's waiting jobs per kind for bothy.job.queue outside the collection:
// the callback of the gauge only reads the last count and starts the next one in the background,
// so a collection never waits for the database (17 rule 4), and the value it observes is the one
// counted after the previous collection. A failed count drops the last one, so the next
// collection observes nothing instead of an old value, and writes the line msgQueueCountFailed
// with error.type.
type queueCounter struct {
	pool    *pg.Pool
	query   string
	timeout time.Duration
	log     *slog.Logger
	// ctx ends with stop; it cancels a running count.
	ctx    context.Context
	cancel context.CancelFunc
	wg     sync.WaitGroup

	mu      sync.Mutex
	last    map[string]int64 // nil: no count since the start or since a failed one
	running bool
}

// newQueueCounter returns the counter over River's job table in schema, each count bounded by
// timeout (database.statement_timeout; 0 means no bound of its own).
func newQueueCounter(pool *pg.Pool, schema string, timeout time.Duration, log *slog.Logger) *queueCounter {
	ctx, cancel := context.WithCancel(context.Background())
	return &queueCounter{
		pool: pool, timeout: timeout, log: log, ctx: ctx, cancel: cancel,
		query: "SELECT kind, count(*) FROM " + pgx.Identifier{schema, "river_job"}.Sanitize() +
			" WHERE state IN " + queueStates + " GROUP BY kind",
	}
}

// latest returns the last count (nil for none) and starts the next one unless one runs or the
// counter has stopped. It never waits for the database.
func (c *queueCounter) latest() map[string]int64 {
	c.mu.Lock()
	defer c.mu.Unlock()
	if !c.running && c.ctx.Err() == nil {
		c.running = true
		c.wg.Add(1)
		go c.refresh()
	}
	return c.last
}

// refresh runs one count and keeps its result, or drops the last count and logs the failure.
func (c *queueCounter) refresh() {
	defer c.wg.Done()
	counts, err := c.count()
	c.mu.Lock()
	c.running = false
	c.last = counts
	c.mu.Unlock()
	if err != nil && c.ctx.Err() == nil {
		c.log.WarnContext(c.ctx, msgQueueCountFailed, slog.String(attr.ErrorType, errorType(err)))
	}
}

// count runs the grouped count; the error is that of the query, nil counts with it.
func (c *queueCounter) count() (map[string]int64, error) {
	ctx := c.ctx
	if c.timeout > 0 {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, c.timeout)
		defer cancel()
	}
	rows, err := c.pool.PGX().Query(ctx, c.query) // nosemgrep: bothy-go-sql-string-building -- the schema of River's table is a sanitized identifier and queueStates a constant; no value reaches the text
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	counts := map[string]int64{}
	for rows.Next() {
		var kind string
		var n int64
		if err := rows.Scan(&kind, &n); err != nil {
			return nil, err
		}
		counts[kind] = n
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	return counts, nil
}

// stop cancels a running count and waits for it; latest starts no further one.
func (c *queueCounter) stop() {
	c.cancel()
	c.wg.Wait()
}

// registerQueue registers the callback of bothy.job.queue for a runtime that works: it observes
// every registered kind from the last count of c (0 when a kind has no waiting job) and nothing
// while c has no count; it never blocks the collection (17 rule 4).
func (m *jobMetrics) registerQueue(c *queueCounter) (metric.Registration, error) {
	return m.queue.Register(func(_ context.Context, o metric.Observer) error {
		counts := c.latest()
		if counts == nil {
			return nil
		}
		for _, k := range m.kinds {
			m.queue.Observe(o, float64(counts[k]), k)
		}
		return nil
	})
}

// sortedKinds returns the registered kinds in order.
func sortedKinds(kinds map[string]*entry) []string {
	return slices.Sorted(maps.Keys(kinds))
}
