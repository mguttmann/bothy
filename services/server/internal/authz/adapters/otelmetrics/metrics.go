// SPDX-License-Identifier: Apache-2.0

// Package otelmetrics is the metrics adapter of the authz module (docs/observability/signals.md
// 4.1): bothy.authz.decisions, the failed checks in bothy.authz.errors, the durations
// bothy.authz.authorize.duration and bothy.authz.scope.duration and the snapshot cache counters
// bothy.authz.snapshot_cache.lookups and bothy.authz.snapshot_cache.evictions, through the
// declarations of the metric registry. It implements app.Metrics.
//
// Example:
//
//	m, err := otelmetrics.New(nil) // the global provider of platform/otel
//	az, err := app.NewAuthorizer(cfg, app.AuthorizerDeps{..., Metrics: m})
package otelmetrics

import (
	"context"
	"fmt"
	"time"

	"go.opentelemetry.io/otel/metric"

	"github.com/OWNER/bothy/services/server/internal/authz/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/platform/otel/metrics"
)

// Metrics holds the instruments of app.Metrics.
type Metrics struct {
	decisions, errors, lookups, evictions *metrics.Counter
	authorize, scope                      *metrics.Histogram
}

// Compile-time check: Metrics is the outgoing port of app.
var _ app.Metrics = (*Metrics)(nil)

// New creates the instruments on mp; nil means the global provider that platform/otel installs
// in otel.Setup. bothy.action takes its values from the action catalogue (authorize.AllActions).
// The error comes from the meter provider.
func New(mp metric.MeterProvider) (*Metrics, error) {
	acts := authorize.AllActions()
	names := make([]string, len(acts))
	for i, a := range acts {
		names[i] = string(a)
	}
	var m Metrics
	var err error
	if m.decisions, err = metrics.NewCounter(mp, metrics.AuthzDecisions, metrics.Values{metrics.SourceActions: names}); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	for _, c := range []struct {
		dst  **metrics.Counter
		spec metrics.Spec
	}{{&m.errors, metrics.AuthzErrors}, {&m.lookups, metrics.AuthzSnapshotCacheLookups}, {&m.evictions, metrics.AuthzSnapshotCacheEvictions}} {
		if *c.dst, err = metrics.NewCounter(mp, c.spec, nil); err != nil {
			return nil, fmt.Errorf("otelmetrics: %w", err)
		}
	}
	if m.authorize, err = metrics.NewHistogram(mp, metrics.AuthzAuthorizeDuration, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.scope, err = metrics.NewHistogram(mp, metrics.AuthzScopeDuration, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	return &m, nil
}

// Decision implements app.Metrics.
func (m *Metrics) Decision(ctx context.Context, act authorize.Action, o authorize.Outcome) {
	m.decisions.Add(ctx, 1, string(act), string(o))
}

// CheckError implements app.Metrics.
func (m *Metrics) CheckError(ctx context.Context, reason string) {
	m.errors.Add(ctx, 1, reason)
}

// CheckDuration implements app.Metrics; a check other than app.CheckScope is an Authorize.
func (m *Metrics) CheckDuration(ctx context.Context, check string, d time.Duration) {
	if check == app.CheckScope {
		m.scope.RecordDuration(ctx, d)
		return
	}
	m.authorize.RecordDuration(ctx, d)
}

// CacheLookup implements app.Metrics.
func (m *Metrics) CacheLookup(ctx context.Context, hit bool) {
	outcome := "miss"
	if hit {
		outcome = "hit"
	}
	m.lookups.Add(ctx, 1, outcome)
}

// CacheEvicted implements app.Metrics.
func (m *Metrics) CacheEvicted(ctx context.Context, store string, n int) {
	m.evictions.Add(ctx, int64(n), store)
}
