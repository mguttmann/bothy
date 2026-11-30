// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// The outgoing ports of the gateway across several api nodes (M7-17, docs/spec/02-architecture.md
// sections 11.6 and 16; docs/decisions.d/M7-17.md). adapters/postgres implements both.

// SignalSender sends one encoded gateway signal (domain.EncodeSignal) on the channel ephemeral, in
// its own statement outside any transaction, to every node that listens, the sender included
// (each node ignores its own). It is safe for concurrent use. Errors: those of the statement; the
// caller logs them and drops the signal, because ephemeral events are at most once (04 9 point 4).
type SignalSender interface {
	Send(ctx context.Context, payload []byte) error
}

// HintPreview holds the preview fields of notification.created (13 6.3 and 6.4, schema
// NotificationCreatedPayload): the names of the place, the display name of the author, the excerpt
// and the number of attachments. A zero value is an absent member.
type HintPreview struct {
	SpaceName, ChannelName, ThreadTitle, SenderDisplayName, Excerpt string
	AttachmentCount                                                 int
}

// HintPreviews builds the preview fields of a hint that reached this node as a signal. A signal
// carries IDs only (02 11.6), so the node that holds the connection of the recipient builds what
// notification.created shows (13 6.3). internal/wire implements it with the preview builder of
// notify, the one of the job notify.gateway_send: the fields of the recipient's
// notify.preview_mode for a kind that points at a message; nothing for the mode none, for an
// unknown or deleted message and for a message of kind run or system; never an image.
//
// It does not authorize: the hub admits every connection with push.deliver on thread, the thread
// the signal names, before the frame leaves. That check covers the fields only of a message in
// that thread, and a signal is not a trusted pair of IDs (PostgreSQL lets every role that may
// connect send on the channel). So an implementation returns no field unless message lies in
// thread, and none for a zero thread.
//
// It is safe for concurrent use. Errors: those of the reads; the cluster then sends the hint with
// its IDs and logs the failure.
type HintPreviews interface {
	HintPreview(ctx context.Context, recipient ids.ID, kind string, thread, message ids.ID) (HintPreview, error)
}

// PresenceRow is one counted connection of this node for the table gateway_presence (03 4.16,
// R-DM-51): a live connection of a human with a device (D-M3-23-2), its gateway session, the
// focused threads after the checks of the gateway and the idle flag of the last focus op.
type PresenceRow struct {
	SessionID, PrincipalID, DeviceID ids.ID
	// Focus is never nil; empty for a connection without focus.
	Focus []ids.ID
	Idle  bool
}

// PresenceFlush is one write of the presence writer: the counted connections of Node now (Rows),
// the rows new or changed since the last successful write (Changed) and the sessions written then
// and no longer counted (Gone), at At; StaleBefore is At minus cluster.presence_ttl. Full asks
// for all rows (the periodic full flush that heals rows lost outside the writer's knowledge).
type PresenceFlush struct {
	Node            ids.ID
	Rows, Changed   []PresenceRow
	Gone            []ids.ID
	At, StaleBefore time.Time
	Full            bool
}

// PresenceStore is the outgoing port of the presence writer over gateway_presence and
// gateway_presence_nodes (M7-17 Design note 2, AUD-Q12): only the gateway, the owner of the
// tables, writes them (03 principle 12). Implementations are safe for concurrent use.
type PresenceStore interface {
	// Flush refreshes the node row of f.Node with f.At, writes f.Changed (with updated_at = f.At)
	// and deletes the rows of f.Gone; with f.Full, or when the node row was missing (the first
	// write, a row lost with the UNLOGGED tables or deleted as stale), it writes all of f.Rows
	// instead, deletes every other row of the node and the stale rows without a node row. Then it
	// deletes the node rows not refreshed since f.StaleBefore with the rows of their nodes
	// (cluster.presence_ttl). Errors: those of the database; nothing is half-applied.
	Flush(ctx context.Context, f PresenceFlush) error
	// DeleteNode deletes every row of node and its node row (a clean shutdown). Errors: those of
	// the database.
	DeleteNode(ctx context.Context, node ids.ID) error
}

// ClusterSignals is what the gateway and the consumer engine announce to the other api nodes
// (M7-17); Cluster implements it, and a process with cluster.mode single has none.
type ClusterSignals interface {
	// DeviceBound announces the binding bind of the session of device to a connection of this
	// node (identify or resume of a person).
	DeviceBound(ctx context.Context, device, session, bind ids.ID)
	// ConsumerTaken announces that session took a consumer of agent over on this node.
	ConsumerTaken(ctx context.Context, agent, session ids.ID)
}
