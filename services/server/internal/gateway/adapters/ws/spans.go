// SPDX-License-Identifier: Apache-2.0

package ws

import (
	"context"
	"errors"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"

	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// attrEventSeq is the first seq a page span reads (signals.md 5.2 gateway.catchup).
const attrEventSeq = "bothy.event.seq"

// RunnerSpans implements app.RunnerSpans with OpenTelemetry (AUD-Q12, signals.md 5.2): Detach
// replaces the active span of a runner's context with an empty one and keeps the removed span as
// a link, so every database span of the runner outside a page is a root and never a child of the
// ended gateway.connect; Page starts the root span gateway.catchup with that link. It is safe for
// concurrent use.
type RunnerSpans struct {
	// Tracer is the tracer provider; nil means the global one.
	Tracer trace.TracerProvider
}

// Compile-time check.
var _ app.RunnerSpans = RunnerSpans{}

// linkKey is the context key of the span Detach removed.
type linkKey struct{}

// Detach implements app.RunnerSpans; cancellation and values of ctx stay.
func (RunnerSpans) Detach(ctx context.Context) context.Context {
	sc := trace.SpanContextFromContext(ctx)
	ctx = trace.ContextWithSpanContext(ctx, trace.SpanContext{})
	if !sc.IsValid() {
		return ctx
	}
	return context.WithValue(ctx, linkKey{}, sc)
}

// Page implements app.RunnerSpans. The span ends with the outcome ok (also for a page that
// maintenance mode holds, app.ErrDeliveryHeld), client_error for an
// unauthenticated read (the connection closes with 4012) or server_error.
func (s RunnerSpans) Page(ctx context.Context, after int64) (context.Context, func(error)) {
	tp := s.Tracer
	if tp == nil {
		tp = otel.GetTracerProvider()
	}
	opts := []trace.SpanStartOption{trace.WithNewRoot(), trace.WithSpanKind(trace.SpanKindInternal),
		trace.WithAttributes(attribute.Int64(attrEventSeq, after+1))}
	if sc, ok := ctx.Value(linkKey{}).(trace.SpanContext); ok {
		opts = append(opts, trace.WithLinks(trace.Link{SpanContext: sc}))
	}
	pctx, span := tp.Tracer(instrumentationName).Start(ctx, app.SpanCatchUp, opts...)
	return pctx, func(err error) {
		outcome := "ok"
		switch {
		case err == nil, errors.Is(err, app.ErrDeliveryHeld):
		case errs.KindOf(err) == errs.KindUnauthenticated:
			outcome = "client_error"
		default:
			outcome = "server_error"
		}
		span.SetAttributes(attribute.String(attrOutcome, outcome))
		span.End()
	}
}
