// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// TestListHistory_ChannelFilterNoThreadIDs (V3-79): with many threads in visible and invisible
// channels the history reads by the visible channels only, never by a thread list, and keeps the
// runs without a channel (not filled yet) of visible channels, while those of invisible channels
// are dropped through Locate.
func TestListHistory_ChannelFilterNoThreadIDs(t *testing.T) {
	t.Parallel()
	w, _ := historyWorld(t)
	hidden := ids.New()
	var want []ids.ID
	for i := range 300 {
		want = append(want, w.historyRun(w.channel, w.space, w.lotse, lifecycle.StateCompleted, i).ID)
		w.historyRun(hidden, w.space, w.lotse, lifecycle.StateCompleted, i)
	}
	legacy := w.historyRun(w.channel, w.space, w.lotse, lifecycle.StateCompleted, 400)
	legacyHidden := w.historyRun(hidden, w.space, w.lotse, lifecycle.StateCompleted, 401)
	w.repo.mu.Lock()
	for i := range w.repo.runs {
		if id := w.repo.runs[i].ID; id == legacy.ID || id == legacyHidden.ID {
			w.repo.runs[i].ChannelID = ids.ID{}
		}
	}
	w.repo.mu.Unlock()
	want = append(want, legacy.ID)
	slices.Reverse(want)
	var got []ids.ID
	cursor := ""
	for {
		page, err := w.svc.ListHistory(w.asAlex(), runs.HistoryQuery{Limit: 100, Cursor: cursor})
		if err != nil {
			t.Fatal(err)
		}
		for _, e := range page.Items {
			got = append(got, e.ID)
		}
		if cursor = page.NextCursor; cursor == "" {
			break
		}
	}
	if !slices.Equal(got, want) {
		t.Fatalf("history has %d runs, want %d", len(got), len(want))
	}
	reads := w.repo.historyReads()
	if len(reads) == 0 {
		t.Fatal("no history read")
	}
	for _, r := range reads {
		if !slices.Equal(r.ChannelIDs, []ids.ID{w.channel}) {
			t.Fatalf("history read with channels %v, want only the visible channel", r.ChannelIDs)
		}
	}
}

// TestListActive_ChannelFilter (V3-79): listActiveRuns and the snapshot read the active runs of
// the visible channels; the live frame of stats reads every channel (nil).
func TestListActive_ChannelFilter(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	w.activeRun(w.channel, 1)
	if _, err := w.svc.ListActive(w.asAlex(), runs.ActiveRunsQuery{}); err != nil {
		t.Fatal(err)
	}
	if _, err := w.svc.ActiveForActor(w.asAlex()); err != nil {
		t.Fatal(err)
	}
	if _, err := w.svc.LiveRuns(context.Background(), 10); err != nil {
		t.Fatal(err)
	}
	reads := w.repo.activeReads()
	if len(reads) != 3 {
		t.Fatalf("active reads %+v", reads)
	}
	for _, r := range reads[:2] {
		if !slices.Equal(r.ChannelIDs, []ids.ID{w.channel}) {
			t.Fatalf("active read with channels %v", r.ChannelIDs)
		}
	}
	if reads[2].ChannelIDs != nil {
		t.Fatalf("live frame read with channels %v", reads[2].ChannelIDs)
	}
}

// TestOnThreadMoved_MovesTheChannelCopies (V3-79): every run of the moved thread gets the target
// channel; runs of other threads keep theirs.
func TestOnThreadMoved_MovesTheChannelCopies(t *testing.T) {
	t.Parallel()
	w, _ := historyWorld(t)
	moved := w.historyRun(w.channel, w.space, w.lotse, lifecycle.StateCompleted, 1)
	other := w.historyRun(w.channel, w.space, w.lotse, lifecycle.StateCompleted, 2)
	target := ids.New()
	if err := w.acc.OnThreadMoved(context.Background(), chat.ThreadMoved{ThreadID: moved.ThreadID, FromChannelID: w.channel, ToChannelID: target}); err != nil {
		t.Fatal(err)
	}
	got := map[ids.ID]ids.ID{}
	w.repo.mu.Lock()
	for _, r := range w.repo.runs {
		got[r.ID] = r.ChannelID
	}
	w.repo.mu.Unlock()
	if got[moved.ID] != target || got[other.ID] != w.channel {
		t.Fatalf("channels %v", got)
	}
	if err := app.NewAcceptor().OnThreadMoved(context.Background(), chat.ThreadMoved{ThreadID: moved.ThreadID, ToChannelID: ids.New()}); err != nil {
		t.Fatalf("unbound acceptor: %v", err)
	}
}

// TestChannelBackfill_FillsInPages (V3-79): the job fills the channel of every run without one
// across several pages from the place chat names, keeps a value already set (a concurrent move
// won) and leaves a run whose thread chat no longer resolves without a channel.
func TestChannelBackfill_FillsInPages(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	var rows []app.RunRow
	for i := range 1100 {
		rows = append(rows, w.activeRun(w.channel, i))
	}
	set := w.activeRun(w.channel, 2000)
	moved := ids.New()
	if err := w.repo.MoveRunsOfThread(context.Background(), set.ThreadID, moved); err != nil {
		t.Fatal(err)
	}
	gone := w.activeRun(w.channel, 2001)
	w.threads.mu.Lock()
	delete(w.threads.infos, gone.ThreadID)
	w.threads.mu.Unlock()
	if err := w.svc.ChannelBackfill(context.Background()); err != nil {
		t.Fatal(err)
	}
	got := map[ids.ID]ids.ID{}
	w.repo.mu.Lock()
	for _, r := range w.repo.runs {
		got[r.ID] = r.ChannelID
	}
	w.repo.mu.Unlock()
	for i, r := range rows {
		if got[r.ID] != w.channel {
			t.Fatalf("run %d has channel %v", i, got[r.ID])
		}
	}
	if got[set.ID] != moved || !got[gone.ID].IsZero() {
		t.Fatalf("set %v gone %v", got[set.ID], got[gone.ID])
	}
}
