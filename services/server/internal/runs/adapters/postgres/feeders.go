// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"errors"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/runs/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
)

// RecordFeeders implements app.Repository: one row of run_feeders per principal, NULL for a zero
// principal; a row already stored changes nothing.
func (r *Repository) RecordFeeders(ctx context.Context, runID ids.ID, source string, principals []ids.ID) error {
	if len(principals) == 0 {
		return nil
	}
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	list := make([]pgtype.UUID, len(principals))
	for i, p := range principals {
		list[i] = pg.NullableUUID(p)
	}
	if err := q.InsertRunFeeders(ctx, sqlcgen.InsertRunFeedersParams{RunID: pg.UUID(runID), Source: source, PrincipalIds: list}); err != nil {
		return mapError(err, "recording the feeders of a run")
	}
	return nil
}

// Feeders implements app.Repository.
func (r *Repository) Feeders(ctx context.Context, runID ids.ID) ([]app.Feeder, error) {
	rows, err := r.read(ctx).RunFeeders(ctx, pg.UUID(runID))
	if err != nil {
		return nil, mapError(err, "reading the feeders of a run")
	}
	out := make([]app.Feeder, len(rows))
	for i, row := range rows {
		out[i] = app.Feeder{Source: row.Source}
		if row.PrincipalID.Valid {
			out[i].PrincipalID = pg.IDOf(row.PrincipalID)
		}
	}
	return out, nil
}

// RecordAnswer implements app.Repository.
func (r *Repository) RecordAnswer(ctx context.Context, messageID, runID ids.ID) error {
	q, err := r.write(ctx)
	if err != nil {
		return err
	}
	if err := q.InsertRunAnswer(ctx, sqlcgen.InsertRunAnswerParams{MessageID: pg.UUID(messageID), RunID: pg.UUID(runID)}); err != nil {
		return mapError(err, "recording the run of an answer")
	}
	return nil
}

// AnswerRun implements app.Repository.
func (r *Repository) AnswerRun(ctx context.Context, messageID ids.ID) (ids.ID, bool, error) {
	run, err := r.read(ctx).RunAnswer(ctx, pg.UUID(messageID))
	if errors.Is(err, pgx.ErrNoRows) {
		return ids.ID{}, false, nil
	}
	if err != nil {
		return ids.ID{}, false, mapError(err, "reading the run of an answer")
	}
	return pg.IDOf(run), true, nil
}
