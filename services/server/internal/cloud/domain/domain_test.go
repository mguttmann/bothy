// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"os"
	"regexp"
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
	if len(want) == 0 || !slices.Equal(states, append(want, State{StateUnknown, runRunning, ActorNobody})) {
		t.Errorf("states\n got %v\nwant %v and unknown", states, want)
	}

	// The contract and the check of the table know the same names.
	names := StatesWhere(nil, "")
	for file, form := range map[string]string{
		"../../../../../docs/api/openapi.yaml":       `(?s)\n    CloudSessionState:\n.*?enum: \[([^\]]*)\]`,
		"../../../migrations/00141_cloud_agents.sql": `cloud_sessions_state_check CHECK \(state IN \(([^)]*)\)`,
	} {
		raw, err := os.ReadFile(file)
		if err != nil {
			t.Fatal(err)
		}
		list := regexp.MustCompile(form).FindStringSubmatch(string(raw))
		if list == nil {
			t.Errorf("%s: no list of the states", file)
			continue
		}
		if got := regexp.MustCompile(`\w+`).FindAllString(list[1], -1); !slices.Equal(got, names) {
			t.Errorf("%s\n got %v\nwant %v", file, got, names)
		}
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
	if got, want := StatesWhere(&yes, ActorOwner), []string{"account_blocked", "clock_unknown", "starts_paused", "message_unclear",
		"client_missing", "login_expired", "paid_usage_on"}; !slices.Equal(got, want) {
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

func TestLinks(t *testing.T) {
	t.Parallel()
	for link, want := range map[string]bool{
		"https://login.example.com/authorize?code=true&state=a%20b#x": true, "https://login.example.com": true,
		"http://login.example.com/": false, "javascript:alert(1)": false, "https://alex@login.example.com/": false,
		"https://login.example.com@evil.example/": false, "https://login.example.com/a b": false, "https://login.example.com/\n": false,
		"https:///authorize": false, "": false, "https://login.example.com/" + strings.Repeat("a", 2048): false,
		"https://xn--lgin-example-1pb.example:8443/": true, "https://192.0.2.7/": true,
		"https://localhost/": false, "https://LocalHost:8443/": false, "https://login.localhost/": false,
		"https://127.0.0.1/": false, "https://127.8.8.8/": false, "https://127.1/": false, "https://2130706433/": false, "https://0x7f000001/": false,
		"https://0x7f.0.0.1/": false, "https://0177.0.0.1/": false, "https://0.0.0.0/": false,
		"https://./": false, "https://.../x": false, "https://.example.com/": false, "https://login..example.com/": false, "https://login.example.com./": false,
		"https://-login.example.com/": false, "https://" + strings.Repeat("a", 64) + ".example.com/": false,
		"https://login.example.com:0/": false, "https://login.example.com:65536/": false, "https://login.example.com:65535/": true,
	} {
		if got := ValidLink(link); got != want {
			t.Errorf("ValidLink(%.60q) = %v", link, got)
		}
	}
	for link, want := range map[string]bool{
		"https://git.example.com/team/app/pull/12": true, "https://git.example.com/team/app/-/merge_requests/3": true,
		"https://git.example.com/team/app/pull/12?x=1": false, "https://git.example.com/team/app": false, "http://git.example.com/team/app/pull/12": false,
		"https://localhost/team/app/pull/12": false, "https://git..example.com/team/app/pull/12": false, "https://git.example.com:99999/team/app/pull/12": false,
	} {
		if got := ValidPullRequestURL(link); got != want {
			t.Errorf("ValidPullRequestURL(%q) = %v", link, got)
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
