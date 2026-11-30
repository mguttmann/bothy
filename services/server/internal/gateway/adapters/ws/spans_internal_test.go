// SPDX-License-Identifier: Apache-2.0

package ws

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"

	"go.opentelemetry.io/otel/attribute"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"go.opentelemetry.io/otel/sdk/trace/tracetest"

	"github.com/OWNER/bothy/services/server/internal/gateway/adapters/wstest"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
)

// endedSpan returns the ended span named name of rec, or nil.
func endedSpan(rec *tracetest.SpanRecorder, name string) sdktrace.ReadOnlySpan {
	for _, s := range rec.Ended() {
		if s.Name() == name {
			return s
		}
	}
	return nil
}

// TestSpans_ConnectEndsAtReadyAndOpsGetTheirOwn: gateway.connect ends at ready while the
// connection stays open, with outcome ok and no close code, and an op after ready runs in a root
// span gateway.op <op> of another trace with a link to gateway.connect (AUD-Q12,
// srv-gateway-sync-14; signals.md 5.2).
func TestSpans_ConnectEndsAtReadyAndOpsGetTheirOwn(t *testing.T) {
	t.Parallel()
	rec := tracetest.NewSpanRecorder()
	tp := sdktrace.NewTracerProvider(sdktrace.WithSpanProcessor(rec))
	t.Cleanup(func() { _ = tp.Shutdown(context.Background()) })
	s := newTestServer(t, 16, func(h *Handler) { h.d.Tracer = tp })
	c := s.dial(t, wstest.WithoutHeartbeat())
	ctx, cancel := context.WithTimeout(context.Background(), testkit.Patience)
	defer cancel()
	if _, err := c.Identify(ctx, wstest.IdentifyParams{APIToken: agentToken}); err != nil {
		t.Fatal(err)
	}
	// The reader ends the span right after the handler of identify returned, which sent ready.
	testkit.Until(t, "gateway.connect ended after ready", func() bool { return endedSpan(rec, SpanName) != nil })
	connect := endedSpan(rec, SpanName)
	attrs := map[attribute.Key]attribute.Value{}
	for _, kv := range connect.Attributes() {
		attrs[kv.Key] = kv.Value
	}
	if attrs[attrOutcome].AsString() != "ok" || attrs[attrPrincipalKind].AsString() != "agent" {
		t.Errorf("gateway.connect attributes %v", connect.Attributes())
	}
	if _, ok := attrs[attrCloseCode]; ok {
		t.Errorf("gateway.connect of a ready connection carries a close code: %v", connect.Attributes())
	}
	if err := c.Send("heartbeat", map[string]any{"last_seq": 0}); err != nil {
		t.Fatal(err)
	}
	if op, _, err := c.Next(ctx); err != nil || op != "heartbeat_ack" {
		t.Fatalf("next %q %v, want heartbeat_ack", op, err)
	}
	testkit.Until(t, "the span of the heartbeat", func() bool { return endedSpan(rec, OpSpanPrefix+"heartbeat") != nil })
	op := endedSpan(rec, OpSpanPrefix+"heartbeat")
	if op.Parent().IsValid() || op.SpanContext().TraceID() == connect.SpanContext().TraceID() {
		t.Errorf("the op span is not a root of its own trace: parent %v", op.Parent())
	}
	if links := op.Links(); len(links) != 1 || !links[0].SpanContext.Equal(connect.SpanContext()) {
		t.Errorf("the op span links %v, want gateway.connect", links)
	}
}

// TestSpans_UpgradeRequestSpanEndsAtTheUpgrade: the server span of the upgrade request (otelhttp
// in the chain) ends with the upgrade, not with the connection (signals.md 5.2: a WebSocket
// connection is not a span).
func TestSpans_UpgradeRequestSpanEndsAtTheUpgrade(t *testing.T) {
	t.Parallel()
	rec := tracetest.NewSpanRecorder()
	tp := sdktrace.NewTracerProvider(sdktrace.WithSpanProcessor(rec))
	t.Cleanup(func() { _ = tp.Shutdown(context.Background()) })
	s := newTestServer(t, 16, func(h *Handler) { h.d.Tracer = tp })
	outer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ctx, span := tp.Tracer("test").Start(r.Context(), "GET /api/v1/gateway")
		defer span.End()
		s.h.ServeHTTP(w, r.WithContext(ctx))
	}))
	t.Cleanup(outer.Close)
	ctx, cancel := context.WithTimeout(context.Background(), testkit.Patience)
	defer cancel()
	c, err := wstest.Dial(t, ctx, outer.URL, wstest.WithOrigin(publicURL), wstest.WithMaxFrameBytes(1<<16), wstest.WithoutHeartbeat())
	if err != nil {
		t.Fatal(err)
	}
	if _, err := c.Identify(ctx, wstest.IdentifyParams{APIToken: agentToken}); err != nil {
		t.Fatal(err)
	}
	testkit.Until(t, "the request span ended while the connection is open", func() bool {
		return endedSpan(rec, "GET /api/v1/gateway") != nil
	})
}
