// SPDX-License-Identifier: Apache-2.0

// Package httpapi holds the REST handlers of the cloud module as part of
// rest.StrictServerInterface (docs/spec/28-cloud-agents.md sections 16 and 17). The use cases
// authorize; the handlers only convert.
package httpapi

import (
	"context"
	"net/http"
	"time"

	"github.com/OWNER/bothy/services/server/api/rest"
	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/httpserver"
)

// sessionURL is where the owner opens a cloud session (28 section 17.2).
const sessionURL = "https://claude.ai/code/"

// Cursors implements app.Cursors with the cursor codec of the HTTP layer (06 "Pagination").
type Cursors struct{}

// Compile-time check: Cursors is the cursor port of the use cases.
var _ app.Cursors = Cursors{}

// Encode implements app.Cursors.
func (Cursors) Encode(list string, binding []byte, key any) (string, error) {
	return httpserver.EncodeCursor(list, binding, key)
}

// Decode implements app.Cursors.
func (Cursors) Decode(list string, binding []byte, s string, key any) error {
	return httpserver.DecodeCursor(list, binding, s, key)
}

// Cloud implements the REST operations of the cloud module.
type Cloud struct {
	places   cloud.Places
	overview cloud.Overview
	reports  cloud.Reports
}

// New returns the handlers over the ports of cloud.
func New(p cloud.Places, o cloud.Overview, r cloud.Reports) *Cloud {
	return &Cloud{places: p, overview: o, reports: r}
}

// ListCloudPlaces implements rest.StrictServerInterface (GET /cloud/places).
func (h *Cloud) ListCloudPlaces(ctx context.Context, req rest.ListCloudPlacesRequestObject) (rest.ListCloudPlacesResponseObject, error) {
	p, err := h.places.ListPlaces(ctx, page(req.Params.Cursor, req.Params.Limit))
	if err != nil {
		return nil, err
	}
	out := rest.CloudPlacePage{DefaultPlace: rest.CloudPlaceValue(p.Default), NextCursor: optional(p.NextCursor),
		Items: list(p.Items, func(s cloud.PlaceSetting) rest.CloudPlaceSetting {
			ch, th := targetREST(s.Target)
			return rest.CloudPlaceSetting{ChannelId: ch, ThreadId: th, Place: rest.CloudPlaceValue(s.Place), Reason: optional(s.Reason),
				UpdatedAt: timestamp(s.UpdatedAt)}
		})}
	return rest.ListCloudPlaces200JSONResponse{Body: out}, nil
}

// GetChannelCloudPlace implements rest.StrictServerInterface (GET /channels/{channel_id}/cloud-place).
func (h *Cloud) GetChannelCloudPlace(ctx context.Context, req rest.GetChannelCloudPlaceRequestObject) (rest.GetChannelCloudPlaceResponseObject, error) {
	p, err := h.places.Place(ctx, cloud.Target{Level: cloud.LevelChannel, ID: ids.ID(req.ChannelId)})
	if err != nil {
		return nil, err
	}
	return rest.GetChannelCloudPlace200JSONResponse{Body: placeREST(p)}, nil
}

// SetChannelCloudPlace implements rest.StrictServerInterface (PUT /channels/{channel_id}/cloud-place).
func (h *Cloud) SetChannelCloudPlace(ctx context.Context, req rest.SetChannelCloudPlaceRequestObject) (rest.SetChannelCloudPlaceResponseObject, error) {
	p, err := h.setPlace(ctx, cloud.LevelChannel, ids.ID(req.ChannelId), req.Body)
	if err != nil {
		return nil, err
	}
	return rest.SetChannelCloudPlace200JSONResponse{Body: p}, nil
}

// GetThreadCloudPlace implements rest.StrictServerInterface (GET /threads/{thread_id}/cloud-place).
func (h *Cloud) GetThreadCloudPlace(ctx context.Context, req rest.GetThreadCloudPlaceRequestObject) (rest.GetThreadCloudPlaceResponseObject, error) {
	p, err := h.places.Place(ctx, cloud.Target{Level: cloud.LevelThread, ID: ids.ID(req.ThreadId)})
	if err != nil {
		return nil, err
	}
	return rest.GetThreadCloudPlace200JSONResponse{Body: placeREST(p)}, nil
}

// SetThreadCloudPlace implements rest.StrictServerInterface (PUT /threads/{thread_id}/cloud-place).
func (h *Cloud) SetThreadCloudPlace(ctx context.Context, req rest.SetThreadCloudPlaceRequestObject) (rest.SetThreadCloudPlaceResponseObject, error) {
	p, err := h.setPlace(ctx, cloud.LevelThread, ids.ID(req.ThreadId), req.Body)
	if err != nil {
		return nil, err
	}
	return rest.SetThreadCloudPlace200JSONResponse{Body: p}, nil
}

func (h *Cloud) setPlace(ctx context.Context, level string, id ids.ID, b *rest.CloudPlacePut) (rest.CloudPlace, error) {
	if b == nil {
		return rest.CloudPlace{}, missingBody()
	}
	p, err := h.places.SetPlace(ctx, cloud.Target{Level: level, ID: id}, string(b.Place), value(b.Reason))
	if err != nil {
		return rest.CloudPlace{}, err
	}
	return placeREST(p), nil
}

// GetRunCloudPlace implements rest.StrictServerInterface (GET /runs/{run_id}/cloud-place).
func (h *Cloud) GetRunCloudPlace(ctx context.Context, req rest.GetRunCloudPlaceRequestObject) (rest.GetRunCloudPlaceResponseObject, error) {
	for name, id := range map[string]*rest.Uuid{"message_id": req.Params.MessageId, "interaction_id": req.Params.InteractionId} {
		// The zero ID stands for "none" behind the port, so a given one must not pass as that.
		if id != nil && ids.ID(*id).IsZero() {
			return nil, errs.New(errs.CodeValidationFailed, "no ID").
				WithFields(errs.FieldError{Pointer: "#query/" + name, Code: "invalid", Detail: "no ID"})
		}
	}
	p, err := h.places.RunPlace(ctx, ids.ID(req.RunId),
		cloud.RunInput{MessageID: ids.ID(value(req.Params.MessageId)), InteractionID: ids.ID(value(req.Params.InteractionId))})
	if err != nil {
		return nil, err
	}
	return rest.GetRunCloudPlace200JSONResponse{Body: rest.CloudRunPlace{Place: rest.CloudPlaceValue(p.Place),
		Source: rest.CloudRunPlaceSource(p.Source)}}, nil
}

// GetCloudSettings implements rest.StrictServerInterface (GET /cloud/settings).
func (h *Cloud) GetCloudSettings(ctx context.Context, _ rest.GetCloudSettingsRequestObject) (rest.GetCloudSettingsResponseObject, error) {
	s, err := h.overview.Settings(ctx)
	if err != nil {
		return nil, err
	}
	etag := httpserver.FormatETag(s.Version)
	return rest.GetCloudSettings200JSONResponse{Body: settingsREST(s), Headers: rest.GetCloudSettings200ResponseHeaders{ETag: &etag}}, nil
}

// PutCloudSettings implements rest.StrictServerInterface (PUT /cloud/settings).
func (h *Cloud) PutCloudSettings(ctx context.Context, req rest.PutCloudSettingsRequestObject) (rest.PutCloudSettingsResponseObject, error) {
	b := req.Body
	if b == nil {
		return nil, missingBody()
	}
	header := http.Header{}
	header.Set("If-Match", req.Params.IfMatch)
	im := httpserver.ParseIfMatch(header)
	s, err := h.overview.PutSettings(ctx, cloud.Wishes{StartsPaused: b.StartsPaused, DefaultPlace: string(b.DefaultPlace),
		MaxSessions: value(b.MaxSessions), MaxSessionsPerAccount: value(b.MaxSessionsPerAccount), MaxOrdersPerRun: value(b.MaxOrdersPerRun),
		MaxOrdersPerDay: value(b.MaxOrdersPerDay)}, im.Version, im.Valid)
	if err != nil {
		// The problem body carries the current wishes in their API form (06 section 8).
		if e, ok := errs.As(err); ok {
			if cur, ok := e.Current.(cloud.Settings); ok {
				e.Current = settingsREST(cur)
			}
		}
		return nil, err
	}
	etag := httpserver.FormatETag(s.Version)
	return rest.PutCloudSettings200JSONResponse{Body: settingsREST(s), Headers: rest.PutCloudSettings200ResponseHeaders{ETag: &etag}}, nil
}

// ListCloudAccounts implements rest.StrictServerInterface (GET /cloud/accounts).
func (h *Cloud) ListCloudAccounts(ctx context.Context, _ rest.ListCloudAccountsRequestObject) (rest.ListCloudAccountsResponseObject, error) {
	as, err := h.overview.Accounts(ctx)
	if err != nil {
		return nil, err
	}
	return rest.ListCloudAccounts200JSONResponse{Body: rest.CloudAccountList{Items: list(as, accountREST)}}, nil
}

// SetCloudAccountPause implements rest.StrictServerInterface (PUT /cloud/accounts/{account_id}/pause).
func (h *Cloud) SetCloudAccountPause(ctx context.Context, req rest.SetCloudAccountPauseRequestObject) (rest.SetCloudAccountPauseResponseObject, error) {
	if req.Body == nil {
		return nil, missingBody()
	}
	a, err := h.overview.PauseAccount(ctx, ids.ID(req.AccountId), req.Body.Paused)
	if err != nil {
		return nil, err
	}
	return rest.SetCloudAccountPause200JSONResponse{Body: accountREST(a)}, nil
}

// ListCloudAccountUsage implements rest.StrictServerInterface (GET /cloud/accounts/{account_id}/usage).
func (h *Cloud) ListCloudAccountUsage(ctx context.Context, req rest.ListCloudAccountUsageRequestObject) (rest.ListCloudAccountUsageResponseObject, error) {
	us, err := h.overview.Usage(ctx, ids.ID(req.AccountId), req.Params.From, req.Params.To)
	if err != nil {
		return nil, err
	}
	return rest.ListCloudAccountUsage200JSONResponse{Body: rest.CloudUsageHistory{Items: list(us, func(u cloud.UsageHour) rest.CloudUsageHour {
		return rest.CloudUsageHour{Hour: timestamp(u.Hour), FiveHourPercent: u.FiveHour, SevenDayPercent: u.SevenDay}
	})}}, nil
}

// ListCloudSessions implements rest.StrictServerInterface (GET /cloud/sessions).
func (h *Cloud) ListCloudSessions(ctx context.Context, req rest.ListCloudSessionsRequestObject) (rest.ListCloudSessionsResponseObject, error) {
	p := req.Params
	out, err := h.overview.Sessions(ctx, cloud.SessionFilter{Open: p.Open, Actor: string(value(p.Actor)), ThreadID: ids.ID(value(p.ThreadId))},
		page(p.Cursor, p.Limit))
	if err != nil {
		return nil, err
	}
	return rest.ListCloudSessions200JSONResponse{Body: rest.CloudSessionPage{Items: list(out.Items, sessionREST),
		NextCursor: optional(out.NextCursor)}}, nil
}

// GetCloudSession implements rest.StrictServerInterface (GET /cloud/sessions/{cloud_session_id}).
func (h *Cloud) GetCloudSession(ctx context.Context, req rest.GetCloudSessionRequestObject) (rest.GetCloudSessionResponseObject, error) {
	s, err := h.overview.Session(ctx, ids.ID(req.CloudSessionId))
	if err != nil {
		return nil, err
	}
	return rest.GetCloudSession200JSONResponse{Body: sessionREST(s)}, nil
}

// StopCloudSession implements rest.StrictServerInterface (POST /cloud/sessions/{cloud_session_id}/stop).
func (h *Cloud) StopCloudSession(ctx context.Context, req rest.StopCloudSessionRequestObject) (rest.StopCloudSessionResponseObject, error) {
	s, err := h.overview.StopSession(ctx, ids.ID(req.CloudSessionId))
	if err != nil {
		return nil, err
	}
	return rest.StopCloudSession200JSONResponse{Body: sessionREST(s)}, nil
}

// DismissCloudSession implements rest.StrictServerInterface (POST /cloud/sessions/{cloud_session_id}/dismiss).
func (h *Cloud) DismissCloudSession(ctx context.Context, req rest.DismissCloudSessionRequestObject) (rest.DismissCloudSessionResponseObject, error) {
	if req.Body == nil {
		return nil, missingBody()
	}
	s, err := h.overview.DismissSession(ctx, cloud.SeenSession{ID: ids.ID(req.CloudSessionId), StateSince: req.Body.StateSince})
	if err != nil {
		return nil, err
	}
	return rest.DismissCloudSession200JSONResponse{Body: sessionREST(s)}, nil
}

// DismissCloudSessions implements rest.StrictServerInterface (POST /cloud/sessions/dismiss).
func (h *Cloud) DismissCloudSessions(ctx context.Context, req rest.DismissCloudSessionsRequestObject) (rest.DismissCloudSessionsResponseObject, error) {
	if req.Body == nil {
		return nil, missingBody()
	}
	out, err := h.overview.DismissSessions(ctx, list(req.Body.Sessions, func(s rest.CloudSeenSession) cloud.SeenSession {
		return cloud.SeenSession{ID: ids.ID(s.Id), StateSince: s.StateSince}
	}))
	if err != nil {
		return nil, err
	}
	return rest.DismissCloudSessions200JSONResponse{Body: rest.CloudSessionPage{Items: list(out, sessionREST)}}, nil
}

// AnswerCloudSession implements rest.StrictServerInterface (POST /cloud/sessions/{cloud_session_id}/answer).
func (h *Cloud) AnswerCloudSession(ctx context.Context, req rest.AnswerCloudSessionRequestObject) (rest.AnswerCloudSessionResponseObject, error) {
	if req.Body == nil {
		return nil, missingBody()
	}
	s, err := h.overview.AnswerMessage(ctx, cloud.MessageAnswer{SessionID: ids.ID(req.CloudSessionId), MessageID: req.Body.MessageId,
		SendAgain: req.Body.SendAgain})
	if err != nil {
		return nil, err
	}
	return rest.AnswerCloudSession200JSONResponse{Body: sessionREST(s)}, nil
}

// ListCloudLog implements rest.StrictServerInterface (GET /cloud/log).
func (h *Cloud) ListCloudLog(ctx context.Context, req rest.ListCloudLogRequestObject) (rest.ListCloudLogResponseObject, error) {
	p, err := h.overview.Log(ctx, ids.ID(value(req.Params.SubjectId)), page(req.Params.Cursor, req.Params.Limit))
	if err != nil {
		return nil, err
	}
	return rest.ListCloudLog200JSONResponse{Body: rest.CloudLogPage{NextCursor: optional(p.NextCursor),
		Items: list(p.Items, func(e cloud.LogEntry) rest.CloudLogEntry {
			return rest.CloudLogEntry{Id: rest.Uuid(e.ID), OccurredAt: timestamp(e.OccurredAt), Action: rest.CloudLogAction(e.Action),
				Subject: rest.CloudLogSubject(e.Subject), SubjectId: optional(rest.Uuid(e.SubjectID)), Code: e.Code}
		})}}, nil
}

// SubmitCloudReport implements rest.StrictServerInterface (POST /cloud/reports).
func (h *Cloud) SubmitCloudReport(ctx context.Context, req rest.SubmitCloudReportRequestObject) (rest.SubmitCloudReportResponseObject, error) {
	b := req.Body
	if b == nil {
		return nil, missingBody()
	}
	service := value(b.Service)
	r := cloud.Report{
		Version: value(service.Version), ReportInterval: value(service.ReportIntervalSeconds),
		AccountTasks:    list(value(b.AccountTasks), taskReportOf),
		Accounts:        list(value(b.Accounts), accountOf),
		RemovedAccounts: list(value(b.RemovedAccountIds), func(id rest.Uuid) ids.ID { return ids.ID(id) }),
		Sessions: list(value(b.Sessions), func(s rest.CloudSessionReport) cloud.SessionReport {
			return cloud.SessionReport{ID: ids.ID(s.Id), State: s.State, ChangedAt: s.ChangedAt, ThreadID: (*ids.ID)(s.ThreadId),
				AccountID: (*ids.ID)(s.AccountId), Branch: value(s.Branch), SessionRef: value(s.SessionRef),
				PullRequestURL: value(s.PullRequestUrl), UnclearMessageID: value(s.UnclearMessageId)}
		}),
		Log: list(value(b.Log), func(e rest.CloudLogReport) cloud.LogEntry {
			return cloud.LogEntry{ID: ids.ID(e.Id), OccurredAt: e.OccurredAt, Action: e.Action, Subject: e.Subject,
				SubjectID: ids.ID(value(e.SubjectId)), Code: e.Code}
		}),
	}
	if b.Alerts != nil {
		r.Alerts = list(*b.Alerts, func(a rest.CloudAlertReport) cloud.Alert {
			return cloud.Alert{Code: a.Code, AccountID: ids.ID(value(a.AccountId)), Since: a.Since}
		})
	}
	a, err := h.reports.Report(ctx, r)
	if err != nil {
		return nil, err
	}
	return rest.SubmitCloudReport200JSONResponse{Body: rest.CloudWishes{Settings: settingsREST(a.Settings),
		PausedAccountIds: list(a.PausedAccounts, func(id ids.ID) rest.Uuid { return rest.Uuid(id) }),
		StopSessionIds:   list(a.StopSessions, func(w cloud.StopRequest) rest.Uuid { return rest.Uuid(w.SessionID) }),
		StopRequests: list(a.StopSessions, func(w cloud.StopRequest) rest.CloudStopRequest {
			return rest.CloudStopRequest{SessionId: rest.Uuid(w.SessionID), RequestedAt: timestamp(w.RequestedAt)}
		}),
		MessageAnswers: list(a.MessageAnswers, func(m cloud.MessageAnswer) rest.CloudMessageAnswer {
			return rest.CloudMessageAnswer{SessionId: rest.Uuid(m.SessionID), MessageId: m.MessageID, SendAgain: m.SendAgain}
		}),
		AccountTasks: list(a.AccountTasks, func(t cloud.AccountTask) rest.CloudOpenAccountTask {
			return rest.CloudOpenAccountTask{Id: rest.Uuid(t.ID), Kind: rest.CloudAccountTaskKind(t.Kind), AccountId: optional(rest.Uuid(t.AccountID)),
				Label: optional(t.Label), State: rest.CloudAccountTaskState(t.State), AnswerReady: t.AnswerReady,
				CreatedAt: timestamp(t.CreatedAt), ExpiresAt: timestamp(t.ExpiresAt)}
		}),
		Skipped: list(a.Skipped, func(f errs.FieldError) rest.FieldError {
			return rest.FieldError{Pointer: f.Pointer, Code: f.Code, Detail: optional(f.Detail)}
		})}}, nil
}

// CheckCloudRun implements rest.StrictServerInterface (GET /cloud/runs/{run_id}).
func (h *Cloud) CheckCloudRun(ctx context.Context, req rest.CheckCloudRunRequestObject) (rest.CheckCloudRunResponseObject, error) {
	c, err := h.reports.CheckRun(ctx, ids.ID(req.RunId))
	if err != nil {
		return nil, err
	}
	return rest.CheckCloudRun200JSONResponse{Body: rest.CloudRunCheck{RunId: rest.Uuid(c.RunID), ThreadId: rest.Uuid(c.ThreadID),
		ChannelId: rest.Uuid(c.ChannelID), Active: c.Active}}, nil
}

func placeREST(p cloud.Place) rest.CloudPlace {
	ch, th := targetREST(p.Target)
	return rest.CloudPlace{ChannelId: ch, ThreadId: th, Place: rest.CloudPlaceChoice(p.Choice), Reason: optional(p.Reason),
		Effective: rest.CloudPlaceValue(p.Effective), Source: rest.CloudPlaceSource(p.Source), UpdatedAt: optionalTime(p.UpdatedAt)}
}

func targetREST(t cloud.Target) (channel, thread *rest.Uuid) {
	id := rest.Uuid(t.ID)
	if t.Level == cloud.LevelChannel {
		return &id, nil
	}
	return nil, &id
}

func settingsREST(s cloud.Settings) rest.CloudSettings {
	return rest.CloudSettings{StartsPaused: s.StartsPaused, DefaultPlace: rest.CloudPlaceValue(s.DefaultPlace), MaxSessions: optional(s.MaxSessions),
		MaxSessionsPerAccount: s.MaxSessionsPerAccount, MaxOrdersPerRun: optional(s.MaxOrdersPerRun),
		MaxOrdersPerDay: optional(s.MaxOrdersPerDay), Version: s.Version, UpdatedAt: timestamp(s.UpdatedAt)}
}

func accountREST(a cloud.Account) rest.CloudAccount {
	out := rest.CloudAccount{Id: rest.Uuid(a.ID), Label: a.Label, CloudEnabled: a.CloudEnabled,
		LocalLogin: rest.CloudLocalLogin(a.LocalLogin), Paused: a.Paused, Next: value(a.Next), LoginExpiresAt: optionalTime(a.LoginExpiresAt), ReportedAt: timestamp(a.ReportedAt)}
	if !a.Usage.ReadAt.IsZero() {
		out.Usage = &rest.CloudUsage{ReadAt: timestamp(a.Usage.ReadAt), FiveHour: windowREST(a.Usage.FiveHour), SevenDay: windowREST(a.Usage.SevenDay)}
	}
	return out
}

func windowREST(w cloud.Window) *rest.CloudUsageWindow {
	if w.Percent == nil {
		return nil
	}
	return &rest.CloudUsageWindow{UsedPercent: *w.Percent, ResetsAt: optionalTime(w.ResetsAt)}
}

// accountOf converts the state of an account in a report.
func accountOf(a rest.CloudAccountReport) cloud.Account {
	out := cloud.Account{ID: ids.ID(a.Id), Label: a.Label, CloudEnabled: a.CloudEnabled, LocalLogin: a.LocalLogin,
		LocalLoginSince: given(&a.LocalLoginSince),
		LoginExpiresAt:  given(a.LoginExpiresAt), Next: a.Next}
	if a.Usage != nil {
		out.Usage = cloud.Usage{ReadAt: given(&a.Usage.ReadAt), FiveHour: windowOf(a.Usage.FiveHour), SevenDay: windowOf(a.Usage.SevenDay)}
	}
	return out
}

func windowOf(w *rest.CloudUsageWindowReport) cloud.Window {
	if w == nil {
		return cloud.Window{}
	}
	return cloud.Window{Percent: &w.UsedPercent, ResetsAt: given(w.ResetsAt)}
}

func sessionREST(s cloud.Session) rest.CloudSession {
	out := rest.CloudSession{Id: rest.Uuid(s.ID), State: rest.CloudSessionState(s.State), RunState: rest.CloudRunState(s.RunState),
		Actor: rest.CloudActor(s.Actor), StateSince: timestamp(s.StateSince), ThreadId: optional(rest.Uuid(s.ThreadID)),
		AccountId: optional(rest.Uuid(s.AccountID)), Branch: optional(s.Branch), SessionRef: optional(s.SessionRef),
		PullRequestUrl:  optional(s.PullRequestURL),
		StopRequestedAt: optionalTime(s.StopRequestedAt), DismissedAt: optionalTime(s.DismissedAt), UnclearMessageId: optional(s.UnclearMessageID), SendAgain: s.SendAgain,
		CreatedAt: timestamp(s.CreatedAt), ReportedAt: timestamp(s.ReportedAt)}
	if s.SessionRef != "" {
		out.Url = optional(sessionURL + s.SessionRef)
	}
	return out
}

func page(cursor *string, limit *int) cloud.Page {
	return cloud.Page{Cursor: value(cursor), Limit: value(limit)}
}

// list converts the items; never nil, so a list is never null (ADR 0053).
func list[A, B any](in []A, conv func(A) B) []B {
	out := make([]B, len(in))
	for i, a := range in {
		out[i] = conv(a)
	}
	return out
}

// value returns *p, or the zero value for an absent member.
func value[T any](p *T) T {
	if p == nil {
		var zero T
		return zero
	}
	return *p
}

// given returns *t, or the zero time for an absent member. The time 0001-01-01T00:00:00Z is
// itself the zero value, so a given one moves by a nanosecond and is refused like its neighbors.
func given(t *time.Time) time.Time {
	if t != nil && t.IsZero() {
		return t.Add(1)
	}
	return value(t)
}

// optional returns a pointer to v, or nil for the zero value, which the contract leaves out.
func optional[T comparable](v T) *T {
	var zero T
	if v == zero {
		return nil
	}
	return &v
}

func optionalTime(t time.Time) *time.Time {
	if t.IsZero() {
		return nil
	}
	t = timestamp(t)
	return &t
}

// timestamp is t in UTC at the millisecond precision of the schema Timestamp.
func timestamp(t time.Time) time.Time { return t.UTC().Truncate(time.Millisecond) }

// missingBody is the 400 of a request without its required body; the schema validation of the
// chain normally answers first.
func missingBody() error {
	return errs.New(errs.CodeValidationFailed, "the request body is required").
		WithFields(errs.FieldError{Pointer: "", Code: "required", Detail: "the request body is required"})
}
