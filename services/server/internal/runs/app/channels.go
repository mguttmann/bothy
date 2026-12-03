// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"log/slog"

	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// channelBackfillBatch is the page size of runs.channel_backfill, and channelBackfillPages the
// most pages one run of the job fills; the next run continues (V3-79).
const (
	msgChannelBackfill   = "runs: channel backfill filled runs"
	logKeyFilled         = "filled"
	channelBackfillBatch = 500
	channelBackfillPages = 20
)

// OnThreadMoved is the in-transaction subscriber of chat.ThreadMoved (V3-79): every run of the
// moved thread gets the target channel in runs.channel_id, in the transaction of the move, which
// holds the thread row FOR UPDATE; it runs before the subscribers of messaging, sync and files, so
// the move locks thread, runs, then messages, the order of a run transition (run row, then the
// triggering message). A path that locks a run and then the thread row (a team input copy) can
// still meet a move in a deadlock, which the unit of work retries (40P01). Until
// Bind it does nothing; the reads never trust the copy alone, so a missed write only hides a run
// from the lists of its new channel until the next move. Errors: those of the database, which roll
// the move back.
func (a *Acceptor) OnThreadMoved(ctx context.Context, ev chat.ThreadMoved) error {
	s := a.svc.Load()
	if s == nil {
		return nil
	}
	return s.core.d.Repo.MoveRunsOfThread(ctx, ev.ThreadID, ev.ToChannelID)
}

// ChannelBackfill is the use case of the periodic job runs.channel_backfill (V3-79, upgrade.md
// rule M7): it reads the runs without a channel in pages of channelBackfillBatch by ascending id,
// at most channelBackfillPages pages per run, from where the last run on this node stopped, resolves their threads through chat.Threads.Locate
// and writes the channel of each found thread in one short unit of work per page, only where
// runs.channel_id is still NULL (a concurrent thread.move wins). A run whose thread chat no longer
// resolves stays without a channel; the reads keep such rows and drop them through Locate. The
// rows are the runs written before the column existed and the runs Open wrote since the last run of
// the job (Open writes no channel, so a run opened during a move of its thread cannot keep the old
// one). Errors: those of the database and of chat; River retries the job.
func (s *runLifecycle) ChannelBackfill(ctx context.Context) error {
	var after ids.ID
	if p := s.backfillAfter.Load(); p != nil {
		after = *p
	}
	var filled int64
	defer func() {
		if filled > 0 {
			// The progress of the backfill (upgrade.md rule M7): a count, never an id.
			s.d.Log.LogAttrs(ctx, slog.LevelInfo, msgChannelBackfill, slog.Int64(logKeyFilled, filled))
		}
	}()
	for range channelBackfillPages {
		page, err := s.d.Repo.RunsWithoutChannel(ctx, after, channelBackfillBatch)
		if err != nil {
			return err
		}
		if len(page) > 0 {
			n, err := s.fillChannels(ctx, page)
			filled += n
			if err != nil {
				return err
			}
		}
		if len(page) < channelBackfillBatch {
			// The end of the ids: the next run starts from the beginning again.
			s.backfillAfter.Store(nil)
			return nil
		}
		after = page[len(page)-1].ID
		next := after
		s.backfillAfter.Store(&next)
	}
	return nil
}

// fillChannels writes the channels of one page of runs without a channel and returns how many it
// wrote.
func (s *runLifecycle) fillChannels(ctx context.Context, page []RunThread) (int64, error) {
	threads := make([]ids.ID, 0, len(page))
	seen := make(map[ids.ID]bool, len(page))
	for _, r := range page {
		if !seen[r.ThreadID] {
			seen[r.ThreadID] = true
			threads = append(threads, r.ThreadID)
		}
	}
	infos, err := s.d.Threads.Locate(ctx, threads)
	if err != nil {
		return 0, err
	}
	channel := make(map[ids.ID]ids.ID, len(infos))
	for _, in := range infos {
		channel[in.ID] = in.ChannelID
	}
	fills := make([]RunChannel, 0, len(page))
	for _, r := range page {
		if ch, ok := channel[r.ThreadID]; ok && !ch.IsZero() {
			fills = append(fills, RunChannel{ID: r.ID, ChannelID: ch})
		}
	}
	if len(fills) == 0 {
		return 0, nil
	}
	var n int64
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		var err error
		n, err = s.d.Repo.FillRunChannels(ctx, fills)
		return err
	})
	return n, err
}
