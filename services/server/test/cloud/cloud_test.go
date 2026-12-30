// SPDX-License-Identifier: Apache-2.0

// Package cloud_test holds the cloud module against a whole server (CA-17, CA-18,
// docs/spec/28-cloud-agents.md sections 16 and 17): the place of a run with its inheritance, who
// may use which route, and the report of a local service.
package cloud_test

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"maps"
	"net/http"
	"net/url"
	"reflect"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/test/harness"
)

const (
	consumer = "cloud"
	zeroID   = "00000000-0000-0000-0000-000000000000"
)

type env struct {
	*testing.T
	s                    *harness.Server
	w                    *harness.World
	owner, alex          *harness.Client
	runner, lotse, other *harness.Client
}

func newEnv(t *testing.T) *env {
	t.Helper()
	return newEnvLog(t, nil)
}

// newEnvLog is newEnv with a reader of the server's log.
func newEnvLog(t *testing.T, log io.Writer) *env {
	t.Helper()
	return newEnvWith(t, harness.Options{LogWriter: log})
}

func newEnvWith(t *testing.T, o harness.Options) *env {
	t.Helper()
	o.Config, o.EgressDenyAll = harness.RaisedRateLimits(), true
	s := harness.Start(t, o)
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

// TestPlace_InheritanceAndRunningSession (CA-T81, CA-T82, CA-T84): default, channel and thread decide in this order; a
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

// TestPlace_OnlyOwnersRunsGoToTheCloud (CA-T83): a run of somebody else stays local whatever the default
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

// TestPlace_NonOwnerNeverContinuesACloudSession (CA-T83): who triggered a run decides before the session of
// its thread does, also when the owner of the run stopped being one. The local session such a run
// starts is then the one of the thread.
func TestPlace_NonOwnerNeverContinuesACloudSession(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	e.events(e.lotse)
	thread, run := e.thread(e.owner, "Support/Allgemein", e.lotse)
	e.set("thread", thread, "cloud")
	e.start(e.lotse, run, "session_EXAMPLE0001")
	e.wantRun(e.lotse, run, "cloud", "session")
	e.finish(e.lotse, run)

	e.say(e.alex, thread, "And from me?")
	second := e.runOf(thread, e.lotse, run)
	e.wantRun(e.lotse, second, "local", "run")

	// While Alex is an owner the cloud session goes on; afterwards the same run is local.
	e.exec(`INSERT INTO owners (id, user_id, granted_by, reason) VALUES ($1, $2, $3, 'Deputy')`, ids.New().String(), e.alex.PrincipalID, e.owner.PrincipalID)
	e.wantRun(e.lotse, second, "cloud", "session")
	e.exec(`UPDATE owners SET revoked_at = now() WHERE user_id = $1`, e.alex.PrincipalID)
	e.wantRun(e.lotse, second, "local", "run")

	// The runner starts a local session and reports it, which replaces the reference of the thread.
	e.start(e.lotse, second, "0f0e0d0c-local")
	etag := fmt.Sprintf(`"%d"`, e.count(`SELECT version FROM agent_sessions WHERE thread_id = $1 AND is_current`, thread))
	if got := e.lotse.Do(t.Context(), harness.Request{Method: http.MethodPost, Path: "/threads/" + thread + "/agent-sessions/report",
		Header: http.Header{"If-Match": {etag}}, Body: map[string]any{"external_session_ref": "0f0e0d0c-local", "started": true}}); got.Status != http.StatusOK {
		t.Fatalf("report of the session: %d %s", got.Status, got.Body)
	}
	e.finish(e.lotse, second)
	e.say(e.owner, thread, "Go on")
	third := ""
	testkit.Until(t, "the third run", func() bool {
		return e.s.AdminDB().QueryRow(t.Context(), `SELECT id::text FROM runs WHERE thread_id = $1 AND triggered_by = $2 AND id::text <> $3`,
			thread, e.owner.PrincipalID, run).Scan(&third) == nil
	})
	e.wantRun(e.lotse, third, "local", "session")
}

// say posts text into thread as c and returns the message.
func (e *env) say(c *harness.Client, thread, text string) string {
	e.Helper()
	var m struct {
		ID string `json:"id"`
	}
	e.must(c, http.MethodPost, "/threads/"+thread+"/messages",
		map[string]any{"client_msg_id": ids.New().String(), "content_md": text}, http.StatusCreated).JSON(e.T, &m)
	return m.ID
}

func (e *env) exec(query string, args ...any) {
	e.Helper()
	if _, err := e.s.AdminDB().Exec(e.Context(), query, args...); err != nil {
		e.Fatal(err)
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
		{http.MethodPost, "/cloud/sessions/" + session + "/answer", map[string]any{"message_id": unclear, "send_again": true}},
		{http.MethodPost, "/cloud/sessions/" + session + "/stop", nil},
		{http.MethodGet, "/cloud/log?subject_id=" + session, nil},
		{http.MethodGet, "/cloud/account-tasks", nil},
		{http.MethodGet, "/cloud/services", nil},
	}
}

// stepUpRoutes are the owner routes that need a step-up.
func stepUpRoutes(account string) []route {
	return []route{
		{http.MethodPost, "/cloud/accounts", map[string]any{"label": "New account"}},
		{http.MethodPost, "/cloud/accounts/" + account + "/sign-in", nil},
		{http.MethodPost, "/cloud/accounts/" + account + "/activate", nil},
		{http.MethodPost, "/cloud/accounts/" + account + "/remove", nil},
		{http.MethodPost, "/cloud/account-tasks/" + ids.New().String() + "/answer", map[string]any{"answer": "EXAMPLE"}},
	}
}

// strangers are principals that are signed in and no owner of the instance: persons without and
// with a right in the channel, one that manages it, and an agent.
func (e *env) strangers() map[string]*harness.Client {
	e.Helper()
	robin := e.w.People["Robin"]
	e.must(e.owner, http.MethodPost, "/grants", map[string]any{"subject_kind": "user", "subject_id": robin.PrincipalID, "target_kind": "space",
		"target_id": e.w.Spaces["Support"], "level": "trigger", "capabilities": []string{"manage"}, "reason": "Runs the space"}, http.StatusCreated)
	return map[string]*harness.Client{"a person": e.alex, "a reader": e.w.People["Sam"], "a manager of the space": robin, "an agent": e.lotse}
}

// TestRoutes_OnlyTheOwner (CA-T85): every route refuses a person, an agent and the reporting app, changes
// nothing then, and answers the owner; the report refuses everybody but an app with its scope.
func TestRoutes_OnlyTheOwner(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	thread, run := e.thread(e.owner, "Support/Allgemein", e.lotse)
	service := e.installApp("cloud:report")
	strangers := e.strangers()
	e.exec(`INSERT INTO feature_flags (key, enabled) VALUES ('tokens.personal_enabled', true) ON CONFLICT (key) DO UPDATE SET enabled = true`)
	personal := e.s.NewTokenClient(t, e.owner)
	account, session, ended, since := ids.New().String(), ids.New().String(), ids.New().String(), stamp(time.Now())
	if got := e.report(service, map[string]any{
		"accounts": []any{map[string]any{"id": account, "label": "Example account", "cloud_enabled": true, "local_login": "available", "local_login_since": stamp(time.Now())}},
		"sessions": []any{map[string]any{"id": session, "state": "message_unclear", "unclear_message_id": unclear, "changed_at": stamp(time.Now())},
			map[string]any{"id": ended, "state": "result_refused", "changed_at": since}},
	}); got.Status != http.StatusOK {
		t.Fatalf("report: %d %s", got.Status, got.Body)
	}
	routes := append(e.ownerRoutes(thread, account, session),
		route{http.MethodPost, "/cloud/sessions/" + ended + "/dismiss", map[string]any{"state_since": since}},
		route{http.MethodPost, "/cloud/sessions/dismiss", map[string]any{"sessions": []any{map[string]any{"id": ended, "state_since": since}}}})
	guarded := stepUpRoutes(account)
	for _, r := range append(slices.Clone(routes), guarded...) {
		// The personal token and the service read no channel: 404 before 403 (R-AZ-01).
		unread := http.StatusForbidden
		if strings.HasSuffix(r.path, "/cloud-place") {
			unread = http.StatusNotFound
		}
		if got := e.status(personal, r.method, r.path, r.body); got != unread {
			t.Errorf("a personal token of the owner: %s %s: %d, want %d", r.method, r.path, got, unread)
		}
		for name, c := range strangers {
			if got := e.status(c, r.method, r.path, r.body); got != http.StatusForbidden {
				t.Errorf("%s: %s %s: %d, want 403", name, r.method, r.path, got)
			}
		}
		if got := e.bearer(service, r.method, r.path, r.body); got.Status != unread {
			t.Errorf("the service: %s %s: %d, want %d", r.method, r.path, got.Status, unread)
		}
	}
	// A channel or thread one cannot read answers like an unknown one, also to a change.
	for _, unread := range []string{"/channels/" + e.channel("Marketing/Kampagnen"), "/channels/" + ids.New().String(),
		"/threads/" + e.w.Threads["Marketing/Kampagnen"], "/threads/" + ids.New().String()} {
		for name, c := range map[string]*harness.Client{"a person": e.alex, "an agent": e.lotse} {
			for method, body := range map[string]any{http.MethodGet: nil, http.MethodPut: map[string]any{"place": "cloud"}} {
				if got := e.status(c, method, unread+"/cloud-place", body); got != http.StatusNotFound {
					t.Errorf("%s: %s %s: %d, want 404", name, method, unread, got)
				}
			}
		}
	}
	if n := e.count(`SELECT (SELECT count(*) FROM cloud_places) + (SELECT count(*) FROM cloud_accounts WHERE paused)
		+ (SELECT count(*) FROM cloud_sessions WHERE stop_requested_at IS NOT NULL OR send_again IS NOT NULL OR dismissed_at IS NOT NULL)
		+ (SELECT count(*) FROM cloud_account_tasks) + (SELECT version FROM cloud_settings) - 1`); n != 0 {
		t.Errorf("%d changes by refused requests", n)
	}
	for _, r := range routes {
		if got := e.status(e.owner, r.method, r.path, r.body); got != http.StatusOK {
			t.Errorf("the owner: %s %s: %d, want 200", r.method, r.path, got)
		}
	}
	e.exec(`UPDATE auth_sessions SET step_up_at = NULL, step_up_method = NULL`)
	for _, r := range guarded { // CA-T122
		if got := e.owner.Do(e.Context(), harness.Request{Method: r.method, Path: r.path, Body: r.body}); got.Status != http.StatusUnauthorized || !strings.Contains(string(got.Body), "step_up_required") {
			t.Errorf("the owner without a step-up: %s %s: %d %s", r.method, r.path, got.Status, got.Body)
		}
	}
	if n := e.count(`SELECT count(*) FROM cloud_account_tasks`); n != 0 {
		t.Errorf("%d tasks without a step-up", n)
	}
	strangers["the owner"], strangers["a personal token"] = e.owner, personal
	foreign := e.installApp("costs:reconcile")
	for _, r := range []route{{http.MethodPost, "/cloud/reports", map[string]any{}}, {http.MethodGet, "/cloud/runs/" + run, nil},
		{http.MethodPost, "/cloud/account-tasks/" + ids.New().String() + "/take-answer", nil}} {
		for name, c := range strangers {
			if got := e.status(c, r.method, r.path, r.body); got != http.StatusForbidden {
				t.Errorf("%s: %s %s: %d, want 403", name, r.method, r.path, got)
			}
		}
		if got := e.bearer(foreign, r.method, r.path, r.body); got.Status != http.StatusForbidden || !strings.Contains(string(got.Body), "scope_missing") {
			t.Errorf("an app without the scope: %s %s: %d %s", r.method, r.path, got.Status, got.Body)
		}
	}

	// A suspended app is out at once.
	var app string
	if err := e.s.AdminDB().QueryRow(t.Context(), `SELECT id::text FROM principals WHERE kind = 'app' AND handle LIKE 'cloud%'`).Scan(&app); err != nil {
		t.Fatal(err)
	}
	e.must(e.owner, http.MethodPost, "/apps/"+app+"/suspend", nil, http.StatusNoContent)
	if got := e.report(service, map[string]any{}); got.Status != http.StatusUnauthorized {
		t.Errorf("a suspended app: %d, want 401", got.Status)
	}
}

// TestCheckRun (CA-T89): the cloud service learns of a run whether it still runs and where, when an
// active owner triggered it, and gets one and the same answer for every other run.
func TestCheckRun(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	e.events(e.lotse)
	service := e.installApp("cloud:report")
	check := func(run string) harness.Response { return e.bearer(service, http.MethodGet, "/cloud/runs/"+run, nil) }
	want := func(name, run, thread, key string, active bool) {
		t.Helper()
		if got, want := e.object(check(run)), (map[string]any{"run_id": run, "active": active, "thread_id": thread, "channel_id": e.channel(key)}); !reflect.DeepEqual(got, want) {
			t.Errorf("%s: %v, want %v", name, got, want)
		}
	}
	unknown := e.object(check(ids.New().String()), "correlation_id", "instance")
	if unknown["code"] != "not_found" {
		t.Fatalf("an unknown run: %v", unknown)
	}
	refused := func(name, run string) {
		t.Helper()
		if got := e.object(check(run), "correlation_id", "instance"); !reflect.DeepEqual(got, unknown) {
			t.Errorf("%s: %v, want %v", name, got, unknown)
		}
	}

	const key = "Support/Allgemein"
	thread, run := e.thread(e.owner, key, e.lotse)
	want("queued", run, thread, key, true)
	e.start(e.lotse, run, "session_EXAMPLE0001")
	want("running", run, thread, key, true)
	e.finish(e.lotse, run)
	want("ended", run, thread, key, false)

	foreignThread, foreign := e.thread(e.alex, key, e.lotse)
	refused("the run of another person", foreign)
	e.exec(`INSERT INTO owners (id, user_id, granted_by, reason) VALUES ($1, $2, $3, 'Deputy')`, ids.New().String(), e.alex.PrincipalID, e.owner.PrincipalID)
	want("a second owner", foreign, foreignThread, key, true)
	e.exec(`UPDATE owners SET revoked_at = now() WHERE user_id = $1`, e.alex.PrincipalID)
	refused("the run of a removed owner", foreign)

	const hidden = "Engineering/Werkzeuge"
	gone, goneRun := e.thread(e.owner, hidden, e.runner)
	want("another channel", goneRun, gone, hidden, true)
	e.must(e.owner, http.MethodPost, "/threads/"+gone+"/delete", nil, http.StatusOK)
	refused("a run in a deleted thread", goneRun)
	_, inChannel := e.thread(e.owner, hidden, e.runner)
	e.must(e.owner, http.MethodPost, "/channels/"+e.channel(hidden)+"/delete", nil, http.StatusOK)
	refused("a run in a deleted channel", inChannel)
}

// TestPlace_InputIntoACloudRun (CA-T90): before the runner passes an input into an active cloud
// session it asks for the author of the input.
func TestPlace_InputIntoACloudRun(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	e.events(e.lotse)
	thread, run := e.thread(e.owner, "Support/Allgemein", e.lotse)
	e.start(e.lotse, run, "session_EXAMPLE0001")
	ask := func(query, place, source string) {
		t.Helper()
		got := e.object(e.must(e.lotse, http.MethodGet, "/runs/"+run+"/cloud-place?"+query, nil, http.StatusOK))
		if want := map[string]any{"place": place, "source": source}; !reflect.DeepEqual(got, want) {
			t.Errorf("%s: %v, want %v", query, got, want)
		}
	}
	theirs, own := e.say(e.alex, thread, "And from me?"), e.say(e.owner, thread, "One more thing")
	ask("message_id="+theirs, "local", "run")
	ask("message_id="+own, "cloud", "session")

	var card struct {
		ID         string `json:"id"`
		Components []struct {
			ID string `json:"id"`
		} `json:"components"`
	}
	e.must(e.lotse, http.MethodPost, "/threads/"+thread+"/messages", map[string]any{"client_msg_id": ids.New().String(), "kind": "card",
		"content_md": "Go on?", "run_id": run, "components": []any{map[string]any{"custom_id": "go", "type": "button", "single_use": false,
			"definition": map[string]any{"label": "Go", "value": "go"}, "restricted_to": "any"}}}, http.StatusCreated).JSON(t, &card)
	click := func(c *harness.Client) string {
		client := ids.New().String()
		e.must(c, http.MethodPost, "/components/"+card.Components[0].ID+"/interactions", map[string]any{"client_interaction_id": client}, http.StatusCreated)
		var id string
		if err := e.s.AdminDB().QueryRow(t.Context(), `SELECT id::text FROM interactions WHERE client_interaction_id = $1`, client).Scan(&id); err != nil {
			t.Fatal(err)
		}
		return id
	}
	byAlex, byOwner := click(e.alex), click(e.owner)
	ask("interaction_id="+byAlex, "local", "run")
	ask("interaction_id="+byOwner, "cloud", "session")

	for query, want := range map[string]int{
		"message_id=" + zeroID:                             http.StatusBadRequest,
		"interaction_id=" + zeroID:                         http.StatusBadRequest,
		"message_id=" + ids.New().String():                 http.StatusNotFound,
		"message_id=" + card.ID:                            http.StatusNotFound,
		"interaction_id=" + ids.New().String():             http.StatusNotFound,
		"message_id=" + own + "&interaction_id=" + byOwner: http.StatusBadRequest,
	} {
		if got := e.status(e.lotse, http.MethodGet, "/runs/"+run+"/cloud-place?"+query, nil); got != want {
			t.Errorf("%s: %d, want %d", query, got, want)
		}
	}

	// Not passed on, the follow-up of the other person becomes its own run after this one: local.
	e.must(e.lotse, http.MethodPatch, "/runs/"+run, map[string]any{"base_version": e.count(`SELECT version FROM runs WHERE id = $1`, run),
		"ops": []any{map[string]any{"op": "replace", "path": "/followups/" + own + "/state", "value": "absorbed"}}}, http.StatusOK)
	e.finish(e.lotse, run)
	e.wantRun(e.lotse, e.runOf(thread, e.lotse, run), "local", "run")
}

// TestPlace_DeletedTargets: a deleted thread or channel has no switch and is in no list.
func TestPlace_DeletedTargets(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	const key = "Engineering/Werkzeuge"
	ch := e.channel(key)
	thread, _ := e.thread(e.owner, key, e.runner)
	e.set("thread", thread, "cloud")
	e.set("channel", ch, "cloud")
	e.set("channel", e.channel("Support/Allgemein"), "local")
	for _, c := range []struct {
		target string
		left   int
	}{{"/threads/" + thread, 2}, {"/channels/" + ch, 1}} {
		e.must(e.owner, http.MethodPost, c.target+"/delete", nil, http.StatusOK)
		if got := e.status(e.owner, http.MethodGet, c.target+"/cloud-place", nil); got != http.StatusNotFound {
			t.Errorf("read %s: %d, want 404", c.target, got)
		}
		if got := e.status(e.owner, http.MethodPut, c.target+"/cloud-place", map[string]any{"place": "local"}); got != http.StatusNotFound {
			t.Errorf("set %s: %d, want 404", c.target, got)
		}
		if got := len(e.items("/cloud/places?limit=2")); got != c.left {
			t.Errorf("%d switches after deleting %s, want %d", got, c.target, c.left)
		}
	}
}

func asList(v any) []any {
	l, _ := v.([]any)
	return l
}

func account2(now time.Time) map[string]any {
	return map[string]any{"id": ids.New().String(), "label": "Second account", "cloud_enabled": false, "local_login": "none", "local_login_since": stamp(now)}
}

// with returns a copy of item with another value of one member.
func with(item map[string]any, key string, v any) map[string]any {
	c := maps.Clone(item)
	c[key] = v
	return c
}

// pointers are the parts an answer to a report names as skipped.
func pointers(answer map[string]any) []string {
	out := []string{}
	skipped, _ := answer["skipped"].([]any)
	for _, k := range skipped {
		out = append(out, k.(map[string]any)["pointer"].(string))
	}
	return out
}

func account(id, label, login string) map[string]any {
	return map[string]any{"id": id, "label": label, "cloud_enabled": true, "local_login": login, "local_login_since": stamp(time.Now())}
}

// TestReport_AccountsAndTheActiveLogin (CA-T86): one account is one entry; the active login moves
// with the report that names it, and the owner's pause outlives the removal of its account.
func TestReport_AccountsAndTheActiveLogin(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	first, second := ids.New().String(), ids.New().String()
	send := func(want int, body map[string]any) {
		t.Helper()
		if got := e.report(service, body); got.Status != want {
			t.Fatalf("report: %d %s, want %d", got.Status, got.Body, want)
		}
	}
	logins := func(want ...string) {
		t.Helper()
		var got []string
		for _, a := range e.items("/cloud/accounts") {
			got = append(got, a["label"].(string)+" "+a["local_login"].(string))
		}
		if !slices.Equal(got, want) {
			t.Errorf("accounts %v, want %v", got, want)
		}
	}
	send(http.StatusOK, map[string]any{"accounts": []any{account(first, "A", "active"), account(second, "B", "available")}})
	logins("A active", "B available")
	send(http.StatusOK, map[string]any{"accounts": []any{account(second, "B", "active")}})
	logins("A available", "B active")
	// Older news change neither the own login nor the one of another account.
	old := stamp(time.Now().Add(-time.Hour))
	send(http.StatusOK, map[string]any{"accounts": []any{with(account(first, "A", "active"), "local_login_since", old),
		with(account(second, "B", "none"), "local_login_since", old)}})
	logins("A available", "B active")
	third := ids.New().String()
	send(http.StatusOK, map[string]any{"accounts": []any{with(account(third, "C", "active"), "local_login_since", old)}})
	logins("A available", "B active", "C available")
	// Of two active ones the first counts, and an account that is present is not removed.
	got := e.object(e.report(service, map[string]any{"accounts": []any{account(second, "B", "active"), account(first, "A", "active")},
		"removed_account_ids": []any{second, third}}))
	if want := []string{"/removed_account_ids/0", "/accounts/1/local_login"}; !slices.Equal(pointers(got), want) {
		t.Errorf("skipped %v, want %v", pointers(got), want)
	}
	logins("A available", "B active")

	// The pause concerns new cloud sessions and leaves the login of the host alone.
	paused := e.object(e.must(e.owner, http.MethodPut, "/cloud/accounts/"+second+"/pause", map[string]any{"paused": true}, http.StatusOK))
	if paused["local_login"] != "active" || paused["paused"] != true {
		t.Errorf("paused account %v", paused)
	}
	send(http.StatusOK, map[string]any{"removed_account_ids": []any{first, second}})
	logins()
	// It comes back with a bad label: the account is refused, its pause is not forgotten.
	got = e.object(e.report(service, map[string]any{"accounts": []any{account(second, "alex@example.com", "available")}}))
	if !slices.Equal(pointers(got), []string{"/accounts/0/label"}) || !reflect.DeepEqual(got["paused_account_ids"], []any{second}) {
		t.Errorf("the return with a bad label: %v", got)
	}
	if got := e.status(e.owner, http.MethodPut, "/cloud/accounts/"+second+"/pause", map[string]any{"paused": false}); got != http.StatusNotFound {
		t.Errorf("the pause of a removed account: %d, want 404", got)
	}
	send(http.StatusOK, map[string]any{"accounts": []any{account(first, "A", "active"), account(second, "B", "available")}})
	logins("A active", "B available")
	if got := e.object(e.report(service, map[string]any{})); !reflect.DeepEqual(got["paused_account_ids"], []any{second}) {
		t.Errorf("paused after the return %v, want the second", got["paused_account_ids"])
	}
}

// TestReport_RefusesWhatNobodyMayStore (CA-T86): control characters, forms of a token and absurd
// times are named as skipped and never stored.
func TestReport_RefusesWhatNobodyMayStore(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	now := time.Now()
	session := func(key string, v any) map[string]any {
		m := map[string]any{"id": ids.New().String(), "state": "working", "changed_at": stamp(now)}
		m[key] = v
		return map[string]any{"sessions": []any{m}}
	}
	acct := func(key string, v any) map[string]any {
		m := account(ids.New().String(), "Example account", "none")
		m[key] = v
		return map[string]any{"accounts": []any{m}}
	}
	entry := func(at string) map[string]any {
		return map[string]any{"log": []any{map[string]any{"id": ids.New().String(), "occurred_at": at, "action": "changed", "subject": "service", "code": "x"}}}
	}
	logged := func(key string, v any) map[string]any {
		b := entry(stamp(now))
		b["log"].([]any)[0].(map[string]any)[key] = v
		return b
	}
	reading := func(window map[string]any) map[string]any {
		return acct("usage", map[string]any{"read_at": stamp(now), "five_hour": window, "seven_day": map[string]any{"used_percent": 7}})
	}
	const year1, year9999 = "0001-01-01T00:00:00.000Z", "9999-12-31T23:59:59.000Z"
	type rows struct{ sessions, accounts, log int }
	stored := func() rows {
		return rows{e.count(`SELECT count(*) FROM cloud_sessions`), e.count(`SELECT count(*) FROM cloud_accounts`), e.count(`SELECT count(*) FROM cloud_log_entries`)}
	}
	// Only the bad value goes, unless there is nothing to store without it.
	whole := []string{"a change in year 1", "NUL in a label", "a token as a label", "a long label", "a new account without an ID", "a session without an ID"}
	for name, body := range map[string]map[string]any{
		"a long branch":               session("branch", strings.Repeat("b", 256)),
		"a wrong session ID":          session("session_ref", "https://example.com/x"),
		"a wrong message":             session("unclear_message_id", "x"),
		"an unknown thread":           session("thread_id", ids.New().String()),
		"no thread":                   session("thread_id", zeroID),
		"no account":                  session("account_id", zeroID),
		"a state of a newer service":  session("state", "dreaming"),
		"a session without an ID":     session("id", zeroID),
		"a new account without an ID": acct("id", zeroID),
		"a long label":                acct("label", strings.Repeat("ä", 65)),
		"an unknown login":            acct("local_login", "both"),
		"a login of year 1":           acct("local_login_since", year1),
		"101 percent":                 reading(map[string]any{"used_percent": 101}),
		"a reset in year 9999":        reading(map[string]any{"used_percent": 1, "resets_at": year9999}),
		"a code in capitals":          logged("code", "SESSION_LAUNCHED"),
		"an unknown action":           logged("action", "read"),
		"an unknown subject":          logged("subject", "host"),
		"NUL in a branch":             session("branch", "a\x00b"),
		"newline in a branch":         session("branch", "work/a\nb"),
		"bidi in a branch":            session("branch", "work/a\u202eb"),
		"an address as a branch":      session("branch", "alex@example.com"),
		"a token as a branch":         session("branch", "work/sk-ant-oat01-EXAMPLE"),
		"a change in year 1":          session("changed_at", year1),
		"NUL in a label":              acct("label", "a\x00b"),
		"a token as a label":          acct("label", "sk-ant-oat01-EXAMPLE"),
		"a reading in year 1":         acct("usage", map[string]any{"read_at": year1}),
		"an expiry in year 1":         acct("login_expires_at", year1),
		"an expiry in year 9999":      acct("login_expires_at", year9999),
		"a log entry of year 1":       entry(year1),
		"a log entry of 1970":         entry("1970-01-01T00:00:00.000Z"),
	} {
		want := stored()
		if !slices.Contains(whole, name) {
			want.sessions += len(asList(body["sessions"]))
			want.accounts += len(asList(body["accounts"]))
		}
		got := e.report(service, body)
		if have := stored(); have != want {
			t.Errorf("%s: rows %v, want %v", name, have, want)
		}
		if got.Status != http.StatusOK || len(pointers(e.object(got))) != 1 {
			t.Errorf("%s: %d %s, want one skipped part", name, got.Status, got.Body)
		} else if strings.Contains(string(got.Body), "EXAMPLE") {
			t.Errorf("%s: the answer repeats the text: %s", name, got.Body)
		}
	}
	path := "/channels/" + e.channel("Support/Allgemein") + "/cloud-place"
	for _, reason := range []string{"a\x00b", "bothy_pat_EXAMPLE0123456789"} {
		if got := e.status(e.owner, http.MethodPut, path, map[string]any{"place": "cloud", "reason": reason}); got != http.StatusBadRequest {
			t.Errorf("reason %q: %d, want 400", reason, got)
		}
	}
	if n := e.count(`SELECT (SELECT count(*) FROM cloud_sessions WHERE num_nonnulls(branch, session_ref, unclear_message_id, thread_id, account_id) > 0)
		+ (SELECT count(*) FROM cloud_accounts WHERE login_expires_at IS NOT NULL OR five_hour_resets_at IS NOT NULL OR five_hour_percent > 1)
		+ (SELECT count(*) FROM cloud_places)`); n != 0 {
		t.Errorf("%d rows with a refused value", n)
	}
	// A known account keeps what a report cannot replace.
	known := account(ids.New().String(), "Known account", "active")
	e.report(service, map[string]any{"accounts": []any{known}})
	got := e.object(e.report(service, map[string]any{"accounts": []any{with(with(with(known, "label", "alex@example.com"), "local_login", "both"), "cloud_enabled", false)}}))
	if want := []string{"/accounts/0/local_login", "/accounts/0/label"}; !slices.Equal(pointers(got), want) {
		t.Errorf("skipped %v, want %v", pointers(got), want)
	}
	for _, a := range e.items("/cloud/accounts") {
		if a["id"] == known["id"] && (a["label"] != "Known account" || a["local_login"] != "active" || a["cloud_enabled"] != false) {
			t.Errorf("the known account %v", a)
		}
	}
	// Ordinary names pass, and an entry from the future counts as now.
	for _, branch := range []string{"work/task-cleanup-of-risk-assessment", "work/bothy_cloud_service", "fix/#12+café",
		"work/a\u1680\u2000\u2003\u2028\u2029\u205f\u3000b", strings.Repeat("ä", 255)} {
		if got := e.report(service, session("branch", branch)); got.Status != http.StatusOK || len(pointers(e.object(got))) != 0 {
			t.Errorf("the branch %s: %d %s", branch, got.Status, got.Body)
		}
	}
	if got := e.status(e.owner, http.MethodPut, path, map[string]any{"place": "cloud", "reason": "needs bothy_terminal_session here"}); got != http.StatusOK {
		t.Errorf("an ordinary reason: %d", got)
	}
	if got := e.report(service, entry(year9999)); got.Status != http.StatusOK || e.count(`SELECT count(*) FROM cloud_log_entries WHERE occurred_at <= now() + interval '1 minute'`) != 1 {
		t.Errorf("an entry from the future: %d %s", got.Status, got.Body)
	}
}

// TestReport_AtTheSameTime (CA-T86): reports that name the same rows in the opposite order, and
// each another active login, all succeed.
func TestReport_AtTheSameTime(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	list := make([]string, 20)
	for i := range list {
		list[i] = ids.New().String()
	}
	// The login of the second report is the newer one: one time for two answers would leave it open.
	body := func(order []string, since time.Time) map[string]any {
		var accounts, sessions []any
		for i, id := range order {
			login := "available"
			if i == 0 {
				login = "active"
			}
			accounts = append(accounts, with(account(id, "Example", login), "local_login_since", stamp(since)))
			sessions = append(sessions, map[string]any{"id": id, "state": "working", "changed_at": stamp(time.Now())})
		}
		return map[string]any{"accounts": accounts, "sessions": sessions}
	}
	backward := slices.Clone(list)
	slices.Reverse(backward)
	bodies := []map[string]any{body(list, time.Now().Add(-time.Second)), body(backward, time.Now())}
	var wg sync.WaitGroup
	for i := range 24 {
		wg.Go(func() {
			if got := e.report(service, bodies[i%2]); got.Status != http.StatusOK {
				t.Errorf("report %d: %d %s", i, got.Status, got.Body)
			}
		})
	}
	wg.Wait()
	if n := e.count(`SELECT count(*) FROM cloud_accounts WHERE local_login = 'active' AND id = $1`, backward[0]); n != 1 {
		t.Errorf("%d active logins, want the newer one", n)
	}
}

// unclear is the ID of a message as the cloud service makes it.
const unclear = "0123456789abcdef0123456789abcdef"

// TestSession_StopAndAnswer (CA-T96): the wishes of the owner about a session reach the service with
// every report until it reports what became of them, and never a later message or later work.
func TestSession_StopAndAnswer(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	session, clock := ids.New().String(), time.Now().Add(-time.Minute)
	// later moves the service past every wish so far.
	later := func() { clock = time.Now().Add(time.Millisecond) }
	send := func(state, message string) map[string]any {
		t.Helper()
		clock = clock.Add(time.Second)
		m := map[string]any{"id": session, "state": state, "changed_at": stamp(clock)}
		if message != "" {
			m["unclear_message_id"] = message
		}
		got := e.object(e.report(service, map[string]any{"sessions": []any{m}}))
		if skipped := pointers(got); len(skipped) != 0 {
			t.Fatalf("skipped %v", skipped)
		}
		return got
	}
	wishes := func(name string, got map[string]any, stops, answers []any) {
		t.Helper()
		if !reflect.DeepEqual(got["stop_session_ids"], stops) || !reflect.DeepEqual(got["message_answers"], answers) || len(got["stop_requests"].([]any)) != len(stops) {
			t.Errorf("%s: stops %v, answers %v, want %v, %v", name, got["stop_session_ids"], got["message_answers"], stops, answers)
		}
	}
	answer := func(message string, again bool) harness.Response {
		return e.owner.Do(t.Context(), harness.Request{Method: http.MethodPost, Path: "/cloud/sessions/" + session + "/answer",
			Body: map[string]any{"message_id": message, "send_again": again}})
	}
	stop := func() map[string]any {
		t.Helper()
		return e.object(e.must(e.owner, http.MethodPost, "/cloud/sessions/"+session+"/stop", nil, http.StatusOK))
	}
	none := []any{}
	conflict := func(name string, r harness.Response) {
		t.Helper()
		if r.Status != http.StatusConflict || e.object(r)["reason"] != "message_not_unclear" {
			t.Errorf("%s: %d %s, want 409", name, r.Status, r.Body)
		}
	}

	wishes("no wish", send("working", ""), none, none)
	conflict("no question", answer(unclear, true))
	send("message_unclear", unclear)
	other := strings.Repeat("f", 32)
	conflict("another message", answer(other, true))
	for _, again := range []bool{true, true, false} { // a repetition, then another word
		if got := e.object(answer(unclear, again)); got["send_again"] != again || got["unclear_message_id"] != unclear {
			t.Errorf("after the answer %v: %v", again, got)
		}
	}
	wishes("an answer", send("message_unclear", unclear), none, []any{map[string]any{"session_id": session, "message_id": unclear, "send_again": false}})
	wishes("the next message", send("message_unclear", other), none, none)
	conflict("the message before", answer(unclear, true))
	if got := answer(other, true); got.Status != http.StatusOK {
		t.Errorf("the next answer: %d %s", got.Status, got.Body)
	}
	wishes("the service went on", send("sending", ""), none, none)

	first := stop()
	if first["stop_requested_at"] == nil || first["state"] != "sending" {
		t.Errorf("after the stop %v", first)
	}
	// The service never reported the end; the wish keeps its time until the owner asks again.
	e.exec(`UPDATE cloud_sessions SET stop_requested_at = '2026-12-29T09:00:00Z' WHERE id = $1`, session)
	got := send("working", "")
	wishes("a stop", got, []any{session}, none)
	if r := got["stop_requests"].([]any)[0].(map[string]any); r["session_id"] != session || r["requested_at"] != "2026-12-29T09:00:00Z" {
		t.Errorf("the time of an old stop: %v", r)
	}
	if again := stop(); again["stop_requested_at"] == nil || again["stop_requested_at"] == "2026-12-29T09:00:00Z" {
		t.Errorf("a second stop kept the old time: %v", again)
	}
	// The service reports the end of the former work first, and then the work the owner means.
	wishes("an end before the stop", send("finished", ""), []any{session}, none)
	wishes("the work the stop means", send("working", ""), []any{session}, none)
	// An end counts although the branch beside it cannot be stored (renovate names branches so).
	later()
	got = e.object(e.report(service, map[string]any{"sessions": []any{map[string]any{"id": session, "state": "stopped", "changed_at": stamp(clock),
		"branch": "renovate/@types-node"}}}))
	if !slices.Equal(pointers(got), []string{"/sessions/0/branch"}) {
		t.Errorf("skipped %v", pointers(got))
	}
	wishes("the end", got, none, none)
	if ended := stop(); ended["stop_requested_at"] != nil || ended["run_state"] != "cancelled" {
		t.Errorf("the stop of an ended session: %v", ended)
	}
	wishes("work after the end", send("working", ""), none, none)
	if got := e.status(e.owner, http.MethodPost, "/cloud/sessions/"+ids.New().String()+"/stop", nil); got != http.StatusNotFound {
		t.Errorf("an unknown session: %d, want 404", got)
	}
	for action, want := range map[string]int{"cloud.session.stop": 3, "cloud.session.answer": 4} {
		if n := e.count(`SELECT count(*) FROM audit_events WHERE action = $1 AND decision = 'allow'`, action); n != want {
			t.Errorf("%s: %d audit entries, want %d", action, n, want)
		}
	}
}

// TestSession_Dismiss (CA-T124): the owner marks ends as settled, one or several at once; only the end
// that the owner saw, and only until the service reports another state.
func TestSession_Dismiss(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	clock := time.Now().Add(-time.Hour)
	send := func(state string, sessions ...string) (since string) {
		t.Helper()
		clock = clock.Add(time.Second)
		var in []any
		for _, id := range sessions {
			in = append(in, map[string]any{"id": id, "state": state, "changed_at": stamp(clock)})
		}
		if got := e.report(service, map[string]any{"sessions": in}); got.Status != http.StatusOK || len(pointers(e.object(got))) != 0 {
			t.Fatalf("report: %d %s", got.Status, got.Body)
		}
		return stamp(clock)
	}
	found := func(filter string) []string {
		t.Helper()
		out := []string{}
		for _, s := range e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions?"+filter, nil, http.StatusOK))["items"].([]any) {
			out = append(out, s.(map[string]any)["id"].(string))
		}
		slices.Sort(out)
		return out
	}
	wantFound := func(when, filter string, want ...string) {
		t.Helper()
		slices.Sort(want)
		if got := found(filter); !slices.Equal(got, want) {
			t.Errorf("%s: %s lists %v, want %v", when, filter, got, want)
		}
	}
	dismiss := func(id, since string) harness.Response {
		return e.owner.Do(t.Context(), harness.Request{Method: http.MethodPost, Path: "/cloud/sessions/" + id + "/dismiss", Body: map[string]any{"state_since": since}})
	}

	one, two, open, changed := ids.New().String(), ids.New().String(), ids.New().String(), ids.New().String()
	since := send("result_refused", one, two, changed)
	working := send("message_unclear", open)
	later := send("import_failed", changed)

	e.wantConflict(dismiss(open, working), "session_open")
	e.wantConflict(dismiss(changed, since), "state_changed")
	if got := dismiss(ids.New().String(), since); got.Status != http.StatusNotFound {
		t.Errorf("an unknown session: %d, want 404", got.Status)
	}
	wantFound("nothing dismissed", "actor=owner", one, two, open, changed)

	first, second := e.object(dismiss(one, since)), e.object(dismiss(one, since))
	if first["actor"] != "nobody" || first["state"] != "result_refused" || first["dismissed_at"] == nil || first["dismissed_at"] != second["dismissed_at"] {
		t.Errorf("dismissed %v, again %v", first, second)
	}
	wantFound("one dismissed", "actor=owner", two, open, changed)
	wantFound("one dismissed", "actor=nobody", one)
	wantFound("one dismissed", "open=false", one, two, changed)
	wantFound("one dismissed", "open=true&actor=nobody")

	seen := func(id, since string) map[string]any { return map[string]any{"id": id, "state_since": since} }
	got := e.object(e.must(e.owner, http.MethodPost, "/cloud/sessions/dismiss", map[string]any{"sessions": []any{
		seen(two, since), seen(two, since), seen(open, working), seen(changed, since), seen(ids.New().String(), since)}}, http.StatusOK))
	if items := got["items"].([]any); len(items) != 1 || items[0].(map[string]any)["id"] != two || items[0].(map[string]any)["actor"] != "nobody" {
		t.Errorf("several at once: %v", got)
	}
	wantFound("several dismissed", "actor=owner", open, changed)

	// The same report again changes nothing. A newer change is a new end, also when nothing was
	// heard of the work between (A), and an old view does not dismiss it (B).
	repeat := func(state, since string, id string) {
		t.Helper()
		e.report(service, map[string]any{"sessions": []any{map[string]any{"id": id, "state": state, "changed_at": since}}})
	}
	repeat("result_refused", since, one)
	wantFound("the same report again", "actor=owner", open, changed)
	fresh := send("result_refused", one)
	wantFound("refused again", "actor=owner", one, open, changed)
	e.wantConflict(dismiss(one, since), "state_changed")
	if got := e.object(dismiss(one, fresh)); got["actor"] != "nobody" || got["state_since"] != fresh {
		t.Errorf("the new end dismissed: %v", got)
	}
	again := send("import_failed", changed)
	e.wantConflict(dismiss(changed, later), "state_changed")
	later = again
	send("working", one)
	if s := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+one, nil, http.StatusOK)); s["dismissed_at"] != nil {
		t.Errorf("the mark outlived its state: %v", s)
	}
	send("result_refused", one)
	wantFound("a new end", "actor=owner", one, open, changed)
	e.wantConflict(dismiss(one, since), "state_changed")
	if got := dismiss(changed, later); got.Status != http.StatusOK {
		t.Errorf("the end the owner saw: %d %s", got.Status, got.Body)
	}
	if n := e.count(`SELECT count(*) FROM audit_events WHERE action = 'cloud.session.dismiss' AND decision = 'allow'`); n != 5 {
		t.Errorf("%d audit entries, want 5", n)
	}
}

// TestSession_NewNeed (CA-T125): a state that waits for the owner is a new need when the service
// reports a later change under the same name, so a stop of before does not cover it; a state that
// needs nobody keeps the time it began.
func TestSession_NewNeed(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	id, start := ids.New().String(), time.Now().Add(-time.Hour)
	since := func(state string, at time.Duration) string {
		t.Helper()
		e.report(service, map[string]any{"sessions": []any{map[string]any{"id": id, "state": state, "changed_at": stamp(start.Add(at))}}})
		s := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+id, nil, http.StatusOK))["state_since"].(string)
		got, err := time.Parse(time.RFC3339, s)
		if err != nil {
			t.Fatal(err)
		}
		return stamp(got)
	}
	for _, step := range []struct {
		state    string
		at, want time.Duration
	}{
		{"working", 0, 0}, {"working", time.Second, 0}, // the branch or the account changed
		{"client_missing", 2 * time.Second, 2 * time.Second}, {"client_missing", 2 * time.Second, 2 * time.Second},
		{"client_missing", 3 * time.Second, 3 * time.Second}, {"client_missing", 2 * time.Second, 3 * time.Second}, // the last one is late
		{"finished", 4 * time.Second, 4 * time.Second}, {"finished", 5 * time.Second, 5 * time.Second},
	} {
		if got, want := since(step.state, step.at), stamp(start.Add(step.want)); got != want {
			t.Errorf("%s reported with %v: since %s, want %s", step.state, step.at, got, want)
		}
	}
}

// TestSession_WishesDuringReports (CA-T124): wishes about many sessions and reports that name them in
// another order do not lock each other out.
func TestSession_WishesDuringReports(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	since := stamp(time.Now().Add(-time.Hour))
	var reported, seen []any
	for range 100 {
		id := ids.New().String()
		reported = append(reported, map[string]any{"id": id, "state": "result_refused", "changed_at": since})
		seen = append(seen, map[string]any{"id": id, "state_since": since})
	}
	slices.Reverse(reported) // the IDs ascend, and the bulk goes through them in that order
	e.report(service, map[string]any{"sessions": reported})
	one := seen[50].(map[string]any)["id"].(string)
	var wg sync.WaitGroup
	for range 16 {
		wg.Go(func() {
			if got := e.report(service, map[string]any{"sessions": reported}); got.Status != http.StatusOK {
				t.Errorf("report: %d %s", got.Status, got.Body)
			}
		})
		wg.Go(func() {
			if got := e.owner.Do(t.Context(), harness.Request{Method: http.MethodPost, Path: "/cloud/sessions/dismiss", Body: map[string]any{"sessions": seen}}); got.Status != http.StatusOK {
				t.Errorf("several: %d %s", got.Status, got.Body)
			}
		})
		wg.Go(func() {
			if got := e.owner.Do(t.Context(), harness.Request{Method: http.MethodPost, Path: "/cloud/sessions/" + one + "/dismiss", Body: map[string]any{"state_since": since}}); got.Status != http.StatusOK {
				t.Errorf("one: %d %s", got.Status, got.Body)
			}
		})
	}
	wg.Wait()
}

// TestReport_IdempotencyReplay (CA-T86): the same key answers with the first answer, and another
// body under it is refused.
func TestReport_IdempotencyReplay(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	id, key := ids.New().String(), ids.New().String()
	body := map[string]any{"accounts": []any{account(id, "Example account", "none")}}
	first := e.keyed(service, key, http.MethodPost, "/cloud/reports", body)
	e.must(e.owner, http.MethodPut, "/cloud/accounts/"+id+"/pause", map[string]any{"paused": true}, http.StatusOK)
	second := e.keyed(service, key, http.MethodPost, "/cloud/reports", body)
	if first.Status != http.StatusOK || second.Status != http.StatusOK || second.Header.Get("Idempotent-Replay") != "true" ||
		!reflect.DeepEqual(e.object(first), e.object(second)) {
		t.Errorf("first %d %s, second %d %s", first.Status, first.Body, second.Status, second.Body)
	}
	if got := e.keyed(service, key, http.MethodPost, "/cloud/reports", map[string]any{}); got.Status != http.StatusUnprocessableEntity {
		t.Errorf("another body: %d %s, want 422", got.Status, got.Body)
	}
}

// TestReport_ForeignIDs (CA-T97): the IDs of the services are UUIDs of any version, on every route and
// in the cursors, and one that equals an ID of the server's own names nothing but its own entry.
func TestReport_ForeignIDs(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	thread, _ := e.thread(e.owner, "Engineering/Werkzeuge", e.runner)
	before := e.object(e.must(e.owner, http.MethodGet, "/threads/"+thread, nil, http.StatusOK))
	foreign := []string{"c232ab00-9414-11ec-b3c8-9f6bdeced846", "9f1c2d3e-4b5a-4c6d-8e7f-0a1b2c3d4e5f", "2ed6657d-e927-568b-95e1-2665a8aea6a2", thread}
	now := time.Now()
	var accounts, sessions, log []any
	for i, id := range foreign {
		accounts = append(accounts, with(account(id, fmt.Sprintf("Example %d", i), "none"), "usage",
			map[string]any{"read_at": stamp(now), "five_hour": map[string]any{"used_percent": 7}}))
		sessions = append(sessions, map[string]any{"id": id, "state": "working", "changed_at": stamp(now), "account_id": id})
		log = append(log, map[string]any{"id": id, "occurred_at": stamp(now), "action": "started", "subject": "session", "subject_id": id, "code": "x"})
	}
	nobody := ids.ID{}.String()
	got := e.object(e.report(service, map[string]any{"accounts": append(accounts, account(nobody, "Nobody", "none")),
		"sessions": append(sessions, map[string]any{"id": nobody, "state": "working", "changed_at": stamp(now)}),
		"log":      append(log, map[string]any{"id": nobody, "occurred_at": stamp(now), "action": "started", "subject": "service", "code": "x"})}))
	if want := []string{"/accounts/4/id", "/sessions/4/id", "/log/4/id"}; !slices.Equal(pointers(got), want) {
		t.Errorf("skipped %v, want %v", pointers(got), want)
	}

	want := slices.Sorted(slices.Values(foreign))
	for _, list := range []string{"/cloud/sessions", "/cloud/log"} {
		var seen []string
		for cursor, more := "", true; more; {
			page := e.object(e.must(e.owner, http.MethodGet, list+"?limit=1"+cursor, nil, http.StatusOK))
			for _, item := range page["items"].([]any) {
				seen = append(seen, item.(map[string]any)["id"].(string))
			}
			next, _ := page["next_cursor"].(string)
			cursor, more = "&cursor="+url.QueryEscape(next), next != ""
		}
		if slices.Sort(seen); !slices.Equal(seen, want) {
			t.Errorf("%s in pages: %v, want %v", list, seen, want)
		}
	}
	for _, id := range foreign {
		e.must(e.owner, http.MethodPut, "/cloud/accounts/"+id+"/pause", map[string]any{"paused": true}, http.StatusOK)
		e.must(e.owner, http.MethodPost, "/cloud/sessions/"+id+"/stop", nil, http.StatusOK)
		if usage := e.items("/cloud/accounts/" + id + "/usage?from=" + url.QueryEscape(stamp(now.Add(-2*time.Hour))) + "&to=" + url.QueryEscape(stamp(now.Add(time.Hour)))); len(usage) != 1 {
			t.Errorf("usage of %s: %v", id, usage)
		}
		if id != thread {
			if got := e.status(e.owner, http.MethodGet, "/threads/"+id, nil); got != http.StatusNotFound {
				t.Errorf("a thread with the ID of a cloud session: %d, want 404", got)
			}
		}
	}
	got = e.object(e.report(service, map[string]any{}))
	for _, key := range []string{"paused_account_ids", "stop_session_ids"} {
		var named []string
		for _, id := range got[key].([]any) {
			named = append(named, id.(string))
		}
		if slices.Sort(named); !slices.Equal(named, want) {
			t.Errorf("%s %v, want %v", key, named, want)
		}
	}
	if got := e.report(service, map[string]any{"removed_account_ids": foreign}); got.Status != http.StatusOK {
		t.Fatalf("removal: %d %s", got.Status, got.Body)
	}
	if n := len(e.items("/cloud/accounts")); n != 0 {
		t.Errorf("%d accounts after the removal", n)
	}
	// The thread whose ID the service used for its own things is untouched by all of this.
	if after := e.object(e.must(e.owner, http.MethodGet, "/threads/"+thread, nil, http.StatusOK)); !reflect.DeepEqual(after, before) {
		t.Errorf("the thread\n was %v\n now %v", before, after)
	}
}

// TestReport_ManySessions (CA-T98): one report holds 200 sessions; a longer one stores nothing, the
// rest goes into a second one, and its answer still names the wishes about the sessions of the first.
func TestReport_ManySessions(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	service := e.installApp("cloud:report")
	var all []any
	for range 201 {
		all = append(all, map[string]any{"id": ids.New().String(), "state": "working", "changed_at": stamp(time.Now()),
			"branch": "work/example", "session_ref": "session_EXAMPLE0001"})
	}
	stored := func(want int) {
		t.Helper()
		if n := e.count("SELECT count(*) FROM cloud_sessions"); n != want {
			t.Fatalf("%d sessions stored, want %d", n, want)
		}
	}
	if got := e.report(service, map[string]any{"sessions": all}); got.Status != http.StatusBadRequest {
		t.Errorf("201 sessions: %d, want 400", got.Status)
	}
	stored(0)
	if got := e.object(e.report(service, map[string]any{"sessions": all[:200]})); len(pointers(got)) != 0 {
		t.Errorf("200 sessions: skipped %v", pointers(got))
	}
	stored(200)
	first := all[0].(map[string]any)["id"].(string)
	e.must(e.owner, http.MethodPost, "/cloud/sessions/"+first+"/stop", nil, http.StatusOK)
	if got := e.object(e.report(service, map[string]any{"sessions": all[200:]})); !reflect.DeepEqual(got["stop_session_ids"], []any{first}) {
		t.Errorf("the answer to the rest %v, want the wish about the first", got["stop_session_ids"])
	}
	stored(201)
}

// TestReport_StoresAndAnswersWishes (CA-T86) walks through the life of a report: an empty one reads the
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
		got["settings"].(map[string]any)["default_place"] != "local" || got["settings"].(map[string]any)["starts_paused"] != false ||
		got["settings"].(map[string]any)["max_sessions_per_account"] != float64(15) || got["settings"].(map[string]any)["max_sessions"] != nil {
		t.Errorf("wishes %v", got)
	}

	now := time.Now().UTC().Truncate(time.Millisecond)
	account, session, entry := ids.New().String(), ids.New().String(), ids.New().String()
	reset := stamp(now.Add(3 * time.Hour))
	acct := func(percent int, readAt time.Time) map[string]any {
		return map[string]any{"id": account, "label": "Example account", "cloud_enabled": true, "local_login": "active", "local_login_since": stamp(now),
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
	if !reflect.DeepEqual(moments(got), moments(want)) {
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
	if log := e.items("/cloud/log"); len(log) != 1 || !reflect.DeepEqual(moments(log[0]), moments(logged)) {
		t.Errorf("log %v, want %v", log, logged)
	}

	e.must(e.owner, http.MethodPut, "/cloud/accounts/"+account+"/pause", map[string]any{"paused": true}, http.StatusOK)
	if r := e.object(e.report(service, full)); !reflect.DeepEqual(r["paused_account_ids"], []any{account}) {
		t.Errorf("wishes after the pause %v", r)
	}

	// A bad part is named and left out; the wishes and the rest of the report arrive.
	second := account2(now)
	// A state of a newer service is stored as unknown, and the ID may be derived (version 5).
	derived := "2ed6657d-e927-568b-95e1-2665a8aea6a2"
	bad := with(with(sess("dreaming", now), "id", derived), "unclear_message_id", strings.Repeat("0a", 16))
	got = e.object(e.report(service, map[string]any{"accounts": []any{second, with(account2(now), "label", "alex@example.com")},
		"sessions": []any{bad, with(sess("login_expired", now), "changed_at", "2019-12-31T00:00:00.000Z")},
		"log":      []any{map[string]any{"id": ids.New().String(), "occurred_at": stamp(now), "action": "changed", "subject": "session", "code": "x"}}}))
	if want := []string{"/accounts/1/label", "/sessions/0/state", "/sessions/1/changed_at", "/log/0/subject_id"}; !slices.Equal(pointers(got), want) {
		t.Errorf("skipped %v, want %v", pointers(got), want)
	}
	if !reflect.DeepEqual(got["paused_account_ids"], []any{account}) {
		t.Errorf("wishes of a report with bad parts %v", got)
	}
	if n := len(e.items("/cloud/accounts")); n != 2 {
		t.Errorf("%d accounts, want 2", n)
	}
	if state := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+session, nil, http.StatusOK))["state"]; state != "login_expired" {
		t.Errorf("a skipped entry changed the session to %v", state)
	}
	newer := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+derived, nil, http.StatusOK))
	if newer["state"] != "unknown" || newer["run_state"] != "running" || newer["actor"] != "nobody" || newer["branch"] != "work/example" || newer["unclear_message_id"] != nil {
		t.Errorf("a session in a state of a newer service: %v", newer)
	}
	e.must(e.owner, http.MethodPost, "/cloud/sessions/"+derived+"/stop", nil, http.StatusOK)
	wishes := e.object(e.report(service, map[string]any{"sessions": []any{with(sess("dreaming", now), "id", derived)}}))
	if !reflect.DeepEqual(wishes["stop_session_ids"], []any{derived}) {
		t.Errorf("an unknown state took the wish to stop away: %v", wishes)
	}
	e.report(service, map[string]any{"sessions": []any{with(sess("platform_tools", now.Add(time.Second)), "id", derived)}})
	if s := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+derived, nil, http.StatusOK)); s["state"] != "platform_tools" || s["actor"] != "owner" {
		t.Errorf("a known state after the unknown one: %v", s)
	}
	if got := e.report(service, map[string]any{"later": true}); got.Status != http.StatusBadRequest {
		t.Errorf("a member of a later contract: %d, want 400", got.Status)
	}
	if got := e.report(service, map[string]any{"removed_account_ids": []any{second["id"]}}); got.Status != http.StatusOK {
		t.Fatalf("removal: %d %s", got.Status, got.Body)
	}

	if got := e.report(service, map[string]any{"removed_account_ids": []any{account}}); got.Status != http.StatusOK {
		t.Fatalf("removal: %d %s", got.Status, got.Body)
	}
	// The account was paused: only its ID and the pause stay.
	if n := e.count(`SELECT (SELECT count(*) FROM cloud_accounts WHERE NOT (paused AND removed_at IS NOT NULL AND label = 'removed'
		AND usage_read_at IS NULL AND login_expires_at IS NULL)) + (SELECT count(*) FROM cloud_account_usage)`); n != 0 {
		t.Errorf("%d rows of a removed account", n)
	}
	if n := len(e.items("/cloud/accounts")); n != 0 {
		t.Errorf("%d accounts after the removal", n)
	}
	if n := len(e.items("/cloud/sessions")); n != 2 {
		t.Errorf("%d sessions after the removal of the account, want 2", n)
	}
}

// TestSettings_VersionAndLimits (CA-T98): a wish needs the version it is based on; without limits
// there is no total one, and 15 sessions per account.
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
	if got, want := e.object(first, "updated_at"), (map[string]any{"starts_paused": true, "default_place": "cloud", "max_sessions": float64(4),
		"max_sessions_per_account": float64(15), "version": float64(2)}); !reflect.DeepEqual(got, want) {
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
	if got := e.object(put(`"2"`, map[string]any{"starts_paused": false, "default_place": "local"})); got["max_sessions"] != nil || got["max_sessions_per_account"] != float64(15) {
		t.Errorf("the limit stayed: %v", got)
	}
}

// moments parses the times of m, whose form in an answer may drop zeros at the end.
func moments(m map[string]any) map[string]any {
	out := map[string]any{}
	for k, v := range m {
		out[k] = v
		if text, ok := v.(string); ok {
			if at, err := time.Parse(time.RFC3339Nano, text); err == nil {
				out[k] = at.UTC()
			}
		}
	}
	return out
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
	return e.installNamed(strings.ReplaceAll(scope, ":", "-"), scope)
}

// installNamed is installApp with a chosen name.
func (e *env) installNamed(slug, scope string) string {
	e.Helper()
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
	return e.keyed(token, ids.New().String(), method, path, body)
}

// keyed is bearer with a chosen idempotency key.
func (e *env) keyed(token, key, method, path string, body any) harness.Response {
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
	req.Header.Set("Idempotency-Key", key)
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

// stamp writes a time as the server does: milliseconds without zeros at the end.
func stamp(t time.Time) string { return t.UTC().Format("2006-01-02T15:04:05.999Z") }
