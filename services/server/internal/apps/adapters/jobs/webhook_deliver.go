// SPDX-License-Identifier: Apache-2.0

// Package jobs is the adapter of the apps module to platform/jobs (M2-26): the job
// apps.webhook_deliver on the queue delivery, which runs one delivery attempt of a subscription
// (docs/spec/02-architecture.md "Job catalogue"), and the DeliveryScheduler of the use cases over
// jobs.Inserter.InsertTx.
//
// Example:
//
//	sched := &jobs.Scheduler{}
//	svc, _ := app.NewWebhooks(cfg, app.WebhookDeps{Scheduler: sched, ...})
//	_ = jobs.Register(reg, svc, svc.Lease(), apps) // every role
//	sched.Bind(runtime.Inserter()) // after the runtime of the role exists
package jobs

import (
	"context"
	stdsync "sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/apps/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
)

// KindWebhookDeliver is the kind of the job.
const KindWebhookDeliver = "apps.webhook_deliver"

// WebhookDeliver are the arguments of the job: only the subscription (02 "Usage": IDs only).
type WebhookDeliver struct {
	SubscriptionID ids.ID `json:"subscription_id"`
}

// Kind returns KindWebhookDeliver.
func (WebhookDeliver) Kind() string { return KindWebhookDeliver }

// Deliverer is the use case the job runs (app.WebhookService.Deliver).
type Deliverer interface {
	// Deliver runs one attempt of the subscription; its error makes River retry the job.
	Deliver(ctx context.Context, subscriptionID ids.ID) error
}

// Handler works the job: one attempt. The attempt is idempotent through the claimed attempt and
// the lease, so a retry after an error is safe.
type Handler struct {
	Deliverer Deliverer
}

// Work runs the attempt once.
func (h Handler) Work(ctx context.Context, j jobs.Job[WebhookDeliver]) error {
	return h.Deliverer.Deliver(ctx, j.Args.SubscriptionID)
}

// Register adds the handler on the queue delivery. Every role builds the same registry: the api
// role inserts the job (redeliverWebhook, subscription changes), worker and all run it. d may be
// nil only where no job runs (tests of the registration). timeout is River's job timeout of the
// kind, app.WebhookConfig.Lease: an attempt sends within webhook.delivery_timeout after its claim,
// so the job ends before its lease and a hanging receiver is recorded as a failed attempt instead
// of being cut off by River's default timeout; zero means River's default. The error is the
// rejected registration. It also adds apps.cards_disable with the use case c (RegisterCards, V3-80).
func Register(reg *jobs.Registry, d Deliverer, timeout time.Duration, c CardsDisabler) error {
	if err := jobs.Register[WebhookDeliver](reg, Handler{Deliverer: d}, jobs.HandlerOptions{Queue: jobs.QueueDelivery, Timeout: timeout}); err != nil {
		return err
	}
	return RegisterCards(reg, c)
}

// Scheduler implements app.DeliveryScheduler over jobs.Inserter.InsertTx. The use cases are built
// before the job runtime of the role, so internal/wire binds the inserter once the runtime exists
// (Bind); a Schedule before that is an internal error. It is safe for concurrent use.
type Scheduler struct {
	mu  stdsync.RWMutex
	ins jobs.Inserter
}

// Compile-time check: Scheduler is the outgoing port of the use cases.
var _ app.DeliveryScheduler = (*Scheduler)(nil)

// Bind sets the inserter of the job runtime.
func (s *Scheduler) Bind(ins jobs.Inserter) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.ins = ins
}

// Schedule inserts apps.webhook_deliver of the subscription in the ambient unit of work, to run at
// or after at.
func (s *Scheduler) Schedule(ctx context.Context, subscriptionID ids.ID, at time.Time) error {
	s.mu.RLock()
	ins := s.ins
	s.mu.RUnlock()
	if ins == nil {
		return errs.New(errs.CodeInternalError, "apps: the delivery scheduler has no job runtime")
	}
	return ins.InsertTx(ctx, WebhookDeliver{SubscriptionID: subscriptionID}, &jobs.InsertOptions{ScheduledAt: at})
}

// KindCardsDisable is the kind of the job that disables the components of the cards of a
// suspended or uninstalled app in pages after the commit (V3-80).
const KindCardsDisable = "apps.cards_disable"

// CardsDisable are the arguments of apps.cards_disable (02 "Usage": IDs only): the app and the
// cutoff, a UUIDv7 drawn in the unit of the suspension or uninstallation; only cards with a smaller
// message ID are disabled.
type CardsDisable struct {
	AppID    ids.ID `json:"app_id"`
	CutoffID ids.ID `json:"cutoff_id"`
}

// Kind returns KindCardsDisable.
func (CardsDisable) Kind() string { return KindCardsDisable }

// CardsDisabler is the use case apps.cards_disable runs (app.Service.DisableCards).
type CardsDisabler interface {
	DisableCards(ctx context.Context, appID, cutoffID ids.ID) error
}

// CardsHandler works apps.cards_disable; every page commits on its own and only active
// components change, so a retry continues safely.
type CardsHandler struct {
	Disabler CardsDisabler
}

// Work runs the use case for the app of the job.
func (h CardsHandler) Work(ctx context.Context, j jobs.Job[CardsDisable]) error {
	return h.Disabler.DisableCards(ctx, j.Args.AppID, j.Args.CutoffID)
}

// RegisterCards adds the handler of apps.cards_disable on the queue maintenance. d may be nil only
// where no job runs. The error is the rejected registration.
func RegisterCards(reg *jobs.Registry, d CardsDisabler) error {
	return jobs.Register[CardsDisable](reg, CardsHandler{Disabler: d}, jobs.HandlerOptions{Queue: jobs.QueueMaintenance})
}

// Compile-time check: Scheduler also schedules apps.cards_disable.
var _ app.CardsScheduler = (*Scheduler)(nil)

// ScheduleCardsDisable inserts apps.cards_disable of the app and its cutoff in the ambient unit of
// work, so it runs only after the suspension or uninstallation committed.
func (s *Scheduler) ScheduleCardsDisable(ctx context.Context, appID, cutoffID ids.ID) error {
	s.mu.RLock()
	ins := s.ins
	s.mu.RUnlock()
	if ins == nil {
		return errs.New(errs.CodeInternalError, "apps: the cards scheduler has no job runtime")
	}
	return ins.InsertTx(ctx, CardsDisable{AppID: appID, CutoffID: cutoffID}, nil)
}
