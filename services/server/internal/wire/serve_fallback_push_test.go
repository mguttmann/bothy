// SPDX-License-Identifier: Apache-2.0

package wire_test

import (
	"context"
	"encoding/json"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/gateway/adapters/wstest"
	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/notify/adapters/fakepush"
	notifyapp "github.com/OWNER/bothy/services/server/internal/notify/app"
	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/internal/wire"
)

// ackHint is the part of a notification.created the fallback test reads.
type ackHint struct {
	Type    string `json:"type"`
	Payload struct {
		NID          string `json:"nid"`
		Kind         string `json:"kind"`
		AckRequested bool   `json:"ack_requested"`
	} `json:"payload"`
}

// nextAckHint reads the frames of c until a notification.created arrives; it fails the test after
// testkit.Patience.
func nextAckHint(t *testing.T, c *wstest.Client) ackHint {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), testkit.Patience)
	defer cancel()
	for {
		op, d, err := c.Next(ctx)
		if err != nil {
			t.Fatalf("no notification.created: %v", err)
		}
		if op != "dispatch" {
			continue
		}
		var h ackHint
		if err := json.Unmarshal(d, &h); err != nil {
			t.Fatal(err)
		}
		if h.Type == "notification.created" {
			return h
		}
	}
}

// handleOf reads the handle of a principal as the schema owner.
func (w *gwWorld) handleOf(principal ids.ID) string {
	w.t.Helper()
	w.mu.Lock()
	if w.owner == nil {
		w.owner = w.db.Pool(w.t, pg.RoleOwner)
	}
	pool := w.owner
	w.mu.Unlock()
	var h string
	if err := pool.QueryRow(context.Background(), `SELECT handle FROM principals WHERE id = $1`, principal.String()).Scan(&h); err != nil {
		w.t.Fatal(err)
	}
	return h
}

// fallbackDone reports whether the job notify.fallback_push of nid is finalized.
func (w *dlWorld) fallbackDone(nid string) bool {
	var n int64
	w.scan(`SELECT count(*) FROM jobs.river_job WHERE kind = 'notify.fallback_push' AND args->>'notification_id' = '`+nid+
		`' AND finalized_at IS NOT NULL`, &n)
	return n == 1
}

// TestServeAll_FallbackPush (V3-76, 13 4.7, end to end in role all): a started process with the
// real gateway, the consumer push, River and a fake FCM. Sam's laptop holds a live connection and
// a push registration, as a phone does in the moment after its app went to the background. A
// mention of Sam reaches the connection as notification.created with ack_requested; Sam does not
// acknowledge it, and after notify.fallback_push_after the same nid arrives as a push. A second
// mention that Sam acknowledges on receipt becomes no push: its fallback job ends without a send.
func TestServeAll_FallbackPush(t *testing.T) {
	t.Parallel()
	fcm := fakepush.New("fcm", nil)
	w := newDeliveryWorldRole(t, wire.RoleAll, wire.Deps{PushProviders: []notifyapp.PushProvider{fcm}},
		"BOTHY_CONSUMER__POLL_INTERVAL=50ms", "BOTHY_NOTIFY__FALLBACK_PUSH_AFTER=1s")
	space := w.newSpace("Support")
	support := w.newChannel(space, "support")
	sam := w.newPerson("sam", identity.DeviceStateActive)
	w.grant(sam.user, "user", "channel", support.id)
	reg := ids.New()
	w.sql(`INSERT INTO push_registrations (id, user_id, device_id, auth_session_id, provider, token, app_id, created_at)
		VALUES ($1, $2, $3, $4, 'fcm', $5, 'com.example.app', now())`,
		reg.String(), sam.user.String(), sam.device.String(), sam.set.Session.ID.String(), "device-token-"+ids.New().String())
	samC, _ := w.ready(t, w.params(sam))
	marker(t, samC)
	mention := "@" + w.handleOf(sam.user) + " "

	w.post(support.thread, mention+"the export is back")
	first := nextAckHint(t, samC)
	if first.Payload.Kind != "mention" || !first.Payload.AckRequested || first.Payload.NID == "" {
		t.Fatalf("notification.created %+v, want a mention with ack_requested", first.Payload)
	}
	testkit.Until(t, "the fallback push of the unacknowledged hint", func() bool {
		for _, c := range fcm.CallsFor(reg) {
			if c.Notification.ID.String() == first.Payload.NID {
				return true
			}
		}
		return false
	})
	if c := fcm.CallsFor(reg)[0]; c.Notification.Kind != "mention" || c.Notification.ThreadID.String() != support.thread {
		t.Fatalf("fallback push %s", c)
	}

	w.post(support.thread, mention+"and the import too")
	second := nextAckHint(t, samC)
	if second.Payload.NID == first.Payload.NID || !second.Payload.AckRequested {
		t.Fatalf("second hint %+v", second.Payload)
	}
	if err := samC.Send("notification.ack", map[string]any{"nid": second.Payload.NID}); err != nil {
		t.Fatal(err)
	}
	testkit.Until(t, "the fallback job of the acknowledged hint ends", func() bool { return w.fallbackDone(second.Payload.NID) })
	for _, c := range fcm.CallsFor(reg) {
		if c.Notification.ID.String() == second.Payload.NID {
			t.Fatalf("an acknowledged hint became a push: %s", c)
		}
	}
	if n := len(fcm.CallsFor(reg)); n != 1 {
		t.Fatalf("%d pushes, want only the one of the unacknowledged hint", n)
	}
	// The acknowledgement answers nothing: the next frame is the marker, not an error.
	marker(t, samC)
}
