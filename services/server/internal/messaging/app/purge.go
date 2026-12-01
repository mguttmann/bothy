// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/chat"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// Purge is the use case of the job messaging.purge_deleted (FEAT-delete-spaces-chats, D-DEL-1,
// 20 4.2a): for every space, channel and thread whose undo window passed and that is not purged
// yet, oldest deletion first, it deletes the live messages through the deletion path of 20 4.2
// (tombstone, revisions, mentions, reactions, pin, attachments to files.purge_objects, event
// redaction, message.deleted without deleted_by, no audit entry), each message in its own unit of
// work, in batches, after chat claimed the item under its row lock (D-DEL-SRV-10 a); then chat
// clears the titles and topics and sets purged_at. It is idempotent
// and resumable: a run that stops anywhere leaves the item due, and the next run goes on with
// the messages that are left.
type Purge struct {
	r     *Retention
	chat  chat.Purges
	batch int
}

// Purge returns the use case over the deletion path of the service, the purge port of chat and
// the batch size (retention.batch_size); a batch below 1 is 1.
func (s *Service) Purge(p chat.Purges, batch int) *Purge {
	return &Purge{r: s.Retention(), chat: p, batch: max(batch, 1)}
}

// Run first releases the project bindings of purged forums that are not released yet (a folder
// move that ended since the last run, or a forum purged before the release existed,
// FIX-delete-releases-binding), then purges every due item and returns the number of deleted
// messages. Errors: those of the database, and internal when a round over the messages of an item
// deletes none of them, so a persistent refusal cannot loop.
func (p *Purge) Run(ctx context.Context) (int, error) {
	if _, err := p.chat.ReleaseFinalBindings(ctx); err != nil {
		return 0, err
	}
	total := 0
	for {
		items, err := p.chat.DuePurges(ctx, p.batch)
		if err != nil {
			return total, err
		}
		for _, t := range items {
			n, err := p.item(ctx, t)
			total += n
			if err != nil {
				return total, err
			}
		}
		if len(items) < p.batch {
			return total, nil
		}
	}
}

// item claims t in chat, then deletes its live messages in batches and finishes it in chat; an item
// that is no longer due when claimed (restored since DuePurges read it) keeps every message.
func (p *Purge) item(ctx context.Context, t chat.PurgeTarget) (int, error) {
	if due, err := p.chat.ClaimPurge(ctx, t); err != nil || !due {
		return 0, err
	}
	total, err := p.messages(ctx, t)
	if err != nil {
		return total, err
	}
	return total, p.chat.FinishPurge(ctx, t)
}

// messages deletes the live messages of the claimed item t in batches and returns their number.
func (p *Purge) messages(ctx context.Context, t chat.PurgeTarget) (int, error) {
	total := 0
	for {
		list, err := p.r.s.d.Store.LiveMessagesOfDeleted(ctx, t.ChannelIDs, t.ThreadIDs, p.batch)
		if err != nil {
			return total, err
		}
		if len(list) == 0 {
			break
		}
		deleted := 0
		for _, m := range list {
			done, err := p.r.remove(ctx, m)
			if err != nil {
				return total + deleted, err
			}
			if done {
				deleted++
			}
		}
		total += deleted
		if deleted == 0 {
			return total, errs.New(errs.CodeInternalError, "messaging: a purge round deleted no message of a deleted item")
		}
	}
	return total, nil
}
