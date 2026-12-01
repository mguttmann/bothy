// SPDX-License-Identifier: Apache-2.0

package lifecycle_test

import (
	"slices"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// TestCancelDecision covers every state (brief M2-09 notes 7b to 7d).
func TestCancelDecision(t *testing.T) {
	t.Parallel()
	want := map[lifecycle.State]lifecycle.CancelOutcome{
		lifecycle.StateQueued:       lifecycle.CancelImmediate,
		lifecycle.StateRunning:      lifecycle.CancelRequest,
		lifecycle.StateWaitingInput: lifecycle.CancelRequest,
		lifecycle.StateCancelled:    lifecycle.CancelNoChange,
		lifecycle.StateCompleted:    lifecycle.CancelInvalid,
		lifecycle.StateFailed:       lifecycle.CancelInvalid,
	}
	for _, st := range lifecycle.States() {
		if got := lifecycle.CancelDecision(st); got != want[st] {
			t.Errorf("CancelDecision(%s) = %d, want %d", st, got, want[st])
		}
	}
	if got := lifecycle.CancelDecision("unknown"); got != lifecycle.CancelInvalid {
		t.Errorf("CancelDecision(unknown) = %d, want CancelInvalid", got)
	}
}

// TestCancelReasonFor covers the action rule of brief M2-09 note 8c.
func TestCancelReasonFor(t *testing.T) {
	t.Parallel()
	for action, want := range map[string]string{
		"user.disable":        lifecycle.RunReasonUserDisabled,
		"channel.archive":     lifecycle.RunReasonChannelReadOnly,
		"space.archive":       lifecycle.RunReasonChannelReadOnly,
		"channel.delete":      lifecycle.RunReasonChannelReadOnly,
		"space.delete":        lifecycle.RunReasonChannelReadOnly,
		"grant.revoke":        lifecycle.RunReasonAccessRevoked,
		"grant.expire":        lifecycle.RunReasonAccessRevoked,
		"group.member.remove": lifecycle.RunReasonAccessRevoked,
		"owner.remove":        lifecycle.RunReasonAccessRevoked,
		"":                    lifecycle.RunReasonAccessRevoked,
	} {
		if got := lifecycle.CancelReasonFor(action); got != want {
			t.Errorf("CancelReasonFor(%q) = %q, want %q", action, got, want)
		}
	}
}

// TestLostTriggerRuns covers the diff rule of brief M2-09 note 8a.
func TestLostTriggerRuns(t *testing.T) {
	t.Parallel()
	alex, sam := ids.New(), ids.New()
	support, marketing := ids.New(), ids.New()
	allgemein, second, texte := ids.New(), ids.New(), ids.New()
	at := time.Date(2026, 3, 1, 12, 0, 0, 0, time.UTC)
	run := func(by, channel, space ids.ID, st lifecycle.State) lifecycle.LiveRun {
		return lifecycle.LiveRun{ID: ids.New(), AgentID: ids.New(), TriggeredBy: by, ThreadID: ids.New(), ChannelID: channel, SpaceID: space,
			State: st, QueuedAt: at}
	}
	r1 := run(alex, allgemein, support, lifecycle.StateRunning)
	r2 := run(alex, second, support, lifecycle.StateQueued)
	r3 := run(alex, texte, marketing, lifecycle.StateWaitingInput)
	r4 := run(sam, allgemein, support, lifecycle.StateRunning)
	ended := run(alex, allgemein, support, lifecycle.StateCompleted)
	runs := []lifecycle.LiveRun{r1, r2, r3, r4, ended}
	change := func(p ids.ID, removed, changed []lifecycle.AccessTarget) []lifecycle.AccessChange {
		return []lifecycle.AccessChange{{PrincipalID: p, Removed: removed, Changed: changed}}
	}
	rows := []struct {
		name    string
		changes []lifecycle.AccessChange
		want    []ids.ID
	}{
		{"removed channel", change(alex, []lifecycle.AccessTarget{{Kind: "channel", ID: allgemein}}, nil), []ids.ID{r1.ID}},
		{"level changed to read", change(alex, nil, []lifecycle.AccessTarget{{Kind: "channel", ID: allgemein, Level: "read"}}), []ids.ID{r1.ID}},
		{"level changed to write", change(alex, nil, []lifecycle.AccessTarget{{Kind: "channel", ID: second, Level: "write"}}), []ids.ID{r2.ID}},
		{"level absent", change(alex, nil, []lifecycle.AccessTarget{{Kind: "channel", ID: allgemein}}), []ids.ID{r1.ID}},
		{"capability-only change", change(alex, nil, []lifecycle.AccessTarget{{Kind: "channel", ID: allgemein, Level: "trigger"}}), nil},
		{"change on another channel", change(alex, []lifecycle.AccessTarget{{Kind: "channel", ID: ids.New()}}, nil), nil},
		{"removed space", change(alex, []lifecycle.AccessTarget{{Kind: "space", ID: support}}, nil), []ids.ID{r1.ID, r2.ID}},
		{"changed space is no loss of a channel", change(alex, nil, []lifecycle.AccessTarget{{Kind: "space", ID: support, Level: "read"}}), nil},
		{"host target", change(alex, []lifecycle.AccessTarget{{Kind: "host", ID: allgemein}}, nil), nil},
		{"another principal", change(sam, []lifecycle.AccessTarget{{Kind: "channel", ID: texte}}, nil), nil},
		{"another principal on the same channel", change(sam, []lifecycle.AccessTarget{{Kind: "channel", ID: allgemein}}, nil), []ids.ID{r4.ID}},
		{"two principals in input order", append(change(sam, []lifecycle.AccessTarget{{Kind: "space", ID: support}}, nil),
			change(alex, []lifecycle.AccessTarget{{Kind: "space", ID: marketing}}, nil)...), []ids.ID{r3.ID, r4.ID}},
		{"no change", nil, nil},
	}
	for _, row := range rows {
		if got := lifecycle.LostTriggerRuns(row.changes, runs); !slices.Equal(got, row.want) {
			t.Errorf("%s: got %v, want %v", row.name, got, row.want)
		}
	}
}
