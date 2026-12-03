// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Fallback is the use case of the job notify.fallback_push (13 4.7,
// docs/decisions.d/V3-NOTIFY-FALLBACK.md), in one unit of work: a job older than push.max_age
// (now - DueAt) gives the skip expired; a hint that a client of the recipient acknowledged
// (Acknowledge) ends without a push; otherwise one notify.push_send of the same hint (the same
// nid, kind, pointers, quiet flag, count and t0) per registration of the job, due now. The sends
// check registration, device, rights and age of that moment as every push does (Send), and the
// app shows a nid it already showed only once (13 4.7).
//
// Errors: those of the read of the marker and of the inserts; River retries the job.
func (p *Push) Fallback(ctx context.Context, job FallbackJob) error {
	var expired bool
	err := p.d.UoW.Do(ctx, func(ctx context.Context) error {
		expired = false
		if p.d.Clock.Now().Sub(job.DueAt) > p.cfg.MaxAge {
			expired = true
			return nil
		}
		acked, err := p.d.Scheduler.Acknowledged(ctx, job.NotificationID, job.RecipientID)
		if err != nil || acked {
			return err
		}
		for _, reg := range job.Registrations {
			send := PushJob{
				NotificationID: job.NotificationID, RegistrationID: reg, RecipientID: job.RecipientID, ThreadID: job.ThreadID,
				MessageID: job.MessageID, TargetID: job.TargetID, Kind: job.Kind, Quiet: job.Quiet, Count: job.Count,
				DueAt: job.DueAt, Attempt: 1,
			}
			if err := p.d.Scheduler.Send(ctx, send, time.Time{}); err != nil {
				return err
			}
		}
		return nil
	})
	if err != nil {
		return err
	}
	if expired {
		p.d.Metrics.Skipped(ctx, skipReasonExpired)
	}
	return nil
}

// Acknowledge records that a client of user received the gateway hint nid (the op
// notification.ack, 13 4.7): in one unit of work the marker notify.hint_ack of the nid and user,
// pending for push.max_age, so the fallback push of the hint, which is dropped as expired after
// push.max_age anyway, finds it. The gateway calls it only for a hint with ack_requested that the
// same connection received; a second acknowledgement of the same hint adds nothing.
//
// Errors: those of the insert.
func (p *Push) Acknowledge(ctx context.Context, user, nid ids.ID) error {
	until := p.d.Clock.Now().Add(p.cfg.MaxAge)
	return p.d.UoW.Do(ctx, func(ctx context.Context) error {
		return p.d.Scheduler.Acknowledge(ctx, nid, user, until)
	})
}
