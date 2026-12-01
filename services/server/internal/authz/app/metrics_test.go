// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"maps"
	"slices"
	gosync "sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/authz/app"

	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// fakeMetrics records what the Authorizer counts.
type fakeMetrics struct {
	mu        gosync.Mutex
	decisions []string
	errors    []string
	durations map[string]int
	lookups   map[bool]int
	evicted   map[string]int
}

func newFakeMetrics() *fakeMetrics {
	return &fakeMetrics{durations: map[string]int{}, lookups: map[bool]int{}, evicted: map[string]int{}}
}

func (m *fakeMetrics) Decision(_ context.Context, act authorize.Action, o authorize.Outcome) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.decisions = append(m.decisions, string(act)+" "+string(o))
}

func (m *fakeMetrics) CheckError(_ context.Context, reason string) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.errors = append(m.errors, reason)
}

func (m *fakeMetrics) CheckDuration(_ context.Context, check string, d time.Duration) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if d >= 0 {
		m.durations[check]++
	}
}

func (m *fakeMetrics) CacheLookup(_ context.Context, hit bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.lookups[hit]++
}

func (m *fakeMetrics) CacheEvicted(_ context.Context, store string, n int) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.evicted[store] += n
}

func (m *fakeMetrics) got() []string {
	m.mu.Lock()
	defer m.mu.Unlock()
	return slices.Clone(m.decisions)
}

// counts returns copies of the error reasons, durations, lookups and evictions.
func (m *fakeMetrics) counts() (errors []string, durations map[string]int, lookups map[bool]int, evicted map[string]int) {
	m.mu.Lock()
	defer m.mu.Unlock()
	return slices.Clone(m.errors), maps.Clone(m.durations), maps.Clone(m.lookups), maps.Clone(m.evicted)
}

// TestAuthzMetrics_DeliveryChecksNotCounted: bothy.authz.decisions counts the decisions of
// requests and ops (allow and deny alike); checks in filter mode (lists) and in delivery mode
// (the hub and catch-up) count nothing (signals.md 4.1).
func TestAuthzMetrics_DeliveryChecksNotCounted(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	m := newFakeMetrics()
	w.metrics = m
	w.build(t)
	ctx := context.Background()
	w.decide(t, ctx, w.user(w.sam), authorize.ActionMessageRead, w.msg(w.allgemein, w.alex))
	w.decide(t, ctx, w.user(w.robin), authorize.ActionMessageRead, w.msg(w.allgemein, w.alex))
	w.decide(t, authorize.Filter(ctx), w.user(w.sam), authorize.ActionMessageRead, w.msg(w.allgemein, w.alex))
	w.decide(t, authorize.Delivery(ctx), w.user(w.sam), authorize.ActionMessageRead, w.msg(w.allgemein, w.alex))
	want := []string{"message.read allow", "message.read not_found"}
	if got := m.got(); !slices.Equal(got, want) {
		t.Errorf("counted %v, want %v", got, want)
	}
}

// TestAuthzMetrics_FailedChecksAndDurations (#938): every Authorize and Scope call records its
// duration in any mode; a failed call counts dependency_unavailable when a source cannot be read
// and internal for any other error; an unknown action is counted by the Catalog alone.
func TestAuthzMetrics_FailedChecksAndDurations(t *testing.T) {
	t.Parallel()
	w := newWorld(t)
	m := newFakeMetrics()
	w.metrics = m
	w.build(t)
	ctx := context.Background()
	alex := w.user(w.alex)
	w.decide(t, authorize.Filter(ctx), alex, authorize.ActionMessageRead, w.msg(w.allgemein, w.sam))
	if _, err := w.az.Scope(ctx, alex, authorize.ActionMessageRead); err != nil {
		t.Fatal(err)
	}
	if _, err := w.az.Authorize(ctx, alex, authorize.ActionMessageRead, authorize.Resource{Kind: authorize.ResourceMessage, ID: ids.New()}); err == nil {
		t.Fatal("a message without a path was decided")
	}
	if _, err := w.az.Authorize(ctx, alex, unknownAction, w.msg(w.allgemein, w.sam)); err == nil {
		t.Fatal("an unknown action was decided")
	}
	w.structure.Fail(true)
	w.versions.Bump()
	if _, err := w.az.Authorize(authorize.Delivery(ctx), alex, authorize.ActionMessageRead, w.msg(w.allgemein, w.sam)); err == nil {
		t.Fatal("a failing structure source was decided")
	}
	if _, err := w.az.Scope(ctx, alex, authorize.ActionMessageRead); err == nil {
		t.Fatal("a failing structure source listed")
	}
	errors, durations, _, _ := m.counts()
	want := []string{app.ErrorReasonInternal, app.ErrorReasonDependencyUnavailable, app.ErrorReasonDependencyUnavailable}
	if !slices.Equal(errors, want) {
		t.Errorf("errors %v, want %v", errors, want)
	}
	if durations[app.CheckAuthorize] != 4 || durations[app.CheckScope] != 2 {
		t.Errorf("durations %v, want 4 authorize and 2 scope", durations)
	}
}

// TestAuthzMetrics_SnapshotCache (#938): the snapshot cache counts every lookup as hit or miss
// and every entry it drops at authz.snapshot_cache_max_entries.
func TestAuthzMetrics_SnapshotCache(t *testing.T) {
	t.Parallel()
	w := newWorldWith(t, app.AuthorizerConfig{SnapshotCacheMaxEntries: 2, StepUpMaxAge: 5 * time.Minute})
	m := newFakeMetrics()
	w.metrics = m
	w.build(t)
	ctx := context.Background()
	for _, p := range []ids.ID{w.alex, w.alex, w.sam, w.robin} {
		w.decide(t, ctx, w.user(p), authorize.ActionMessageRead, w.msg(w.allgemein, w.alex))
	}
	_, _, lookups, evicted := m.counts()
	if lookups[true] != 1 || lookups[false] != 3 {
		t.Errorf("lookups %v, want 1 hit and 3 misses", lookups)
	}
	if evicted[app.EvictSnapshot] != 1 {
		t.Errorf("evictions %v, want 1 %s", evicted, app.EvictSnapshot)
	}
}

// TestAuthzDelivery_StateEvictsLeastRecent (#1113): above authz.snapshot_cache_max_entries the
// delivery state forgets only its least recently used credentials, one at a time, and counts
// them; the other connections keep their snapshots without a rebuild.
func TestAuthzDelivery_StateEvictsLeastRecent(t *testing.T) {
	t.Parallel()
	w := newWorldWith(t, app.AuthorizerConfig{SnapshotCacheMaxEntries: 2, StepUpMaxAge: 5 * time.Minute})
	m := newFakeMetrics()
	w.metrics = m
	w.build(t)
	msg := w.msg(w.allgemein, w.sam)
	for _, p := range []ids.ID{w.alex, w.sam, w.robin} {
		w.deliver(t, w.user(p), msg)
	}
	reads := w.versions.Reads()
	w.deliver(t, w.user(w.robin), msg)
	w.deliver(t, w.user(w.sam), msg)
	if got := w.versions.Reads(); got != reads {
		t.Fatalf("the two most recent connections rebuilt their snapshots: %d version reads, want %d", got, reads)
	}
	w.deliver(t, w.user(w.alex), msg)
	if got := w.versions.Reads(); got != reads+1 {
		t.Fatalf("the least recent connection: %d version reads, want %d", got, reads+1)
	}
	if _, _, _, evicted := m.counts(); evicted[app.EvictDelivery] != 2 {
		t.Errorf("evictions %v, want 2 %s", evicted, app.EvictDelivery)
	}
}
