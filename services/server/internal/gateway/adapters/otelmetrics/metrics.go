// SPDX-License-Identifier: Apache-2.0

// Package otelmetrics is the metrics adapter of the gateway module: the gateway, delivery and
// fan-out instruments of docs/observability/signals.md 4.1 and 4.2 through the declarations of
// the metric registry. It implements app.Metrics; RegisterFanoutLag registers the gauge
// bothy.event.fanout.lag over the hub.
//
// Example:
//
//	m, err := otelmetrics.New(nil) // the global provider of platform/otel
//	reg, err := otelmetrics.RegisterFanoutLag(nil, hub.FanoutLag)
package otelmetrics

import (
	"context"
	"fmt"
	"strconv"
	"time"

	"go.opentelemetry.io/otel/metric"

	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/gateway/domain"
	"github.com/OWNER/bothy/services/server/internal/platform/otel/metrics"
)

// Metrics are the instruments of the gateway.
type Metrics struct {
	active     *metrics.UpDownCounter
	connect    *metrics.Histogram
	catchup    *metrics.Histogram
	resync     *metrics.Counter
	closes     *metrics.Counter
	dropped    *metrics.Counter
	delivered  *metrics.Histogram
	dispatched *metrics.Histogram
}

// Compile-time check: Metrics is the outgoing port of app.
var _ app.Metrics = (*Metrics)(nil)

// PresenceMetrics is the counter of the failed writes of gateway_presence (M7-17); it implements
// app.PresenceMetrics.
type PresenceMetrics struct {
	failures *metrics.Counter
}

// Compile-time check.
var _ app.PresenceMetrics = (*PresenceMetrics)(nil)

// NewPresence creates bothy.gateway.presence.write_failures on mp; nil means the global provider.
// Errors: those of the meter provider.
func NewPresence(mp metric.MeterProvider) (*PresenceMetrics, error) {
	c, err := metrics.NewCounter(mp, metrics.GatewayPresenceWriteFailures, nil)
	if err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	return &PresenceMetrics{failures: c}, nil
}

// PresenceWriteFailed implements app.PresenceMetrics.
func (m *PresenceMetrics) PresenceWriteFailed(ctx context.Context) { m.failures.Add(ctx, 1) }

// New creates the instruments on mp; nil means the global provider that platform/otel installs
// in otel.Setup. bothy.close.code takes its values from the close codes of 04 (domain.CloseCodes)
// as decimal strings. Errors: those of the meter provider.
func New(mp metric.MeterProvider) (*Metrics, error) {
	codes := domain.CloseCodes()
	names := make([]string, len(codes))
	for i, c := range codes {
		names[i] = strconv.Itoa(int(c))
	}
	var m Metrics
	var err error
	if m.active, err = metrics.NewUpDownCounter(mp, metrics.GatewayConnectionsActive, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.connect, err = metrics.NewHistogram(mp, metrics.GatewayConnectDuration, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.catchup, err = metrics.NewHistogram(mp, metrics.GatewayCatchupDuration, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.resync, err = metrics.NewCounter(mp, metrics.GatewayResync, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.closes, err = metrics.NewCounter(mp, metrics.GatewayClose, metrics.Values{metrics.SourceCloseCodes: names}); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.dropped, err = metrics.NewCounter(mp, metrics.GatewayOutboundDropped, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.delivered, err = metrics.NewHistogram(mp, metrics.DeliveryDuration, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	if m.dispatched, err = metrics.NewHistogram(mp, metrics.GatewayDispatchDuration, nil); err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	return &m, nil
}

// ConnectionOpened implements app.Metrics.
func (m *Metrics) ConnectionOpened(ctx context.Context, kind string) { m.active.Add(ctx, 1, kind) }

// ConnectionClosed implements app.Metrics.
func (m *Metrics) ConnectionClosed(ctx context.Context, kind string) { m.active.Add(ctx, -1, kind) }

// Connected implements app.Metrics.
func (m *Metrics) Connected(ctx context.Context, d time.Duration, outcome, kind string) {
	m.connect.RecordDuration(ctx, d, outcome, kind)
}

// CatchupDone implements app.Metrics.
func (m *Metrics) CatchupDone(ctx context.Context, d time.Duration, outcome string) {
	m.catchup.RecordDuration(ctx, d, outcome)
}

// Resync implements app.Metrics.
func (m *Metrics) Resync(ctx context.Context, reason string) { m.resync.Add(ctx, 1, reason) }

// Closed implements app.Metrics: a code outside 04 "Close codes" (a client may send any code)
// counts as other.
func (m *Metrics) Closed(ctx context.Context, code int) {
	m.closes.Add(ctx, 1, strconv.Itoa(code))
}

// Dropped implements app.Metrics.
func (m *Metrics) Dropped(ctx context.Context, reason string, n int) {
	m.dropped.Add(ctx, int64(n), reason)
}

// Delivered implements app.Metrics.
func (m *Metrics) Delivered(ctx context.Context, d time.Duration, durability, kind string) {
	m.delivered.RecordDuration(ctx, d, durability, kind)
}

// Dispatched implements app.Metrics.
func (m *Metrics) Dispatched(ctx context.Context, d time.Duration) {
	m.dispatched.RecordDuration(ctx, d)
}

// Gauges are the sources of the operating gauges of the gateway (signals.md 4.1, AUD-Q12); every
// field may be nil, and its gauge then observes nothing. Each source reads the state of the node
// under short locks of its own, never a database or a connection queue.
type Gauges struct {
	// Phases is Hub.Phases: the connections by delivery phase (bothy.gateway.connections).
	Phases func() map[domain.Phase]int
	// Queued is the frames in the outbound queues (ws.Handler.Queued).
	Queued func() int64
	// Sessions is Sessions.Len.
	Sessions func() int
	// Consumers is ConsumerEngine.Len: the consumer connections and the REST windows.
	Consumers func() (conns, windows int)
	// LiveBox is Coalescer.Pending: the runs and the snapshots still to send.
	LiveBox func() (runs, snapshots int)
}

// RegisterGauges registers the operating gauges of the gateway on mp (nil means the global
// provider) with one callback over src, which lives as long as the registration. Errors: those of
// the meter provider.
func RegisterGauges(mp metric.MeterProvider, src Gauges) (metric.Registration, error) {
	specs := []metrics.Spec{metrics.GatewayConnections, metrics.GatewayOutboundQueued, metrics.GatewaySessions,
		metrics.GatewayConsumerConnections, metrics.GatewayConsumerRESTWindows, metrics.GatewayLiveBoxRuns, metrics.GatewayLiveBoxPending}
	g := make([]*metrics.ObservableGauge, len(specs))
	obs := make([]metric.Observable, len(specs))
	for i, s := range specs {
		var err error
		if g[i], err = metrics.NewObservableGauge(mp, s, nil); err != nil {
			return nil, fmt.Errorf("otelmetrics: %w", err)
		}
		obs[i] = g[i].Observable()
	}
	set := gaugeSet{connections: g[0], queued: g[1], sessions: g[2], consumers: g[3], windows: g[4], runs: g[5], pending: g[6]}
	return g[0].Meter().RegisterCallback(func(_ context.Context, o metric.Observer) error {
		set.observe(o, src)
		return nil
	}, obs...)
}

// gaugeSet are the instruments RegisterGauges observes.
type gaugeSet struct {
	connections, queued, sessions, consumers, windows, runs, pending *metrics.ObservableGauge
}

// observe observes every source of src that is set.
func (g gaugeSet) observe(o metric.Observer, src Gauges) {
	if src.Phases != nil {
		for phase, n := range src.Phases() {
			g.connections.Observe(o, float64(n), string(phase))
		}
	}
	if src.Queued != nil {
		g.queued.Observe(o, float64(src.Queued()))
	}
	if src.Sessions != nil {
		g.sessions.Observe(o, float64(src.Sessions()))
	}
	if src.Consumers != nil {
		c, w := src.Consumers()
		g.consumers.Observe(o, float64(c))
		g.windows.Observe(o, float64(w))
	}
	if src.LiveBox != nil {
		r, p := src.LiveBox()
		g.runs.Observe(o, float64(r))
		g.pending.Observe(o, float64(p))
	}
}

// RegisterFanoutLag registers bothy.event.fanout.lag on mp (nil means the global provider) with a
// callback that observes lag() in seconds; lag is Hub.FanoutLag, which reads only counters of the
// hub, so a collection never waits. Errors: those of the meter provider.
func RegisterFanoutLag(mp metric.MeterProvider, lag func() time.Duration) (metric.Registration, error) {
	g, err := metrics.NewObservableGauge(mp, metrics.EventFanoutLag, nil)
	if err != nil {
		return nil, fmt.Errorf("otelmetrics: %w", err)
	}
	return g.Register(func(_ context.Context, o metric.Observer) error {
		g.Observe(o, lag().Seconds())
		return nil
	})
}
