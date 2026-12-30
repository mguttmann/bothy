// SPDX-License-Identifier: Apache-2.0

package cloud_test

import (
	"bytes"
	"encoding/hex"
	"fmt"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"reflect"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/jackc/pgx/v5"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/test/harness"
)

const signInLink = "https://login.example.com/authorize?state=first"

// logBuffer collects the log of a server.
type logBuffer struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (l *logBuffer) Write(p []byte) (int, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.b.Write(p)
}

func (l *logBuffer) String() string {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.b.String()
}

// startTask starts an account task as the owner and returns its ID.
func (e *env) startTask(path string, body any) string {
	e.Helper()
	t := e.object(e.must(e.owner, http.MethodPost, path, body, http.StatusCreated))
	if t["state"] != "waiting" || t["answer_ready"] != false {
		e.Errorf("a new task %v", t)
	}
	return t["id"].(string)
}

// news reports about one task and returns the answer.
func (e *env) news(token, id, state string, more map[string]any) map[string]any {
	e.Helper()
	item := map[string]any{"id": id, "state": state}
	for k, v := range more {
		item[k] = v
	}
	r := e.report(token, map[string]any{"account_tasks": []any{item}})
	if r.Status != http.StatusOK {
		e.Fatalf("report %s: %d %s", state, r.Status, r.Body)
	}
	return e.object(r)
}

func link(address string) map[string]any {
	return map[string]any{"link": address, "link_expires_at": stamp(time.Now().Add(10 * time.Minute))}
}

// open are the IDs of the tasks in the answer to a report.
func open(answer map[string]any) []string {
	out := []string{}
	for _, t := range answer["account_tasks"].([]any) {
		out = append(out, t.(map[string]any)["id"].(string))
	}
	return out
}

// task is a task as the owner sees it.
func (e *env) task(id string) map[string]any {
	e.Helper()
	for _, t := range e.items("/cloud/account-tasks") {
		if t["id"] == id {
			return t
		}
	}
	e.Fatalf("task %s is not in the list", id)
	return nil
}

func (e *env) wantTask(id, state, code string) {
	e.Helper()
	got := e.task(id)
	if c, _ := got["code"].(string); got["state"] != state || c != code || (state != "link" && got["link"] != nil) {
		e.Errorf("task %v, want %s %s", got, state, code)
	}
}

// answer enters a code as the owner.
func (e *env) answer(id, code string) harness.Response {
	e.Helper()
	r, err := harness.DoWithStepUp(e.Context(), e.owner, harness.Request{Method: http.MethodPost, Path: "/cloud/account-tasks/" + id + "/answer",
		Body: map[string]any{"answer": code}})
	if err != nil {
		e.Fatal(err)
	}
	return r
}

func (e *env) wantConflict(r harness.Response, reason string) {
	e.Helper()
	if p := e.object(r); r.Status != http.StatusConflict || p["reason"] != reason {
		e.Errorf("%d %s, want 409 %s", r.Status, r.Body, reason)
	}
}

func (e *env) take(token, id string) harness.Response {
	e.Helper()
	return e.bearer(token, http.MethodPost, "/cloud/account-tasks/"+id+"/take-answer", nil)
}

// wantNowhere fails when a table holds one of the secrets, as text or as bytes.
func (e *env) wantNowhere(secrets ...string) {
	e.Helper()
	rows, err := e.s.AdminDB().Query(e.Context(), `SELECT format('%I.%I', table_schema, table_name) FROM information_schema.tables
		WHERE table_type = 'BASE TABLE' AND table_schema NOT IN ('pg_catalog', 'information_schema')`)
	if err != nil {
		e.Fatal(err)
	}
	tables, err := pgx.CollectRows(rows, pgx.RowTo[string])
	if err != nil || len(tables) < 50 {
		e.Fatalf("%d tables, %v", len(tables), err)
	}
	for _, table := range tables {
		for _, s := range secrets {
			if n := e.count(fmt.Sprintf(`SELECT count(*) FROM %s t WHERE strpos(t::text, $1) > 0 OR strpos(t::text, $2) > 0`, table), s, hex.EncodeToString([]byte(s))); n != 0 {
				e.Errorf("%s holds a code in %d rows", table, n)
			}
		}
	}
}

// TestSignIn_TheCodeGoesOnceToTheServiceThatAsked (CA-T120).
func TestSignIn_TheCodeGoesOnceToTheServiceThatAsked(t *testing.T) {
	t.Parallel()
	log := &logBuffer{}
	e := newEnvLog(t, log)
	seat, other := e.installApp("cloud:report"), e.installNamed("other-service", "cloud:report")
	id := ids.New().String()
	e.report(seat, map[string]any{"accounts": []any{account(id, "Example account", "active")}})
	const wrong, right = "WRONG-CODE-4711", "RIGHT-CODE-4712#state"
	var seen []harness.Response // every answer that must not hold a code

	task := e.startTask("/cloud/accounts/"+id+"/sign-in", nil)
	for _, token := range []string{seat, other} {
		if got := e.object(e.report(token, map[string]any{})); !slices.Equal(open(got), []string{task}) {
			t.Errorf("open tasks %v", got["account_tasks"])
		}
	}
	e.wantConflict(e.answer(task, wrong), "no_link")
	if r := e.take(seat, task); r.Status != http.StatusNotFound {
		t.Errorf("a code of a task nobody does: %d", r.Status)
	}
	got := e.news(seat, task, "link", link(signInLink))
	if len(pointers(got)) != 0 || strings.Contains(fmt.Sprint(got), "login.example.com") {
		t.Errorf("the answer about a link %v", got)
	}
	var app string
	if err := e.s.AdminDB().QueryRow(t.Context(), `SELECT service_id::text FROM cloud_account_tasks WHERE id = $1`, task).Scan(&app); err != nil {
		t.Fatal(err)
	}
	if got := e.task(task); got["service_id"] != app || got["link"] != signInLink || got["account_id"] != id || got["kind"] != "sign_in" {
		t.Errorf("the owner sees %v", got)
	}
	if got := e.object(e.report(other, map[string]any{})); len(open(got)) != 0 {
		t.Errorf("another service sees the task: %v", got)
	}
	if got := e.news(other, task, "link", link("https://evil.example.com/")); !slices.Equal(pointers(got), []string{"/account_tasks/0/id"}) {
		t.Errorf("another service reported about the task: %v", got)
	}
	e.wantConflict(e.take(seat, task), "no_answer")

	first := e.answer(task, wrong)
	if first.Status != http.StatusOK || e.object(first)["answer_ready"] != true {
		t.Fatalf("the code: %d %s", first.Status, first.Body)
	}
	e.wantConflict(e.answer(task, right), "answer_given")
	ready := e.report(seat, map[string]any{})
	if ts := e.object(ready)["account_tasks"].([]any); len(ts) != 1 || ts[0].(map[string]any)["answer_ready"] != true {
		t.Errorf("open tasks with a code %s", ready.Body)
	}
	if r := e.take(other, task); r.Status != http.StatusNotFound {
		t.Errorf("another service takes the code: %d %s", r.Status, r.Body)
	}
	seen = append(seen, first, ready, e.must(e.owner, http.MethodGet, "/cloud/account-tasks", nil, http.StatusOK))
	if r := e.take(seat, task); r.Status != http.StatusOK || e.object(r)["answer"] != wrong {
		t.Fatalf("the service takes the code: %d %s", r.Status, r.Body)
	}
	e.wantConflict(e.take(seat, task), "no_answer")
	e.wantTask(task, "checking", "")

	// The link of the code that was taken is used up: it does not ask the owner again.
	if got := e.news(seat, task, "link", link(signInLink)); len(pointers(got)) != 0 {
		t.Errorf("a used link again: %v", got)
	}
	e.wantTask(task, "checking", "")

	// The code was wrong: a new link, a new code; the service takes it once even when it asks at the same time.
	e.news(seat, task, "link", link(signInLink+"2"))
	second := e.answer(task, right)
	results := make(chan harness.Response, 4)
	for range cap(results) {
		go func() { results <- e.take(seat, task) }()
	}
	took := 0
	for range cap(results) {
		if r := <-results; r.Status == http.StatusOK && e.object(r)["answer"] == right {
			took++
		}
	}
	if took != 1 {
		t.Errorf("the code came %d times", took)
	}
	last := e.news(seat, task, "done", nil)
	if len(open(last)) != 0 {
		t.Errorf("a task that is done is still open: %v", last)
	}
	e.wantTask(task, "done", "")
	seen = append(seen, second, e.must(e.owner, http.MethodGet, "/cloud/account-tasks", nil, http.StatusOK),
		e.must(e.owner, http.MethodGet, "/audit/events", nil, http.StatusOK))

	for _, code := range []string{wrong, right} {
		for i, r := range seen {
			if strings.Contains(string(r.Body), code) {
				t.Errorf("answer %d holds a code", i)
			}
		}
		if strings.Contains(log.String(), code) {
			t.Error("the log holds a code")
		}
	}
	if log.String() == "" {
		t.Error("the log was not collected")
	}
	e.wantNowhere(wrong, right)
	if n := e.count(`SELECT count(*) FROM audit_events WHERE action = 'cloud.account_task.take' AND decision = 'allow'`); n != 2 {
		t.Errorf("%d audit entries for 2 codes", n)
	}
	if n := e.count(`SELECT count(*) FROM audit_events a WHERE strpos(a::text, 'login.example.com') > 0`); n != 0 {
		t.Errorf("%d audit entries with a link", n)
	}
}

// TestSignIn_RefusedCodesAreNotRepeated (CA-T120): the answer to a code of a wrong form does not show it.
func TestSignIn_RefusedCodesAreNotRepeated(t *testing.T) {
	t.Parallel()
	log := &logBuffer{}
	e := newEnvLog(t, log)
	seat := e.installApp("cloud:report")
	task := e.startTask("/cloud/accounts", map[string]any{"label": "Second account"})
	e.news(seat, task, "link", link(signInLink))
	for _, code := range []string{"SECRET 4711", "SECRET4711\n", "SECRET4711" + strings.Repeat("x", 2048), ""} {
		r := e.answer(task, code)
		if r.Status != http.StatusBadRequest || strings.Contains(string(r.Body), "SECRET") {
			t.Errorf("%.12q: %d %s", code, r.Status, r.Body)
		}
	}
	if r := e.must(e.owner, http.MethodPost, "/auth/step-up/challenge", nil, http.StatusOK); r.Status != http.StatusOK {
		t.Fatal(r.Status)
	}
	if r := e.owner.Do(t.Context(), harness.Request{Method: http.MethodPost, Path: "/cloud/account-tasks/" + task + "/answer",
		Body: map[string]any{"answer": []string{"SECRET4711"}}}); r.Status != http.StatusBadRequest || strings.Contains(string(r.Body), "SECRET") {
		t.Errorf("a body of a wrong form: %d %s", r.Status, r.Body)
	}
	if strings.Contains(log.String(), "SECRET") {
		t.Error("the log holds a refused code")
	}
	e.wantNowhere("SECRET4711", "SECRET 4711")
}

// TestTasks_EndsAndRefusals (CA-T121).
func TestTasks_EndsAndRefusals(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	seat := e.installApp("cloud:report")
	first, second := ids.New().String(), ids.New().String()
	e.report(seat, map[string]any{"accounts": []any{account(first, "First", "active"), account(second, "Second", "available")}})

	// One switch at a time, whatever the account; a removal does not touch it.
	a := e.startTask("/cloud/accounts/"+first+"/activate", nil)
	b := e.startTask("/cloud/accounts/"+second+"/activate", nil)
	c := e.startTask("/cloud/accounts/"+first+"/remove", nil)
	d := e.startTask("/cloud/accounts/"+second+"/remove", nil)
	e.wantTask(a, "refused", "replaced")
	if got := e.object(e.report(seat, map[string]any{})); !slices.Equal(open(got), []string{b, c, d}) {
		t.Errorf("open tasks %v", got["account_tasks"])
	}
	bad := e.object(e.report(seat, map[string]any{"account_tasks": []any{
		map[string]any{"id": a, "state": "done"}, map[string]any{"id": b, "state": "link", "link": signInLink, "link_expires_at": stamp(time.Now().Add(time.Minute))},
		map[string]any{"id": b, "state": "refused"}, map[string]any{"id": b, "state": "dreaming"}, map[string]any{"id": ids.New().String(), "state": "done"},
		map[string]any{"id": d, "state": "refused", "code": "account_in_use"},
	}}))
	if want := []string{"/account_tasks/0/state", "/account_tasks/1/state", "/account_tasks/2/code", "/account_tasks/3/state", "/account_tasks/4/id"}; !slices.Equal(pointers(bad), want) {
		t.Errorf("skipped %v, want %v", pointers(bad), want)
	}
	e.wantTask(d, "refused", "account_in_use")
	e.news(seat, b, "done", nil)
	if got := e.news(seat, b, "done", nil); len(pointers(got)) != 0 {
		t.Errorf("a repeated end: %v", got)
	}
	e.wantTask(b, "done", "")

	// Past its time a task is refused; what the service did all the same counts, a link does not.
	s := e.startTask("/cloud/accounts/"+first+"/sign-in", nil)
	e.news(seat, s, "link", link(signInLink))
	e.answer(s, "EXAMPLE-CODE")
	e.exec(`UPDATE cloud_account_tasks SET expires_at = now() - interval '1 second' WHERE id = ANY($1::uuid[])`, []string{c, s})
	e.wantTask(c, "refused", "expired")
	e.wantTask(s, "refused", "expired")
	if got := e.news(seat, s, "link", link(signInLink+"2")); !slices.Equal(pointers(got), []string{"/account_tasks/0/state"}) || len(open(got)) != 0 {
		t.Errorf("a late link: %v", got)
	}
	e.wantConflict(e.answer(s, "EXAMPLE-CODE"), "no_link")
	e.wantConflict(e.take(seat, s), "no_answer")
	// A new switch, removal or sign-in replaces an open task and leaves an expired one as it is,
	// so its late end still counts.
	e.startTask("/cloud/accounts/"+first+"/remove", nil)
	e.wantTask(c, "refused", "expired")
	e.news(seat, c, "done", nil)
	e.wantTask(c, "done", "")

	// Links of a wrong form, and one that is over.
	n := e.startTask("/cloud/accounts", map[string]any{"label": "Third account"})
	for _, l := range []map[string]any{link("http://login.example.com/"), link("https://alex@login.example.com/"), link("javascript:alert(1)")} {
		if got := e.news(seat, n, "link", l); !slices.Equal(pointers(got), []string{"/account_tasks/0/link"}) {
			t.Errorf("link %v: %v", l["link"], got)
		}
	}
	old := map[string]any{"link": signInLink, "link_expires_at": stamp(time.Now().Add(-time.Minute))}
	if got := e.news(seat, n, "link", old); !slices.Equal(pointers(got), []string{"/account_tasks/0/link_expires_at"}) {
		t.Errorf("a link that is over: %v", got)
	}

	// Five codes, then the next link ends the task. A code belongs to its link.
	for i := range 5 {
		e.news(seat, n, "link", link(fmt.Sprintf("%s&n=%d", signInLink, i)))
		if r := e.answer(n, "EXAMPLE-CODE"); r.Status != http.StatusOK {
			t.Fatalf("code %d: %d %s", i, r.Status, r.Body)
		}
	}
	e.news(seat, n, "link", link(signInLink+"&n=6"))
	e.wantTask(n, "refused", "too_many_answers")
	n = e.startTask("/cloud/accounts", map[string]any{"label": "Third account"})
	added := ids.New().String()
	e.news(seat, n, "done", map[string]any{"account_id": added})
	if got := e.task(n); got["account_id"] != added || got["label"] != "Third account" {
		t.Errorf("the added account %v", got)
	}
	for path, body := range map[string]any{"/cloud/accounts/" + ids.New().String() + "/sign-in": nil} {
		e.must(e.owner, http.MethodPost, path, body, http.StatusNotFound)
	}
	e.must(e.owner, http.MethodPost, "/cloud/accounts", map[string]any{"label": "alex@example.com"}, http.StatusBadRequest)
}

// TestSignIn_AfterARestart (CA-T121): a restart forgets the code, and the owner enters it again.
func TestSignIn_AfterARestart(t *testing.T) {
	t.Parallel()
	var upstream atomic.Pointer[url.URL]
	ln, err := (&net.ListenConfig{}).Listen(t.Context(), "tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	// The address of the server stays while the server behind it restarts.
	proxy := &http.Server{ReadHeaderTimeout: time.Minute, Handler: &httputil.ReverseProxy{Rewrite: func(r *httputil.ProxyRequest) {
		r.SetURL(upstream.Load())
		r.Out.Host = r.In.Host
	}}}
	go func() { _ = proxy.Serve(ln) }()
	t.Cleanup(func() { _ = proxy.Close() })
	e := newEnvWith(t, harness.Options{PublicURL: "http://" + ln.Addr().String(), OnListen: func(s string) {
		u, err := url.Parse(s)
		if err != nil {
			t.Error(err)
		}
		upstream.Store(u)
	}})
	seat := e.installApp("cloud:report")
	task := e.startTask("/cloud/accounts", map[string]any{"label": "Second account"})
	e.news(seat, task, "link", link(signInLink))
	if r := e.answer(task, "EXAMPLE-CODE"); e.object(r)["answer_ready"] != true {
		t.Fatalf("the code: %d %s", r.Status, r.Body)
	}
	e.s.Restart(t, harness.RestartOptions{})
	if got := e.task(task); got["state"] != "link" || got["link"] != signInLink || got["answer_ready"] != false {
		t.Errorf("after the restart %v", got)
	}
	e.wantConflict(e.take(seat, task), "no_answer")
	if r := e.answer(task, "EXAMPLE-CODE"); r.Status != http.StatusOK {
		t.Fatalf("the code again: %d %s", r.Status, r.Body)
	}
	if r := e.take(seat, task); r.Status != http.StatusOK || e.object(r)["answer"] != "EXAMPLE-CODE" {
		t.Errorf("the service takes the code: %d %s", r.Status, r.Body)
	}
}

// TestReport_NextAlertsServiceAndPullRequest (CA-T123).
func TestReport_NextAlertsServiceAndPullRequest(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	seat := e.installApp("cloud:report")
	first, second, session, other := ids.New().String(), ids.New().String(), ids.New().String(), ids.New().String()
	at := func(id, login string, next any) map[string]any {
		a := account(id, "Account", login)
		if next != nil {
			a["next"] = next
		}
		return a
	}
	next := func() []string {
		out := []string{}
		for _, a := range e.items("/cloud/accounts") {
			if a["next"] == true {
				out = append(out, a["id"].(string))
			}
		}
		return out
	}
	for i, step := range []struct {
		accounts []any
		want     []string
		skipped  []string
	}{
		{[]any{at(first, "active", true), at(second, "available", nil)}, []string{first}, []string{}},
		{[]any{at(first, "active", nil), at(second, "available", nil)}, []string{first}, []string{}},
		{[]any{at(second, "available", true)}, []string{second}, []string{}},
		{[]any{at(first, "active", true), at(second, "available", true)}, []string{first}, []string{"/accounts/1/next"}},
		{[]any{at(first, "active", false)}, []string{}, []string{}},
	} {
		got := e.object(e.report(seat, map[string]any{"accounts": step.accounts}))
		if !slices.Equal(next(), step.want) || !slices.Equal(pointers(got), step.skipped) {
			t.Errorf("step %d: next %v, skipped %v", i, next(), pointers(got))
		}
	}

	since := stamp(time.Now().Add(-time.Hour))
	alert := map[string]any{"code": "login_expires_soon", "account_id": first, "since": since}
	e.report(seat, map[string]any{"service": map[string]any{"version": "1.4.0", "report_interval_seconds": 30},
		"alerts": []any{alert, map[string]any{"code": "clock_off", "since": since}}})
	e.report(seat, map[string]any{}) // absent keeps
	ss := e.items("/cloud/services")
	if len(ss) != 1 || ss[0]["version"] != "1.4.0" || ss[0]["report_interval_seconds"] != float64(30) || len(ss[0]["alerts"].([]any)) != 2 ||
		!reflect.DeepEqual(moments(ss[0]["alerts"].([]any)[0].(map[string]any)), moments(alert)) {
		t.Errorf("services %v", ss)
	}
	got := e.object(e.report(seat, map[string]any{"service": map[string]any{"version": "free text"}, "alerts": []any{}}))
	if ss = e.items("/cloud/services"); !slices.Equal(pointers(got), []string{"/service/version"}) || ss[0]["version"] != "1.4.0" || len(ss[0]["alerts"].([]any)) != 0 {
		t.Errorf("skipped %v, services %v", pointers(got), ss)
	}

	now := time.Now()
	sess := func(id, address string) map[string]any {
		return map[string]any{"id": id, "state": "working", "changed_at": stamp(now), "pull_request_url": address}
	}
	entry := func(id string) map[string]any {
		return map[string]any{"id": ids.New().String(), "occurred_at": stamp(now), "action": "started", "subject": "session", "subject_id": id, "code": "session_launched"}
	}
	const pull = "https://git.example.com/team/app/pull/12"
	got = e.object(e.report(seat, map[string]any{"sessions": []any{sess(session, pull), sess(other, "https://git.example.com/?q=x")},
		"log": []any{entry(session), entry(session), entry(other)}}))
	if !slices.Equal(pointers(got), []string{"/sessions/1/pull_request_url"}) {
		t.Errorf("skipped %v", pointers(got))
	}
	if s := e.object(e.must(e.owner, http.MethodGet, "/cloud/sessions/"+session, nil, http.StatusOK)); s["pull_request_url"] != pull {
		t.Errorf("session %v", s)
	}
	if n := len(e.items("/cloud/log?subject_id=" + session)); n != 2 {
		t.Errorf("%d entries of the session, want 2", n)
	}
	cursor := e.object(e.must(e.owner, http.MethodGet, "/cloud/log?limit=1&subject_id="+session, nil, http.StatusOK))["next_cursor"].(string)
	e.must(e.owner, http.MethodGet, "/cloud/log?limit=1&cursor="+cursor, nil, http.StatusBadRequest)
}
