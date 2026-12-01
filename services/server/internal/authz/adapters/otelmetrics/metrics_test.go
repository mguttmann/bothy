// SPDX-License-Identifier: Apache-2.0

package otelmetrics_test

import (
	"context"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/authz/adapters/otelmetrics"
	"github.com/OWNER/bothy/services/server/internal/authz/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/platform/otel/metrics/metricstest"
)

// TestDecisions_ActionAndDecision: a decision counts once in bothy.authz.decisions with exactly
// bothy.action and bothy.decision from their closed sets.
func TestDecisions_ActionAndDecision(t *testing.T) {
	metricstest.Strict(t)
	mp, reader := metricstest.Provider(t)
	m, err := otelmetrics.New(mp)
	if err != nil {
		t.Fatal(err)
	}
	ctx := context.Background()
	m.Decision(ctx, authorize.ActionMessageRead, authorize.OutcomeAllow)
	m.Decision(ctx, authorize.ActionMessageRead, authorize.OutcomeAllow)
	m.Decision(ctx, authorize.ActionMessageCreate, authorize.OutcomeForbidden)
	got := metricstest.Find(t, reader, "bothy.authz.decisions")
	if n := metricstest.Sum(got, map[string]string{"bothy.action": "message.read", "bothy.decision": "allow"}); n != 2 {
		t.Errorf("message.read allow = %v, want 2", n)
	}
	if n := metricstest.Sum(got, map[string]string{"bothy.action": "message.create", "bothy.decision": "forbidden"}); n != 1 {
		t.Errorf("message.create forbidden = %v, want 1", n)
	}
	for _, p := range metricstest.Points(got) {
		if len(p.Attrs) != 2 {
			t.Errorf("attributes %v, want bothy.action and bothy.decision", p.Attrs)
		}
	}
}

// TestChecksAndCache (#938): failed checks count in bothy.authz.errors with their reason, the
// durations land in their histograms, and the cache counters carry bothy.outcome and bothy.reason.
func TestChecksAndCache(t *testing.T) {
	metricstest.Strict(t)
	mp, reader := metricstest.Provider(t)
	m, err := otelmetrics.New(mp)
	if err != nil {
		t.Fatal(err)
	}
	ctx := context.Background()
	m.CheckError(ctx, app.ErrorReasonInternal)
	m.CheckError(ctx, app.ErrorReasonDependencyUnavailable)
	m.CheckDuration(ctx, app.CheckAuthorize, time.Millisecond)
	m.CheckDuration(ctx, app.CheckScope, time.Millisecond)
	m.CheckDuration(ctx, app.CheckScope, time.Millisecond)
	m.CacheLookup(ctx, true)
	m.CacheLookup(ctx, false)
	m.CacheEvicted(ctx, app.EvictDelivery, 3)
	all := metricstest.Collect(t, reader)
	checks := []struct {
		name  string
		attrs map[string]string
		want  float64
	}{
		{"bothy.authz.errors", map[string]string{"bothy.reason": "internal"}, 1},
		{"bothy.authz.errors", map[string]string{"bothy.reason": "dependency_unavailable"}, 1},
		{"bothy.authz.authorize.duration", nil, 1},
		{"bothy.authz.scope.duration", nil, 2},
		{"bothy.authz.snapshot_cache.lookups", map[string]string{"bothy.outcome": "hit"}, 1},
		{"bothy.authz.snapshot_cache.lookups", map[string]string{"bothy.outcome": "miss"}, 1},
		{"bothy.authz.snapshot_cache.evictions", map[string]string{"bothy.reason": "delivery_bound"}, 3},
	}
	for _, c := range checks {
		got, ok := all[c.name]
		if !ok {
			t.Errorf("%s not recorded", c.name)
			continue
		}
		if n := metricstest.Sum(got, c.attrs); n != c.want {
			t.Errorf("%s %v = %v, want %v", c.name, c.attrs, n, c.want)
		}
	}
}
