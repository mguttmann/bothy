// SPDX-License-Identifier: Apache-2.0

package wake_test

import (
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/wake"
)

var wakeLim = wake.Limits{LabelMaxChars: 10, TextMaxBytes: 64, MinDelay: time.Minute, MaxWait: 7 * 24 * time.Hour}

// pointers returns the field pointers of a validation error.
func pointers(t *testing.T, err error) []string {
	t.Helper()
	e, ok := errs.As(err)
	if !ok || e.Code != errs.CodeValidationFailed {
		t.Fatalf("want validation_failed, got %v", err)
	}
	var out []string
	for _, f := range e.Fields {
		out = append(out, f.Pointer+" "+f.Code)
	}
	return out
}

// TestCheckWakeRequest: every field rule of run.wake.create is its own 400 with its pointer (06
// R-API-30); a valid request of each kind passes.
func TestCheckWakeRequest(t *testing.T) {
	t.Parallel()
	ok := []wake.Request{
		{Kind: wake.WakeAt, Reason: wake.WakeReasonAgent, Label: "CI of #12"},
		{Kind: wake.WakePRChecks, Reason: wake.WakeReasonAgent, Condition: wake.Condition{Repository: "example/app", Number: 12, HeadCommit: "abc1234"}},
		{Kind: wake.WakeCommand, Reason: wake.WakeReasonAgent, Condition: wake.Condition{CommandLine: "test -f done\n\techo ok"}},
		{Kind: wake.WakeAt, Reason: wake.WakeReasonUsageLimit, Outage: 1},
	}
	for _, r := range ok {
		if err := wake.CheckWakeRequest(r, wakeLim); err != nil {
			t.Errorf("%+v: %v", r, err)
		}
	}
	bad := []struct {
		r    wake.Request
		want string
	}{
		{wake.Request{Kind: "timer", Reason: wake.WakeReasonAgent}, "/kind invalid"},
		{wake.Request{Kind: wake.WakeAt, Reason: wake.WakeReasonRecovery}, "/reason not_allowed"},
		{wake.Request{Kind: wake.WakeAt, Reason: "boredom"}, "/reason invalid"},
		{wake.Request{Kind: wake.WakeAt, Reason: wake.WakeReasonAgent, Outage: 2}, "/outage not_allowed"},
		{wake.Request{Kind: wake.WakeAt, Reason: wake.WakeReasonUsageLimit}, "/outage required"},
		{wake.Request{Kind: wake.WakeCommand, Reason: wake.WakeReasonUsageLimit, Outage: 1,
			Condition: wake.Condition{CommandLine: "true"}}, "/kind not_allowed"},
		{wake.Request{Kind: wake.WakeAt, Reason: wake.WakeReasonAgent, Label: "eleven char"}, "/label too_long"},
		{wake.Request{Kind: wake.WakeAt, Reason: wake.WakeReasonAgent, Label: "a\u202eb"}, "/label invalid"},
		{wake.Request{Kind: wake.WakePRChecks, Reason: wake.WakeReasonAgent, Condition: wake.Condition{Repository: "app", Number: 1}},
			"/condition/repository invalid"},
		{wake.Request{Kind: wake.WakePRChecks, Reason: wake.WakeReasonAgent, Condition: wake.Condition{Repository: "a/b"}},
			"/condition/number invalid"},
		{wake.Request{Kind: wake.WakePRChecks, Reason: wake.WakeReasonAgent,
			Condition: wake.Condition{Repository: "a/b", Number: 1, HeadCommit: "XYZ"}}, "/condition/head_commit invalid"},
		{wake.Request{Kind: wake.WakeCommand, Reason: wake.WakeReasonAgent}, "/condition/command_line required"},
		{wake.Request{Kind: wake.WakeCommand, Reason: wake.WakeReasonAgent,
			Condition: wake.Condition{CommandLine: strings.Repeat("x", 65)}}, "/condition/command_line too_long"},
		{wake.Request{Kind: wake.WakeCommand, Reason: wake.WakeReasonAgent,
			Condition: wake.Condition{CommandLine: "echo \x07"}}, "/condition/command_line invalid"},
		{wake.Request{Kind: wake.WakeAt, Reason: wake.WakeReasonAgent, Condition: wake.Condition{CommandLine: "true"}},
			"/condition not_allowed"},
		{wake.Request{Kind: wake.WakeCommand, Reason: wake.WakeReasonAgent, NotBefore: time.Now(),
			Condition: wake.Condition{CommandLine: "true"}}, "/not_before not_allowed"},
	}
	for _, b := range bad {
		got := pointers(t, wake.CheckWakeRequest(b.r, wakeLim))
		if len(got) == 0 || got[0] != b.want {
			t.Errorf("%+v: got %v, want %s first", b.r, got, b.want)
		}
	}
}

// TestWakeWindow: the minimum delay holds also for a time in the past and for none; the deadline
// is capped at run.wake_max_wait after creation, for usage_limit after not_before (D-AR-01-12); a
// deadline before not_before is a field error.
func TestWakeWindow(t *testing.T) {
	t.Parallel()
	now := time.Date(2026, 11, 6, 12, 0, 0, 0, time.UTC)
	nb, dl, err := wake.Window(now, now.Add(-time.Hour), time.Time{}, wake.WakeReasonAgent, wakeLim)
	if err != nil || !nb.Equal(now.Add(time.Minute)) || !dl.Equal(now.Add(wakeLim.MaxWait)) {
		t.Fatalf("past time: %v %v %v", nb, dl, err)
	}
	reset := now.Add(6 * 24 * time.Hour)
	nb, dl, err = wake.Window(now, reset, time.Time{}, wake.WakeReasonUsageLimit, wakeLim)
	if err != nil || !nb.Equal(reset) || !dl.Equal(reset.Add(wakeLim.MaxWait)) {
		t.Fatalf("usage limit: %v %v %v", nb, dl, err)
	}
	nb, dl, err = wake.Window(now, reset, time.Time{}, wake.WakeReasonAgent, wakeLim)
	if err != nil || !nb.Equal(reset) || !dl.Equal(now.Add(wakeLim.MaxWait)) {
		t.Fatalf("agent: %v %v %v", nb, dl, err)
	}
	_, dl, err = wake.Window(now, time.Time{}, now.Add(30*24*time.Hour), wake.WakeReasonAgent, wakeLim)
	if err != nil || !dl.Equal(now.Add(wakeLim.MaxWait)) {
		t.Fatalf("capped deadline: %v %v", dl, err)
	}
	if _, _, err := wake.Window(now, now.Add(time.Hour), now.Add(10*time.Minute), wake.WakeReasonAgent, wakeLim); pointers(t, err)[0] != "/deadline invalid" {
		t.Fatalf("deadline before not_before: %v", err)
	}
	// A not_before past creation plus max_wait could never fire before its deadline: refused for
	// every reason but usage_limit (audit srv-runs-app-6).
	late := now.Add(wakeLim.MaxWait + time.Hour)
	for _, reason := range []wake.Reason{wake.WakeReasonAgent, wake.WakeReasonRecovery} {
		if _, _, err := wake.Window(now, late, time.Time{}, reason, wakeLim); err == nil || pointers(t, err)[0] != "/not_before invalid" {
			t.Fatalf("%s: not_before past max_wait: %v", reason, err)
		}
	}
	if nb, dl, err := wake.Window(now, now.Add(wakeLim.MaxWait), time.Time{}, wake.WakeReasonAgent, wakeLim); err != nil ||
		!nb.Equal(dl) {
		t.Fatalf("not_before at max_wait: %v %v %v", nb, dl, err)
	}
}

// TestAutonomyCaps: the chain cap refuses at the cap and 0 switches it off; the idle cap refuses
// at its cap whatever the chain cap is; an ended chain keeps its reason; an idle report raises the
// idle count, one with work resets it, and reaching the cap ends the chain once.
func TestAutonomyCaps(t *testing.T) {
	t.Parallel()
	lim := wake.AutonomyLimits{ChainMax: 3, IdleMax: 2}
	if r := wake.AutonomyRefusal(wake.Autonomy{Chain: 2}, lim); r != "" {
		t.Fatalf("below the cap: %q", r)
	}
	if r := wake.AutonomyRefusal(wake.AfterInput(wake.Autonomy{Chain: 2}), lim); r != wake.WakeCodeChainMax {
		t.Fatalf("at the chain cap: %q", r)
	}
	if r := wake.AutonomyRefusal(wake.Autonomy{Chain: 300}, wake.AutonomyLimits{IdleMax: 2}); r != "" {
		t.Fatalf("no chain cap: %q", r)
	}
	if r := wake.AutonomyRefusal(wake.Autonomy{Idle: 2}, wake.AutonomyLimits{IdleMax: 2}); r != wake.WakeCodeIdleMax {
		t.Fatalf("idle cap without chain cap: %q", r)
	}
	if r := wake.AutonomyRefusal(wake.Autonomy{EndedReason: wake.WakeCodeIdleMax}, lim); r != wake.WakeCodeIdleMax {
		t.Fatalf("ended chain: %q", r)
	}
	a, reached := wake.AfterIdleReport(wake.Autonomy{Idle: 1}, false, lim)
	if a.Idle != 0 || reached {
		t.Fatalf("work resets: %+v %v", a, reached)
	}
	a, reached = wake.AfterIdleReport(wake.Autonomy{Idle: 1}, true, lim)
	if a.Idle != 2 || !reached || a.EndedReason != wake.WakeCodeIdleMax {
		t.Fatalf("idle cap reached: %+v %v", a, reached)
	}
	if _, again := wake.AfterIdleReport(a, true, lim); again {
		t.Fatal("the cap is reached once")
	}
	if _, reached := wake.AfterIdleReport(wake.Autonomy{}, true, wake.AutonomyLimits{}); !reached {
		t.Fatal("an idle cap below 1 counts as 1")
	}
}

// TestWakeStateAndNotes: refused, expired and failed notify, fired and cancelled do not; every
// note names the label and the reason.
func TestWakeStateAndNotes(t *testing.T) {
	t.Parallel()
	for s, want := range map[wake.State]bool{wake.WakeRefused: true, wake.WakeExpired: true, wake.WakeFailed: true,
		wake.WakeFired: false, wake.WakeCancelled: false, wake.WakePending: false} {
		if s.Notifies() != want {
			t.Errorf("%s notifies %v", s, !want)
		}
	}
	for _, s := range []wake.State{wake.WakeRefused, wake.WakeExpired, wake.WakeFailed, wake.WakeCancelled} {
		n := wake.NoteText("CI of #12", s, "agent_not_reachable")
		if !strings.Contains(n, "CI of #12") || (s != wake.WakeExpired && !strings.Contains(n, "agent_not_reachable")) {
			t.Errorf("%s: %q", s, n)
		}
	}
	if n := wake.NoteText("", wake.WakeRefused, wake.WakeCodeChainMax); !strings.Contains(n, "reply") {
		t.Errorf("chain cap note: %q", n)
	}
	if !wake.FireInputSkipped.Valid() || wake.FireOutcome("done").Valid() {
		t.Error("fire outcomes")
	}
	c, err := wake.DecodeCondition(wake.EncodeCondition(wake.Condition{Repository: "a/b", Number: 3}))
	if err != nil || c.Repository != "a/b" || c.Number != 3 || string(wake.EncodeCondition(wake.Condition{})) != "{}" {
		t.Errorf("condition round trip %+v %v", c, err)
	}
	if c, err := wake.DecodeCondition(nil); err != nil || c != (wake.Condition{}) {
		t.Errorf("empty condition %+v %v", c, err)
	}
	if _, err := wake.DecodeCondition([]byte(`[1]`)); err == nil {
		t.Error("a stored condition that is no object decoded")
	}
	if last, ok := wake.AutonomyLastOf([]byte(`{"autonomy_last":{"input":"w1","idle":true}}`)); !ok || last.Input != "w1" || !last.Idle {
		t.Errorf("autonomy_last %+v %v", last, ok)
	}
	if _, ok := wake.AutonomyLastOf([]byte(`{}`)); ok {
		t.Error("absent autonomy_last")
	}
	if err := wake.CheckResultText("line 1\nline 2", 64); err != nil {
		t.Errorf("multi-line result: %v", err)
	}
	if got := pointers(t, wake.CheckResultText(strings.Repeat("x", 65), 64)); got[0] != "/result_text too_long" {
		t.Errorf("long result %v", got)
	}
}
