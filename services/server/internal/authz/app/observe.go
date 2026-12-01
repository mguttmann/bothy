// SPDX-License-Identifier: Apache-2.0

package app

import (
	"container/list"
	"context"
	"sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/authz"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// structureEvents are the event types that change the path or the read-only state of a resource
// without a new rights version for every affected principal (04 section 8.1), and
// channel.settings_changed, which changes the mention switches of the channel facts that
// agent.invoke evaluates at delivery time (M2-02, docs/DECISIONS.md D-M2-02-8).
var structureEvents = map[string]bool{
	"channel.created": true, "channel.updated": true, "channel.archived": true, "space.archived": true, "thread.moved": true,
	"channel.settings_changed": true,
}

// credRef keys the delivery state of one credential: the principal with session, device and
// token, like cacheKey without the version.
type credRef struct {
	principal, session, device, token ids.ID
}

// builtAt is the rights version and structure generation a delivery snapshot was built at.
type builtAt struct {
	version int64
	gen     uint64
}

// deliveryState is the part of the rights cache that Observe drives (02 "Permission cache"): the
// highest rights version of the log so far, a process-wide structure generation, and per
// credential the version and generation of the snapshot the last delivery check built. A snapshot
// serves a delivery check while its version is at least the highest rights version the log has
// shown and its generation is current. The key is the process-wide version, not a floor per
// principal, because a rights change without a difference of visible targets writes no
// access.changed (04 section 8.2), for example the revocation of an API token; every later event
// carries the new version (docs/DECISIONS.md M1-65). The credentials are kept in least recently
// used order: above authz.snapshot_cache_max_entries the least recently used one is forgotten,
// which costs it one rebuild, and counted. It is safe for concurrent use.
type deliveryState struct {
	mu sync.Mutex
	// max bounds order; order holds the credRefs, the most recently used at the front.
	max   int
	order *list.List
	// built indexes the elements of order by principal, so access.changed forgets an audience.
	built   map[ids.ID]map[credRef]*list.Element
	gen     uint64
	seen    int64
	metrics Metrics
}

// deliveryEntry is one element of deliveryState.order.
type deliveryEntry struct {
	ref credRef
	at  builtAt
}

func newDeliveryState(maxEntries int, m Metrics) *deliveryState {
	return &deliveryState{max: maxEntries, order: list.New(), built: map[ids.ID]map[credRef]*list.Element{}, metrics: m}
}

// observe applies one event: its rights version raises the highest version seen, so every older
// delivery snapshot is rebuilt at its next use; access.changed also forgets the delivery
// snapshots of its audience; a structure event starts a new generation.
func (s *deliveryState) observe(ev authorize.LogEvent) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.seen = max(s.seen, ev.PermissionVersion)
	switch {
	case ev.Type == eventAccessChanged && !ev.Audience.IsZero():
		for _, el := range s.built[ev.Audience] {
			s.order.Remove(el)
		}
		delete(s.built, ev.Audience)
	case structureEvents[ev.Type]:
		s.gen++
	}
}

// lookup returns the version of the delivery snapshot of r when it is still valid.
func (s *deliveryState) lookup(r credRef) (int64, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	el, ok := s.built[r.principal][r]
	if !ok {
		return 0, false
	}
	e, _ := el.Value.(deliveryEntry)
	b := e.at
	if b.version < s.seen || b.gen != s.gen {
		return 0, false
	}
	s.order.MoveToFront(el)
	return b.version, true
}

// generation returns the current structure generation.
func (s *deliveryState) generation() uint64 {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.gen
}

// record notes that the snapshot of r was built at version v and generation gen. Above the bound
// of authz.snapshot_cache_max_entries the least recently used credentials are forgotten, which
// only costs their next delivery check a rebuild, and counted as EvictDelivery.
func (s *deliveryState) record(ctx context.Context, r credRef, v int64, gen uint64) {
	if n := s.put(r, builtAt{version: v, gen: gen}); n > 0 {
		s.metrics.CacheEvicted(ctx, EvictDelivery, n)
	}
}

// put is record without the count; it returns the number of forgotten credentials.
func (s *deliveryState) put(r credRef, b builtAt) int {
	s.mu.Lock()
	defer s.mu.Unlock()
	m := s.built[r.principal]
	if m == nil {
		m = map[credRef]*list.Element{}
		s.built[r.principal] = m
	}
	if el, ok := m[r]; ok {
		el.Value = deliveryEntry{ref: r, at: b}
		s.order.MoveToFront(el)
		return 0
	}
	m[r] = s.order.PushFront(deliveryEntry{ref: r, at: b})
	n := 0
	for s.order.Len() > s.max {
		last := s.order.Back()
		e, _ := last.Value.(deliveryEntry)
		old := e.ref
		s.order.Remove(last)
		delete(s.built[old.principal], old)
		if len(s.built[old.principal]) == 0 {
			delete(s.built, old.principal)
		}
		n++
	}
	return n
}

// observed returns the highest rights version Observe has seen; 0 before the first event.
func (s *deliveryState) observed() int64 {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.seen
}

// Observe implements authorize.Authorizer (02 "Permission cache"): the log tail calls it for every
// durable event in seq order before the hub delivers it. An event with a newer rights version than
// a delivery snapshot makes the next delivery check rebuild that snapshot (access.changed is one
// such event; a revocation without access.changed is covered by the next event of the log); the
// structure events advance the generation, so every delivery snapshot is rebuilt at
// its next use (docs/DECISIONS.md M1-65: a global generation is correct without knowing every
// affected principal, and these events are rare). Requests are unaffected: they read the rights
// version per request (R-RE-02).
func (a *Authorizer) Observe(_ context.Context, ev authorize.LogEvent) {
	a.delivery.observe(ev)
}

// loadDelivery is load in delivery mode: the snapshot of ref serves while it is valid at t, its
// version is at least the highest rights version of the log and its generation is current; otherwise it is
// rebuilt from the current database state at the current rights version, which is never older
// than the log position (permissions at delivery time, 04 section 8.1).
func (a *Authorizer) loadDelivery(ctx context.Context, ref authz.CredentialRef, t time.Time) (entry, error) {
	r := credRef{principal: ref.PrincipalID, session: ref.SessionID, device: ref.DeviceID, token: ref.TokenID}
	key := cacheKey{principal: ref.PrincipalID, session: ref.SessionID, device: ref.DeviceID, token: ref.TokenID}
	if v, ok := a.delivery.lookup(r); ok {
		key.version = v
		if e, ok := a.cache.get(ctx, key, t); ok {
			return e, nil
		}
	}
	// The generation is read before the state, so a structure event that commits meanwhile makes
	// the next check rebuild again.
	gen := a.delivery.generation()
	v, err := a.versions.PermissionVersion(ctx)
	if err != nil {
		return entry{}, errs.Wrap(errs.CodeUnavailable, err, "authz: the rights version cannot be read").
			WithCause(errs.CauseDependencyUnavailable)
	}
	key.version = v
	e, err := a.build(ctx, key, ref, t)
	if err != nil {
		return entry{}, err
	}
	a.cache.put(ctx, e)
	a.delivery.record(ctx, r, v, gen)
	return e, nil
}
