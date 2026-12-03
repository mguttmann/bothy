// SPDX-License-Identifier: Apache-2.0

package trigger_test

import (
	"reflect"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// fuzzTrigger builds a MessageTrigger from the fuzz input. Every enum has one value outside its
// list, so the fuzzer also reaches the validation.
func fuzzTrigger(origin, chKind, thKind, sw, ops, mention, flags, voice uint8) trigger.MessageTrigger {
	origins := []trigger.Origin{trigger.OriginHuman, trigger.OriginAgent, trigger.OriginApp, trigger.OriginImport, trigger.OriginSystem, "bogus"}
	chKinds := []trigger.ChannelKind{trigger.ChannelText, trigger.ChannelForum, trigger.ChannelDM, "bogus"}
	thKinds := []trigger.ThreadKind{trigger.ThreadMain, trigger.ThreadThread, "bogus"}
	modes := []trigger.VoiceMode{trigger.VoiceOff, trigger.VoiceAgent, trigger.VoiceService, "bogus"}

	tex := texter()
	robot := trigger.AgentFacts{ID: robotID, Active: flags&0x80 == 0, BillingMode: trigger.BillingOrganization}
	if flags&0x40 != 0 {
		robot.BillingMode = trigger.BillingPersonal
	}
	pool := []trigger.AgentFacts{lotse(), tex, assistent(), robot}
	for i := range pool {
		pool[i].VoiceInput = voice&0x10 != 0
	}

	in := trigger.MessageTrigger{
		MessageID: msgM, ThreadID: threadT, ChannelID: channelC,
		Origin:      origins[int(origin)%len(origins)],
		ChannelKind: chKinds[int(chKind)%len(chKinds)],
		ThreadKind:  thKinds[int(thKind)%len(thKinds)],
		Switches: trigger.Switches{
			RequireMention: sw&1 != 0, ThreadRequireMention: sw&2 != 0, FreeResponse: sw&4 != 0,
			AutoThread: sw&8 != 0, AllowMentionedAgents: sw&16 != 0,
		},
		Voice:     flags&2 != 0,
		VoiceMode: modes[int(voice)%len(modes)],
	}
	if ops&1 != 0 {
		in.ThreadOperator = ptr(pool[(ops>>2)&3])
	}
	if ops&2 != 0 {
		in.ChannelOperator = ptr(pool[(ops>>4)&3])
	}
	for i := range pool {
		if mention&(1<<i) != 0 {
			in.Mentioned = append(in.Mentioned, pool[i])
		}
	}
	if mention&0x10 != 0 && len(in.Mentioned) > 0 {
		in.Mentioned = append(in.Mentioned, in.Mentioned[0])
	}
	if flags&4 != 0 {
		in.ActiveRun = &trigger.ActiveRun{RunID: runR, AgentID: pool[(flags>>3)&3].ID}
	}
	return in
}

// cloneTrigger deep-copies a MessageTrigger, so the fuzz test can see a mutated input.
func cloneTrigger(in trigger.MessageTrigger) trigger.MessageTrigger {
	out := in
	if in.ThreadOperator != nil {
		out.ThreadOperator = ptr(*in.ThreadOperator)
	}
	if in.ChannelOperator != nil {
		out.ChannelOperator = ptr(*in.ChannelOperator)
	}
	if in.ActiveRun != nil {
		r := *in.ActiveRun
		out.ActiveRun = &r
	}
	out.Mentioned = append([]trigger.AgentFacts(nil), in.Mentioned...)
	return out
}

// FuzzDecide checks the invariants of Decide and Settle over generated inputs. The seed corpus
// mirrors the table cases (operator, guest, auto thread, active runs, voice, non-human origin).
func FuzzDecide(f *testing.F) {
	// origin, channel kind, thread kind, switches, operators, mentions, flags, voice
	seeds := [][8]uint8{
		{0, 0, 0, 0x09, 0x02, 0x01, 0x01, 0},    // main, operator mentioned, auto thread
		{0, 0, 1, 0x00, 0x03, 0x00, 0x01, 0},    // thread, operator without mention
		{0, 0, 1, 0x10, 0x03, 0x02, 0x21, 0},    // thread, eligible guest
		{0, 0, 1, 0x10, 0x03, 0x04, 0x01, 0},    // personal guest
		{0, 0, 1, 0x00, 0x03, 0x03, 0x01, 0},    // two agents
		{0, 0, 1, 0x10, 0x03, 0x02, 0x25, 0},    // guest during the operator's run
		{0, 0, 1, 0x00, 0x03, 0x00, 0x05, 0},    // operator follow-up
		{0, 0, 1, 0x00, 0x03, 0x00, 0x03, 0x11}, // voice, agent mode, voice_input
		{0, 0, 1, 0x00, 0x03, 0x00, 0x03, 0},    // voice, off
		{1, 0, 0, 0x04, 0x02, 0x01, 0x01, 0},    // agent origin, free response
		{2, 0, 0, 0x04, 0x02, 0x00, 0x01, 0},    // app origin, free response
		{0, 2, 0, 0x04, 0x00, 0x01, 0x01, 0},    // DM
		{0, 0, 0, 0x04, 0x00, 0x00, 0x00, 0},    // free response, no trigger right
		{5, 3, 2, 0x1f, 0xff, 0x1f, 0xff, 3},    // invalid enums
	}
	for _, s := range seeds {
		f.Add(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7])
	}
	codes := map[trigger.Reason]bool{}
	for _, c := range []trigger.Reason{
		trigger.ReasonMultipleAgentsMentioned, trigger.ReasonAgentNotAllowedHere, trigger.ReasonNoTriggerRight,
		trigger.ReasonRunActiveOtherAgent, trigger.ReasonAgentDisabled, trigger.ReasonBillingModePersonalNotHolder,
		trigger.ReasonProjectNotReady, trigger.ReasonVoiceUnsupported, trigger.ReasonRunActive,
	} {
		codes[c] = true
	}
	f.Fuzz(func(t *testing.T, origin, chKind, thKind, sw, ops, mention, flags, voice uint8) {
		in := fuzzTrigger(origin, chKind, thKind, sw, ops, mention, flags, voice)
		orig := cloneTrigger(in)
		d, err := trigger.Decide(in)
		if !reflect.DeepEqual(in, orig) {
			t.Fatalf("Decide mutated its input")
		}
		if err != nil {
			if d != (trigger.Decision{}) {
				t.Fatalf("error with a non-zero decision %+v", d)
			}
			return
		}
		d2, err2 := trigger.Decide(cloneTrigger(orig))
		if err2 != nil || !reflect.DeepEqual(d, d2) {
			t.Fatalf("Decide is not deterministic: %+v vs %+v (%v)", d, d2, err2)
		}

		if (in.Origin != trigger.OriginHuman || in.ChannelKind == trigger.ChannelDM) && d.Outcome != trigger.OutcomeNone {
			t.Fatalf("non-human or DM triggered: %+v", d)
		}
		if (d.Reason != "") != (d.Outcome == trigger.OutcomeReject) {
			t.Fatalf("reason without reject or reject without reason: %+v", d)
		}
		if d.Reason != "" && !codes[d.Reason] {
			t.Fatalf("reason %q is not a code of 09 3.5", d.Reason)
		}
		switch d.Outcome {
		case trigger.OutcomeInvoke, trigger.OutcomeFollowUp:
			if d.Check == trigger.CheckNone || d.Agent == nil {
				t.Fatalf("%v without check or candidate: %+v", d.Outcome, d)
			}
			op := in.ChannelOperator
			if in.ThreadKind == trigger.ThreadThread {
				op = in.ThreadOperator
			}
			isOp := op != nil && op.ID == d.Agent.ID
			onlyMentioned := len(in.Mentioned) > 0
			for _, m := range in.Mentioned {
				if m.ID != d.Agent.ID {
					onlyMentioned = false
				}
			}
			if !isOp && !onlyMentioned {
				t.Fatalf("candidate %v is neither the operator nor the only mention", d.Agent.ID)
			}
			if d.Guest && (d.Agent.BillingMode != trigger.BillingOrganization || !in.Switches.AllowMentionedAgents || isOp) {
				t.Fatalf("guest breaks the guest rule: %+v", d)
			}
		case trigger.OutcomeNone, trigger.OutcomeReject:
			if d.Check != trigger.CheckNone || d.Agent != nil {
				t.Fatalf("%v with a check or candidate: %+v", d.Outcome, d)
			}
		case trigger.OutcomeControl:
			t.Fatalf("Decide gave outcome %v", d.Outcome)
		default:
			t.Fatalf("Decide gave outcome %v", d.Outcome)
		}
		if d.NewThread != nil && (in.ThreadKind != trigger.ThreadMain || !in.Switches.AutoThread) {
			t.Fatalf("new thread outside the main thread with auto_thread: %+v", d)
		}
		if d.Outcome == trigger.OutcomeFollowUp && (in.ActiveRun == nil || in.ActiveRun.AgentID != d.Agent.ID || d.RunID != in.ActiveRun.RunID) {
			t.Fatalf("follow-up to a run that is not the candidate's: %+v", d)
		}
		for _, deny := range []string{"agent_not_reachable", "no_grant", "level_insufficient", "project_not_ready"} {
			s, err := trigger.Settle(d, trigger.Verdict{Reason: deny})
			if err != nil {
				t.Fatalf("Settle: %v", err)
			}
			if s.State == trigger.TriggerStateReceived || s.Accepted {
				t.Fatalf("a denial was accepted: %+v", s)
			}
		}
	})
}
