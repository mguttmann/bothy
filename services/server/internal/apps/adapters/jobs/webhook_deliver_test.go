// SPDX-License-Identifier: Apache-2.0

package jobs_test

import (
	"context"
	"reflect"
	"testing"
	"time"

	appsjobs "github.com/OWNER/bothy/services/server/internal/apps/adapters/jobs"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
)

// deliverer records the subscriptions it was asked for.
type deliverer struct{ got []ids.ID }

func (d *deliverer) Deliver(_ context.Context, id ids.ID) error {
	d.got = append(d.got, id)
	return nil
}

// TestWebhookDeliverJob: the kind apps.webhook_deliver on the queue delivery with arguments of IDs
// only; the handler runs the attempt of its subscription; an unbound scheduler refuses.
func TestWebhookDeliverJob(t *testing.T) {
	t.Parallel()
	reg := jobs.NewRegistry()
	d := &deliverer{}
	if err := appsjobs.Register(reg, d, time.Minute, nil); err != nil {
		t.Fatal(err)
	}
	if q, ok := reg.Queue(appsjobs.KindWebhookDeliver); !ok || q != jobs.QueueDelivery {
		t.Fatalf("queue %q %v", q, ok)
	}
	if err := jobs.ValidateArgsType(reflect.TypeFor[appsjobs.WebhookDeliver]()); err != nil {
		t.Fatal(err)
	}
	sub := ids.New()
	if err := (appsjobs.Handler{Deliverer: d}).Work(context.Background(), jobs.Job[appsjobs.WebhookDeliver]{Args: appsjobs.WebhookDeliver{SubscriptionID: sub}}); err != nil ||
		len(d.got) != 1 || d.got[0] != sub {
		t.Fatalf("Work: %v %v", err, d.got)
	}
	var s appsjobs.Scheduler
	if err := s.Schedule(context.Background(), sub, time.Now()); errs.KindOf(err) != errs.KindInternal {
		t.Fatalf("unbound scheduler: %v", err)
	}
}

// TestRegister_RejectedDelivery (V3-80): a rejected registration of apps.webhook_deliver is the
// error of Register, and apps.cards_disable is not added after it.
func TestRegister_RejectedDelivery(t *testing.T) {
	t.Parallel()
	reg := jobs.NewRegistry()
	if err := appsjobs.Register(reg, &deliverer{}, -time.Second, nil); err == nil {
		t.Fatal("a negative timeout was registered")
	}
	if _, ok := reg.Queue(appsjobs.KindCardsDisable); ok {
		t.Fatal("apps.cards_disable was registered after the rejected delivery")
	}
}

// TestScheduleCardsDisable_Unbound (V3-80): a scheduler without a job runtime refuses
// apps.cards_disable with internal_error instead of dropping it.
func TestScheduleCardsDisable_Unbound(t *testing.T) {
	t.Parallel()
	var s appsjobs.Scheduler
	if err := s.ScheduleCardsDisable(context.Background(), ids.New(), ids.New()); errs.KindOf(err) != errs.KindInternal {
		t.Fatalf("unbound scheduler: %v", err)
	}
}
