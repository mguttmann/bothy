// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"os"
	"slices"
	"strings"
	"testing"
	"time"
)

// TestStates_MatchTheChapter holds the table of states against docs/spec/28-cloud-agents.md
// section 10: name, run state and actor of every row, in order.
func TestStates_MatchTheChapter(t *testing.T) {
	t.Parallel()
	raw, err := os.ReadFile("../../../../../docs/spec/28-cloud-agents.md")
	if err != nil {
		t.Fatal(err)
	}
	_, rest, _ := strings.Cut(string(raw), "\n## 10. States\n")
	section, _, _ := strings.Cut(rest, "\n## ")
	var want []State
	for _, line := range strings.Split(section, "\n") {
		cells := strings.Split(line, "|")
		if len(cells) == 6 && strings.HasPrefix(cells[1], " `") {
			want = append(want, State{Name: strings.Trim(cells[1], " `"), RunState: strings.Trim(cells[2], " `"), Actor: strings.Trim(cells[3], " `")})
		}
	}
	if len(want) == 0 || !slices.Equal(states, want) {
		t.Errorf("states\n got %v\nwant %v", states, want)
	}
}

func TestStatesWhere(t *testing.T) {
	t.Parallel()
	yes, no := true, false
	if got := len(StatesWhere(nil, "")); got != len(states) {
		t.Errorf("no filter: %d of %d states", got, len(states))
	}
	if got := len(StatesWhere(&yes, "")) + len(StatesWhere(&no, "")); got != len(states) {
		t.Errorf("open and ended: %d of %d states", got, len(states))
	}
	if got, want := StatesWhere(&yes, ActorOwner), []string{"starts_paused", "message_unclear", "login_expired"}; !slices.Equal(got, want) {
		t.Errorf("open, owner: %v, want %v", got, want)
	}
}

func TestResolve(t *testing.T) {
	t.Parallel()
	for _, c := range [][5]string{
		{"", "", "local", "local", "default"},
		{"", "", "cloud", "cloud", "default"},
		{"", "local", "cloud", "local", "channel"},
		{"cloud", "local", "local", "cloud", "thread"},
		{"local", "", "cloud", "local", "thread"},
	} {
		if place, source := Resolve(c[0], c[1], c[2]); place != c[3] || source != c[4] {
			t.Errorf("Resolve(%q, %q, %q) = %s, %s, want %s, %s", c[0], c[1], c[2], place, source, c[3], c[4])
		}
	}
	if PlaceOfSession("session_EXAMPLE0001") != "cloud" || PlaceOfSession("0f0e0d0c-0000") != "local" {
		t.Error("the place of an existing session is not its own")
	}
}

func TestLooksLikeSecret(t *testing.T) {
	t.Parallel()
	for text, want := range map[string]bool{
		"sk-ant-oat01-EXAMPLE": true, "work/ghp_EXAMPLE0001": true, "my bothy_pat_EXAMPLE0123456789": true, "-----" + "BEGIN": true,
		"work/task-cleanup": false, "risk-assessment-of-everything": false, "needs the host": false, "work/bothy_cloud_service": false,
		"fix/bothy_hermes_adapter": false, "needs bothy_terminal_session here": false, "work/bothy_app_settings_screen": false, "": false,
	} {
		if got := LooksLikeSecret(text); got != want {
			t.Errorf("LooksLikeSecret(%q) = %v", text, got)
		}
	}
}

func TestPlausibleTime(t *testing.T) {
	t.Parallel()
	now := time.Date(2026, 12, 29, 0, 0, 0, 0, time.UTC)
	for at, want := range map[time.Time]bool{now: true, now.AddDate(9, 0, 0): true, now.AddDate(11, 0, 0): false, now.AddDate(-7, 0, 0): false, {}: false} {
		if got := PlausibleTime(at, now); got != want {
			t.Errorf("PlausibleTime(%v) = %v", at, got)
		}
	}
}
