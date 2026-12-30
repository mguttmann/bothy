// SPDX-License-Identifier: Apache-2.0

package canary

import (
	"encoding/json"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/OWNER/bothy/services/server/test/harness"
)

// cloudScope is the scope of the cloud canaries: only the owner reads them, and the owner is no
// observer, so a value in any event or page of an observer is a finding.
const cloudScope = "cloud agents (owner only)"

// cloud drives the operations of the cloud agents (28 sections 16 and 17). The owner sets the switches
// and the wishes with canary reasons; a service, an app with the scope cloud:report, reports
// accounts, sessions, a log and alerts whose every text is a canary; the owner reads all of it,
// pauses, answers, stops and dismisses. Then every account task runs: the link and both codes of a
// sign-in are secrets and pass through the server once. At the end the refusals: values of a wrong
// form, a code without a task, and Alex on every kind of route.
func (sc *Scenario) cloud() {
	sc.T.Helper()
	service := sc.cloudService()
	sc.cloudPlaces()
	sc.cloudWishes()
	now := sc.Server.Clock().Now()
	account, second := newID(), newID()
	unclear, stopped, ended, endedToo := newID(), newID(), newID(), newID()
	message := strings.ReplaceAll(newID(), "-", "")
	sc.Reg.Register(message, ClassContent, cloudScope, "ID of a message in doubt")
	session := func(id, state string) map[string]any {
		return map[string]any{"id": id, "state": state, "changed_at": timestamp(now), "account_id": account,
			"thread_id": sc.W.Threads["Support/Allgemein"], "branch": "work/" + sc.cloudText("branch"), "session_ref": "session_" + sc.cloudText("session reference"),
			"pull_request_url": "https://git.example.com/example/" + sc.cloudText("pull request address") + "/pull/7"}
	}
	doubt := session(unclear, "message_unclear")
	doubt["unclear_message_id"] = message
	report := map[string]any{
		"accounts": []any{sc.cloudAccount(account, now), sc.cloudAccount(second, now)},
		"sessions": []any{doubt, session(stopped, "working"), session(ended, "result_refused"), session(endedToo, "result_refused")},
		"log": []any{map[string]any{"id": newID(), "occurred_at": timestamp(now), "action": "started", "subject": "session", "subject_id": stopped,
			"code": sc.cloudText("log code")}},
		"service": map[string]any{"version": sc.cloudText("service version"), "report_interval_seconds": 30},
		"alerts":  []any{map[string]any{"code": sc.cloudText("alert code"), "account_id": account, "since": timestamp(now)}},
	}
	sc.cloudReport(service, report)

	o := sc.W.Owner
	hours := "?from=" + url.QueryEscape(timestamp(now.Add(-time.Hour))) + "&to=" + url.QueryEscape(timestamp(now.Add(time.Hour)))
	for _, path := range []string{"/cloud/accounts", "/cloud/accounts/" + account + "/usage" + hours, "/cloud/sessions", "/cloud/sessions/" + unclear,
		"/cloud/log?subject_id=" + stopped, "/cloud/services"} {
		sc.get(o, path, ok...)
	}
	sc.put(o, "/cloud/accounts/"+account+"/pause", map[string]any{"paused": true}, ok...)
	sc.post(o, "/cloud/sessions/"+unclear+"/answer", map[string]any{"message_id": message, "send_again": true}, ok...)
	sc.post(o, "/cloud/sessions/"+stopped+"/stop", nil, ok...)
	sc.post(o, "/cloud/sessions/"+ended+"/dismiss", map[string]any{"state_since": timestamp(now)}, ok...)
	sc.post(o, "/cloud/sessions/dismiss", map[string]any{"sessions": []any{map[string]any{"id": endedToo, "state_since": timestamp(now)}}}, ok...)
	sc.cloudReport(service, map[string]any{}) // the wishes

	sc.cloudRuns(service)
	sc.cloudTasks(service, account)
	sc.cloudRefusals(service, account, unclear)
}

// cloudText is a new canary of the cloud steps.
func (sc *Scenario) cloudText(what string) string {
	return sc.Reg.New(ClassContent, cloudScope, "cloud "+what)
}

// cloudService installs the reporting app and returns its token.
func (sc *Scenario) cloudService() string {
	sc.T.Helper()
	o := sc.W.Owner
	app := firstID(sc.post(o, "/apps", map[string]any{
		"manifest": map[string]any{"schema_version": 1, "slug": "canary-cloud", "name": "Canary cloud service", "version": "1.0.0",
			"publisher": "Example Org", "description": "Reports.", "min_api_version": "0.1",
			"scopes": map[string]any{"required": []string{"cloud:report"}, "optional": []string{}}},
		"granted_scopes": []string{"cloud:report"}, "reason": sc.Reg.New(ClassAdminReason, "", "cloud app install reason"),
	}, created...), "app.id", "id")
	return str(obj(sc.post(o, "/principals/"+app+"/tokens", map[string]any{"name": "Service",
		"expires_at": timestamp(sc.Server.Clock().Now().Add(24 * time.Hour))}, created...)), "secret")
}

// asService sends a request with the token of the service.
func (sc *Scenario) asService(token, method, path string, body any, want int) harness.Response {
	sc.T.Helper()
	var raw []byte
	if body != nil {
		var err error
		if raw, err = json.Marshal(body); err != nil {
			sc.T.Fatal(err)
		}
	}
	r := sc.raw(method, path, header("Authorization", "Bearer "+token, "Idempotency-Key", newID()), raw, "cloud service")
	if r.Status != want {
		sc.T.Errorf("the service: %s %q: %d %q, want %d", method, routeOf(method, path), r.Status, clip(r.Body), want)
	}
	return r
}

// cloudReport sends a report of which nothing may be skipped, so every canary of it is stored.
func (sc *Scenario) cloudReport(token string, body map[string]any) {
	sc.T.Helper()
	r := obj(sc.asService(token, http.MethodPost, "/cloud/reports", body, http.StatusOK))
	if skipped, _ := r["skipped"].([]any); len(skipped) != 0 {
		sc.T.Errorf("the report skipped %v", skipped)
	}
}

// cloudAccount is an account in a report.
func (sc *Scenario) cloudAccount(id string, now time.Time) map[string]any {
	return map[string]any{"id": id, "label": sc.cloudText("account label"), "cloud_enabled": true, "local_login": "available",
		"local_login_since": timestamp(now), "usage": map[string]any{"read_at": timestamp(now), "five_hour": map[string]any{"used_percent": 40}}}
}

// cloudPlaces sets and reads the switches of a channel and a thread that observers read: none of
// them may learn the reason.
func (sc *Scenario) cloudPlaces() {
	sc.T.Helper()
	o := sc.W.Owner
	for _, target := range []string{"/channels/" + sc.W.Channels["Support/Allgemein"], "/threads/" + sc.W.Threads["Support/Allgemein"]} {
		sc.put(o, target+"/cloud-place", map[string]any{"place": "cloud", "reason": sc.cloudText("reason of a switch")}, ok...)
		sc.get(o, target+"/cloud-place", ok...)
		sc.get(sc.W.People["Alex"], target+"/cloud-place", http.StatusForbidden)
	}
	sc.get(o, "/cloud/places", ok...)
}

// cloudWishes changes the settings, also with a version that is too old.
func (sc *Scenario) cloudWishes() {
	sc.T.Helper()
	wishes := map[string]any{"starts_paused": true, "default_place": "local"}
	sc.matched(sc.W.Owner, "/cloud/settings", req{method: http.MethodPut, path: "/cloud/settings", body: wishes}, ok...)
	sc.call(sc.W.Owner, req{method: http.MethodPut, path: "/cloud/settings", body: wishes, header: ifMatch(1)}, http.StatusPreconditionFailed)
}

// cloudRuns reads the run of the owner in Support/Allgemein as the service and its place as Lotse.
func (sc *Scenario) cloudRuns(service string) {
	sc.T.Helper()
	runs := items(sc.get(sc.W.Owner, "/threads/"+sc.W.Threads["Support/Allgemein"]+"/runs", ok...))
	if len(runs) == 0 {
		sc.T.Error("cloud: the thread of Support/Allgemein has no run")
		return
	}
	run := jsonText(runs[len(runs)-1]["id"])
	sc.get(sc.W.Agents["Lotse"], "/runs/"+run+"/cloud-place", ok...)
	sc.asService(service, http.MethodGet, "/cloud/runs/"+run, nil, http.StatusOK)
	sc.asService(service, http.MethodGet, "/cloud/runs/"+newID(), nil, http.StatusNotFound)
}

// cloudTasks runs every account task. The code of the sign-in is entered twice, because the first
// one is refused by the provider with a new link; the service takes each once.
func (sc *Scenario) cloudTasks(service, account string) {
	sc.T.Helper()
	o := sc.W.Owner
	news := func(task, state string, more map[string]any) {
		sc.T.Helper()
		item := map[string]any{"id": task, "state": state}
		for k, v := range more {
			item[k] = v
		}
		sc.cloudReport(service, map[string]any{"account_tasks": []any{item}})
	}
	task := id(sc.post(o, "/cloud/accounts/"+account+"/sign-in", nil, created...))
	for range 2 {
		news(task, "link", map[string]any{"link": "https://login.example.com/authorize?state=" + sc.Reg.New(ClassSecret, "", "sign-in link"),
			"link_expires_at": timestamp(time.Now().Add(10 * time.Minute))})
		sc.get(o, "/cloud/account-tasks", ok...)
		code := sc.Reg.New(ClassSecret, "", "sign-in code")
		sc.post(o, "/cloud/account-tasks/"+task+"/answer", map[string]any{"answer": code}, ok...)
		sc.post(o, "/cloud/account-tasks/"+task+"/answer", map[string]any{"answer": sc.Reg.New(ClassSecret, "", "second sign-in code")}, http.StatusConflict)
		took := sc.asService(service, http.MethodPost, "/cloud/account-tasks/"+task+"/take-answer", nil, http.StatusOK)
		if str(obj(took), "answer") != code {
			sc.T.Error("the service did not get the code of the owner")
		}
		sc.asService(service, http.MethodPost, "/cloud/account-tasks/"+task+"/take-answer", nil, http.StatusConflict)
	}
	news(task, "done", nil)
	task = id(sc.post(o, "/cloud/accounts", map[string]any{"label": sc.cloudText("label of a new account")}, created...))
	news(task, "refused", map[string]any{"code": sc.cloudText("code of a refusal")})
	for _, what := range []string{"activate", "remove"} {
		news(id(sc.post(o, "/cloud/accounts/"+account+"/"+what, nil, created...)), "done", nil)
	}
	sc.get(o, "/cloud/account-tasks", ok...)
}

// cloudRefusals sends values the server refuses: no error, log line or trace may repeat them.
func (sc *Scenario) cloudRefusals(service, account, session string) {
	sc.T.Helper()
	o, alex := sc.W.Owner, sc.W.People["Alex"]
	token := func(what string) string { return "bothy_pat_" + sc.Reg.New(ClassSecret, "", what) }
	place := "/channels/" + sc.W.Channels["Support/Allgemein"] + "/cloud-place"
	sc.put(o, place, map[string]any{"place": "local", "reason": token("token in a reason")}, http.StatusBadRequest)
	sc.put(o, place, map[string]any{"place": sc.cloudText("unknown place")}, http.StatusBadRequest)
	sc.post(o, "/cloud/accounts", map[string]any{"label": sc.cloudText("e-mail address as a label") + "@example.com"}, http.StatusBadRequest)
	code := "/cloud/account-tasks/" + newID() + "/answer"
	sc.post(o, code, map[string]any{"answer": sc.Reg.New(ClassSecret, "", "code of an unknown task")}, http.StatusNotFound)
	sc.post(o, code, map[string]any{"answer": sc.Reg.New(ClassSecret, "", "code with a space") + " x"}, http.StatusBadRequest)
	sc.post(o, "/cloud/sessions/"+session+"/answer", map[string]any{"message_id": sc.cloudText("malformed message ID"), "send_again": true}, http.StatusBadRequest)

	now := sc.Server.Clock().Now()
	bad := sc.cloudAccount(newID(), now)
	bad["label"] = token("token in a label")
	r := obj(sc.asService(service, http.MethodPost, "/cloud/reports", map[string]any{
		"accounts": []any{bad},
		"sessions": []any{map[string]any{"id": newID(), "state": sc.cloudText("unknown state"), "changed_at": timestamp(now),
			"branch": token("token in a branch"), "session_ref": sc.cloudText("malformed reference")}},
		"log": []any{map[string]any{"id": newID(), "occurred_at": timestamp(now), "action": "changed", "subject": "service",
			"code": sc.cloudText("log text") + " as a sentence"}},
		"account_tasks": []any{map[string]any{"id": newID(), "state": "link", "link": "http://login.example.com/" + sc.Reg.New(ClassSecret, "", "link without TLS"),
			"link_expires_at": timestamp(now.Add(time.Minute))}},
	}, http.StatusOK))
	if skipped, _ := r["skipped"].([]any); len(skipped) < 5 {
		sc.T.Errorf("the report with wrong values skipped only %v", skipped)
	}
	sc.asService(service, http.MethodPost, "/cloud/reports", map[string]any{sc.cloudText("unknown member"): true}, http.StatusBadRequest)

	for _, path := range []string{"/cloud/settings", "/cloud/accounts", "/cloud/sessions/" + session, "/cloud/log", "/cloud/account-tasks", "/cloud/services"} {
		sc.get(alex, path, http.StatusForbidden)
	}
	sc.post(alex, "/cloud/accounts/"+account+"/sign-in", nil, http.StatusForbidden)
	sc.post(alex, code, map[string]any{"answer": sc.Reg.New(ClassSecret, "", "code of somebody else")}, http.StatusForbidden)
}
