// SPDX-License-Identifier: Apache-2.0

package token_test

import (
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
)

// TestStartVerdict covers every branch of StartVerdict (brief M2-09 note 3b) in the order of
// first match.
func TestStartVerdict(t *testing.T) {
	t.Parallel()
	now := time.Date(2026, 3, 1, 12, 0, 0, 0, time.UTC)
	leeway := 30 * time.Second
	current, started, older := ids.New(), ids.New(), ids.New()
	fresh := token.Claims{JTI: current, ExpiresAt: now.Add(time.Minute)}
	type row struct {
		name   string
		claims token.Claims
		run    token.RunTokenState
		op     token.StartOp
		now    time.Time
		want   token.StartCheck
	}
	rows := []row{
		{"replay after expiry", token.Claims{JTI: started, ExpiresAt: now.Add(-time.Hour)},
			token.RunTokenState{State: lifecycle.StateRunning, InvocationJTI: started, StartedJTI: started}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextReplay}},
		{"replay of a resume token", token.Claims{JTI: started, ExpiresAt: now.Add(time.Minute)},
			token.RunTokenState{State: lifecycle.StateRunning, InvocationJTI: current, StartedJTI: started}, token.StartOpResume, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextReplay}},
		{"consumed in waiting_input", token.Claims{JTI: started, ExpiresAt: now.Add(time.Minute)},
			token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: started, StartedJTI: started}, token.StartOpResume, now,
			token.StartCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"superseded by a newer delivery", token.Claims{JTI: older, ExpiresAt: now.Add(time.Minute)},
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"superseded beats expired", token.Claims{JTI: older, ExpiresAt: now.Add(-time.Hour)},
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"exactly at exp plus leeway still valid", token.Claims{JTI: current, ExpiresAt: now.Add(-leeway)},
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextTransition, ModeFacts: true}},
		{"one second after exp plus leeway expired", token.Claims{JTI: current, ExpiresAt: now.Add(-leeway - time.Second)},
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictExpired, Next: token.NextDeny}},
		{"expired beats the endpoint mismatch", token.Claims{JTI: current, ExpiresAt: now.Add(-time.Hour)},
			token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: current}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictExpired, Next: token.NextDeny}},
		{"start on waiting_input", fresh,
			token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: current, StartedJTI: started}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextInvalidTransition}},
		{"resume on queued", fresh,
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current}, token.StartOpResume, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextInvalidTransition}},
		{"start valid", fresh,
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextTransition, ModeFacts: true}},
		{"start valid after a renewal", fresh,
			token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current, RenewedFromJTI: older}, token.StartOpStart, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextTransition, ModeFacts: true}},
		{"resume valid", fresh,
			token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: current, StartedJTI: started}, token.StartOpResume, now,
			token.StartCheck{Verdict: token.VerdictValid, Next: token.NextTransition, ModeFacts: true}},
	}
	// already_started for running and every end state, with the current token, an older one and
	// an expired one: state is checked before currency and expiry.
	for _, st := range []lifecycle.State{lifecycle.StateRunning, lifecycle.StateCompleted, lifecycle.StateFailed, lifecycle.StateCancelled} {
		for _, op := range []token.StartOp{token.StartOpStart, token.StartOpResume} {
			rows = append(rows,
				row{"already started " + string(st), token.Claims{JTI: older, ExpiresAt: now.Add(-time.Hour)},
					token.RunTokenState{State: st, InvocationJTI: current, StartedJTI: started}, op, now,
					token.StartCheck{Verdict: token.VerdictValid, Next: token.NextAlreadyStarted}},
				row{"already started never started " + string(st), fresh,
					token.RunTokenState{State: st, InvocationJTI: current}, op, now,
					token.StartCheck{Verdict: token.VerdictValid, Next: token.NextAlreadyStarted}})
		}
	}
	// The started jti on an ended run is no replay: only running replays.
	rows = append(rows, row{"started jti on an ended run", token.Claims{JTI: started, ExpiresAt: now.Add(time.Minute)},
		token.RunTokenState{State: lifecycle.StateCompleted, InvocationJTI: started, StartedJTI: started}, token.StartOpStart, now,
		token.StartCheck{Verdict: token.VerdictValid, Next: token.NextAlreadyStarted}})
	for _, r := range rows {
		if got := token.StartVerdict(r.claims, r.run, r.op, r.now, leeway); got != r.want {
			t.Errorf("%s: got %+v, want %+v", r.name, got, r.want)
		}
	}
}

// TestStartVerdict_ZeroStartedJTI: a run never started has a zero started_jti (NULL); a token
// without a jti never matches it as a replay.
func TestStartVerdict_ZeroStartedJTI(t *testing.T) {
	t.Parallel()
	now := time.Date(2026, 3, 1, 12, 0, 0, 0, time.UTC)
	got := token.StartVerdict(token.Claims{ExpiresAt: now.Add(time.Minute)},
		token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: ids.New()}, token.StartOpResume, now, 0)
	if want := (token.StartCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}); got != want {
		t.Fatalf("got %+v, want %+v", got, want)
	}
}

// TestRenewVerdict covers steps 2 and 3 of 09 4.5.1 (brief M2-09 note 4b).
func TestRenewVerdict(t *testing.T) {
	t.Parallel()
	current, from, started, other := ids.New(), ids.New(), ids.New(), ids.New()
	rows := []struct {
		name string
		jti  ids.ID
		run  token.RunTokenState
		want token.RenewCheck
	}{
		{"current", current, token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current},
			token.RenewCheck{Verdict: token.VerdictValid, Next: token.NextTransition, WasCurrent: true}},
		{"current after a renewal", current, token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current, RenewedFromJTI: from},
			token.RenewCheck{Verdict: token.VerdictValid, Next: token.NextTransition, WasCurrent: true}},
		{"current in waiting_input", current, token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: current, StartedJTI: started},
			token.RenewCheck{Verdict: token.VerdictValid, Next: token.NextTransition, WasCurrent: true}},
		{"renewed from", from, token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current, RenewedFromJTI: from},
			token.RenewCheck{Verdict: token.VerdictValid, Next: token.NextTransition}},
		{"consumed", started, token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: started, StartedJTI: started},
			token.RenewCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"consumed renewed-from", from, token.RunTokenState{State: lifecycle.StateWaitingInput, InvocationJTI: current, RenewedFromJTI: from, StartedJTI: from},
			token.RenewCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"replaced", other, token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current, RenewedFromJTI: from},
			token.RenewCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"replaced without renewal", other, token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current},
			token.RenewCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"zero jti never matches a NULL renewed_from_jti", ids.ID{}, token.RunTokenState{State: lifecycle.StateQueued, InvocationJTI: current},
			token.RenewCheck{Verdict: token.VerdictSuperseded, Next: token.NextDeny}},
		{"running before a replaced jti", other, token.RunTokenState{State: lifecycle.StateRunning, InvocationJTI: current, StartedJTI: started},
			token.RenewCheck{Verdict: token.VerdictValid, Next: token.NextAlreadyStarted}},
	}
	for _, st := range []lifecycle.State{lifecycle.StateCompleted, lifecycle.StateFailed, lifecycle.StateCancelled} {
		rows = append(rows, struct {
			name string
			jti  ids.ID
			run  token.RunTokenState
			want token.RenewCheck
		}{"ended " + string(st), current, token.RunTokenState{State: st, InvocationJTI: current},
			token.RenewCheck{Verdict: token.VerdictValid, Next: token.NextAlreadyStarted}})
	}
	for _, r := range rows {
		// The expiry is never checked here: an expired token gives the same answer.
		got := token.RenewVerdict(token.Claims{JTI: r.jti, ExpiresAt: time.Unix(0, 0)}, r.run)
		if got != r.want {
			t.Errorf("%s: got %+v, want %+v", r.name, got, r.want)
		}
	}
}
