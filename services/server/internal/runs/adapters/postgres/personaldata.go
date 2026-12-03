// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/personaldata"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
)

// PersonalData is the participant of runs in the privacy requests (M7-06,
// docs/spec/20-privacy.md sections 2, 4.4 and 5.2). It exports the runs the person triggered into
// runs.jsonl and the person's interactions into interactions.jsonl. It erases nothing: runs, run
// steps, follow-ups, wake-ups and components go with their thread or message (20 section 2), the
// interactions of a deleted message go with it by their foreign key, and the counts of
// run_autonomy go with the thread or the person (ON DELETE CASCADE, AR-04). The team tables
// (FEAT-TEAM-CHANNEL-SERVER) and run_feeders keep the sponsor, the adder, the authority and the
// feeder as pseudonymous IDs like runs.triggered_by and are not exported: they carry no content of
// the person. Wake-ups are not
// exported: their label, condition and result are written by the agent from the whole thread,
// like the status line of a run.
type PersonalData struct {
	pool *pg.Pool
	// page is the number of rows of one keyset read of Export.
	page int
}

// exportPage is the page of the keyset reads of Export (V3-80): the memory of an export holds at
// most this many runs or interactions, whatever the person triggered.
const exportPage = 500

// Compile-time check: PersonalData is a participant of kernel/personaldata.
var _ personaldata.Participant = (*PersonalData)(nil)

// NewPersonalData returns the participant over pool, the pool of the role bothy_app.
func NewPersonalData(pool *pg.Pool) *PersonalData { return &PersonalData{pool: pool, page: exportPage} }

// Module returns "runs".
func (*PersonalData) Module() string { return tableRuns }

// Tables returns the tables of runs with personal data of 20 section 2.
func (*PersonalData) Tables() []string {
	return []string{tableRuns, "run_steps", "run_followups", "run_wakes", "run_autonomy", "message_components", "interactions", "team_channels", "team_members", "team_inputs", "run_feeders"}
}

// exportRun is one line of runs.jsonl (docs/api/gdpr-export/v1/lines/runs.schema.json). The
// status line, the last text excerpt, the summary, the plan, the state reason and the run steps
// are left out: the agent writes them from the whole thread, so they can carry contents of other
// people (Art. 15(4) GDPR), and a filter cannot tell which.
type exportRun struct {
	ID             ids.ID      `json:"id"`
	ThreadID       ids.ID      `json:"thread_id"`
	AgentID        ids.ID      `json:"agent_id"`
	TriggerKind    string      `json:"trigger_kind"`
	State          string      `json:"state"`
	QueuedAt       time.Time   `json:"queued_at"`
	StartedAt      time.Time   `json:"started_at,omitzero"`
	FinishedAt     time.Time   `json:"finished_at,omitzero"`
	CostMicros     int64       `json:"cost_micros"`
	Currency       string      `json:"currency"`
	CostIsEstimate bool        `json:"cost_is_estimate"`
	Metrics        *runMetrics `json:"metrics,omitempty"`
}

// runMetrics are the numeric members of run_metrics.v1. last_api_retry is left out, because it
// carries the error text of the model provider.
type runMetrics struct {
	ContextPct         float64 `json:"context_pct,omitempty"`
	TokensIn           int64   `json:"tokens_in,omitempty"`
	TokensOut          int64   `json:"tokens_out,omitempty"`
	TokensCacheRead    int64   `json:"tokens_cache_read,omitempty"`
	TokensCacheWrite   int64   `json:"tokens_cache_write,omitempty"`
	TokensCacheWrite1h int64   `json:"tokens_cache_write_1h,omitempty"`
	Subagents          int64   `json:"subagents,omitempty"`
	BackgroundJobs     int64   `json:"background_jobs,omitempty"`
	APIRetries         int64   `json:"api_retries,omitempty"`
	ProgressEvents     int64   `json:"progress_events,omitempty"`
}

// exportInteraction is one line of interactions.jsonl
// (docs/api/gdpr-export/v1/lines/interactions.schema.json). The response is left out: the app or
// agent wrote it.
type exportInteraction struct {
	ID          ids.ID          `json:"id"`
	ComponentID ids.ID          `json:"component_id"`
	MessageID   ids.ID          `json:"message_id"`
	State       string          `json:"state"`
	CreatedAt   time.Time       `json:"created_at"`
	Values      json.RawMessage `json:"values"`
}

// Export implements personaldata.Participant: one line per run of e.Subject into runs.jsonl and
// one line per own interaction into interactions.jsonl, oldest first, read in one read-only
// snapshot in keyset pages of p.page rows, each page written before the next is read, so the
// memory stays bounded by the page (V3-80). Errors: those of the storage and of w; a stored
// metrics object that is no JSON object.
func (p *PersonalData) Export(ctx context.Context, e personaldata.Export, w personaldata.Writer) error {
	return pg.ReadSnapshot(ctx, p.pool, func(ctx context.Context, q pg.DBTX) error {
		if err := p.exportRuns(ctx, sqlcgen.New(q), e.Subject, w); err != nil {
			return err
		}
		return p.exportInteractions(ctx, sqlcgen.New(q), e.Subject, w)
	})
}

// exportRuns writes the runs of subject page by page.
func (p *PersonalData) exportRuns(ctx context.Context, q *sqlcgen.Queries, subject ids.ID, w personaldata.Writer) error {
	arg := sqlcgen.PersonalDataRunsParams{Subject: pg.UUID(subject), RowLimit: int32(min(p.page, math.MaxInt32))} //nolint:gosec // G115: bounded by min
	for {
		rows, err := q.PersonalDataRuns(ctx, arg)
		if err != nil {
			return err
		}
		for _, r := range rows {
			line, err := runLine(r)
			if err != nil {
				return err
			}
			if err := w.Line(personaldata.FileRuns, line); err != nil {
				return err
			}
		}
		if len(rows) < p.page {
			return nil
		}
		last := rows[len(rows)-1]
		arg.AfterAt, arg.AfterID = last.QueuedAt, last.ID
	}
}

// exportInteractions writes the interactions of subject page by page.
func (p *PersonalData) exportInteractions(ctx context.Context, q *sqlcgen.Queries, subject ids.ID, w personaldata.Writer) error {
	arg := sqlcgen.PersonalDataInteractionsParams{Subject: pg.UUID(subject), RowLimit: int32(min(p.page, math.MaxInt32))} //nolint:gosec // G115: bounded by min
	for {
		rows, err := q.PersonalDataInteractions(ctx, arg)
		if err != nil {
			return err
		}
		for _, r := range rows {
			line := exportInteraction{
				ID: pg.IDOf(r.ID), ComponentID: pg.IDOf(r.ComponentID), MessageID: pg.IDOf(r.MessageID),
				State: r.State, CreatedAt: pg.TimeOf(r.CreatedAt), Values: r.Values,
			}
			if err := w.Line(personaldata.FileInteractions, line); err != nil {
				return err
			}
		}
		if len(rows) < p.page {
			return nil
		}
		last := rows[len(rows)-1]
		arg.AfterAt, arg.AfterID = last.CreatedAt, last.ID
	}
}

// runLine converts a stored run into its line. Errors: metrics that are no JSON object.
func runLine(r sqlcgen.PersonalDataRunsRow) (exportRun, error) {
	line := exportRun{
		ID: pg.IDOf(r.ID), ThreadID: pg.IDOf(r.ThreadID), AgentID: pg.IDOf(r.AgentID), TriggerKind: r.TriggerKind,
		State: r.State, QueuedAt: pg.TimeOf(r.QueuedAt), StartedAt: pg.TimeOf(r.StartedAt),
		FinishedAt: pg.TimeOf(r.FinishedAt), CostMicros: r.CostMicros, Currency: r.Currency,
		CostIsEstimate: r.CostIsEstimate,
	}
	var m runMetrics
	if err := json.Unmarshal(r.Metrics, &m); err != nil {
		return exportRun{}, fmt.Errorf("runs: metrics of run %s: %w", line.ID, err)
	}
	if m != (runMetrics{}) {
		line.Metrics = &m
	}
	return line, nil
}

// Erase implements personaldata.Participant and changes nothing in any step: 20 section 2 deletes
// the rows of runs with their thread or message, never with the account; with
// privacy.account_deletion_content = delete, the message deletion of messaging (20 section 4.2)
// deletes the components of each deleted message, and their interactions follow by cascade.
func (*PersonalData) Erase(context.Context, personaldata.Step, personaldata.Erasure) error {
	return nil
}
