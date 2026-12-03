// SPDX-License-Identifier: Apache-2.0

package canary

import (
	"context"
	"encoding/json"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/test/harness"
)

// errorPaths sends requests that fail, each with a canary, so the error sink holds every class
// of answer of brief M1-69 "Scenario" item 4.
func (sc *Scenario) errorPaths() {
	sc.T.Helper()
	o, alex, sam := sc.W.Owner, sc.W.People["Alex"], sc.Observers["Sam"]
	esk := sc.W.Channels["Support/Eskalation"]
	thread := sc.W.Threads["Support/Eskalation"]

	// 400: a display name with a bidi control (SEC-IN-4), duplicate JSON keys, an unknown member
	// whose name is a canary (W7).
	sc.patch(alex, "/me/profile", map[string]any{"display_name": "\u202e" + sc.Reg.New(ClassContent, "", "bidi display name")}, http.StatusBadRequest)
	dup := sc.Reg.New(ClassContent, "", "duplicate key value")
	sc.call(o, req{method: http.MethodPost, path: "/spaces", body: []byte(`{"name":"Duplicate","name":"` + dup + `"}`)}, http.StatusBadRequest)
	sc.post(o, "/spaces", map[string]any{"name": "Field", sc.Reg.New(ClassContent, "", "unknown member name"): true}, http.StatusBadRequest)
	// 401 without credentials, with a canary in the body.
	if r := sc.raw(http.MethodPost, "/spaces", nil, []byte(`{"name":"`+sc.Reg.New(ClassContent, "", "space name (401)")+`"}`), "anonymous"); r.Status != http.StatusUnauthorized {
		sc.T.Errorf("anonymous createSpace: %d, want 401", r.Status)
	}
	// 403: a person creates a space.
	sc.post(sam, "/spaces", map[string]any{"name": sc.Reg.New(ClassContent, "", "space name (403)")}, http.StatusForbidden)
	// 404: a foreign message and thread for Sam, with canary content.
	msg := sc.W.Messages["Support/Eskalation"][0]
	sc.call(sam, req{method: http.MethodPatch, path: "/messages/" + msg, header: ifMatch(1), body: map[string]any{
		"content_md": sc.Reg.New(ClassContent, esk, "foreign edit (404)"),
	}}, http.StatusNotFound)
	sc.post(sam, "/threads/"+thread+"/messages", map[string]any{"client_msg_id": newID(), "content_md": sc.Reg.New(ClassContent, esk, "foreign message (404)")}, http.StatusNotFound)
	// 409: a unique conflict on a space name, so a database detail would carry it.
	taken := sc.Reg.New(ClassContent, "", "space name (409)")
	sp := id(sc.post(o, "/spaces", map[string]any{"name": taken}, created...))
	sc.Reg.Rescope(taken, sp)
	sc.post(o, "/spaces", map[string]any{"name": taken}, http.StatusConflict)
	// 412 and 428 on a message edit; 413 for a message over message.max_content_bytes.
	own := id(sc.post(alex, "/threads/"+thread+"/messages", map[string]any{"client_msg_id": newID(), "content_md": sc.Reg.New(ClassContent, esk, "message text (412)")}, created...))
	sc.call(alex, req{method: http.MethodPatch, path: "/messages/" + own, header: ifMatch(999), body: map[string]any{
		"content_md": sc.Reg.New(ClassContent, esk, "message edit (412)"),
	}}, http.StatusPreconditionFailed)
	sc.call(alex, req{method: http.MethodPatch, path: "/messages/" + own, body: map[string]any{
		"content_md": sc.Reg.New(ClassContent, esk, "message edit (428)"),
	}}, http.StatusPreconditionRequired)
	limit, err := strconv.Atoi(sc.Server.ConfigValue("message.max_content_bytes"))
	if err != nil {
		sc.T.Errorf("message.max_content_bytes: %v", err)
	}
	big := sc.Reg.New(ClassContent, esk, "message text (413)")
	sc.post(alex, "/threads/"+thread+"/messages", map[string]any{"client_msg_id": newID(), "content_md": big + " " + strings.Repeat("x", limit)}, http.StatusRequestEntityTooLarge)
	// 422: an Idempotency-Key reused with another body.
	key := header("Idempotency-Key", newID())
	first := sc.Reg.New(ClassContent, "", "space name (idempotency)")
	sp2 := id(sc.call(o, req{method: http.MethodPost, path: "/spaces", header: key, body: map[string]any{"name": first}}, created...))
	sc.Reg.Rescope(first, sp2)
	sc.call(o, req{method: http.MethodPost, path: "/spaces", header: key, body: map[string]any{"name": sc.Reg.New(ClassContent, "", "space name (422)")}}, http.StatusUnprocessableEntity)
}

// gatewayOps sends every client gateway op M1 registers: identify, heartbeat, focus,
// typing.start, typing.stop and notification.ack on a connection of Alex, reauth and resume on further ones,
// stats.subscribe and stats.unsubscribe on a connection of the Owner (M6-15), and ack and
// command.autocomplete_result on a connection of the agent Lotse.
func (sc *Scenario) gatewayOps() {
	sc.T.Helper()
	alex := sc.W.People["Alex"]
	thread := sc.W.Threads["Support/Eskalation"]
	g, err := alex.Gateway(sc.Ctx)
	if err != nil {
		sc.T.Errorf("gateway of Alex: %v", err)
		return
	}
	sc.GatewaySent["identify"]++
	for _, f := range []struct {
		op string
		d  any
	}{
		{"heartbeat", map[string]any{"last_seq": 0}},
		{"focus", map[string]any{"thread_ids": []string{thread}}},
		{"typing.start", map[string]any{"thread_id": thread}},
		{"typing.stop", map[string]any{"thread_id": thread}},
		// A nid this connection was never offered changes nothing (13 4.7).
		{"notification.ack", map[string]any{"nid": ids.New().String()}},
	} {
		if err := g.Send(f.op, f.d); err != nil {
			sc.T.Errorf("send %s: %v", f.op, err)
		} else {
			sc.GatewaySent[f.op]++
		}
	}
	if err := g.Reauth(); err != nil {
		sc.T.Errorf("reauth: %v", err)
	} else {
		sc.GatewaySent["reauth"]++
	}
	sc.drain(g, "Alex")
	session := g.Ready.GatewaySessionId.String()
	head := g.Ready.HeadSeq
	g.Close()
	r, err := alex.GatewayResume(sc.Ctx, session, head)
	if err != nil {
		sc.T.Errorf("resume: %v", err)
	} else {
		sc.GatewaySent["resume"]++
		sc.drain(r, "Alex resumed")
		r.Close()
	}
	sc.statsOps()
	lotse := sc.W.Agents["Lotse"]
	a, err := lotse.Gateway(sc.Ctx)
	if err != nil {
		sc.T.Errorf("gateway of Lotse: %v", err)
		return
	}
	if err := a.Send("ack", map[string]any{"seq": a.Ready.HeadSeq}); err != nil {
		sc.T.Errorf("ack: %v", err)
	} else {
		sc.GatewaySent["ack"]++
	}
	// An answer to an unknown autocomplete request: an error frame, the connection stays (M2-17).
	if err := a.Send("command.autocomplete_result", map[string]any{"request_id": newID(), "choices": []any{}}); err != nil {
		sc.T.Errorf("command.autocomplete_result: %v", err)
	} else {
		sc.GatewaySent["command.autocomplete_result"]++
	}
	sc.drainExpecting(a, "Lotse", "command.autocomplete_result")
	// A live-box patch over the gateway (M2-10) on the run of Support/Allgemein; a stale base or
	// an ended run answers an error frame and keeps the connection.
	if runs := items(sc.get(sc.W.Owner, "/threads/"+sc.W.Threads["Support/Allgemein"]+"/runs", ok...)); len(runs) > 0 {
		if err := a.Send("run.update", map[string]any{"run_id": jsonText(runs[0]["id"]), "base_version": runs[0]["version"],
			"ops": []any{map[string]any{"op": "replace", "path": "/status_line", "value": "Reading the export log"}}, "ref": "canary"}); err != nil {
			sc.T.Errorf("run.update: %v", err)
		} else {
			sc.GatewaySent["run.update"]++
		}
	}
	sc.drain(a, "Lotse")
	a.Close()
}

// statsOps subscribes the Owner to the live stream of the instance and ends the subscription
// (M6-15): both ops answer nothing, and a stats.live frame that arrives meanwhile is scanned like
// every other frame.
func (sc *Scenario) statsOps() {
	sc.T.Helper()
	g, err := sc.W.Owner.Gateway(sc.Ctx)
	if err != nil {
		sc.T.Errorf("gateway of the Owner: %v", err)
		return
	}
	for _, op := range []string{"stats.subscribe", "stats.unsubscribe"} {
		if err := g.Send(op, map[string]any{}); err != nil {
			sc.T.Errorf("send %s: %v", op, err)
		} else {
			sc.GatewaySent[op]++
		}
	}
	sc.drain(g, "Owner")
	g.Close()
}

// drain reads the frames of g for a moment; frames to the principal itself are no sink, but a
// close of the server is a failure.
func (sc *Scenario) drain(g *harness.GatewayConn, who string) {
	sc.T.Helper()
	sc.drainExpecting(g, who, "")
}

// drainExpecting is drain that accepts the one error frame of op with code not_found, which an
// answer to an unknown autocomplete request gets (M2-17); "" accepts none.
func (sc *Scenario) drainExpecting(g *harness.GatewayConn, who, op string) {
	sc.T.Helper()
	expected := op != ""
	for {
		ctx, cancel := context.WithTimeout(sc.Ctx, time.Second)
		f, err := g.Next(ctx)
		cancel()
		if err != nil {
			if ctx.Err() == nil {
				sc.T.Errorf("gateway of %s ended: %v", who, err)
			}
			return
		}
		if f.Op == "error" && expected {
			var e struct {
				Op   string `json:"op"`
				Code string `json:"code"`
			}
			if json.Unmarshal(f.D, &e) == nil && e.Op == op && e.Code == "not_found" {
				expected = false
				continue
			}
		}
		if f.Op == "error" || f.Op == "invalid_session" {
			sc.T.Errorf("gateway of %s: %s %s", who, f.Op, clip(f.D))
		}
	}
}
