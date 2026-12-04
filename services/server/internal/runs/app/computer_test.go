// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/kernel/eventlog"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/messaging"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// TestComputerFacts_TeamRunReadsItsInput: SR13 needs the origin and author of the input of a team
// run (the copy of the owner's message in the member's work thread), like those of a message run
// (owner ruling of 2026-12-04).
func TestComputerFacts_TeamRunReadsItsInput(t *testing.T) {
	w := newWorld(t)
	for _, kind := range []string{"message", "team"} {
		msg := ids.New()
		w.msgFacts.mu.Lock()
		w.msgFacts.m[msg] = messaging.TriggerMessage{ID: msg, ThreadID: w.thread, ChannelID: w.channel, Origin: "human", Kind: "text",
			Author: messaging.PrincipalRef{ID: w.alex, Kind: "user", Handle: "alex", DisplayName: "Alex"}}
		w.msgFacts.mu.Unlock()
		r := app.RunRow{ID: ids.New(), ThreadID: w.thread, AgentID: ids.New(), TriggerKind: kind, TriggeringMessageID: msg, TriggeredBy: w.alex,
			State: lifecycle.StateRunning, Version: 1, BillingModeExpected: "organization"}
		w.repo.mu.Lock()
		w.repo.runs = append(w.repo.runs, r)
		w.repo.mu.Unlock()
		f, found, err := w.svc.ComputerFacts(context.Background(), r.ID)
		if err != nil || !found {
			t.Fatalf("%s: found %v err %v", kind, found, err)
		}
		if f.TriggerKind != kind || f.TriggerOrigin != "human" || f.TriggerAuthorID != w.alex {
			t.Fatalf("%s: facts %+v, want origin human and author Alex", kind, f)
		}
	}
}

// TestComputerFacts_MemberFollowupOfATeamRunFails: a follow-up of a team run whose input is another
// member's reply (team_inputs.source member) is an agent's input; the facts carry it as a feeder
// without a person, so SR13 item 5 refuses the run (red team finding of 2026-12-04). A follow-up
// that copies the owner's own message adds no such row.
func TestComputerFacts_MemberFollowupOfATeamRunFails(t *testing.T) {
	w := newTeamWorld(t, defaultTeamConfig())
	trigger := ids.New()
	w.msgFacts.mu.Lock()
	w.msgFacts.m[trigger] = messaging.TriggerMessage{ID: trigger, ThreadID: w.thread, ChannelID: w.channel, Origin: "human", Kind: "text",
		Author: messaging.PrincipalRef{ID: w.alex, Kind: "user", Handle: "alex", DisplayName: "Alex"}}
	w.msgFacts.mu.Unlock()
	r := app.RunRow{ID: ids.New(), ThreadID: w.thread, AgentID: ids.New(), TriggerKind: "team", TriggeringMessageID: trigger, TriggeredBy: w.alex,
		State: lifecycle.StateRunning, Version: 1, BillingModeExpected: "organization"}
	w.repo.mu.Lock()
	w.repo.runs = append(w.repo.runs, r)
	w.repo.mu.Unlock()
	nullFeeders := func() int {
		f, found, err := w.svc.ComputerFacts(context.Background(), r.ID)
		if err != nil || !found {
			t.Fatalf("found %v err %v", found, err)
		}
		n := 0
		for _, fd := range f.Feeders {
			if fd.PrincipalID.IsZero() {
				n++
			}
		}
		return n
	}
	addFollowup := func(source string) {
		msg := ids.New()
		w.trepo.mu.Lock()
		w.trepo.inputs[msg] = app.TeamInputRow{MessageID: msg, MemberID: ids.New(), SourceMessageID: ids.New(), Source: source, AuthorityID: w.alex}
		w.trepo.mu.Unlock()
		w.fus.mu.Lock()
		w.fus.rows = append(w.fus.rows, app.FollowupRow{RunID: r.ID, MessageID: msg, State: lifecycle.FollowupDelivered})
		w.fus.mu.Unlock()
	}
	addFollowup("owner")
	if n := nullFeeders(); n != 0 {
		t.Fatalf("owner follow-up: %d feeders without a person, want 0", n)
	}
	addFollowup("member")
	if n := nullFeeders(); n != 1 {
		t.Fatalf("member follow-up: %d feeders without a person, want 1", n)
	}
}

// holdingSessions is a computer module whose every run holds a computer session.
type holdingSessions struct{}

func (holdingSessions) OnComputerRunEnded(context.Context, ids.ID) (bool, error) { return false, nil }
func (holdingSessions) RunHoldsComputerSession(context.Context, ids.ID) (bool, error) {
	return true, nil
}

// TestTeam_MemberFollowupWaitsWhileTheRunHoldsAComputerSession: another member's reply is an
// agent's input, so it stays queued while the run holds a computer session, although run_feeders
// records it with the sponsor (07 SR13 item 5, red team finding of 2026-12-04).
func TestTeam_MemberFollowupWaitsWhileTheRunHoldsAComputerSession(t *testing.T) {
	t.Parallel()
	w := newTeamWorld(t, defaultTeamConfig())
	if err := w.svc.BindTokens(newInvEnv(t).svc); err != nil {
		t.Fatal(err)
	}
	w.svc.BindComputer(holdingSessions{})
	w.setUp()
	// A waiting run gets agent.followup in every mode, unless SR13 holds the input back.
	w.repo.mu.Lock()
	w.repo.runs = append(w.repo.runs, app.RunRow{ID: ids.New(), ThreadID: w.reviewWork, AgentID: w.texter, TriggerKind: "team",
		TriggeredBy: w.alex, State: lifecycle.StateWaitingInput, Version: 1})
	w.repo.mu.Unlock()
	followups := func() int {
		n := 0
		for _, c := range w.j.list() {
			if ev, ok := c.arg.(eventlog.Event); ok && c.what == "event" && ev.Type == "agent.followup" {
				n++
			}
		}
		return n
	}
	before := followups()
	w.input(w.reply(w.coding, "@review open the desktop"))
	if in := w.tmsgs.copiesInto(w.reviewWork); len(in) != 1 {
		t.Fatalf("inputs %+v", in)
	}
	if followups() != before {
		t.Fatal("a member's reply reached a run that holds a computer session")
	}
}
