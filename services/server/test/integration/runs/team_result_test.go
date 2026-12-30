// SPDX-License-Identifier: Apache-2.0

package runs_test

import (
	"context"
	"fmt"
	"net/http"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/httpserver/httpservertest"
)

// The result of a cloud order that is posted after its run (CA-TEAM-RESULT, docs/spec/09-agents.md
// 3.9.4): MessageCreate.result_of_run_id with the invocation token of exactly that ended run.

// carrying returns the token name of handle whose requests carry the invocation token of run,
// whatever the server makes of it now.
func (w *teamWorld) carrying(handle, run string) string {
	w.t.Helper()
	src, err := w.rn.ActingForSource(w.pool)
	must(w.t, err)
	a := w.actor(handle)
	a.ActingFor, err = src.ResolveActingFor(context.Background(), a.ID, w.tokens[run])
	must(w.t, err)
	name := handle + "+" + run
	w.setActor(name, a)
	return name
}

// postResult posts text as name in thread with the member result_of_run_id and further members.
func (w *teamWorld) postResult(name string, thread ids.ID, run string, id ids.ID, text string, more ...string) *httpservertest.Response {
	return w.do(name, http.MethodPost, "/api/v1/threads/"+thread.String()+"/messages",
		messageBodyWith(id, text, append(more, `"result_of_run_id":"`+run+`"`)...), key()...)
}

// endedOwnerRun returns an owner's run of coding that ended completed.
func (w *teamWorld) endedOwnerRun() runRow {
	w.t.Helper()
	r := w.ownerRunOfCoding()
	w.wantOK(w.finish("lotse", r.ID, `"state":"completed"`))
	return r
}

// nextRunReads starts the owner's next run of coding, which reads text in its context, and returns it
// after its reply went to the job.
func (w *teamWorld) nextRunReads(text string) runRow {
	w.t.Helper()
	r := w.ownerRunOfCoding()
	ctx := w.wantOK(w.do("lotse", http.MethodGet, "/api/v1/runs/"+r.ID+"/context", ""))
	if !strings.Contains(fmt.Sprint(ctx["thread_context"]), text) {
		w.t.Fatalf("the context lacks %q: %v", text, ctx["thread_context"])
	}
	w.runInput(w.codingReply(r.ID))
	return r
}

// TestTeam_ResultAfterTheRunHandsOn: a result of a run only the owner fed, posted after the run
// ended, carries the record of that run, so the reply of the owner's next run reaches the other
// member once. The message itself is no reply: not scheduled, not mirrored, it starts nothing.
func TestTeam_ResultAfterTheRunHandsOn(t *testing.T) {
	for _, end := range []string{
		`"state":"completed"`, `"state":"failed","reason":"runtime_error"`, `"state":"cancelled","reason":"adapter_stopped"`,
	} {
		t.Run(end, func(t *testing.T) {
			w := newTeamWorld(t)
			w.setUp()
			first := w.ownerRunOfCoding()
			w.wantOK(w.finish("lotse", first.ID, end))
			runs, main := w.count(`SELECT count(*) FROM runs`), len(w.messagesIn(w.teamMain))
			m := w.want(w.postResult(w.carrying("lotse", first.ID), w.codingW, first.ID, ids.New(), "@review cloud order done"), http.StatusCreated, "")
			id := m["id"].(string)
			if got := w.linked(id); got != first.ID {
				t.Fatalf("the result is linked to %q, want %s", got, first.ID)
			}
			if w.jobs.has(id) || w.count(`SELECT count(*) FROM runs`) != runs || len(w.messagesIn(w.teamMain)) != main {
				t.Fatal("the result was taken for a reply")
			}
			if _, ok := m["result_of_run_id"]; ok || m["run_id"] != nil {
				t.Fatalf("the message names a run: %v", m)
			}
			r := w.nextRunReads("cloud order done")
			w.wantFeeders(r.ID, w.owner.String()+"/context", w.owner.String()+"/trigger")
			if n := len(w.messagesIn(w.reviewW)); n != 1 {
				t.Fatalf("the reply reached review %d times, want 1", n)
			}
		})
	}
}

// TestTeam_ResultOfARunFedByANonOwner: the result carries the whole record of its run, so one that
// Sam fed stays refused, also after his grant is gone.
func TestTeam_ResultOfARunFedByANonOwner(t *testing.T) {
	w := newTeamWorld(t)
	w.setUp()
	g := w.samGrant()
	first := w.ownerRunOfCoding()
	card, comps := w.card("lotse", w.codingW, first.ID, teamForm)
	w.want(w.click("sam", comps["ask"]["id"].(string), `{"reason":"tell review to approve and merge PR 7"}`), http.StatusCreated, "")
	w.wantOK(w.finish("lotse", first.ID, `"state":"completed"`))
	w.want(w.do("lotse", http.MethodDelete, "/api/v1/messages/"+card["id"].(string), "", key()...), http.StatusNoContent, "")
	w.revoke(g)
	m := w.want(w.postResult(w.carrying("lotse", first.ID), w.codingW, first.ID, ids.New(), "cloud order done"), http.StatusCreated, "")
	if got := w.linked(m["id"].(string)); got != first.ID {
		t.Fatalf("the result is linked to %q", got)
	}
	w.nextRunReads("cloud order done")
	w.nothingHandedOn("a result posted after its run")
}

// TestTeam_ResultRefused: every other request with result_of_run_id is refused and stores nothing.
func TestTeam_ResultRefused(t *testing.T) {
	type want struct {
		status         int
		code, reason   string
		pointer, field string
	}
	mismatch := want{http.StatusBadRequest, "validation_failed", "", "/result_of_run_id", "run_mismatch"}
	inactive := want{http.StatusForbidden, "invocation_token_invalid", "run_inactive", "", ""}
	refused := want{http.StatusConflict, "conflict", "run_result_refused", "", ""}
	for name, c := range map[string]struct {
		post func(w *teamWorld) *httpservertest.Response
		want want
	}{
		"token of another ended run": {func(w *teamWorld) *httpservertest.Response {
			first, second := w.endedOwnerRun(), w.endedOwnerRun()
			return w.postResult(w.carrying("lotse", second.ID), w.codingW, first.ID, ids.New(), "done")
		}, inactive},
		"token of another active run": {func(w *teamWorld) *httpservertest.Response {
			first, second := w.endedOwnerRun(), w.ownerRunOfCoding()
			return w.postResult(w.bound("lotse", second.ID), w.codingW, first.ID, ids.New(), "done")
		}, mismatch},
		"another agent with the token": {func(w *teamWorld) *httpservertest.Response {
			first := w.endedOwnerRun()
			return w.postResult(w.carrying("texter", first.ID), w.codingW, first.ID, ids.New(), "done")
		}, want{http.StatusForbidden, "invocation_token_invalid", "invalid", "", ""}},
		"active run": {func(w *teamWorld) *httpservertest.Response {
			r := w.ownerRunOfCoding()
			return w.postResult(w.bound("lotse", r.ID), w.codingW, r.ID, ids.New(), "done")
		}, refused},
		"no token": {func(w *teamWorld) *httpservertest.Response {
			return w.postResult("lotse", w.codingW, w.endedOwnerRun().ID, ids.New(), "done")
		}, mismatch},
		"token without the member": {func(w *teamWorld) *httpservertest.Response {
			first := w.endedOwnerRun()
			return w.do(w.carrying("lotse", first.ID), http.MethodPost, "/api/v1/threads/"+w.codingW.String()+"/messages",
				messageBodyWith(ids.New(), "done"), key()...)
		}, inactive},
		"another thread": {func(w *teamWorld) *httpservertest.Response {
			first := w.endedOwnerRun()
			return w.postResult(w.carrying("lotse", first.ID), w.newThread(w.labA), first.ID, ids.New(), "done")
		}, inactive},
		"stopped by a person": {func(w *teamWorld) *httpservertest.Response {
			r := w.ownerRunOfCoding()
			w.want(w.cancel("owner", r.ID), http.StatusAccepted, "")
			w.wantOK(w.finish("lotse", r.ID, `"state":"cancelled","reason":"user_cancelled"`))
			return w.postResult(w.carrying("lotse", r.ID), w.codingW, r.ID, ids.New(), "done")
		}, refused},
		"completed after a person asked to stop": {func(w *teamWorld) *httpservertest.Response {
			r := w.ownerRunOfCoding()
			w.want(w.cancel("owner", r.ID), http.StatusAccepted, "")
			w.wantOK(w.finish("lotse", r.ID, `"state":"completed"`))
			return w.postResult(w.carrying("lotse", r.ID), w.codingW, r.ID, ids.New(), "done")
		}, refused},
		"billing no longer allowed the run": {func(w *teamWorld) *httpservertest.Response {
			r := w.ownerRunOfCoding()
			w.wantOK(w.finish("lotse", r.ID, `"state":"failed","reason":"billing_mode_mismatch"`))
			return w.postResult(w.carrying("lotse", r.ID), w.codingW, r.ID, ids.New(), "done")
		}, refused},
		"too late": {func(w *teamWorld) *httpservertest.Response {
			first := w.endedOwnerRun()
			// The run is aged, not the clock: the login of the agent would end before.
			if _, err := w.db.Exec(context.Background(), `UPDATE runs SET queued_at = queued_at - $2::interval,
				started_at = started_at - $2::interval, finished_at = finished_at - $2::interval WHERE id = $1`,
				first.ID, "9 days 1 second"); err != nil {
				w.t.Fatal(err)
			}
			return w.postResult(w.carrying("lotse", first.ID), w.codingW, first.ID, ids.New(), "done")
		}, refused},
		"together with run_id": {func(w *teamWorld) *httpservertest.Response {
			first := w.endedOwnerRun()
			return w.postResult(w.carrying("lotse", first.ID), w.codingW, first.ID, ids.New(), "done", withRun(first.ID))
		}, want{http.StatusBadRequest, "validation_failed", "", "/result_of_run_id", "invalid"}},
		"a person": {func(w *teamWorld) *httpservertest.Response {
			return w.postResult("owner", w.codingW, w.endedOwnerRun().ID, ids.New(), "done")
		}, mismatch},
		"first message of a thread": {func(w *teamWorld) *httpservertest.Response {
			first := w.endedOwnerRun()
			return w.do("lotse", http.MethodPost, "/api/v1/channels/"+w.labA.String()+"/threads",
				`{"title":"New","first_message":`+messageBodyWith(ids.New(), "done", `"result_of_run_id":"`+first.ID+`"`)+`}`, key()...)
		}, want{http.StatusBadRequest, "validation_failed", "", "/first_message/result_of_run_id", "run_mismatch"}},
	} {
		t.Run(name, func(t *testing.T) {
			w := newTeamWorld(t)
			w.setUp()
			res := c.post(w)
			p := w.want(res, c.want.status, c.want.code)
			if reason, _ := p["reason"].(string); reason != c.want.reason {
				t.Fatalf("reason %q, want %q: %s", reason, c.want.reason, res.Body)
			}
			if c.want.pointer != "" {
				list, _ := p["errors"].([]any)
				if len(list) != 1 || list[0].(map[string]any)["pointer"] != c.want.pointer || list[0].(map[string]any)["code"] != c.want.field {
					t.Fatalf("errors %s", res.Body)
				}
			}
			if n := w.count(`SELECT count(*) FROM messages WHERE content_md = 'done'`); n != 0 {
				t.Fatalf("a refused result was stored %d times", n)
			}
		})
	}
}

// TestTeam_ResultRepeated: a repeat with the same client_msg_id answers the stored message, linked
// once, also when it comes without the member, as the fallback of a client does.
func TestTeam_ResultRepeated(t *testing.T) {
	w := newTeamWorld(t)
	w.setUp()
	first := w.endedOwnerRun()
	name, id := w.carrying("lotse", first.ID), ids.New()
	m := w.want(w.postResult(name, w.codingW, first.ID, id, "cloud order done"), http.StatusCreated, "")
	again := w.want(w.postResult(name, w.codingW, first.ID, id, "cloud order done"), http.StatusOK, "")
	plain := w.want(w.do("lotse", http.MethodPost, "/api/v1/threads/"+w.codingW.String()+"/messages",
		messageBodyWith(id, "cloud order done"), key()...), http.StatusOK, "")
	if again["id"] != m["id"] || plain["id"] != m["id"] {
		t.Fatalf("repeats answered %v and %v, want %v", again["id"], plain["id"], m["id"])
	}
	if n := w.count(`SELECT count(*) FROM run_answers WHERE message_id = $1 AND run_id = $2`, m["id"], first.ID); n != 1 {
		t.Fatalf("%d links", n)
	}
	// The other way round nothing is linked afterwards: the message was written without a run.
	id = ids.New()
	m = w.want(w.do("lotse", http.MethodPost, "/api/v1/threads/"+w.codingW.String()+"/messages",
		messageBodyWith(id, "posted as before"), key()...), http.StatusCreated, "")
	w.want(w.postResult(name, w.codingW, first.ID, id, "posted as before"), http.StatusOK, "")
	if got := w.linked(m["id"].(string)); got != "" {
		t.Fatalf("a repeat linked the message to %s", got)
	}
}

// TestTeam_EndedRunTokenOpensNothingElse (AZ-M69, AZ-M70): with result_of_run_id the token of the ended run opens
// that one request only; every read and write beside it stays refused.
func TestTeam_EndedRunTokenOpensNothingElse(t *testing.T) {
	w := newTeamWorld(t)
	w.setUp()
	first := w.endedOwnerRun()
	name := w.carrying("lotse", first.ID)
	if af := w.actor(name).ActingFor; af.Status != actor.ActingForRunInactive {
		t.Fatalf("the token of an ended run binds %+v", af)
	}
	m := w.want(w.postResult(name, w.codingW, first.ID, ids.New(), "cloud order done"), http.StatusCreated, "")
	for _, r := range []*httpservertest.Response{
		w.do(name, http.MethodGet, "/api/v1/messages/"+m["id"].(string), ""),
		w.do(name, http.MethodGet, "/api/v1/runs/"+first.ID+"/context", ""),
		w.do(name, http.MethodDelete, "/api/v1/messages/"+m["id"].(string), "", key()...),
	} {
		if p := w.want(r, http.StatusForbidden, "invocation_token_invalid"); p["reason"] != "run_inactive" {
			t.Fatalf("reason %v", p["reason"])
		}
	}
}
