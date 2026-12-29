// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"encoding/json"
	"time"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// ReplaceAccountTask implements app.Repository.
func (r *Repository) ReplaceAccountTask(ctx context.Context, kind string, account ids.ID, at time.Time) error {
	return r.write(ctx, "replacing an account task", func(q *sqlcgen.Queries) error {
		return q.ReplaceAccountTask(ctx, sqlcgen.ReplaceAccountTaskParams{Kind: kind, AccountID: pg.NullableUUID(account), At: pg.Timestamptz(at)})
	})
}

// AddAccountTask implements app.Repository.
func (r *Repository) AddAccountTask(ctx context.Context, t cloud.AccountTask) error {
	return r.write(ctx, "storing an account task", func(q *sqlcgen.Queries) error {
		return q.InsertAccountTask(ctx, sqlcgen.InsertAccountTaskParams{ID: pg.UUID(t.ID), Kind: t.Kind, AccountID: pg.NullableUUID(t.AccountID),
			Label: text(t.Label), CreatedAt: pg.Timestamptz(t.CreatedAt), ExpiresAt: pg.Timestamptz(t.ExpiresAt)})
	})
}

// AccountTask implements app.Repository.
func (r *Repository) AccountTask(ctx context.Context, id ids.ID) (cloud.AccountTask, bool, error) {
	row, err := r.read(ctx).GetAccountTask(ctx, pg.UUID(id))
	return one(row, err, toAccountTask, "reading an account task")
}

// AccountTasks implements app.Repository.
func (r *Repository) AccountTasks(ctx context.Context, limit int) ([]cloud.AccountTask, error) {
	rows, err := r.read(ctx).ListAccountTasks(ctx, pg.Limit(limit))
	return many(rows, err, toAccountTask, "listing the account tasks")
}

// OpenAccountTasks implements app.Repository.
func (r *Repository) OpenAccountTasks(ctx context.Context, service ids.ID, now time.Time) ([]cloud.AccountTask, error) {
	rows, err := r.read(ctx).ListOpenAccountTasks(ctx, sqlcgen.ListOpenAccountTasksParams{ServiceID: pg.UUID(service), Now: pg.Timestamptz(now)})
	return many(rows, err, toAccountTask, "listing the open account tasks")
}

// PutAccountTask implements app.Repository.
func (r *Repository) PutAccountTask(ctx context.Context, t cloud.AccountTask) error {
	return r.write(ctx, "changing an account task", func(q *sqlcgen.Queries) error {
		return q.UpdateAccountTask(ctx, sqlcgen.UpdateAccountTaskParams{ID: pg.UUID(t.ID), State: t.State, Code: text(t.Code), Link: text(t.Link),
			LinkExpiresAt: optionalTime(t.LinkExpiresAt), ServiceID: pg.NullableUUID(t.ServiceID), AccountID: pg.NullableUUID(t.AccountID),
			Answers: pg.Limit(t.Answers), UsedLinks: append([][]byte{}, t.UsedLinks...), UpdatedAt: pg.Timestamptz(t.UpdatedAt)})
	})
}

// alertRow is an alert in cloud_services.alerts.
type alertRow struct {
	Code      string    `json:"code"`
	AccountID []byte    `json:"account_id,omitempty"`
	Since     time.Time `json:"since"`
}

// PutService implements app.Repository.
func (r *Repository) PutService(ctx context.Context, id ids.ID, rep cloud.Report, at time.Time) error {
	var alerts []byte
	if rep.Alerts != nil {
		rows := make([]alertRow, len(rep.Alerts))
		for i, a := range rep.Alerts {
			rows[i] = alertRow{Code: a.Code, Since: a.Since}
			if !a.AccountID.IsZero() {
				rows[i].AccountID = a.AccountID[:]
			}
		}
		var err error
		if alerts, err = json.Marshal(rows); err != nil {
			return mapError(err, "encoding the alerts")
		}
	}
	return r.write(ctx, "storing a service", func(q *sqlcgen.Queries) error {
		return q.UpsertService(ctx, sqlcgen.UpsertServiceParams{ID: pg.UUID(id), Version: text(rep.Version),
			ReportIntervalSeconds: limitOf(rep.ReportInterval), Alerts: alerts, UpdatedAt: pg.Timestamptz(at)})
	})
}

// Services implements app.Repository.
func (r *Repository) Services(ctx context.Context) ([]cloud.ServiceState, error) {
	rows, err := r.read(ctx).ListServices(ctx)
	if err != nil {
		return nil, mapError(err, "listing the services")
	}
	out := make([]cloud.ServiceState, len(rows))
	for i, s := range rows {
		var alerts []alertRow
		if err := json.Unmarshal(s.Alerts, &alerts); err != nil {
			return nil, mapError(err, "decoding the alerts")
		}
		out[i] = cloud.ServiceState{ID: pg.IDOf(s.ID), Version: s.Version.String, ReportInterval: int(s.ReportIntervalSeconds.Int32),
			ReportedAt: pg.TimeOf(s.UpdatedAt)}
		for _, a := range alerts {
			var account ids.ID
			copy(account[:], a.AccountID)
			out[i].Alerts = append(out[i].Alerts, cloud.Alert{Code: a.Code, AccountID: account, Since: a.Since})
		}
	}
	return out, nil
}

func toAccountTask(t sqlcgen.CloudAccountTask) cloud.AccountTask {
	return cloud.AccountTask{ID: pg.IDOf(t.ID), Kind: t.Kind, AccountID: pg.IDOf(t.AccountID), Label: t.Label.String, State: t.State,
		Code: t.Code.String, Link: t.Link.String, LinkExpiresAt: pg.TimeOf(t.LinkExpiresAt), ServiceID: pg.IDOf(t.ServiceID),
		Answers: int(t.Answers), UsedLinks: t.UsedLinks, CreatedAt: pg.TimeOf(t.CreatedAt), ExpiresAt: pg.TimeOf(t.ExpiresAt), UpdatedAt: pg.TimeOf(t.UpdatedAt)}
}
