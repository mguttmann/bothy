// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"math"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/statskit"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	runsport "github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// Stats implements app.StatsReader: the statistics reads of runs (M6-05). It is safe for
// concurrent use.
type Stats struct{ store }

// NewStats returns the statistics reads over pool, a pool of bothy_app.
func NewStats(pool *pg.Pool) *Stats { return &Stats{store{pool: pool}} }

// Compile-time check: Stats is the outgoing port of the statistics reads.
var _ app.StatsReader = (*Stats)(nil)

// customPlans runs every statement as an unnamed statement (pgx.QueryExecModeDescribeExec), which
// PostgreSQL plans with the values of the call. The statistics reads take the thread set of the
// visible channels as an array: on the generic plan the statement cache switches to after five
// calls, the planner does not know its size, and with the threads of an old instance a read over
// stats.max_range ran into database.statement_timeout (finding srv-stats-status-6, measured by
// perf/stats_queries).
type customPlans struct{ db pg.DBTX }

// Exec implements sqlcgen.DBTX.
func (c customPlans) Exec(ctx context.Context, sql string, args ...any) (pgconn.CommandTag, error) {
	return c.db.Exec(ctx, sql, append([]any{pgx.QueryExecModeDescribeExec}, args...)...)
}

// Query implements sqlcgen.DBTX.
func (c customPlans) Query(ctx context.Context, sql string, args ...any) (pgx.Rows, error) {
	return c.db.Query(ctx, sql, append([]any{pgx.QueryExecModeDescribeExec}, args...)...)
}

// QueryRow implements sqlcgen.DBTX.
func (c customPlans) QueryRow(ctx context.Context, sql string, args ...any) pgx.Row {
	return c.db.QueryRow(ctx, sql, append([]any{pgx.QueryExecModeDescribeExec}, args...)...)
}

// statsRead returns the queries of the statistics reads: like read, with a plan per call.
func (r *Stats) statsRead(ctx context.Context) *sqlcgen.Queries {
	return sqlcgen.New(customPlans{db: pg.Querier(ctx, r.pool)})
}

// RunStats implements app.StatsReader with the statements RunStateStats and RunDurationStats
// (M6-05): the counts per end state and failure reason, then the duration percentiles.
func (r *Stats) RunStats(ctx context.Context, q runsport.StatsQuery) ([]runsport.StatsValue, error) {
	threads, groups, agent := pg.UUIDs(q.ThreadIDs), pg.UUIDs(q.GroupIDs), pg.NullableUUID(q.AgentID)
	db := r.statsRead(ctx)
	states, err := db.RunStateStats(ctx, sqlcgen.RunStateStatsParams{Granularity: q.Granularity, TimeZone: q.TimeZone, ByAgent: q.ByAgent,
		ThreadIds: threads, GroupIds: groups, FromAt: pg.Timestamptz(q.From), ToAt: pg.Timestamptz(q.To), AgentID: agent})
	if err != nil {
		return nil, statskit.ReadError(err, "counting runs")
	}
	type key struct {
		bucket time.Time
		group  string
	}
	totals := map[key]float64{}
	var order []key
	var out []runsport.StatsValue
	for _, row := range states {
		k := key{row.Bucket.Time, pg.UUIDText(row.GroupID)}
		if _, ok := totals[k]; !ok {
			order = append(order, k)
		}
		totals[k] += float64(row.Value)
		out = append(out, runsport.StatsValue{Bucket: k.bucket, Group: k.group, Metric: row.State, Value: float64(row.Value)})
		if row.State == runsport.MetricFailed && row.StateReason != "" {
			out = append(out, runsport.StatsValue{Bucket: k.bucket, Group: k.group, Metric: runsport.MetricFailedReasonPrefix + row.StateReason, Value: float64(row.Value)})
		}
	}
	for _, k := range order {
		out = append(out, runsport.StatsValue{Bucket: k.bucket, Group: k.group, Metric: runsport.MetricRuns, Value: totals[k]})
	}
	durations, err := db.RunDurationStats(ctx, sqlcgen.RunDurationStatsParams{Granularity: q.Granularity, TimeZone: q.TimeZone, ByAgent: q.ByAgent,
		ThreadIds: threads, GroupIds: groups, FromAt: pg.Timestamptz(q.From), ToAt: pg.Timestamptz(q.To), AgentID: agent})
	if err != nil {
		return nil, statskit.ReadError(err, "computing run durations")
	}
	for _, row := range durations {
		b, g := row.Bucket.Time, pg.UUIDText(row.GroupID)
		out = append(out, runsport.StatsValue{Bucket: b, Group: g, Metric: runsport.MetricDurationP50, Value: row.P50},
			runsport.StatsValue{Bucket: b, Group: g, Metric: runsport.MetricDurationP95, Value: row.P95})
	}
	return out, nil
}

// ToolStats implements app.StatsReader with the statement ToolStats (M6-05). The median is absent
// for a bucket without a finished call.
func (r *Stats) ToolStats(ctx context.Context, q runsport.StatsQuery) ([]runsport.StatsValue, error) {
	rows, err := r.statsRead(ctx).ToolStats(ctx, sqlcgen.ToolStatsParams{Granularity: q.Granularity, TimeZone: q.TimeZone,
		ThreadIds: pg.UUIDs(q.ThreadIDs), FromAt: pg.Timestamptz(q.From), ToAt: pg.Timestamptz(q.To), AgentID: pg.NullableUUID(q.AgentID)})
	if err != nil {
		return nil, statskit.ReadError(err, "counting tool calls")
	}
	var out []runsport.StatsValue
	for _, row := range rows {
		b := row.Bucket.Time
		out = append(out, runsport.StatsValue{Bucket: b, Group: row.Name, Metric: runsport.MetricCalls, Value: float64(row.Calls)})
		if row.Failed > 0 {
			out = append(out, runsport.StatsValue{Bucket: b, Group: row.Name, Metric: runsport.MetricFailed, Value: float64(row.Failed)})
		}
		if row.P50 >= 0 {
			out = append(out, runsport.StatsValue{Bucket: b, Group: row.Name, Metric: runsport.MetricDurationP50, Value: row.P50})
		}
	}
	return out, nil
}

// TimelineRuns implements app.StatsReader with the statement TimelineRuns (M6-14).
func (r *Stats) TimelineRuns(ctx context.Context, q runsport.TimelineQuery) ([]runsport.TimelineRun, error) {
	rows, err := r.statsRead(ctx).TimelineRuns(ctx, sqlcgen.TimelineRunsParams{ThreadIds: pg.UUIDs(q.ThreadIDs), FromAt: pg.Timestamptz(q.From),
		ToAt: pg.Timestamptz(q.To), MaxRows: int32(min(q.Limit, math.MaxInt32))}) //nolint:gosec // G115: bounded by min above
	if err != nil {
		return nil, statskit.ReadError(err, "reading the runs of the timeline")
	}
	out := make([]runsport.TimelineRun, len(rows))
	for i, row := range rows {
		out[i] = runsport.TimelineRun{ID: pg.IDOf(row.ID), ThreadID: pg.IDOf(row.ThreadID), AgentID: pg.IDOf(row.AgentID), State: row.State,
			QueuedAt: pg.TimeOf(row.QueuedAt), StartedAt: pg.TimeOf(row.StartedAt), FinishedAt: pg.TimeOf(row.FinishedAt)}
	}
	return out, nil
}

// TimelineAgents implements app.StatsReader with the statement TimelineAgents (M6-14).
func (r *Stats) TimelineAgents(ctx context.Context, q runsport.TimelineQuery) ([]ids.ID, error) {
	rows, err := r.statsRead(ctx).TimelineAgents(ctx, sqlcgen.TimelineAgentsParams{ThreadIds: pg.UUIDs(q.ThreadIDs), FromAt: pg.Timestamptz(q.From),
		ToAt: pg.Timestamptz(q.To)})
	if err != nil {
		return nil, statskit.ReadError(err, "reading the agents of the timeline")
	}
	out := make([]ids.ID, len(rows))
	for i, row := range rows {
		out[i] = pg.IDOf(row)
	}
	return out, nil
}
