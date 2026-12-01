// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"encoding/json"
	"slices"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/presence"
	"github.com/OWNER/bothy/services/server/internal/notify/app"
	"github.com/OWNER/bothy/services/server/internal/notify/domain"
)

// fallbackAfter is the fixture value of notify.fallback_push_after, not its default.
const fallbackAfter = 5 * time.Second

// connectedPhone gives Alex's phone a live connection that does not focus the thread and
// returns its registration.
func connectedPhone(w *pushWorld) ids.ID {
	phone := w.devices[w.alex][0].ID
	w.conns[w.alex] = []presence.Connection{{DeviceID: phone, Focus: []ids.ID{}}}
	return w.regs[w.alex][0].ID
}

// TestFallback_GatewayJobCarriesRegistrations (13 4.7): a mention to Alex, whose phone is
// connected, goes over the gateway with the phone's registration for the fallback push; with
// notify.fallback_push_after zero, and for a plain message, the job carries none.
func TestFallback_GatewayJobCarriesRegistrations(t *testing.T) {
	t.Parallel()
	cases := []struct {
		name     string
		after    time.Duration
		mentions bool
		want     bool
	}{
		{"mention", fallbackAfter, true, true},
		{"fallback off", 0, true, false},
		{"message stays at most once", fallbackAfter, false, false},
	}
	for _, c := range cases {
		w, _ := liveWorld(t)
		w.cfg.FallbackPushAfter = c.after
		w.levels[w.alex] = domain.LevelAll
		reg := connectedPhone(w)
		m := msg{thread: w.thread, channel: w.channel, author: w.sam, seq: 4}
		if c.mentions {
			m.mentions = []ids.ID{w.alex}
		}
		w.mustHandle(w.messageEvent(nextSeq(), m))
		var alexPushes int
		for _, p := range w.sched.sends {
			if p.job.RecipientID == w.alex {
				alexPushes++
			}
		}
		if len(w.sched.gateways) != 1 || w.sched.gateways[0].RecipientID != w.alex || alexPushes != 0 {
			t.Fatalf("%s: %d gateway jobs, %d pushes to Alex; want one gateway job", c.name, len(w.sched.gateways), alexPushes)
		}
		got := w.sched.gateways[0].Fallback
		if c.want != slices.Equal(got, []ids.ID{reg}) || !c.want && len(got) != 0 {
			t.Errorf("%s: fallback registrations %v", c.name, got)
		}
	}
}

// fallbackPayload returns the payload members of the published hint i.
func fallbackPayload(t *testing.T, w *pushWorld, i int) map[string]any {
	t.Helper()
	b, err := json.Marshal(w.publisher.events[i].Payload)
	if err != nil {
		t.Fatal(err)
	}
	strictPayload(t, b)
	var m map[string]any
	if err := json.Unmarshal(b, &m); err != nil {
		t.Fatal(err)
	}
	return m
}

// TestGatewaySend_SchedulesFallback (13 4.7): a gateway job with fallback registrations asks for
// an acknowledgement and inserts notify.fallback_push with the same hint, due
// notify.fallback_push_after after the send, once however often the job runs; a job without
// registrations, or with the key zero, asks for nothing; a skipped job inserts nothing.
func TestGatewaySend_SchedulesFallback(t *testing.T) {
	t.Parallel()
	w, _ := liveWorld(t)
	w.cfg.FallbackPushAfter = fallbackAfter
	reg := ids.New()
	job := gatewayJob(w)
	job.Kind, job.Quiet, job.Fallback = domain.KindMention, true, []ids.ID{reg}
	w.clock.Advance(time.Second)
	sent := w.clock.Now()
	for range 2 {
		if err := w.push().GatewaySend(context.Background(), job); err != nil {
			t.Fatal(err)
		}
	}
	if len(w.sched.fallbacks) != 1 {
		t.Fatalf("%d fallback jobs, want 1", len(w.sched.fallbacks))
	}
	f := w.sched.fallbacks[0]
	want := app.FallbackJob{NotificationID: job.NotificationID, RecipientID: w.alex, ThreadID: w.thread, MessageID: job.MessageID,
		Kind: domain.KindMention, Quiet: true, Count: 1, DueAt: job.DueAt, Registrations: []ids.ID{reg}}
	if !f.at.Equal(sent.Add(fallbackAfter)) || f.job.NotificationID != want.NotificationID || f.job.Kind != want.Kind ||
		!f.job.DueAt.Equal(want.DueAt) || !slices.Equal(f.job.Registrations, want.Registrations) || !f.job.Quiet ||
		f.job.MessageID != want.MessageID || f.job.ThreadID != want.ThreadID {
		t.Fatalf("fallback %+v at %v, want %+v at %v", f.job, f.at, want, sent.Add(fallbackAfter))
	}
	if p := fallbackPayload(t, w, 0); p["ack_requested"] != true {
		t.Fatalf("payload %v without ack_requested", p)
	}

	plain := gatewayJob(w)
	if err := w.push().GatewaySend(context.Background(), plain); err != nil {
		t.Fatal(err)
	}
	if _, ok := fallbackPayload(t, w, 2)["ack_requested"]; ok || len(w.sched.fallbacks) != 1 {
		t.Fatalf("a job without registrations asked for an acknowledgement or scheduled a fallback")
	}

	off, _ := liveWorld(t)
	offJob := gatewayJob(off)
	offJob.Kind, offJob.Fallback = domain.KindDM, []ids.ID{reg}
	if err := off.push().GatewaySend(context.Background(), offJob); err != nil {
		t.Fatal(err)
	}
	if _, ok := fallbackPayload(t, off, 0)["ack_requested"]; ok || len(off.sched.fallbacks) != 0 {
		t.Fatal("notify.fallback_push_after zero still asked for an acknowledgement")
	}

	old, _ := liveWorld(t)
	old.cfg.FallbackPushAfter = fallbackAfter
	oldJob := gatewayJob(old)
	oldJob.Kind, oldJob.Fallback = domain.KindMention, []ids.ID{reg}
	old.clock.Advance(old.cfg.MaxAge + time.Second)
	if err := old.push().GatewaySend(context.Background(), oldJob); err != nil {
		t.Fatal(err)
	}
	if len(old.sched.fallbacks) != 0 || len(old.publisher.events) != 0 {
		t.Fatal("an expired gateway job scheduled a fallback")
	}
}

// fallbackJob returns the fallback push of a mention to Alex's phone, due at the world's now.
func fallbackJob(w *pushWorld) app.FallbackJob {
	return app.FallbackJob{NotificationID: ids.New(), RecipientID: w.alex, ThreadID: w.thread, MessageID: ids.New(),
		Kind: domain.KindMention, Count: 1, DueAt: w.clock.Now(), Registrations: []ids.ID{w.regs[w.alex][0].ID}}
}

// TestFallback_PushUnlessAcknowledged (13 4.7): without an acknowledgement the job inserts one
// notify.push_send per registration with the hint's nid, kind, pointers and t0; after an
// acknowledgement of the nid by Alex it inserts nothing, and an acknowledgement of the same nid
// by another person changes nothing; a job older than push.max_age counts expired and sends
// nothing.
func TestFallback_PushUnlessAcknowledged(t *testing.T) {
	t.Parallel()
	w, _ := liveWorld(t)
	extra := ids.New()
	job := fallbackJob(w)
	job.Registrations = append(job.Registrations, extra)
	w.clock.Advance(fallbackAfter)
	if err := w.push().Fallback(context.Background(), job); err != nil {
		t.Fatal(err)
	}
	if len(w.sched.sends) != 2 {
		t.Fatalf("%d pushes, want one per registration", len(w.sched.sends))
	}
	for i, s := range w.sched.sends {
		j := s.job
		if j.NotificationID != job.NotificationID || j.RegistrationID != job.Registrations[i] || j.RecipientID != w.alex ||
			j.ThreadID != job.ThreadID || j.MessageID != job.MessageID || j.Kind != domain.KindMention || j.Count != 1 ||
			!j.DueAt.Equal(job.DueAt) || j.Attempt != 1 || j.ReleaseSeq != 0 || !s.at.IsZero() {
			t.Errorf("push %d: %+v at %v", i, j, s.at)
		}
	}

	acked, _ := liveWorld(t)
	ackedJob := fallbackJob(acked)
	if err := acked.push().Acknowledge(context.Background(), acked.sam, ackedJob.NotificationID); err != nil {
		t.Fatal(err)
	}
	if err := acked.push().Fallback(context.Background(), ackedJob); err != nil {
		t.Fatal(err)
	}
	if len(acked.sched.sends) != 1 {
		t.Fatalf("Sam's acknowledgement of Alex's hint stopped the push: %d pushes", len(acked.sched.sends))
	}
	for range 2 {
		if err := acked.push().Acknowledge(context.Background(), acked.alex, ackedJob.NotificationID); err != nil {
			t.Fatal(err)
		}
	}
	until := acked.sched.acks[[2]ids.ID{ackedJob.NotificationID, acked.alex}]
	if !until.Equal(acked.clock.Now().Add(acked.cfg.MaxAge)) {
		t.Errorf("the acknowledgement is pending until %v, want now + push.max_age", until)
	}
	if err := acked.push().Fallback(context.Background(), ackedJob); err != nil {
		t.Fatal(err)
	}
	if len(acked.sched.sends) != 1 || len(acked.skips) != 0 {
		t.Fatalf("an acknowledged hint was pushed: %d pushes, skips %v", len(acked.sched.sends), acked.skips)
	}

	old, _ := liveWorld(t)
	oldJob := fallbackJob(old)
	old.clock.Advance(old.cfg.MaxAge + time.Second)
	if err := old.push().Fallback(context.Background(), oldJob); err != nil {
		t.Fatal(err)
	}
	if len(old.sched.sends) != 0 || !slices.Equal(old.skips, []string{"expired"}) {
		t.Fatalf("expired fallback: %d pushes, skips %v", len(old.sched.sends), old.skips)
	}
}

// TestNewPush_FallbackBounds: notify.fallback_push_after must not be negative and must stay
// below push.max_age, or every fallback push would be dropped as expired (13 4.7).
func TestNewPush_FallbackBounds(t *testing.T) {
	t.Parallel()
	for after, ok := range map[time.Duration]bool{0: true, fallbackAfter: true, -time.Second: false, time.Hour: false} {
		w := newPushWorld(t)
		w.cfg.FallbackPushAfter = after
		if _, err := w.newPush(nil); (err == nil) != ok {
			t.Errorf("after %v: error %v, want accepted %v", after, err, ok)
		}
	}
}
