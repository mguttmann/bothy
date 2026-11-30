// SPDX-License-Identifier: Apache-2.0

package ws

import (
	"context"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/netip"
	"net/url"
	"strings"
	gosync "sync"
	"sync/atomic"
	"time"

	"github.com/coder/websocket"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"

	"github.com/OWNER/bothy/services/server/internal/gateway/app"
	"github.com/OWNER/bothy/services/server/internal/gateway/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/reqmeta"
	"github.com/OWNER/bothy/services/server/internal/platform/httpserver"
)

// Names of the span, the log messages and keys of the adapter (docs/observability/signals.md).
const (
	SpanName = "gateway.connect"
	// OpSpanPrefix is the start of the name of the span of an op after ready or resumed:
	// "gateway.op <op>", a root span with a link to gateway.connect (AUD-Q12).
	OpSpanPrefix        = "gateway.op "
	instrumentationName = "github.com/OWNER/bothy/services/server/internal/gateway"
	attrOutcome         = "bothy.outcome"
	attrCloseCode       = "bothy.close.code"
	attrPrincipalKind   = "bothy.principal.kind"
	logKeyErrorType     = "error.type"
	logKeyDuration      = "bothy.connection.duration"
	msgConnectionClosed = "gateway connection closed"
	msgEncodeFailed     = "gateway frame not encodable"
	msgPanic            = "panic recovered"
	errorTypeEncode     = "encode"
	errorTypePanic      = "panic"
	actionConnect       = "gateway.connect"
)

// Config holds the configuration keys of the adapter.
type Config struct {
	// PublicURL is server.public_url: its origin is the only Origin the upgrade accepts.
	PublicURL string
	// MaxFrameBytes is sync.ws_max_frame_bytes.
	MaxFrameBytes int
	// MaxJSONDepth is http.max_json_depth, the nesting limit of SEC-IN-2 for frames as for bodies.
	MaxJSONDepth int
	// OutboundQueueMax is sync.outbound_queue_max.
	OutboundQueueMax int
	// WriteTimeout is gateway.write_timeout.
	WriteTimeout time.Duration
}

// Deps are the collaborators of the adapter.
type Deps struct {
	// Gateway holds the use cases.
	Gateway *app.Gateway
	// Snapshot converts the snapshot of ready.
	Snapshot SnapshotEncoder
	// Clock drives the deadlines of the connections; nil means clock.System().
	Clock clock.Clock
	// Log receives panics and encoding failures; nil means slog.Default().
	Log *slog.Logger
	// Tracer is the tracer provider of the span gateway.connect; nil means the global one.
	Tracer trace.TracerProvider
	// Metrics records the frames discarded at a 4014 close and the delivery duration of live
	// frames (M1-68); nil records nothing.
	Metrics app.Metrics
}

// Handler is the HTTP handler of GET /api/v1/gateway (04 section 6, 19 SEC-CORS-3): it checks
// the Origin, upgrades with github.com/coder/websocket (compression off, origin verification
// on) and runs one connection per request with a reader, a writer and a deadline goroutine until
// the connection ends. It is safe for concurrent use.
type Handler struct {
	cfg    Config
	d      Deps
	origin *url.URL
	// beforeWrite is a test hook passed to every connection's writer; nil in production.
	beforeWrite func()
	// queued counts the frames in the outbound queues of every connection of the handler.
	queued atomic.Int64
}

// Queued returns the frames waiting in the outbound queues of every connection of the handler,
// for the gauge bothy.gateway.outbound.queued (AUD-Q12); it reads one counter, so a collection
// never waits.
func (h *Handler) Queued() int64 { return h.queued.Load() }

// NewHandler returns the handler. Errors: a server.public_url that is no absolute http or https
// URL, a limit below 1 or a missing gateway or snapshot encoder.
func NewHandler(cfg Config, d Deps) (*Handler, error) {
	u, err := url.Parse(cfg.PublicURL)
	if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Host == "" {
		return nil, errors.New("gateway: server.public_url must be an absolute http or https URL")
	}
	if cfg.MaxFrameBytes < 1 || cfg.MaxJSONDepth < 1 || cfg.OutboundQueueMax < 1 || cfg.WriteTimeout <= 0 {
		return nil, errors.New("gateway: sync.ws_max_frame_bytes, http.max_json_depth, sync.outbound_queue_max and gateway.write_timeout must be positive")
	}
	if d.Gateway == nil || d.Snapshot == nil {
		return nil, errors.New("gateway: NewHandler needs the gateway and the snapshot encoder")
	}
	if d.Clock == nil {
		d.Clock = clock.System()
	}
	if d.Log == nil {
		d.Log = slog.Default()
	}
	if d.Tracer == nil {
		d.Tracer = otel.GetTracerProvider()
	}
	if d.Metrics == nil {
		d.Metrics = app.NopMetrics{}
	}
	return &Handler{cfg: cfg, d: d, origin: u}, nil
}

// HTU returns the htu of the gateway for server.public_url: the HTTPS form of its origin plus
// /api/v1/gateway, also when the server itself speaks HTTP behind a TLS terminator (04 section 6.3
// step 3). Errors: a URL that does not parse or has no host.
func HTU(publicURL string) (string, error) {
	u, err := url.Parse(publicURL)
	if err != nil || u.Host == "" {
		return "", fmt.Errorf("gateway: server.public_url %q has no host", publicURL)
	}
	host := u.Host
	if u.Scheme == "http" && u.Port() == "80" {
		host = u.Hostname()
	}
	return "https://" + host + "/api/v1/gateway", nil
}

// sameOrigin reports whether the Origin value o names the scheme, host and port of server.public_url.
func (h *Handler) sameOrigin(o string) bool {
	u, err := url.Parse(o)
	if err != nil || u.Host == "" || u.Path != "" || u.RawQuery != "" || u.User != nil {
		return false
	}
	return strings.EqualFold(u.Scheme, h.origin.Scheme) && strings.EqualFold(u.Hostname(), h.origin.Hostname()) &&
		port(u) == port(h.origin)
}

// port returns the port of u, the default port of its scheme when none is given.
func port(u *url.URL) string {
	if p := u.Port(); p != "" {
		return p
	}
	if strings.EqualFold(u.Scheme, "https") {
		return "443"
	}
	return "80"
}

// ServeHTTP implements http.Handler. A present Origin other than the origin of server.public_url
// (several Origin headers included) answers 403 forbidden before the upgrade (SEC-CORS-3), and so
// does a request with the console cookie and no Origin at all (a browser always sends one, so the
// cookie without it is a forged request; M6-01, D-M6-01-5); nothing else is checked there. After
// the upgrade the connection runs until it ends.
func (h *Handler) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	origins := r.Header.Values("Origin")
	if len(origins) > 1 || len(origins) == 1 && !h.sameOrigin(origins[0]) || len(origins) == 0 && hasConsoleCookie(r) {
		httpserver.WriteProblem(w, r, errs.New(errs.CodeForbidden, ""))
		return
	}
	ws, err := websocket.Accept(w, r, &websocket.AcceptOptions{
		OriginPatterns:  []string{h.origin.Host},
		CompressionMode: websocket.CompressionDisabled,
	})
	if err != nil {
		return // Accept has answered the request
	}
	// The frame limit is enforced by the reader below with its own close code (4002), not by
	// the library's 1009.
	ws.SetReadLimit(-1)
	// The TCP peer, the header fields of the upgrade request and the action reach identity as
	// on every REST request (the authenticate stage does it there): the session binding of
	// trusted header logins checks them on every identify, resume and reauth (M1-43).
	// The connection outlives the upgrade request: it drops the request memo of the chain, so
	// identify, heartbeats, ops, catch-up pages and live checks read the current rights version
	// (AZ-P9), each op and page with its own memo.
	peer, _ := netip.ParseAddrPort(r.RemoteAddr)
	// A span never lives longer than one operation (signals.md 5.2): the server span of the
	// upgrade request ends with the upgrade, gateway.connect at ready or resumed, and every later
	// op has a span of its own.
	trace.SpanFromContext(r.Context()).End()
	base := reqmeta.WithTransport(authorize.WithoutRequestScope(context.WithoutCancel(r.Context())),
		reqmeta.Transport{Peer: peer.Addr().Unmap(), Header: r.Header.Clone(), Action: actionConnect})
	tracer := h.d.Tracer.Tracer(instrumentationName)
	ctx, span := tracer.Start(base, SpanName, trace.WithSpanKind(trace.SpanKindServer))
	h.run(ctx, ws, &connTrace{tracer: tracer, base: base, span: span}, h.d.Clock.Now())
}

// connTrace holds the spans of one connection: gateway.connect until ready, resumed or the end
// of the connection, and the context the spans of later ops start from. Only the reader goroutine
// and run use it, one after the other.
type connTrace struct {
	tracer trace.Tracer
	// base is the context of the connection without a span; the ops after ready start from it.
	base  context.Context
	span  trace.Span
	ended bool
}

// opContext returns the context op runs in on c and the function that ends its span: before ready
// or resumed the op is part of the setup and runs in ctx, the context of gateway.connect; after it
// the op gets its own root span gateway.op <op> with a link to gateway.connect, so no op, catch-up
// page or database span of a later op hangs below the span of the connection.
func (t *connTrace) opContext(ctx context.Context, c *app.Connection, op string) (context.Context, func()) {
	if !t.ended {
		return ctx, func() {}
	}
	_, _, kind := c.Result()
	octx, span := t.tracer.Start(t.base, OpSpanPrefix+op, trace.WithNewRoot(), trace.WithSpanKind(trace.SpanKindServer),
		trace.WithLinks(trace.Link{SpanContext: t.span.SpanContext()}),
		trace.WithAttributes(attribute.String(attrPrincipalKind, string(kind))))
	return octx, func() { span.End() }
}

// run serves one connection, started at started, and ends gateway.connect with its outcome at
// ready or resumed, or else at the end of the connection.
func (h *Handler) run(ctx context.Context, ws *websocket.Conn, tr *connTrace, started time.Time) {
	conn := newConn(ws, h.cfg.OutboundQueueMax, h.d.Snapshot, h.d.Log)
	conn.metrics, conn.clock, conn.queued = h.d.Metrics, h.d.Clock, &h.queued
	conn.beforeWrite = h.beforeWrite
	var wg gosync.WaitGroup
	wg.Add(1)
	go func() {
		defer wg.Done()
		defer h.recover(ctx, conn)
		conn.write(h.cfg.WriteTimeout)
	}()
	c, err := h.d.Gateway.Open(ctx, conn)
	if err != nil {
		conn.Close(domain.CloseUnknownError, domain.CloseUnknownError.Name())
		conn.closed.Wait()
		wg.Wait()
		h.endConnect(tr, domain.CloseUnknownError, false, "")
		h.end(ctx, domain.CloseUnknownError, false, "", started)
		return
	}
	conn.bind(c)
	poke := make(chan struct{}, 1)
	wg.Add(1)
	go func() {
		defer wg.Done()
		defer h.recover(ctx, conn)
		h.deadlines(ctx, c, conn, poke)
	}()
	h.read(ctx, c, conn, poke, tr)
	conn.abort()
	h.d.Gateway.Closed(c)
	conn.closed.Wait()
	wg.Wait()
	code, ready, kind := c.Result()
	h.endConnect(tr, code, ready, string(kind))
	h.end(ctx, code, ready, string(kind), started)
}

// endConnect sets the attributes of the span gateway.connect and ends it, once: at ready or
// resumed with the outcome ok and no close code, or at the end of a connection that never got
// there with its close code and outcome.
func (h *Handler) endConnect(tr *connTrace, code domain.CloseCode, ready bool, kind string) {
	if tr.ended {
		return
	}
	tr.ended = true
	if kind == "" {
		kind = app.KindAnonymous
	}
	attrs := []attribute.KeyValue{attribute.String(attrOutcome, domain.Outcome(code, ready)), attribute.String(attrPrincipalKind, kind)}
	if !ready {
		attrs = append(attrs, attribute.Int(attrCloseCode, int(code)))
	}
	tr.span.SetAttributes(attrs...)
	tr.span.End()
}

// end writes one info line with the close code, the outcome, the principal kind and the duration
// since started; no frame contents.
func (h *Handler) end(ctx context.Context, code domain.CloseCode, ready bool, kind string, started time.Time) {
	if kind == "" {
		kind = app.KindAnonymous
	}
	outcome := domain.Outcome(code, ready)
	h.d.Log.LogAttrs(ctx, slog.LevelInfo, msgConnectionClosed, slog.Int(attrCloseCode, int(code)), slog.String(attrOutcome, outcome),
		slog.String(attrPrincipalKind, kind), slog.Float64(logKeyDuration, h.d.Clock.Now().Sub(started).Seconds()))
}

// recover turns a panic of a connection goroutine into the close 4000 (02 "Panics"); the log line
// names neither frame contents nor the stack.
func (h *Handler) recover(ctx context.Context, conn *wsConn) {
	if p := recover(); p != nil {
		h.d.Log.LogAttrs(ctx, slog.LevelError, msgPanic, slog.String(logKeyErrorType, errorTypePanic))
		conn.closeApp(domain.CloseUnknownError)
	}
}

// read is the reader loop: one frame after the other, in order. A binary frame, a frame above
// sync.ws_max_frame_bytes and a frame that is not one JSON object {op, d} close with 4002;
// every other frame goes to the gateway. It returns when the connection ends.
func (h *Handler) read(ctx context.Context, c *app.Connection, conn *wsConn, poke chan<- struct{}, tr *connTrace) {
	defer h.recover(ctx, conn)
	for !c.Closing() {
		typ, rd, err := conn.ws.Reader(ctx)
		if err != nil {
			peerClosed(c, err)
			return
		}
		if typ != websocket.MessageText {
			c.Close(domain.CloseDecodeError, reasonBinaryFrame)
			continue
		}
		b, err := io.ReadAll(io.LimitReader(rd, int64(h.cfg.MaxFrameBytes)+1))
		if err != nil {
			return
		}
		if len(b) > h.cfg.MaxFrameBytes {
			c.Close(domain.CloseDecodeError, reasonFrameTooLarge)
			continue
		}
		op, d, err := decodeEnvelope(b, h.cfg.MaxJSONDepth)
		if err != nil {
			c.Close(domain.CloseDecodeError, "")
			continue
		}
		octx, endOp := tr.opContext(ctx, c, op)
		h.d.Gateway.Handle(octx, c, op, d)
		endOp()
		if _, ready, kind := c.Result(); ready {
			h.endConnect(tr, 0, true, string(kind))
		}
		select {
		case poke <- struct{}{}:
		default:
		}
	}
	// After the close the reader stops: the close handshake of coder/websocket reads until the
	// peer's close frame itself, and a frame left half read (binary or too large) must not be
	// parsed as the next one.
}

// peerClosed hands the code of a client's close frame that ended the reader (err) to the
// connection, for bothy.gateway.close.
func peerClosed(c *app.Connection, err error) {
	if code := websocket.CloseStatus(err); code != -1 {
		c.PeerClosed(int(code))
	}
}

// deadlines is the deadline goroutine: it ticks the gateway at the instant the connection asks
// for and after every op, until the connection is closed.
func (h *Handler) deadlines(ctx context.Context, c *app.Connection, conn *wsConn, poke <-chan struct{}) {
	timer := time.NewTimer(time.Hour)
	defer timer.Stop()
	for {
		next := h.d.Gateway.Tick(ctx, c, h.d.Clock.Now())
		if next.IsZero() {
			return
		}
		timer.Reset(max(next.Sub(h.d.Clock.Now()), time.Millisecond))
		select {
		case <-conn.done:
			return
		case <-poke:
		case <-timer.C:
		}
	}
}

// hasConsoleCookie reports a request that carries the cookie of the web console (M6-01).
func hasConsoleCookie(r *http.Request) bool {
	_, err := r.Cookie(actor.ConsoleCookieName)
	return err == nil
}
