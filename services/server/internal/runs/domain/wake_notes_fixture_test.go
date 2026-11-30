// SPDX-License-Identifier: Apache-2.0

package domain_test

import (
	"bytes"
	"encoding/json"
	"flag"
	"os"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/runs/domain"
)

var updateWakeNotes = flag.Bool("update-wake-notes", false, "rewrite the texts of testdata/wake_notes.json")

// wakeNotesFixture is the shared fixture of the note texts (#1242): the client reads them back
// into kind, label and reason (apps/client/lib/agents/wakes/wake_notes.dart, ruling D-AR-08-2),
// and apps/client/test/agents/wake_notes_fixture_test.dart decodes every text of this file.
const wakeNotesFixture = "testdata/wake_notes.json"

// wakeNoteCase is one note: the input of WakeNoteText (or of AutonomyNoteText when Autonomy is
// set), the server's Text, and what the client reads from it (Expect).
type wakeNoteCase struct {
	Label    string          `json:"label"`
	State    string          `json:"state,omitempty"`
	Reason   string          `json:"reason"`
	Autonomy bool            `json:"autonomy,omitempty"`
	Text     string          `json:"text"`
	Expect   json.RawMessage `json:"expect"`
}

func (c wakeNoteCase) serverText() string {
	if c.Autonomy {
		return domain.AutonomyNoteText(c.Reason)
	}
	return domain.WakeNoteText(c.Label, domain.WakeState(c.State), c.Reason)
}

// TestWakeNoteTextsMatchTheClientFixture: every text of the shared fixture is what the server
// writes for its input, so a changed sentence fails here and, once the fixture is rewritten
// with -update-wake-notes, in the client's decoder test (#1242).
func TestWakeNoteTextsMatchTheClientFixture(t *testing.T) {
	t.Parallel()
	raw, err := os.ReadFile(wakeNotesFixture)
	if err != nil {
		t.Fatal(err)
	}
	var cases []wakeNoteCase
	if err := json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	if len(cases) == 0 {
		t.Fatal("the fixture has no notes")
	}
	states := map[string]bool{}
	for i := range cases {
		got := cases[i].serverText()
		if !cases[i].Autonomy {
			states[cases[i].State] = true
		}
		if *updateWakeNotes {
			cases[i].Text = got
			continue
		}
		if got != cases[i].Text {
			t.Errorf("note %d: the server writes %q, the fixture holds %q; rewrite it with -update-wake-notes and adapt the client's decoder", i, got, cases[i].Text)
		}
	}
	// Every end of a wake-up that writes a note is in the fixture.
	for _, s := range []domain.WakeState{domain.WakeExpired, domain.WakeCancelled, domain.WakeFailed, domain.WakeRefused} {
		if !states[string(s)] {
			t.Errorf("the fixture has no note of a %s wake-up", s)
		}
	}
	if !*updateWakeNotes {
		return
	}
	var out bytes.Buffer
	enc := json.NewEncoder(&out)
	enc.SetEscapeHTML(false)
	enc.SetIndent("", "  ")
	if err := enc.Encode(cases); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(wakeNotesFixture, out.Bytes(), 0o600); err != nil {
		t.Fatal(err)
	}
}
