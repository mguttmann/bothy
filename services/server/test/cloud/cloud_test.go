// SPDX-License-Identifier: Apache-2.0

// Package cloud_test holds the cloud module against a whole server (CA-17, CA-18,
// docs/spec/28-cloud-agents.md sections 16 and 17): the place of a run with its inheritance, who
// may use which route, and the report of a local service.
package cloud_test

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/url"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/test/harness"
)

const consumer = "cloud"

type env struct {
	*testing.T
	s                    *harness.Server
	w                    *harness.World
	owner, alex          *harness.Client
	runner, lotse, other *harness.Client
}

func newEnv(t *testing.T) *env {
	t.Helper()
	s := harness.Start(t, harness.Options{Config: harness.RaisedRateLimits(), EgressDenyAll: true})
	w := harness.BuildMatrixWorld(t, s)
	e := &env{T: t, s: s, w: w, owner: w.Owner, alex: w.People["Alex"], runner: w.Agents["Runner"], lotse: w.Agents["Lotse"], other: w.Agents["Texter"]}
	e.events(e.runner)
	return e
}

func (e *env) must(c *harness.Client, method, path string, body any, want int) harness.Response {
	e.Helper()
	return harness.MustDo(e.T, c, harness.Request{Method: method, Path: path, Body: body}, want)
}

// status is the status of a request without a step-up retry.
func (e *env) status(c *harness.Client, method, path string, body any) int {
	return c.Do(e.Context(), harness.Request{Method: method, Path: path, Body: body, Header: http.Header{"If-Match": {`"1"`}}}).Status
}

func (e *env) channel(key string) string { return e.w.Channels[key] }

// thread opens a thread as c, whose first message triggers the operator of the channel, and
// returns the thread and the run.
func (e *env) thread(c *harness.Client, key string, agent *harness.Client) (thread, run string) {
	e.Helper()
	var ch struct {
		Channel struct {
			MainThreadID string `json:"main_thread_id"`
		} `json:"channel"`
	}
	e.must(e.owner, http.MethodGet, "/channels/"+e.channel(key), nil, http.StatusOK).JSON(e.T, &ch)
	var parent struct {
		ID string `json:"id"`
	}
	e.must(c, http.MethodPost, "/threads/"+ch.Channel.MainThreadID+"/messages",
		map[string]any{"client_msg_id": ids.New().String(), "content_md": "Question"}, http.StatusCreated).JSON(e.T, &parent)
	var th struct {
		Thread struct {
			ID string `json:"id"`
		} `json:"thread"`
	}
	e.must(c, http.MethodPost, "/channels/"+e.channel(key)+"/threads", map[string]any{"title": "Work", "parent_message_id": parent.ID,
		"first_message": map[string]any{"client_msg_id": ids.New().String(), "content_md": "Please help"}}, http.StatusCreated).JSON(e.T, &th)
	return th.Thread.ID, e.runOf(th.Thread.ID, agent, "")
}

// runOf waits for a run of agent in thread other than not.
func (e *env) runOf(thread string, agent *harness.Client, not string) (id string) {
	e.Helper()
	testkit.Until(e.T, "the run", func() bool {
		return e.s.AdminDB().QueryRow(context.Background(), `SELECT id::text FROM runs WHERE thread_id = $1 AND agent_id = $2
			AND id::text <> $3`, thread, agent.PrincipalID, not).Scan(&id) == nil
	})
	return id
}

type envelope struct {
	Type            string `json:"type"`
	InvocationToken string `json:"invocation_token"`
	Resource        struct {
		ID string `json:"id"`
	} `json:"resource"`
}

func (e *env) events(agent *harness.Client) []envelope {
	e.Helper()
	var p struct {
		Events     []envelope `json:"events"`
		NextCursor int64      `json:"next_cursor"`
	}
	e.must(agent, http.MethodGet, "/agents/me/consumers/"+consumer+"/events?limit=100", nil, http.StatusOK).JSON(e.T, &p)
	if len(p.Events) > 0 {
		e.must(agent, http.MethodPost, "/agents/me/consumers/"+consumer+"/ack", map[string]any{"seq": p.NextCursor}, http.StatusOK)
	}
	return p.Events
}

// start starts run with the external session ref, as a runner that does not know places does.
func (e *env) start(agent *harness.Client, run, ref string) {
	e.Helper()
	token := ""
	testkit.Until(e.T, "the invocation", func() bool {
		for _, ev := range e.events(agent) {
			if ev.Type == "agent.invocation" && ev.Resource.ID == run {
				token = ev.InvocationToken
			}
		}
		return token != ""
	})
	e.must(agent, http.MethodPost, "/runs/"+run+"/start", map[string]any{"invocation_token": token, "billing_mode_used": "organization",
		"tool_class_used": "chat", "external_session_ref": ref}, http.StatusOK)
}

func (e *env) finish(agent *harness.Client, run string) {
	e.Helper()
	e.must(agent, http.MethodPost, "/runs/"+run+"/finish", map[string]any{"state": "completed", "costs": []any{}}, http.StatusOK)
}

// object returns the members of a JSON object without the ones named in drop.
func (e *env) object(r harness.Response, drop ...string) map[string]any {
	e.Helper()
	out := map[string]any{}
	r.JSON(e.T, &out)
	for _, k := range drop {
		delete(out, k)
	}
	return out
}

func (e *env) set(level, id, place string) map[string]any {
	e.Helper()
	return e.object(e.must(e.owner, http.MethodPut, "/"+level+"s/"+id+"/cloud-place", map[string]any{"place": place}, http.StatusOK), "updated_at")
}

func (e *env) wantRun(agent *harness.Client, run, place, source string) {
	e.Helper()
	got := e.object(e.must(agent, http.MethodGet, "/runs/"+run+"/cloud-place", nil, http.StatusOK))
	if want := map[string]any{"place": place, "source": source}; !reflect.DeepEqual(got, want) {
		e.Errorf("run place %v, want %v", got, want)
	}
}

func (e *env) defaultPlace(place string) {
	e.Helper()
	r := e.must(e.owner, http.MethodGet, "/cloud/settings", nil, http.StatusOK)
	got := e.owner.Do(e.Context(), harness.Request{Method: http.MethodPut, Path: "/cloud/settings", Header: http.Header{"If-Match": {r.Header.Get("ETag")}},
		Body: map[string]any{"starts_paused": false, "default_place": place}})
	if got.Status != http.StatusOK {
		e.Fatalf("settings: %d %s", got.Status, got.Body)
	}
}

// TestPlace_InheritanceAndRunningSession (CA-T12, CA-T13, CA-T15): default, channel and thread decide in this order; a
// session that exists keeps its place whatever the switches say later, also for the next run of
// its thread, and a runner that never asks works on.
func TestPlace_InheritanceAndRunningSession(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	const key = "Engineering/Werkzeuge"
	ch := e.channel(key)
	thread, run := e.thread(e.owner, key, e.runner)

	e.wantRun(e.runner, run, "local", "default")
	e.defaultPlace("cloud")
	e.wantRun(e.runner, run, "cloud", "default")
	if got, want := e.set("channel", ch, "local"), (map[string]any{"channel_id": ch, "place": "local", "effective": "local", "source": "channel"}); !reflect.DeepEqual(got, want) {
		t.Errorf("channel switch %v, want %v", got, want)
	}
	e.wantRun(e.runner, run, "local", "channel")
	inherited := map[string]any{"thread_id": thread, "place": "inherit", "effective": "local", "source": "channel"}
	if got := e.object(e.must(e.owner, http.MethodGet, "/threads/"+thread+"/cloud-place", nil, http.StatusOK)); !reflect.DeepEqual(got, inherited) {
		t.Errorf("inheriting thread %v, want %v", got, inherited)
	}
	e.set("thread", thread, "cloud")
	e.wantRun(e.runner, run, "cloud", "thread")

	var page struct {
		DefaultPlace string           `json:"default_place"`
		Items        []map[string]any `json:"items"`
		NextCursor   string           `json:"next_cursor"`
	}
	e.must(e.owner, http.MethodGet, "/cloud/places?limit=1", nil, http.StatusOK).JSON(t, &page)
	if page.DefaultPlace != "cloud" || len(page.Items) != 1 || page.NextCursor == "" {
		t.Fatalf("first page %+v", page)
	}
	next := page.NextCursor
	page.NextCursor = ""
	e.must(e.owner, http.MethodGet, "/cloud/places?limit=1&cursor="+url.QueryEscape(next), nil, http.StatusOK).JSON(t, &page)
	if len(page.Items) != 1 || page.Items[0]["thread_id"] != thread || page.NextCursor != "" {
		t.Errorf("last page %+v", page)
	}

	// The runner starts a session on the host without asking (an older runner). The switches say
	// cloud, the session stays local.
	e.start(e.runner, run, "0f0e0d0c-local")
	e.wantRun(e.runner, run, "local", "session")
	e.finish(e.runner, run)
	e.must(e.owner, http.MethodPost, "/threads/"+thread+"/messages",
		map[string]any{"client_msg_id": ids.New().String(), "content_md": "And now?"}, http.StatusCreated)
	e.wantRun(e.runner, e.runOf(thread, e.runner, run), "local", "session")

	// A cloud session stays in the cloud after its thread was set to local.
	cloudThread, cloudRun := e.thread(e.owner, key, e.runner)
	e.set("thread", cloudThread, "cloud")
	e.start(e.runner, cloudRun, "session_EXAMPLE0001")
	e.set("thread", cloudThread, "local")
	e.wantRun(e.runner, cloudRun, "cloud", "session")

	// Back to inherit: no row, no reason, the level above.
	if got := e.set("thread", thread, "inherit"); !reflect.DeepEqual(got, inherited) {
		t.Errorf("after inherit %v, want %v", got, inherited)
	}
	if n := e.count(`SELECT count(*) FROM audit_events WHERE action = 'cloud.place.set' AND decision = 'allow'`); n != 5 {
		t.Errorf("%d audit entries for 5 changes", n)
	}
}

// TestPlace_OnlyOwnersRunsGoToTheCloud (CA-T14): a run of somebody else stays local whatever the default
// says (I1), and only the agent of a run reads its place.
func TestPlace_OnlyOwnersRunsGoToTheCloud(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	e.defaultPlace("cloud")
	_, run := e.thread(e.alex, "Support/Allgemein", e.lotse)
	e.wantRun(e.lotse, run, "local", "run")
	for name, c := range map[string]*harness.Client{"another agent": e.other, "the person": e.alex, "the owner": e.owner} {
		if got := e.status(c, http.MethodGet, "/runs/"+run+"/cloud-place", nil); got != http.StatusForbidden && got != http.StatusNotFound {
			t.Errorf("%s reads the run place: %d", name, got)
		}
	}
	if got := e.status(e.lotse, http.MethodGet, "/runs/"+ids.New().String()+"/cloud-place", nil); got != http.StatusNotFound {
		t.Errorf("an unknown run: %d", got)
	}
	if got := e.status(e.owner, http.MethodGet, "/threads/"+ids.New().String()+"/cloud-place", nil); got != http.StatusNotFound {
		t.Errorf("an unknown thread: %d", got)
	}
}

func (e *env) count(query string, args ...any) (n int) {
	e.Helper()
	if err := e.s.AdminDB().QueryRow(context.Background(), query, args...).Scan(&n); err != nil {
		e.Fatal(err)
	}
	return n
}

// route is one owner route with a valid body.
type route struct {
	method, path string
	body         any
}

func (e *env) ownerRoutes(thread, account, session string) []route {
	place := map[string]any{"place": "cloud"}
	from := url.QueryEscape(stamp(time.Now().Add(-time.Hour)))
	to := url.QueryEscape(stamp(time.Now().Add(time.Hour)))
	ch := e.channel("Support/Allgemein")
	return []route{
		{http.MethodGet, "/cloud/places", nil},
		{http.MethodGet, "/channels/" + ch + "/cloud-place", nil},
		{http.MethodPut, "/channels/" + ch + "/cloud-place", place},
		{http.MethodGet, "/threads/" + thread + "/cloud-place", nil},
		{http.MethodPut, "/threads/" + thread + "/cloud-place", place},
		{http.MethodGet, "/cloud/settings", nil},
		{http.MethodPut, "/cloud/settings", map[string]any{"starts_paused": true, "default_place": "cloud"}},
		{http.MethodGet, "/cloud/accounts", nil},
		{http.MethodPut, "/cloud/accounts/" + account + "/pause", map[string]any{"paused": true}},
		{http.MethodGet, "/cloud/accounts/" + account + "/usage?from=" + from + "&to=" + to, nil},
		{http.MethodGet, "/cloud/sessions", nil},
		{http.MethodGet, "/cloud/sessions/" + session, nil},
		{http.MethodGet, "/cloud/log", nil},
	}
}

// TestRoutes_OnlyTheOwner (CA-T16): every route refuses a person, an agent and the reporting app, changes
// nothing then, and answers the owner; the report refuses everybody but an app with its scope.
func TestRoutes_OnlyTheOwner(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	thread, _ := e.thread(e.alex, "Support/Allgemein", e.lotse)
	service := e.installApp("cloud:report")
	account, session := ids.New().String(), ids.New().String()
	if got := e.report(service, map[string]any{
		"accounts": []any{map[string]any{"id": account, "label": "Example account", "use": "cloud", "active_local": false}},
		"sessions": []any{map[string]any{"id": session, "state": "working", "changed_at": stamp(time.Now())}},
	}); got.Status != http.StatusOK {
		t.Fatalf("report: %d %s", got.Status, got.Body)
	}
	routes := e.ownerRoutes(thread, account, session)
	for _, r := range routes {
		for name, c := range map[string]*harness.Client{"a person": e.alex, "an agent": e.lotse} {
			if got := e.status(c, r.method, r.path, r.body); got != http.StatusForbidden {
				t.Errorf("%s: %s %s: %d, want 403", name, r.method, r.path, got)
			}
		}
		if got := e.bearer(service, r.method, r.path, r.body); got.Status != http.StatusForbidden {
			t.Errorf("the service: %s %s: %d, want 403", r.method, r.path, got.Status)
		}
	}
	if n := e.count(`SELECT (SELECT count(*) FROM cloud_places) + (SELECT count(*) FROM cloud_accounts WHERE paused)
		+ (SELECT version FROM cloud_settings) - 1`); n != 0 {
		t.Errorf("%d changes by refused requests", n)
	}
	for _, r := range routes {
		if got := e.status(e.owner, r.method, r.path, r.body); got != http.StatusOK {
			t.Errorf("the owner: %s %s: %d, want 200", r.method, r.path, got)
		}
	}
	for name, c := range map[string]*harness.Client{"the owner": e.owner, "a person": e.alex, "an agent": e.lotse} {
		if got := e.status(c, http.MethodPost, "/cloud/reports", map[string]any{}); got != http.StatusForbidden {
			t.Errorf("%s reports: %d, want 403", name, got)
		}
	}
	if got := e.report(e.installApp("costs:reconcile"), map[string]any{}); got.Status != http.StatusForbidden || !strings.Contains(string(got.Body), "scope_missing") {
		t.Errorf("an app without the scope: %d %s", got.Status, got.Body)
	}
}

// TestReport_StoresAndAnswersWishes (CA-T17) walks through the life of a report: an empty one reads the
// wishes, a full one is what the owner sees, an older or repeated one changes nothing, a wrong one
// is refused as a whole, and the owner's pause survives the next report.
func TestReport_StoresAndAnswersWishes(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	thread, _ := e.thread(e.owner, "Engineering/Werkzeuge", e.runner)

	// An older service that reports nothing of what came later: the empty report is valid.
	empty := e.report(service, map[string]any{})
	if empty.Status != http.StatusOK {
		t.Fatalf("empty report: %d %s", empty.Status, empty.Body)
	}
	if got := e.object(empty); !reflect.DeepEqual(got["paused_account_ids"], []any{}) ||
		got["settings"].(map[string]any)["default_place"] != "local" || got["settings"].(map[string]any)["starts_paused"] != false {
		t.Errorf("wishes %v", got)
	}

	now := time.Now().UTC().Truncate(time.Millisecond)
	account, session, entry := ids.New().String(), ids.New().String(), ids.New().String()
	reset := stamp(now.Add(3 * time.Hour))
	acct := func(percent int, readAt time.Time) map[string]any {
		return map[string]any{"id": account, "label": "Example account", "use": "cloud", "active_local": true,
			"login_expires_at": reset, "usage": map[string]any{"read_at": stamp(readAt),
				"five_hour": map[string]any{"used_percent": percent, "resets_at": reset}, "seven_day": map[string]any{"used_percent": 7}}}
	}
	sess := func(state string, at time.Time) map[string]any {
		return map[string]any{"id": session, "state": state, "changed_at": stamp(at), "thread_id": thread, "account_id": account,
			"branch": "work/example", "session_ref": "session_EXAMPLE0001"}
	}
	logged := map[string]any{"id": entry, "occurred_at": stamp(now), "action": "started", "subject": "session", "subject_id": session, "code": "session_launched"}
	full := map[string]any{"accounts": []any{acct(40, now)}, "sessions": []any{sess("login_expired", now)}, "log": []any{logged}}
	for range 2 { // the second one is a repetition
		if got := e.report(service, full); got.Status != http.StatusOK {
			t.Fatalf("report: %d %s", got.Status, got.Body)
		}
	}
	// Older news of the session and of the usage arrive late.
	late := map[string]any{"accounts": []any{acct(12, now.Add(-time.Minute))}, "sessions": []any{sess("working", now.Add(-time.Minute))}}
	if got := e.report(service, late); got.Status != http.StatusOK {
		t.Fatalf("late report: %d %s", got.Status, got.Body)
	}

	got := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+session, nil, http.StatusOK), "created_at", "reported_at")
	want := map[string]any{"id": session, "state": "login_expired", "run_state": "running", "actor": "owner", "state_since": stamp(now),
		"thread_id": thread, "account_id": account, "branch": "work/example", "session_ref": "session_EXAMPLE0001",
		"url": "https://claude.ai/code/session_EXAMPLE0001"}
	if !reflect.DeepEqual(got, want) {
		t.Errorf("session\n got %v\nwant %v", got, want)
	}
	for query, n := range map[string]int{"?open=true": 1, "?open=false": 0, "?actor=owner": 1, "?actor=nobody": 0, "?thread_id=" + thread: 1} {
		if items := e.items("/cloud/sessions" + query); len(items) != n {
			t.Errorf("sessions%s: %d, want %d", query, len(items), n)
		}
	}
	accounts := e.items("/cloud/accounts")
	if len(accounts) != 1 || accounts[0]["usage"].(map[string]any)["five_hour"].(map[string]any)["used_percent"] != float64(40) {
		t.Errorf("accounts %v", accounts)
	}
	usage := e.items("/cloud/accounts/" + account + "/usage?from=" + url.QueryEscape(stamp(now.Add(-2*time.Hour))) + "&to=" + url.QueryEscape(stamp(now.Add(time.Hour))))
	if len(usage) == 0 || usage[len(usage)-1]["five_hour_percent"] != float64(40) {
		t.Errorf("usage history %v", usage)
	}
	if log := e.items("/cloud/log"); len(log) != 1 || !reflect.DeepEqual(log[0], logged) {
		t.Errorf("log %v, want %v", log, logged)
	}

	e.must(e.owner, http.MethodPut, "/cloud/accounts/"+account+"/pause", map[string]any{"paused": true}, http.StatusOK)
	if r := e.object(e.report(service, full)); !reflect.DeepEqual(r["paused_account_ids"], []any{account}) {
		t.Errorf("wishes after the pause %v", r)
	}

	// Each wrong report is refused as a whole: the account of the same report is not stored.
	other := map[string]any{"id": ids.New().String(), "label": "Second account", "use": "local", "active_local": false}
	with := func(member string, item map[string]any, change map[string]any) map[string]any {
		c := map[string]any{}
		for k, v := range item {
			c[k] = v
		}
		for k, v := range change {
			c[k] = v
		}
		return map[string]any{"accounts": []any{other}, member: []any{c}}
	}
	for name, body := range map[string]map[string]any{
		"an unknown state":             with("sessions", sess("working", now), map[string]any{"state": "dreaming"}),
		"an unknown thread":            with("sessions", sess("working", now), map[string]any{"thread_id": ids.New().String()}),
		"a foreign session reference":  with("sessions", sess("working", now), map[string]any{"session_ref": "https://example.com/x"}),
		"a log entry without subject":  with("log", map[string]any{"id": ids.New().String(), "occurred_at": stamp(now), "action": "changed", "subject": "session", "code": "x"}, nil),
		"an email address as a label":  {"accounts": []any{other, map[string]any{"id": account, "label": "alex@example.com", "use": "cloud", "active_local": false}}},
		"a member of a later contract": {"accounts": []any{other}, "later": true},
	} {
		if got := e.report(service, body); got.Status != http.StatusBadRequest {
			t.Errorf("%s: %d %s, want 400", name, got.Status, got.Body)
		}
	}
	if n := len(e.items("/cloud/accounts")); n != 1 {
		t.Errorf("%d accounts after refused reports, want 1", n)
	}

	if got := e.report(service, map[string]any{"removed_account_ids": []any{account}}); got.Status != http.StatusOK {
		t.Fatalf("removal: %d %s", got.Status, got.Body)
	}
	if n := e.count(`SELECT (SELECT count(*) FROM cloud_accounts) + (SELECT count(*) FROM cloud_account_usage)`); n != 0 {
		t.Errorf("%d rows of a removed account", n)
	}
	if n := len(e.items("/cloud/sessions")); n != 1 {
		t.Errorf("the session went with its account: %d", n)
	}
}

// TestSettings_VersionAndLimits: a wish needs the version it is based on; an absent limit is the
// service's own value again.
func TestSettings_VersionAndLimits(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	put := func(etag string, body map[string]any) harness.Response {
		h := http.Header{}
		if etag != "" {
			h.Set("If-Match", etag)
		}
		return e.owner.Do(t.Context(), harness.Request{Method: http.MethodPut, Path: "/cloud/settings", Body: body, Header: h})
	}
	wish := map[string]any{"starts_paused": true, "default_place": "cloud", "max_sessions": 4}
	first := put(`"1"`, wish)
	if first.Status != http.StatusOK || first.Header.Get("ETag") != `"2"` {
		t.Fatalf("first: %d %s", first.Status, first.Body)
	}
	if got, want := e.object(first, "updated_at"), (map[string]any{"starts_paused": true, "default_place": "cloud", "max_sessions": float64(4), "version": float64(2)}); !reflect.DeepEqual(got, want) {
		t.Errorf("settings %v, want %v", got, want)
	}
	stale := put(`"1"`, wish)
	if cur, _ := e.object(stale)["current"].(map[string]any); stale.Status != http.StatusPreconditionFailed || cur["version"] != float64(2) {
		t.Errorf("stale: %d %s", stale.Status, stale.Body)
	}
	if r := put("", wish); r.Status != http.StatusPreconditionRequired {
		t.Errorf("without If-Match: %d", r.Status)
	}
	if r := put(`"2"`, map[string]any{"starts_paused": false, "default_place": "local", "max_sessions": 0}); r.Status != http.StatusBadRequest {
		t.Errorf("a limit of 0: %d", r.Status)
	}
	if got := e.object(put(`"2"`, map[string]any{"starts_paused": false, "default_place": "local"})); got["max_sessions"] != nil {
		t.Errorf("the limit stayed: %v", got)
	}
}

func (e *env) items(path string) []map[string]any {
	e.Helper()
	var p struct {
		Items []map[string]any `json:"items"`
	}
	e.must(e.owner, http.MethodGet, path, nil, http.StatusOK).JSON(e.T, &p)
	return p.Items
}

// installApp installs an app with one scope as the owner and returns its token.
func (e *env) installApp(scope string) string {
	e.Helper()
	slug := strings.ReplaceAll(scope, ":", "-")
	var app struct {
		App struct {
			ID string `json:"id"`
		} `json:"app"`
		ID string `json:"id"`
	}
	e.must(e.owner, http.MethodPost, "/apps", map[string]any{"granted_scopes": []string{scope}, "reason": "Local service",
		"manifest": map[string]any{"schema_version": 1, "slug": slug, "name": "Example service", "version": "1.0.0",
			"publisher": "Example Org", "description": "Reports.", "min_api_version": "0.1",
			"scopes": map[string]any{"required": []string{scope}, "optional": []string{}}}}, http.StatusCreated).JSON(e.T, &app)
	id := app.App.ID
	if id == "" {
		id = app.ID
	}
	var tok struct {
		Secret string `json:"secret"`
	}
	e.must(e.owner, http.MethodPost, "/principals/"+id+"/tokens", map[string]any{"name": "Service",
		"expires_at": stamp(e.s.Clock().Now().Add(24 * time.Hour))}, http.StatusCreated).JSON(e.T, &tok)
	return tok.Secret
}

func (e *env) report(token string, body any) harness.Response {
	e.Helper()
	return e.bearer(token, http.MethodPost, "/cloud/reports", body)
}

// bearer sends a request with an API token as a local service does.
func (e *env) bearer(token, method, path string, body any) harness.Response {
	e.Helper()
	var r io.Reader
	if body != nil {
		raw, err := json.Marshal(body)
		if err != nil {
			e.Fatal(err)
		}
		r = bytes.NewReader(raw)
	}
	req, err := http.NewRequestWithContext(e.Context(), method, e.s.PublicURL+"/api/v1"+path, r)
	if err != nil {
		e.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer "+token)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Idempotency-Key", ids.New().String())
	req.Header.Set("If-Match", `"1"`)
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		e.Fatal(err)
	}
	defer func() { _ = resp.Body.Close() }()
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		e.Fatal(err)
	}
	return harness.Response{Status: resp.StatusCode, Header: resp.Header, Body: raw}
}

func stamp(t time.Time) string { return t.UTC().Format("2006-01-02T15:04:05.000Z") }
