// SPDX-License-Identifier: Apache-2.0

// Package postgres is the PostgreSQL adapter of the cloud module: the only place that runs SQL on
// the cloud_* tables (docs/spec/03-data-model.md section 4.17).
package postgres

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/adapters/postgres/sqlcgen"
	"github.com/OWNER/bothy/services/server/internal/cloud/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
)

// Repository implements app.Repository. Reads join the ambient transaction of ctx or use the
// pool; writes need the ambient transaction. It is safe for concurrent use.
type Repository struct{ pool *pg.Pool }

// Compile-time check: Repository is the outgoing port of the cloud tables.
var _ app.Repository = (*Repository)(nil)

// NewRepository returns the repository over pool, a pool of bothy_app.
func NewRepository(pool *pg.Pool) *Repository { return &Repository{pool: pool} }

func (r *Repository) read(ctx context.Context) *sqlcgen.Queries {
	return sqlcgen.New(pg.Querier(ctx, r.pool))
}

// write runs f with the queries of the ambient transaction.
func (r *Repository) write(ctx context.Context, what string, f func(q *sqlcgen.Queries) error) error {
	tx, err := pg.Tx(ctx)
	if err != nil {
		return err
	}
	return mapError(f(sqlcgen.New(tx)), what)
}

// Place implements app.Repository.
func (r *Repository) Place(ctx context.Context, t cloud.Target) (cloud.PlaceSetting, bool, error) {
	var row sqlcgen.CloudPlace
	var err error
	if t.Level == cloud.LevelChannel {
		row, err = r.read(ctx).GetChannelPlace(ctx, pg.UUID(t.ID))
	} else {
		row, err = r.read(ctx).GetThreadPlace(ctx, pg.UUID(t.ID))
	}
	return one(row, err, toPlace, "reading a place")
}

// Places implements app.Repository.
func (r *Repository) Places(ctx context.Context, after ids.ID, limit int) ([]cloud.PlaceSetting, error) {
	rows, err := r.read(ctx).ListPlaces(ctx, sqlcgen.ListPlacesParams{After: pg.NullableUUID(after), RowLimit: pg.Limit(limit)})
	return many(rows, err, toPlace, "listing the places")
}

// PutPlace implements app.Repository.
func (r *Repository) PutPlace(ctx context.Context, p cloud.PlaceSetting) error {
	return r.write(ctx, "storing a place", func(q *sqlcgen.Queries) error {
		if p.Target.Level == cloud.LevelChannel {
			return q.UpsertChannelPlace(ctx, sqlcgen.UpsertChannelPlaceParams{ID: pg.UUID(p.ID), ChannelID: pg.UUID(p.Target.ID),
				Place: p.Place, Reason: text(p.Reason), UpdatedAt: pg.Timestamptz(p.UpdatedAt)})
		}
		return q.UpsertThreadPlace(ctx, sqlcgen.UpsertThreadPlaceParams{ID: pg.UUID(p.ID), ThreadID: pg.UUID(p.Target.ID),
			Place: p.Place, Reason: text(p.Reason), UpdatedAt: pg.Timestamptz(p.UpdatedAt)})
	})
}

// DeletePlace implements app.Repository.
func (r *Repository) DeletePlace(ctx context.Context, t cloud.Target) error {
	return r.write(ctx, "deleting a place", func(q *sqlcgen.Queries) error {
		if t.Level == cloud.LevelChannel {
			return q.DeleteChannelPlace(ctx, pg.UUID(t.ID))
		}
		return q.DeleteThreadPlace(ctx, pg.UUID(t.ID))
	})
}

// Settings implements app.Repository.
func (r *Repository) Settings(ctx context.Context) (cloud.Settings, error) {
	s, err := r.read(ctx).GetSettings(ctx)
	if err != nil {
		return cloud.Settings{}, mapError(err, "reading the wishes")
	}
	return cloud.Settings{Wishes: cloud.Wishes{StartsPaused: s.StartsPaused, DefaultPlace: s.DefaultPlace, MaxSessions: int(s.MaxSessions.Int32),
		MaxSessionsPerAccount: int(s.MaxSessionsPerAccount), MaxOrdersPerRun: int(s.MaxOrdersPerRun.Int32),
		MaxOrdersPerDay: int(s.MaxOrdersPerDay.Int32)}, Version: s.Version, UpdatedAt: pg.TimeOf(s.UpdatedAt)}, nil
}

// LockSettings implements app.Repository.
func (r *Repository) LockSettings(ctx context.Context) error {
	return r.write(ctx, "locking the wishes", func(q *sqlcgen.Queries) error {
		_, err := q.LockSettings(ctx)
		return err
	})
}

// PutSettings implements app.Repository.
func (r *Repository) PutSettings(ctx context.Context, w cloud.Wishes, at time.Time) error {
	return r.write(ctx, "storing the wishes", func(q *sqlcgen.Queries) error {
		return q.UpdateSettings(ctx, sqlcgen.UpdateSettingsParams{StartsPaused: w.StartsPaused, DefaultPlace: w.DefaultPlace,
			MaxSessions: limitOf(w.MaxSessions), MaxSessionsPerAccount: pg.Limit(w.MaxSessionsPerAccount),
			MaxOrdersPerRun: limitOf(w.MaxOrdersPerRun), MaxOrdersPerDay: limitOf(w.MaxOrdersPerDay), UpdatedAt: pg.Timestamptz(at)})
	})
}

// Accounts implements app.Repository.
func (r *Repository) Accounts(ctx context.Context) ([]cloud.Account, error) {
	rows, err := r.read(ctx).ListAccounts(ctx)
	return many(rows, err, toAccount, "listing the accounts")
}

// Account implements app.Repository.
func (r *Repository) Account(ctx context.Context, id ids.ID) (cloud.Account, bool, error) {
	row, err := r.read(ctx).GetAccount(ctx, pg.UUID(id))
	return one(row, err, toAccount, "reading an account")
}

// PausedAccounts implements app.Repository.
func (r *Repository) PausedAccounts(ctx context.Context) ([]ids.ID, error) {
	rows, err := r.read(ctx).PausedAccountIDs(ctx)
	return many(rows, err, pg.IDOf, "listing the paused accounts")
}

// PauseAccount implements app.Repository.
func (r *Repository) PauseAccount(ctx context.Context, id ids.ID, paused bool) (a cloud.Account, found bool, err error) {
	err = r.write(ctx, "pausing an account", func(q *sqlcgen.Queries) error {
		row, qerr := q.SetAccountPaused(ctx, sqlcgen.SetAccountPausedParams{ID: pg.UUID(id), Paused: paused})
		a, found, qerr = one(row, qerr, toAccount, "pausing an account")
		return qerr
	})
	return a, found, err
}

// PutAccount implements app.Repository.
func (r *Repository) PutAccount(ctx context.Context, a cloud.Account) error {
	return r.write(ctx, "storing an account", func(q *sqlcgen.Queries) error {
		return q.UpsertAccount(ctx, sqlcgen.UpsertAccountParams{ID: pg.UUID(a.ID), Label: a.Label, CloudEnabled: a.CloudEnabled,
			LocalLogin: a.LocalLogin, LocalLoginSince: pg.Timestamptz(a.LocalLoginSince), UsageReadAt: optionalTime(a.Usage.ReadAt), FiveHourPercent: percent(a.Usage.FiveHour.Percent),
			FiveHourResetsAt: optionalTime(a.Usage.FiveHour.ResetsAt), SevenDayPercent: percent(a.Usage.SevenDay.Percent),
			SevenDayResetsAt: optionalTime(a.Usage.SevenDay.ResetsAt), LoginExpiresAt: optionalTime(a.LoginExpiresAt),
			NextAccount: optionalBool(a.Next), UpdatedAt: pg.Timestamptz(a.ReportedAt)})
	})
}

// EndActiveLogin implements app.Repository.
func (r *Repository) EndActiveLogin(ctx context.Context, except ids.ID, at time.Time) error {
	return r.write(ctx, "ending the active login", func(q *sqlcgen.Queries) error {
		return q.EndActiveLogin(ctx, sqlcgen.EndActiveLoginParams{ID: pg.UUID(except), Since: pg.Timestamptz(at)})
	})
}

// EndNextAccount implements app.Repository.
func (r *Repository) EndNextAccount(ctx context.Context, except ids.ID) error {
	return r.write(ctx, "moving the next account", func(q *sqlcgen.Queries) error { return q.EndNextAccount(ctx, pg.UUID(except)) })
}

// RemoveAccount implements app.Repository.
func (r *Repository) RemoveAccount(ctx context.Context, id ids.ID, at time.Time) error {
	return r.write(ctx, "removing an account", func(q *sqlcgen.Queries) error {
		if err := q.DeleteUsageOfAccount(ctx, pg.UUID(id)); err != nil {
			return err
		}
		if err := q.DeleteAccount(ctx, pg.UUID(id)); err != nil {
			return err
		}
		return q.KeepPauseOfAccount(ctx, sqlcgen.KeepPauseOfAccountParams{ID: pg.UUID(id), RemovedAt: pg.Timestamptz(at)})
	})
}

// AddUsage implements app.Repository.
func (r *Repository) AddUsage(ctx context.Context, account ids.ID, h cloud.UsageHour) error {
	return r.write(ctx, "storing a reading", func(q *sqlcgen.Queries) error {
		return q.AddUsage(ctx, sqlcgen.AddUsageParams{ID: pg.UUID(ids.New()), AccountID: pg.UUID(account), Hour: pg.Timestamptz(h.Hour),
			FiveHourPercent: percent(h.FiveHour), SevenDayPercent: percent(h.SevenDay)})
	})
}

// Usage implements app.Repository.
func (r *Repository) Usage(ctx context.Context, account ids.ID, from, to time.Time) ([]cloud.UsageHour, error) {
	rows, err := r.read(ctx).ListUsage(ctx, sqlcgen.ListUsageParams{AccountID: pg.UUID(account), FromHour: pg.Timestamptz(from), ToHour: pg.Timestamptz(to)})
	return many(rows, err, func(u sqlcgen.ListUsageRow) cloud.UsageHour {
		return cloud.UsageHour{Hour: pg.TimeOf(u.Hour), FiveHour: percentOf(u.FiveHourPercent), SevenDay: percentOf(u.SevenDayPercent)}
	}, "reading the usage history")
}

// Session implements app.Repository.
func (r *Repository) Session(ctx context.Context, id ids.ID) (cloud.Session, bool, error) {
	row, err := r.read(ctx).GetSession(ctx, pg.UUID(id))
	return one(row, err, toSession, "reading a cloud session")
}

// Sessions implements app.Repository.
func (r *Repository) Sessions(ctx context.Context, states, dismissed []string, threadID ids.ID, before app.Position, limit int) ([]cloud.Session, error) {
	rows, err := r.read(ctx).ListSessions(ctx, sqlcgen.ListSessionsParams{States: states, DismissedStates: dismissed, ThreadID: pg.NullableUUID(threadID),
		BeforeAt: optionalTime(before.At), BeforeID: pg.NullableUUID(before.ID), RowLimit: pg.Limit(limit)})
	return many(rows, err, toSession, "listing the cloud sessions")
}

// PutSession implements app.Repository.
func (r *Repository) PutSession(ctx context.Context, s cloud.SessionReport, ended, ownerActs bool, now time.Time) error {
	return r.write(ctx, "storing a cloud session", func(q *sqlcgen.Queries) error {
		return q.UpsertSession(ctx, sqlcgen.UpsertSessionParams{ID: pg.UUID(s.ID), State: s.State, ChangedAt: pg.Timestamptz(s.ChangedAt),
			ThreadID: optionalID(s.ThreadID), AccountID: optionalID(s.AccountID), Branch: text(s.Branch),
			SessionRef: text(s.SessionRef), PullRequestUrl: text(s.PullRequestURL), UnclearMessageID: text(s.UnclearMessageID), Ended: ended, OwnerActs: ownerActs, Now: pg.Timestamptz(now)})
	})
}

// StopSession implements app.Repository.
func (r *Repository) StopSession(ctx context.Context, id ids.ID, states []string, at time.Time) error {
	return r.write(ctx, "storing the wish to stop a session", func(q *sqlcgen.Queries) error {
		return q.StopSession(ctx, sqlcgen.StopSessionParams{ID: pg.UUID(id), States: states, At: pg.Timestamptz(at)})
	})
}

// DismissSession implements app.Repository.
func (r *Repository) DismissSession(ctx context.Context, s cloud.SeenSession, states []string, at time.Time) (done bool, err error) {
	err = r.write(ctx, "dismissing a session", func(q *sqlcgen.Queries) error {
		n, err := q.DismissSession(ctx, sqlcgen.DismissSessionParams{ID: pg.UUID(s.ID), States: states, StateSince: pg.Timestamptz(s.StateSince),
			At: pg.Timestamptz(at)})
		done = n > 0
		return err
	})
	return done, err
}

// AnswerMessage implements app.Repository.
func (r *Repository) AnswerMessage(ctx context.Context, a cloud.MessageAnswer) (found bool, err error) {
	err = r.write(ctx, "storing the answer about a message", func(q *sqlcgen.Queries) error {
		n, err := q.AnswerMessage(ctx, sqlcgen.AnswerMessageParams{ID: pg.UUID(a.SessionID), MessageID: a.MessageID, SendAgain: a.SendAgain})
		found = n > 0
		return err
	})
	return found, err
}

// SessionsToStop implements app.Repository.
func (r *Repository) SessionsToStop(ctx context.Context) ([]cloud.StopRequest, error) {
	rows, err := r.read(ctx).ListStopRequests(ctx)
	return many(rows, err, func(s sqlcgen.ListStopRequestsRow) cloud.StopRequest {
		return cloud.StopRequest{SessionID: pg.IDOf(s.ID), RequestedAt: pg.TimeOf(s.StopRequestedAt)}
	}, "listing the sessions to stop")
}

// MessageAnswers implements app.Repository.
func (r *Repository) MessageAnswers(ctx context.Context) ([]cloud.MessageAnswer, error) {
	rows, err := r.read(ctx).ListMessageAnswers(ctx)
	return many(rows, err, func(a sqlcgen.ListMessageAnswersRow) cloud.MessageAnswer {
		return cloud.MessageAnswer{SessionID: pg.IDOf(a.ID), MessageID: a.UnclearMessageID.String, SendAgain: a.SendAgain.Bool}
	}, "listing the answers about messages")
}

// AddLog implements app.Repository.
func (r *Repository) AddLog(ctx context.Context, e cloud.LogEntry) error {
	return r.write(ctx, "storing a log entry", func(q *sqlcgen.Queries) error {
		return q.InsertLogEntry(ctx, sqlcgen.InsertLogEntryParams{ID: pg.UUID(e.ID), OccurredAt: pg.Timestamptz(e.OccurredAt), Action: e.Action,
			Subject: e.Subject, SubjectID: pg.NullableUUID(e.SubjectID), Code: e.Code})
	})
}

// Log implements app.Repository.
func (r *Repository) Log(ctx context.Context, subject ids.ID, before app.Position, limit int) ([]cloud.LogEntry, error) {
	rows, err := r.read(ctx).ListLog(ctx, sqlcgen.ListLogParams{BeforeAt: optionalTime(before.At), BeforeID: pg.NullableUUID(before.ID),
		SubjectID: pg.NullableUUID(subject), RowLimit: pg.Limit(limit)})
	return many(rows, err, func(e sqlcgen.CloudLogEntry) cloud.LogEntry {
		return cloud.LogEntry{ID: pg.IDOf(e.ID), OccurredAt: pg.TimeOf(e.OccurredAt), Action: e.Action, Subject: e.Subject,
			SubjectID: pg.IDOf(e.SubjectID), Code: e.Code}
	}, "listing the log")
}

func toPlace(p sqlcgen.CloudPlace) cloud.PlaceSetting {
	t := cloud.Target{Level: cloud.LevelThread, ID: pg.IDOf(p.ThreadID)}
	if p.ChannelID.Valid {
		t = cloud.Target{Level: cloud.LevelChannel, ID: pg.IDOf(p.ChannelID)}
	}
	return cloud.PlaceSetting{ID: pg.IDOf(p.ID), Target: t, Place: p.Place, Reason: p.Reason.String, UpdatedAt: pg.TimeOf(p.UpdatedAt)}
}

func toAccount(a sqlcgen.CloudAccount) cloud.Account {
	return cloud.Account{ID: pg.IDOf(a.ID), Label: a.Label, CloudEnabled: a.CloudEnabled, LocalLogin: a.LocalLogin, LocalLoginSince: pg.TimeOf(a.LocalLoginSince), Paused: a.Paused, Next: &a.NextAccount,
		Usage: cloud.Usage{ReadAt: pg.TimeOf(a.UsageReadAt),
			FiveHour: cloud.Window{Percent: percentOf(a.FiveHourPercent), ResetsAt: pg.TimeOf(a.FiveHourResetsAt)},
			SevenDay: cloud.Window{Percent: percentOf(a.SevenDayPercent), ResetsAt: pg.TimeOf(a.SevenDayResetsAt)}},
		LoginExpiresAt: pg.TimeOf(a.LoginExpiresAt), ReportedAt: pg.TimeOf(a.UpdatedAt)}
}

func toSession(s sqlcgen.CloudSession) cloud.Session {
	out := cloud.Session{ID: pg.IDOf(s.ID), State: s.State, StateSince: pg.TimeOf(s.StateSince), ThreadID: pg.IDOf(s.ThreadID),
		AccountID: pg.IDOf(s.AccountID), Branch: s.Branch.String, SessionRef: s.SessionRef.String, PullRequestURL: s.PullRequestUrl.String, CreatedAt: pg.TimeOf(s.CreatedAt),
		ReportedAt: pg.TimeOf(s.UpdatedAt), StopRequestedAt: pg.TimeOf(s.StopRequestedAt), DismissedAt: pg.TimeOf(s.DismissedAt), UnclearMessageID: s.UnclearMessageID.String}
	if s.SendAgain.Valid {
		out.SendAgain = &s.SendAgain.Bool
	}
	return out
}

// one converts a row; found is false for no row.
func one[R, T any](row R, err error, conv func(R) T, what string) (out T, found bool, _ error) {
	if errors.Is(err, pgx.ErrNoRows) {
		return out, false, nil
	}
	if err != nil {
		return out, false, mapError(err, what)
	}
	return conv(row), true, nil
}

// many converts rows; never nil.
func many[R, T any](rows []R, err error, conv func(R) T, what string) ([]T, error) {
	if err != nil {
		return nil, mapError(err, what)
	}
	out := make([]T, len(rows))
	for i, r := range rows {
		out[i] = conv(r)
	}
	return out, nil
}

// mapError wraps a database error as internal and keeps its SQLSTATE for the retry of the unit.
func mapError(err error, what string) error {
	if err == nil {
		return nil
	}
	if _, ok := errs.As(err); ok {
		return err
	}
	return errs.Wrap(errs.CodeInternalError, err, "cloud: "+what+" failed")
}

func text(s string) pgtype.Text { return pgtype.Text{String: s, Valid: s != ""} }

func optionalTime(t time.Time) pgtype.Timestamptz {
	return pgtype.Timestamptz{Time: t, Valid: !t.IsZero()}
}

func optionalID(id *ids.ID) pgtype.UUID {
	if id == nil {
		return pgtype.UUID{}
	}
	return pg.UUID(*id)
}

func optionalBool(b *bool) pgtype.Bool {
	if b == nil {
		return pgtype.Bool{}
	}
	return pgtype.Bool{Bool: *b, Valid: true}
}

// limitOf converts a limit of the wishes; 0 becomes NULL.
func limitOf(n int) pgtype.Int4 { return pgtype.Int4{Int32: pg.Limit(n), Valid: n != 0} }

func percent(p *int) pgtype.Int4 {
	if p == nil {
		return pgtype.Int4{}
	}
	return pgtype.Int4{Int32: pg.Limit(*p), Valid: true}
}

func percentOf(p pgtype.Int4) *int {
	if !p.Valid {
		return nil
	}
	n := int(p.Int32)
	return &n
}
