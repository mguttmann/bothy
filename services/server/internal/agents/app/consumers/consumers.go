// SPDX-License-Identifier: Apache-2.0

package consumers

import (
	"context"
	"errors"

	"github.com/OWNER/bothy/services/server/internal/agents"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/kit"
	"github.com/OWNER/bothy/services/server/internal/agents/app/internal/late"
	"github.com/OWNER/bothy/services/server/internal/agents/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Service implements agents.Consumers and agents.ConsumerAPI over agent_consumer_cursors
// (brief M2-07 notes 2, 8, 10 and 11). Every call of an actor authorizes agent.events.consume on
// the descriptor {kind agent, id actor, owner actor}, so agent-self decides: an agent passes for
// itself, a person or app gets forbidden with reason subject_kind_not_allowed and no row is
// created. It is safe for concurrent use.
type Service struct {
	store Store
	az    authorize.Authorizer
	// maxConsumers is agent.max_consumers.
	maxConsumers int

	// feed is the source port of the REST operations (the gateway engine), bound by BindFeed.
	feed *late.Port[agents.ConsumerFeed]
}

// Compile-time checks: the incoming ports.
var (
	_ agents.Consumers   = (*Service)(nil)
	_ agents.ConsumerAPI = (*Service)(nil)
)

// New returns the consumer use cases over store and az. The feed of the REST operations
// is bound later with BindFeed, because the delivery engine of the gateway that implements it needs
// these use cases first. maxConsumers is agent.max_consumers. Errors: a missing collaborator or a
// maxConsumers below 1.
func New(store Store, az authorize.Authorizer, maxConsumers int) (*Service, error) {
	if store == nil || az == nil {
		return nil, errors.New("agents: New needs the store and the authorizer")
	}
	if maxConsumers < 1 {
		return nil, errors.New("agents: agent.max_consumers must be positive")
	}
	return &Service{store: store, az: az, maxConsumers: maxConsumers, feed: late.New[agents.ConsumerFeed]("agents consumer feed (gateway)")}, nil
}

// BindFeed binds the source port of the REST operations (the gateway engine, internal/wire).
func (s *Service) BindFeed(f agents.ConsumerFeed) { s.feed.Bind(f) }

// CheckBound returns an error naming the feed while internal/wire has not bound it; the start of
// the roles api and all fails with it (V3-74).
func (s *Service) CheckBound() error { return late.Check(s.feed) }

// source returns the bound feed. Errors: internal before BindFeed.
func (s *Service) source() (agents.ConsumerFeed, error) {
	feed, ok := s.feed.Get()
	if !ok {
		return nil, errs.New(errs.CodeInternalError, "agents: no consumer feed bound")
	}
	return feed, nil
}

// authorizeConsume authorizes agent.events.consume for the actor of ctx on itself and returns the
// key of consumer. Errors: the decision of authorize, validation_failed on #path/consumer for an
// invalid name (the chain checks the path first; the gateway passes only valid names).
func (s *Service) authorizeConsume(ctx context.Context, consumer string) (agents.ConsumerKey, error) {
	a, ok := actor.FromContext(ctx)
	if !ok {
		a = actor.Anonymous()
	}
	d, err := s.az.Authorize(ctx, a, authorize.ActionAgentEventsConsume, kit.AgentResource(a.ID))
	if err != nil {
		return agents.ConsumerKey{}, err
	}
	if err := d.Err(); err != nil {
		return agents.ConsumerKey{}, err
	}
	if !domain.ValidConsumerName(consumer) {
		return agents.ConsumerKey{}, errs.New(errs.CodeValidationFailed, "the consumer name is not a lower-case identifier").
			WithFields(errs.FieldError{Pointer: "#path/consumer", Code: domain.FieldPattern, Detail: "not a lower-case identifier"})
	}
	return agents.ConsumerKey{AgentID: a.ID, Consumer: consumer}, nil
}

// Take implements agents.Consumers.
func (s *Service) Take(ctx context.Context, consumer string, holder ids.ID, head int64) (agents.ConsumerState, error) {
	key, err := s.authorizeConsume(ctx, consumer)
	if err != nil {
		return agents.ConsumerState{}, err
	}
	acked, created, limited, err := s.store.TakeConsumer(ctx, key, holder, head, s.maxConsumers)
	if err != nil {
		return agents.ConsumerState{}, err
	}
	if limited {
		// A further name of an agent at agent.max_consumers (04 15.1 item 6): the bound keeps an
		// adapter with changing names from creating rows, runners and locks without end.
		return agents.ConsumerState{}, errs.New(errs.CodeForbidden, "the agent has agent.max_consumers consumers").
			WithReason(agents.ReasonConsumerLimit)
	}
	return agents.ConsumerState{Consumer: consumer, AckedSeq: acked, Created: created}, nil
}

// AcceptAck implements agents.Consumers.
func (s *Service) AcceptAck(ctx context.Context, consumer string, seq, head int64) error {
	if _, err := s.authorizeConsume(ctx, consumer); err != nil {
		return err
	}
	_, err := domain.CheckAck(seq, -1, head)
	return err
}

// Save implements agents.Consumers.
func (s *Service) Save(ctx context.Context, key agents.ConsumerKey, holder ids.ID, acked int64) error {
	found, err := s.store.SaveConsumerAck(ctx, key, holder, acked)
	return fenced(found, err)
}

// Restart implements agents.Consumers.
func (s *Service) Restart(ctx context.Context, key agents.ConsumerKey, holder ids.ID, seq int64) error {
	found, err := s.store.RestartConsumer(ctx, key, holder, seq)
	return fenced(found, err)
}

// fenced maps the result of a fenced statement: no row is ErrConsumerReplaced.
func fenced(found bool, err error) error {
	switch {
	case err != nil:
		return err
	case !found:
		return agents.ErrConsumerReplaced
	}
	return nil
}

// State implements agents.ConsumerAPI (getConsumerState): reading never creates a cursor; the
// first connection creates it (04 section 15.1 item 2).
func (s *Service) State(ctx context.Context, consumer string) (agents.ConsumerView, error) {
	key, err := s.authorizeConsume(ctx, consumer)
	if err != nil {
		return agents.ConsumerView{}, err
	}
	feed, err := s.source()
	if err != nil {
		return agents.ConsumerView{}, err
	}
	acked, found, err := s.store.GetConsumer(ctx, key)
	if err != nil {
		return agents.ConsumerView{}, err
	}
	if !found {
		return agents.ConsumerView{}, errs.New(errs.CodeNotFound, "")
	}
	head, _, err := feed.Head(ctx)
	if err != nil {
		return agents.ConsumerView{}, err
	}
	return agents.ConsumerView{Consumer: consumer, AckedSeq: acked, HeadSeq: head}, nil
}

// Poll implements agents.ConsumerAPI (pollAgentEvents): authorize, then the feed of the gateway
// engine, which takes the consumer over for the REST window of this process. A page with a resync
// reason answers 410 resync_required with the reason; the cursor was moved to the head.
func (s *Service) Poll(ctx context.Context, consumer string, limit int) (agents.FeedPage, error) {
	if _, err := s.authorizeConsume(ctx, consumer); err != nil {
		return agents.FeedPage{}, err
	}
	feed, err := s.source()
	if err != nil {
		return agents.FeedPage{}, err
	}
	page, err := feed.Poll(withoutActingFor(ctx), consumer, limit)
	if err != nil {
		return agents.FeedPage{}, err
	}
	if page.Resync != "" {
		return agents.FeedPage{}, errs.New(errs.CodeResyncRequired, "the consumer was moved to the head").WithReason(page.Resync)
	}
	return page, nil
}

// withoutActingFor returns ctx with the actor's Invocation-Token binding removed (07 guard rule
// SR9, section 8.1 row "Agent consumers", brief M2-14 design note 6): an agent consumer receives
// by its own grants, so the feed of pollAgentEvents must never be narrowed by the binding (the
// feed reads in filter mode, which stays bound, and would skip events for good). The binding was
// already checked by authorizeConsume, so an invalid header or an ended run still refuses the
// poll.
func withoutActingFor(ctx context.Context) context.Context {
	a, ok := actor.FromContext(ctx)
	if !ok || !a.ActingFor.Present() {
		return ctx
	}
	a.ActingFor = actor.ActingFor{}
	return actor.WithActor(ctx, a)
}

// Ack implements agents.ConsumerAPI (ackAgentEvents): the head of the serving process, CheckAck,
// then the monotone write without holder condition (idempotency-exempt), then the window of the
// key in this process learns it. It never takes the consumer over.
func (s *Service) Ack(ctx context.Context, consumer string, seq int64) (agents.ConsumerView, error) {
	key, err := s.authorizeConsume(ctx, consumer)
	if err != nil {
		return agents.ConsumerView{}, err
	}
	feed, err := s.source()
	if err != nil {
		return agents.ConsumerView{}, err
	}
	head, _, err := feed.Head(ctx)
	if err != nil {
		return agents.ConsumerView{}, err
	}
	if _, err := domain.CheckAck(seq, -1, head); err != nil {
		return agents.ConsumerView{}, err
	}
	acked, found, err := s.store.AckConsumer(ctx, key, seq)
	if err != nil {
		return agents.ConsumerView{}, err
	}
	if !found {
		return agents.ConsumerView{}, errs.New(errs.CodeNotFound, "")
	}
	feed.Acked(ctx, key, acked)
	return agents.ConsumerView{Consumer: consumer, AckedSeq: acked, HeadSeq: head}, nil
}

// Store is the outgoing port over agent_consumer_cursors (implemented by
// adapters/postgres). Every method is one statement on one row; it runs in the ambient transaction
// of ctx when there is one and on the pool otherwise, because the save ticker of the gateway has no
// request (docs/DECISIONS.md D-M2-07). Errors are kernel/errs errors without SQL text or values.
type Store interface {
	// TakeConsumer creates the row of key at head with holder, or sets holder on the existing row,
	// and returns acked_seq and whether the row was created; limited is true, and nothing is
	// written, when the row is missing and the agent of key already has maxConsumers rows.
	TakeConsumer(ctx context.Context, key agents.ConsumerKey, holder ids.ID, head int64, maxConsumers int) (acked int64, created, limited bool,
		err error)
	// SaveConsumerAck raises acked_seq of key to acked while holder holds it; found is false when
	// no row of key is held by holder.
	SaveConsumerAck(ctx context.Context, key agents.ConsumerKey, holder ids.ID, acked int64) (found bool, err error)
	// RestartConsumer sets acked_seq of key to seq while holder holds it; found as SaveConsumerAck.
	RestartConsumer(ctx context.Context, key agents.ConsumerKey, holder ids.ID, seq int64) (found bool, err error)
	// AckConsumer raises acked_seq of key to seq without a holder condition and returns the stored
	// value; found is false for an unknown consumer.
	AckConsumer(ctx context.Context, key agents.ConsumerKey, seq int64) (acked int64, found bool, err error)
	// GetConsumer reads acked_seq of key; found is false for an unknown consumer.
	GetConsumer(ctx context.Context, key agents.ConsumerKey) (acked int64, found bool, err error)
}
