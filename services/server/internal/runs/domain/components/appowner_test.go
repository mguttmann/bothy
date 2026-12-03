// SPDX-License-Identifier: Apache-2.0

package components_test

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/components"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
)

// TestAppCommandTargetThread (M2-25 design note 5 b): the given thread, else the main thread of a
// text channel, else none in a forum; never an auto thread.
func TestAppCommandTargetThread(t *testing.T) {
	t.Parallel()
	given, main := ids.New(), ids.New()
	if got := components.AppCommandTarget(given, "text", main); got != given {
		t.Errorf("given thread: %v", got)
	}
	if got := components.AppCommandTarget(given, "forum", ids.ID{}); got != given {
		t.Errorf("given thread in a forum: %v", got)
	}
	if got := components.AppCommandTarget(ids.ID{}, "text", main); got != main {
		t.Errorf("text channel: %v", got)
	}
	if got := components.AppCommandTarget(ids.ID{}, "forum", ids.ID{}); !got.IsZero() {
		t.Errorf("forum without thread: %v", got)
	}
}

// TestInteractionStateAfterOutcome (M2-25 design note 8): only from dispatched; answered gives
// acknowledged, deferred keeps dispatched, every failure gives failed; any other state stays.
func TestInteractionStateAfterOutcome(t *testing.T) {
	t.Parallel()
	cases := []struct {
		name, from string
		o          components.AppOutcomeFacts
		to         string
		change     bool
	}{
		{"answered", "dispatched", components.AppOutcomeFacts{Answered: true}, "acknowledged", true},
		{"deferred", "dispatched", components.AppOutcomeFacts{Deferred: true}, "dispatched", false},
		{"failure", "dispatched", components.AppOutcomeFacts{}, "failed", true},
		{"received", "received", components.AppOutcomeFacts{Answered: true}, "received", false},
		{"acknowledged by the app", "acknowledged", components.AppOutcomeFacts{}, "acknowledged", false},
		{"rejected by the app", "rejected", components.AppOutcomeFacts{Answered: true}, "rejected", false},
		{"failed", "failed", components.AppOutcomeFacts{Answered: true}, "failed", false},
	}
	for _, c := range cases {
		to, change := components.InteractionStateAfterOutcome(c.from, c.o)
		if to != c.to || change != c.change {
			t.Errorf("%s: %s %v, want %s %v", c.name, to, change, c.to, c.change)
		}
	}
}

// TestAppCommandPayload (M2-25 design note 13): the payload of an app command validates against
// CommandInvokedPayload, has no run_id and no null, keeps control as stored and leaves thread_id
// out without a target thread.
func TestAppCommandPayload(t *testing.T) {
	t.Parallel()
	in := components.AppCommandInvokedInput{
		InvocationID: ids.New(), CommandID: ids.New(), CommandName: "ticket", ChannelID: ids.New(), ThreadID: ids.New(), InvokedBy: refOf(),
		Options: []token.OptionValue{{Name: "title", Value: "Printer"}},
	}
	for _, control := range []bool{false, true} {
		in.Control = control
		p, err := components.AppCommandInvokedPayload(in)
		if err != nil {
			t.Fatal(err)
		}
		validateAgainst(t, "CommandInvokedPayload", p)
		var m map[string]any
		if err := json.Unmarshal(p, &m); err != nil {
			t.Fatal(err)
		}
		if _, ok := m["run_id"]; ok || m["control"] != control || testkit.HasJSONNull(p) {
			t.Fatalf("payload %s", p)
		}
	}
	in.ThreadID = ids.ID{}
	p, err := components.AppCommandInvokedPayload(in)
	if err != nil {
		t.Fatal(err)
	}
	validateAgainst(t, "CommandInvokedPayload", p)
	if strings.Contains(string(p), "thread_id") {
		t.Fatalf("payload without target thread %s", p)
	}
	in.CommandName = ""
	if _, err := components.AppCommandInvokedPayload(in); err == nil {
		t.Fatal("empty name accepted")
	}
}
