// SPDX-License-Identifier: Apache-2.0

package runs_test

import (
	"context"
	"testing"

	authzdomain "github.com/OWNER/bothy/services/server/internal/authz/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// TestTeamRunComputerOwnRun: SR13 against real Postgres (owner ruling and red team finding of
// 2026-12-04). The team run of the owner's own message counts as the owner's own run; once another
// member's reply reaches it as a follow-up, it no longer does.
func TestTeamRunComputerOwnRun(t *testing.T) {
	w := newTeamWorld(t)
	w.setUp()
	owner := w.post("owner", w.teamMain, "@coding @review build feature X")
	w.runInput(owner["id"].(string))
	coding, review := w.teamRuns(w.codingW)[0], w.teamRuns(w.reviewW)[0]
	w.startRun("lotse", coding.ID)
	w.startRun("texter", review.ID)

	own := func() bool {
		f, found, err := w.runs.ComputerFacts(context.Background(), ids.MustParse(review.ID))
		must(t, err)
		if !found {
			t.Fatal("run not found")
		}
		df := authzdomain.ComputerFacts{TriggeredBy: f.TriggeredBy, PersonOwner: true, TriggerKind: f.TriggerKind,
			TriggerOrigin: f.TriggerOrigin, TriggerAuthorID: f.TriggerAuthorID, TriggeringCommand: f.TriggeringCommand}
		for _, fd := range f.Feeders {
			df.Feeders = append(df.Feeders, authzdomain.ComputerFeeder{PrincipalID: fd.PrincipalID, Source: fd.Source})
		}
		return authzdomain.OwnRun(df)
	}
	if !own() {
		t.Fatal("the team run of the owner's own message is not the owner's own run")
	}
	reply := w.answer(w.codingW, coding.ID, "@review open the desktop", true)
	w.runInput(reply["id"].(string))
	if own() {
		t.Fatal("a member's reply as follow-up still leaves the run the owner's own run")
	}
}
