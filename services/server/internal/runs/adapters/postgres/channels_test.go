// SPDX-License-Identifier: Apache-2.0

package postgres_test

import (
	"context"
	"slices"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs/app"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
)

// channelOf returns the channel of a thread of the fixture.
func (e env) channelOf(t *testing.T, thread ids.ID) ids.ID {
	t.Helper()
	var s string
	if err := e.owner.QueryRow(context.Background(), `SELECT channel_id::text FROM threads WHERE id = $1`, thread.String()).Scan(&s); err != nil {
		t.Fatal(err)
	}
	id, err := ids.Parse(s)
	if err != nil {
		t.Fatal(err)
	}
	return id
}

// ended inserts a run of thread and cancels it at at.
func (e env) ended(t *testing.T, w world, thread ids.ID, at time.Time) app.RunRow {
	t.Helper()
	n := newRun(w, thread, w.robin, at)
	e.insert(t, n, true)
	return e.transition(t, app.TransitionWrite{ID: n.ID, From: lifecycle.StateQueued, Version: 1, To: lifecycle.StateCancelled,
		Reason: "user_cancelled", At: at.Add(time.Second)}, true)
}

// TestRepository_RunChannels (V3-79): a new run has no channel; the backfill pages read the runs
// without one and fill only NULL columns; MoveRunsOfThread sets every run of a thread; the
// history and the active-run reads take the channels and keep the runs without a channel, and
// never a run of another channel.
func TestRepository_RunChannels(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	w := e.world(t)
	ctx := context.Background()
	t0 := time.Date(2026, 12, 1, 9, 0, 0, 0, time.UTC)
	channel := e.channelOf(t, w.thread)
	elsewhere := ids.New()

	a := e.ended(t, w, w.thread, t0)
	b := e.ended(t, w, w.other, t0.Add(time.Minute))
	if !a.ChannelID.IsZero() || !b.ChannelID.IsZero() {
		t.Fatalf("a new run has channels %v %v", a.ChannelID, b.ChannelID)
	}
	var missing []ids.ID
	var after ids.ID
	for {
		page, err := e.repo.RunsWithoutChannel(ctx, after, 1)
		if err != nil {
			t.Fatal(err)
		}
		if len(page) == 0 {
			break
		}
		missing = append(missing, page[0].ID)
		after = page[0].ID
	}
	want := []ids.ID{a.ID, b.ID}
	slices.SortFunc(want, compareID)
	if !slices.Equal(missing, want) {
		t.Fatalf("runs without a channel %v, want %v", missing, want)
	}

	// A run the backfill would fill after a concurrent move keeps the value of the move.
	e.do(t, func(ctx context.Context) error { return e.repo.MoveRunsOfThread(ctx, w.other, elsewhere) })
	e.do(t, func(ctx context.Context) error {
		n, err := e.repo.FillRunChannels(ctx, []app.RunChannel{{ID: a.ID, ChannelID: channel}, {ID: b.ID, ChannelID: channel}})
		if err == nil && n != 1 {
			t.Errorf("FillRunChannels changed %d rows, want 1", n)
		}
		return err
	})
	if page, err := e.repo.RunsWithoutChannel(ctx, ids.ID{}, 10); err != nil || len(page) != 0 {
		t.Fatalf("runs without a channel after the fill %v %v", page, err)
	}

	// The history of channel: a, plus a run without a channel; b is in elsewhere now.
	c := e.ended(t, w, w.thread, t0.Add(2*time.Minute))
	hist, err := e.repo.HistoryRuns(ctx, app.HistoryRead{ChannelIDs: []ids.ID{channel}, Limit: 10})
	if err != nil {
		t.Fatal(err)
	}
	if got := runIDs(hist); !slices.Equal(got, []ids.ID{c.ID, a.ID}) || hist[1].ChannelID != channel {
		t.Fatalf("history of the channel %v", got)
	}
	if hist, err := e.repo.HistoryRuns(ctx, app.HistoryRead{ChannelIDs: []ids.ID{elsewhere}, Limit: 10}); err != nil ||
		!slices.Equal(runIDs(hist), []ids.ID{c.ID, b.ID}) {
		t.Fatalf("history of the other channel %v %v", runIDs(hist), err)
	}
	if hist, err := e.repo.HistoryRuns(ctx, app.HistoryRead{Limit: 10}); err != nil || len(hist) != 0 {
		t.Fatalf("history without channels %v %v", runIDs(hist), err)
	}

	// Active runs: one in channel, one without a channel; the filter of another channel keeps
	// only the one without, nil keeps both.
	active := newRun(w, w.other, w.sam, t0.Add(3*time.Minute))
	e.insert(t, active, true)
	e.do(t, func(ctx context.Context) error { return e.repo.MoveRunsOfThread(ctx, w.other, channel) })
	fresh := newRun(w, w.thread, w.sam, t0.Add(4*time.Minute))
	e.insert(t, fresh, true)
	for _, tc := range []struct {
		channels []ids.ID
		want     []ids.ID
	}{
		{nil, []ids.ID{fresh.ID, active.ID}},
		{[]ids.ID{channel}, []ids.ID{fresh.ID, active.ID}},
		{[]ids.ID{elsewhere}, []ids.ID{fresh.ID}},
		{[]ids.ID{}, []ids.ID{fresh.ID}},
	} {
		rows, err := e.repo.ActiveRuns(ctx, app.ActiveRunsRead{ChannelIDs: tc.channels, Limit: 10})
		if err != nil || !slices.Equal(runIDs(rows), tc.want) {
			t.Errorf("active runs of %v = %v, %v; want %v", tc.channels, runIDs(rows), err, tc.want)
		}
	}
}

// TestRepository_HistoryLoad (V3-79): the load measurement of the history read after a large
// import: 25010 finished runs in 2501 threads of 100 channels. Pages of one channel, of 40 and of
// every channel read by the channel list, never by a thread list, and are measured; the bound
// holds the read far below a scan of the whole table on a loaded CI runner.
func TestRepository_HistoryLoad(t *testing.T) {
	t.Parallel()
	e := newEnv(t)
	w := e.world(t)
	ctx := context.Background()
	channel := e.channelOf(t, w.thread)
	e.exec(t, `INSERT INTO channels (id, space_id, kind, name, sort_key, history_backfill_limit, created_by)
		SELECT uuidv7(), c.space_id, 'text', 'load-' || g, 'b' || g, 20, c.created_by
		FROM channels c, generate_series(1, 99) g WHERE c.id = $1`, channel.String())
	e.exec(t, `INSERT INTO threads (id, channel_id, kind, created_by)
		SELECT uuidv7(), c.id, 'thread', c.created_by
		FROM channels c, generate_series(1, 25) g WHERE c.space_id = (SELECT space_id FROM channels WHERE id = $1)`, channel.String())
	e.exec(t, `INSERT INTO runs (id, thread_id, channel_id, agent_id, trigger_kind, triggering_message_id, triggered_by, state,
		state_reason, version, billing_mode_expected, invocation_jti, queued_at, finished_at)
		SELECT uuidv7(), th.id, th.channel_id, $1, 'message', $2, $3, 'cancelled', 'user_cancelled', 2, 'organization',
		uuidv7(), now() - (g || ' minutes')::interval, now() - (g || ' minutes')::interval + interval '1 second'
		FROM threads th, generate_series(1, 10) g WHERE th.kind = 'thread'`, w.robin.String(), w.msg.String(), w.alex.String())
	e.exec(t, `ANALYZE runs`)
	var total int
	if err := e.owner.QueryRow(ctx, `SELECT count(*) FROM runs`).Scan(&total); err != nil || total < 20000 {
		t.Fatalf("imported %d runs, %v", total, err)
	}
	start := time.Now()
	var pages, rows int
	var after *app.RunKey
	for pages < 5 {
		page, err := e.repo.HistoryRuns(ctx, app.HistoryRead{ChannelIDs: []ids.ID{channel}, After: after, Limit: 50})
		if err != nil {
			t.Fatal(err)
		}
		for _, r := range page {
			if r.ChannelID != channel {
				t.Fatalf("a run of channel %v in the history of %v", r.ChannelID, channel)
			}
		}
		pages, rows = pages+1, rows+len(page)
		if len(page) < 50 {
			break
		}
		last := page[len(page)-1]
		after = &app.RunKey{FinishedAt: last.FinishedAt, ID: last.ID}
	}
	took := time.Since(start)
	t.Logf("listRunHistory read %d runs of one channel in %d pages over %d runs in %v", rows, pages, total, took)
	// channel has 26 threads of kind thread with 10 runs each, so five full pages.
	if rows != 250 {
		t.Fatalf("read %d runs, want 250", rows)
	}
	if took > 5*time.Second {
		t.Fatalf("five history pages took %v", took)
	}

	// With runs not filled yet: every channel visible (above historyPerChannelMax, the ordered
	// scan) and a part of them (one batch per channel); the pages merge the channels and the rows
	// without a channel in keyset order without a gap or a repeat.
	e.exec(t, `UPDATE runs SET channel_id = NULL WHERE id IN (SELECT id FROM runs ORDER BY id LIMIT 500)`)
	var all []ids.ID
	list, err := e.owner.Query(ctx, `SELECT id::text FROM channels ORDER BY id`)
	if err != nil {
		t.Fatal(err)
	}
	for list.Next() {
		var s string
		if err := list.Scan(&s); err != nil {
			t.Fatal(err)
		}
		id, err := ids.Parse(s)
		if err != nil {
			t.Fatal(err)
		}
		all = append(all, id)
	}
	list.Close()
	if len(all) != 100 {
		t.Fatalf("%d channels", len(all))
	}
	e.historyPages(t, all, "every channel")
	e.historyPages(t, all[:40], "40 channels")
}

// historyPages reads five history pages of 50 over channels, checks that each is full, in keyset
// order, without a repeat and only of channels or without a channel, and logs the time.
func (e env) historyPages(t *testing.T, channels []ids.ID, what string) {
	t.Helper()
	ctx := context.Background()
	start := time.Now()
	var after *app.RunKey
	var last *app.RunRow
	seen := map[ids.ID]bool{}
	for range 5 {
		page, err := e.repo.HistoryRuns(ctx, app.HistoryRead{ChannelIDs: channels, After: after, Limit: 50})
		if err != nil || len(page) != 50 {
			t.Fatalf("%s: page of %d rows, %v", what, len(page), err)
		}
		for i := range page {
			r := page[i]
			if !r.ChannelID.IsZero() && !slices.Contains(channels, r.ChannelID) {
				t.Fatalf("%s: a run of another channel", what)
			}
			if seen[r.ID] || (last != nil && (r.FinishedAt.After(last.FinishedAt) || r.FinishedAt.Equal(last.FinishedAt) && compareID(r.ID, last.ID) > 0)) {
				t.Fatalf("%s: row %v out of keyset order", what, r.ID)
			}
			seen[r.ID], last = true, &page[i]
		}
		after = &app.RunKey{FinishedAt: last.FinishedAt, ID: last.ID}
	}
	took := time.Since(start)
	t.Logf("listRunHistory read 250 runs of %s (500 runs without a channel) in %v", what, took)
	if took > 5*time.Second {
		t.Fatalf("%s: five history pages took %v", what, took)
	}
}
