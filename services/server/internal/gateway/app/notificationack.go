// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"log/slog"

	"github.com/OWNER/bothy/services/server/internal/gateway/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// opNotificationAck is the client op that acknowledges a hint (13 4.7).
const opNotificationAck = "notification.ack"

// msgAckFailed is the Warn line of an acknowledgement that was not recorded; it names the error
// kind only, never a person, device or nid.
const msgAckFailed = "hint acknowledgement not recorded"

// HintAcknowledger records that a client of user received the gateway hint nid, so its fallback
// push is not sent (notify: Push.Acknowledge, 13 4.7). Errors: those of the write.
type HintAcknowledger interface {
	Acknowledge(ctx context.Context, user, nid ids.ID) error
}

// notificationAck is the handler of notification.ack (13 4.7, docs/decisions.d/V3-NOTIFY-FALLBACK.md):
// gateway.connect is authorized again (from the authorizer's cache; consumes nothing of
// rl.gateway_connect); then only a nid this connection was offered as a hint with ack_requested
// and has not acknowledged yet counts (Connection.takeAck), so a client can acknowledge only its
// own hints and each once, and an agent, which gets no hints, changes nothing. HintAcks records
// it. There is no reply frame; a failed write answers error with its code and keeps the
// connection, and the fallback push of that hint goes out.
func (g *Gateway) notificationAck(ctx context.Context, c *Connection, d any) error {
	in, ok := d.(NotificationAck)
	if !ok {
		return closeWith(domain.CloseDecodeError)
	}
	_, a := c.current()
	ctx = actor.WithActor(ctx, a)
	if err := g.authorizeConnect(ctx, a); err != nil {
		return err
	}
	if g.d.HintAcks == nil || !c.takeAck(in.NID) {
		return nil
	}
	if err := g.d.HintAcks.Acknowledge(ctx, a.ID, in.NID); err != nil {
		g.d.Log.LogAttrs(ctx, slog.LevelWarn, msgAckFailed, slog.String(logKeyErrorType, errs.KindOf(err).String()))
		if e, ok := errs.As(err); ok {
			return &OpError{Code: string(e.PublicCode())}
		}
		return &OpError{Code: string(errs.CodeInternalError)}
	}
	return nil
}
