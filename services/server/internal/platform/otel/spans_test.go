// SPDX-License-Identifier: Apache-2.0

package otel

import (
	"context"
	"strings"
	"testing"

	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/codes"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"go.opentelemetry.io/otel/sdk/trace/tracetest"
	"go.opentelemetry.io/otel/trace"

	"github.com/OWNER/bothy/services/server/internal/platform/otel/attr"
)

// testSpanAllowlist: span, event and link attributes keep only allowed keys with catalog values;
// the status description is cleared; a server span loses server.address and server.port, a
// client span keeps them.
func testSpanAllowlist(t *testing.T) {
	t.Parallel()
	mem := tracetest.NewInMemoryExporter()
	tp := sdktrace.NewTracerProvider(sdktrace.WithSyncer(filterSpanExporter{next: mem}))
	tracer := tp.Tracer("test")
	link := trace.Link{SpanContext: incoming, Attributes: []attribute.KeyValue{attribute.String("x", "canary-link")}}

	_, s := tracer.Start(context.Background(), "GET /a/{id}", trace.WithSpanKind(trace.SpanKindServer), trace.WithLinks(link))
	s.SetAttributes(
		attribute.String("url.path", "/a/canary-path"),
		attribute.String("url.query", "token=canary-query"),
		attribute.String(attr.HTTPRoute, "/a/{id}"),
		attribute.String(attr.ServerAddress, "canary-host.example.com"),
		attribute.Int(attr.ServerPort, 8443),
		attribute.ByteSlice(attr.Reason, []byte("canary-bytes")),
	)
	s.AddEvent("exception", trace.WithAttributes(
		attribute.String("exception.message", "canary-message"),
		attribute.String(attr.ExceptionType, "*errs.Error"),
	))
	s.SetStatus(codes.Error, "canary-description")
	s.End()

	_, c := tracer.Start(context.Background(), "webhook.deliver", trace.WithSpanKind(trace.SpanKindClient))
	c.SetAttributes(attribute.String(attr.ServerAddress, "hooks.example.com"))
	c.End()

	spans := mem.GetSpans()
	if len(spans) != 2 {
		t.Fatalf("got %d spans, want 2", len(spans))
	}
	if out := dumpSpan(spans[0]); strings.Contains(out, "canary") {
		t.Errorf("server span keeps a dropped value: %s", out)
	}
	if len(spans[0].Attributes) != 1 || spans[0].Attributes[0].Key != attr.HTTPRoute {
		t.Errorf("server span attributes = %v, want only http.route", spans[0].Attributes)
	}
	ev := spans[0].Events
	if len(ev) != 1 || len(ev[0].Attributes) != 1 || ev[0].Attributes[0].Key != attr.ExceptionType {
		t.Errorf("events = %v, want exception.type only", ev)
	}
	if spans[0].Status.Code != codes.Error || spans[0].Status.Description != "" {
		t.Errorf("status = %v, want Error without description", spans[0].Status)
	}
	if len(spans[0].Links) != 1 || len(spans[0].Links[0].Attributes) != 0 || spans[0].Links[0].SpanContext.TraceID() != incoming.TraceID() {
		t.Errorf("links = %v, want the link without attributes", spans[0].Links)
	}
	if v, ok := spanAttr(spans[1], attr.ServerAddress); !ok || v.AsString() != "hooks.example.com" {
		t.Errorf("client span server.address = %v, want kept", v)
	}
}

// TestFilterSpanKeepsOtherFields (#1366): the filtered span overrides only attributes, events,
// links, status and trace states; every other field is the one of the span (name, kind, times,
// resource, scope, dropped counts, children), and the span itself stays unchanged.
func TestFilterSpanKeepsOtherFields(t *testing.T) {
	t.Parallel()
	rec := tracetest.NewSpanRecorder()
	tp := sdktrace.NewTracerProvider(sdktrace.WithSpanProcessor(rec), sdktrace.WithRawSpanLimits(sdktrace.SpanLimits{
		AttributeCountLimit: 1, EventCountLimit: 1, LinkCountLimit: 1,
		AttributeValueLengthLimit: -1, AttributePerEventCountLimit: -1, AttributePerLinkCountLimit: -1,
	}))
	tracer := tp.Tracer("scope-test", trace.WithInstrumentationVersion("1.2.3"))
	ctx, parent := tracer.Start(context.Background(), "parent")
	_, s := tracer.Start(ctx, "GET /x", trace.WithSpanKind(trace.SpanKindServer),
		trace.WithLinks(trace.Link{SpanContext: incoming}, trace.Link{SpanContext: incoming}))
	s.SetAttributes(attribute.String("x", "canary"), attribute.String(attr.HTTPRoute, "/x"))
	s.AddEvent("e1", trace.WithAttributes(attribute.String("x", "canary-event")))
	s.AddEvent("e2")
	s.SetStatus(codes.Error, "canary-status")
	_, child := tracer.Start(trace.ContextWithSpan(ctx, s), "child")
	child.End()
	s.End()
	parent.End()
	var orig sdktrace.ReadOnlySpan
	for _, r := range rec.Ended() {
		if r.Name() == "GET /x" {
			orig = r
		}
	}
	got := filterSpan(orig)
	switch {
	case got.Name() != orig.Name() || got.SpanKind() != orig.SpanKind():
		t.Errorf("name or kind changed: %s %v", got.Name(), got.SpanKind())
	case !got.StartTime().Equal(orig.StartTime()) || !got.EndTime().Equal(orig.EndTime()):
		t.Error("times changed")
	case got.Resource() != orig.Resource() || got.InstrumentationScope() != orig.InstrumentationScope():
		t.Error("resource or scope changed")
	case got.DroppedAttributes() != orig.DroppedAttributes() || got.DroppedEvents() != orig.DroppedEvents() ||
		got.DroppedLinks() != orig.DroppedLinks() || got.ChildSpanCount() != orig.ChildSpanCount():
		t.Errorf("counts changed: %d %d %d %d", got.DroppedAttributes(), got.DroppedEvents(), got.DroppedLinks(), got.ChildSpanCount())
	case orig.DroppedAttributes() == 0 || orig.DroppedEvents() == 0 || orig.DroppedLinks() == 0 || orig.ChildSpanCount() != 1:
		t.Errorf("the test span lacks dropped fields or a child: %d %d %d %d", orig.DroppedAttributes(), orig.DroppedEvents(), orig.DroppedLinks(), orig.ChildSpanCount())
	case got.Status().Description != "" || got.Status().Code != codes.Error:
		t.Errorf("status = %+v, want the code without the description", got.Status())
	case orig.Status().Description != "canary-status" || len(orig.Attributes()) != 1 || len(got.Attributes()) != 0:
		t.Error("filtering changed the span itself")
	}
}
