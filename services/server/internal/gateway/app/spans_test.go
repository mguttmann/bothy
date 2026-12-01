// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"context"
	"testing"

	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"go.opentelemetry.io/otel/sdk/trace/tracetest"
	"go.opentelemetry.io/otel/trace"

	gatewayws "github.com/OWNER/bothy/services/server/internal/gateway/adapters/ws"
	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/gateway/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/sync"
)

// spanWorld is a tracer provider with a recorder, the ended span gateway.connect of a connection
// and its context, in which identify or resume attaches the connection.
type spanWorld struct {
	tp      *sdktrace.TracerProvider
	rec     *tracetest.SpanRecorder
	ctx     context.Context
	connect trace.SpanContext
}

func newSpanWorld(t *testing.T) *spanWorld {
	t.Helper()
	rec := tracetest.NewSpanRecorder()
	tp := sdktrace.NewTracerProvider(sdktrace.WithSpanProcessor(rec))
	t.Cleanup(func() { _ = tp.Shutdown(context.Background()) })
	ctx, span := tp.Tracer("test").Start(context.Background(), gatewayws.SpanName)
	return &spanWorld{tp: tp, rec: rec, ctx: ctx, connect: span.SpanContext()}
}

// dbSpan starts and ends a span from ctx, as otelpgx does for a statement of a page read.
func (w *spanWorld) dbSpan(ctx context.Context) {
	_, s := w.tp.Tracer("test").Start(ctx, "db")
	s.End()
}

// check asserts that no recorded span is a child of gateway.connect, that every page span
// gateway.catchup is a root linked to it, and that every database span is a child of a page span.
func (w *spanWorld) check(t *testing.T) {
	t.Helper()
	pages := map[trace.SpanID]bool{}
	var dbs []sdktrace.ReadOnlySpan
	for _, s := range w.rec.Ended() {
		if s.Parent().SpanID() == w.connect.SpanID() {
			t.Errorf("span %s hangs below gateway.connect", s.Name())
		}
		switch s.Name() {
		case app.SpanCatchUp:
			pages[s.SpanContext().SpanID()] = true
			if s.Parent().IsValid() || s.SpanContext().TraceID() == w.connect.TraceID() {
				t.Errorf("page span is not a root of its own trace: parent %v", s.Parent())
			}
			if l := s.Links(); len(l) != 1 || !l[0].SpanContext.Equal(w.connect) {
				t.Errorf("page span links %v, want gateway.connect", l)
			}
		case "db":
			dbs = append(dbs, s)
		}
	}
	if len(pages) == 0 || len(dbs) == 0 {
		t.Fatalf("pages %d, database spans %d", len(pages), len(dbs))
	}
	for _, s := range dbs {
		if !pages[s.Parent().SpanID()] {
			t.Errorf("database span with parent %v, want a page span", s.Parent())
		}
	}
}

// TestSpans_CatchUpPagesAreNotChildrenOfConnect: the catch-up runner started by identify or resume
// inside gateway.connect reads every page in a root span gateway.catchup linked to it, and the
// database spans of the read are children of that page span (AUD-Q12/3, #982; signals.md 5.2).
func TestSpans_CatchUpPagesAreNotChildrenOfConnect(t *testing.T) {
	t.Parallel()
	sw := newSpanWorld(t)
	w, alex, _, _, _ := catchUpWorld()
	w.gate = sw.dbSpan
	h, err := app.NewHub(hubCfg, app.HubDeps{Authenticator: w, Authorizer: w, CatchUp: w, Spans: gatewayws.RunnerSpans{Tracer: sw.tp}})
	if err != nil {
		t.Fatal(err)
	}
	qc := newQConn(100)
	c, s := app.NewTestConnection(qc, alex)
	qc.live = func() bool { return h.PhaseOf(c) == domain.PhaseLive }
	h.Register(sw.ctx, c, s)
	if err := h.Attach(sw.ctx, c, 0, 10); err != nil {
		t.Fatal(err)
	}
	waitComplete(t, qc)
	sw.check(t)
}

// spanHook starts a database span in the context of the page it prepares an event of.
type spanHook struct{ w *spanWorld }

func (h spanHook) Prepare(ctx context.Context, _ ids.ID, ev sync.Envelope) (sync.Envelope, bool, error) {
	h.w.dbSpan(ctx)
	return ev, true, nil
}

// TestSpans_ConsumerPagesAreNotChildrenOfConnect: the runner of an agent consumer reads every page
// in a root span gateway.catchup linked to gateway.connect (AUD-Q12/3, #982).
func TestSpans_ConsumerPagesAreNotChildrenOfConnect(t *testing.T) {
	t.Parallel()
	sw := newSpanWorld(t)
	env := newEngineEnv(t, func(_ *app.ConsumerConfig, d *app.ConsumerDeps) {
		d.Hook, d.Spans = spanHook{sw}, gatewayws.RunnerSpans{Tracer: sw.tp}
	})
	q := newQConn(64)
	c, s := app.NewTestConnection(q, env.agent)
	s.Consumer = "default"
	if err := env.e.Attach(sw.ctx, c, s, 0); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { env.e.Detach(c) })
	env.publish(3)
	waitDispatches(t, q, count(3))
	sw.check(t)
}
