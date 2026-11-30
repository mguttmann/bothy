// SPDX-License-Identifier: Apache-2.0

package pg

import (
	"context"
	"log/slog"

	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
	"go.opentelemetry.io/otel/metric"
	"go.opentelemetry.io/otel/trace"

	"github.com/OWNER/bothy/services/server/internal/platform/secrets"
)

// SetTracerProviderForTest makes pools opened from now on trace to tp and returns the function
// that restores the global provider. Tests that call it must not run in parallel.
func SetTracerProviderForTest(tp trace.TracerProvider) (restore func()) {
	old := tracerProvider
	tracerProvider = func() trace.TracerProvider { return tp }
	return func() { tracerProvider = old }
}

// SetMeterProviderForTest makes pools opened from now on measure on mp and returns the function
// that restores the global provider. Tests that call it must not run in parallel.
func SetMeterProviderForTest(mp metric.MeterProvider) (restore func()) {
	old := meterProvider
	meterProvider = func() metric.MeterProvider { return mp }
	return func() { meterProvider = old }
}

// TimedOut is timedOut for the external tests: the end of a deadline, of the context or of the
// socket.
var TimedOut = timedOut

// OpenWithDialForTest is Open with dial as the dialer of every new connection of the pool.
func OpenWithDialForTest(ctx context.Context, cfg Config, sp *secrets.Provider, dial pgconn.DialFunc) (*Pool, error) {
	password := passwordFunc(cfg, sp)
	pc, err := poolConfig(cfg, password)
	if err != nil {
		return nil, err
	}
	pc.ConnConfig.DialFunc = dial
	p, err := pgxpool.NewWithConfig(ctx, pc)
	if err != nil {
		return nil, err
	}
	return &Pool{pool: p, cfg: cfg, log: slog.Default(), password: password}, nil
}
