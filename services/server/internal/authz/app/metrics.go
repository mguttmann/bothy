// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
)

// The values of bothy.authz.errors that the Authorizer counts for a failed Authorize or Scope
// (signals.md 4.1); unknown_action is counted by the Catalog.
const (
	// ErrorReasonDependencyUnavailable is a failed call because a source could not be read.
	ErrorReasonDependencyUnavailable = "dependency_unavailable"
	// ErrorReasonInternal is every other failed call: missing facts, contradictory hints or a
	// programming error of the caller.
	ErrorReasonInternal = "internal"
)

// The kinds of a check whose duration CheckDuration records.
const (
	// CheckAuthorize is one Authorize call.
	CheckAuthorize = "authorize"
	// CheckScope is one Scope call.
	CheckScope = "scope"
)

// The bounded stores whose evictions CacheEvicted counts.
const (
	// EvictSnapshot is the snapshot LRU (authz.snapshot_cache_max_entries).
	EvictSnapshot = "snapshot_bound"
	// EvictDelivery is the delivery state of Observe, bounded by the same key.
	EvictDelivery = "delivery_bound"
)

// Metrics is the outgoing port of the authz metrics (02 "Layers within a module" rule 5):
// bothy.authz.decisions, bothy.authz.errors for failed checks, the snapshot cache counters and
// the check durations of signals.md 4.1. internal/wire passes the implementation of
// adapters/otelmetrics; the application layer knows no metrics library. Implementations are safe
// for concurrent use and never block.
type Metrics interface {
	// Decision counts one decision o on the action act of a request or op. It is never called
	// for a check in filter or delivery mode, nor for a check that failed with an error.
	Decision(ctx context.Context, act authorize.Action, o authorize.Outcome)
	// CheckError counts one Authorize or Scope call that failed with an error other than an
	// unknown action, with reason ErrorReasonDependencyUnavailable or ErrorReasonInternal, in
	// every mode.
	CheckError(ctx context.Context, reason string)
	// CheckDuration records how long one Authorize or Scope call (check CheckAuthorize or
	// CheckScope) took, in every mode.
	CheckDuration(ctx context.Context, check string, d time.Duration)
	// CacheLookup counts one lookup of the snapshot LRU, a hit or a miss.
	CacheLookup(ctx context.Context, hit bool)
	// CacheEvicted counts n entries dropped from store (EvictSnapshot or EvictDelivery) because
	// it was full.
	CacheEvicted(ctx context.Context, store string, n int)
}

// noMetrics is the Metrics of an Authorizer built without one, for unit tests.
type noMetrics struct{}

// Decision implements Metrics and counts nothing.
func (noMetrics) Decision(context.Context, authorize.Action, authorize.Outcome) {}

// CheckError implements Metrics and counts nothing.
func (noMetrics) CheckError(context.Context, string) {}

// CheckDuration implements Metrics and records nothing.
func (noMetrics) CheckDuration(context.Context, string, time.Duration) {}

// CacheLookup implements Metrics and counts nothing.
func (noMetrics) CacheLookup(context.Context, bool) {}

// CacheEvicted implements Metrics and counts nothing.
func (noMetrics) CacheEvicted(context.Context, string, int) {}
