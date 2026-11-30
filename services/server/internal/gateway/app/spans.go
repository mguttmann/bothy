// SPDX-License-Identifier: Apache-2.0

package app

import "context"

// SpanCatchUp is the name of the span of one page read of a catch-up or agent consumer runner
// (docs/observability/signals.md 5.2).
const SpanCatchUp = "gateway.catchup"

// RunnerSpans gives the runners of a connection spans of their own (signals.md 5.2, AUD-Q12): a
// catch-up or consumer runner is started by identify or resume inside gateway.connect but runs for
// the whole connection, so no page read and no database span of it may hang below that span. The
// gateway adapter implements it with OpenTelemetry (adapters/ws.RunnerSpans).
type RunnerSpans interface {
	// Detach returns ctx without its active span, with the same cancellation and values; the
	// removed span becomes the link of every later Page span of ctx.
	Detach(ctx context.Context) context.Context
	// Page starts the root span gateway.catchup of the page read after the cursor after, linked
	// to the span Detach removed, and returns its context and the function that ends it with the
	// error of the read.
	Page(ctx context.Context, after int64) (context.Context, func(error))
}

// noSpans is the RunnerSpans of a gateway without tracing: it changes nothing.
type noSpans struct{}

func (noSpans) Detach(ctx context.Context) context.Context { return ctx }

func (noSpans) Page(ctx context.Context, _ int64) (context.Context, func(error)) {
	return ctx, func(error) {}
}
