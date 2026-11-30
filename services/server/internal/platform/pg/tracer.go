// SPDX-License-Identifier: Apache-2.0

package pg

import (
	"context"
	"database/sql"
	"errors"
	"regexp"
	"sync"

	"github.com/exaring/otelpgx"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
	"go.opentelemetry.io/otel"
)

// The providers the tracer of new pools uses: the global ones, so that the telemetry setup
// (M1-10) reaches every pool. Tests swap them (export_test.go).
var (
	tracerProvider = otel.GetTracerProvider
	meterProvider  = otel.GetMeterProvider
)

// newTracer returns the tracer of a connection: otelpgx without query parameters (the option
// WithIncludeQueryParameters stays off), so spans carry db.query.text with placeholders only
// (docs/observability/signals.md "Spans"), wrapped in redactingTracer. The metrics of otelpgx are
// dropped by the view of the metric registry; the wrapper records db.client.operation.duration
// itself with the closed db.operation.name and db.collection.name (metrics.go).
func newTracer() *redactingTracer {
	return &redactingTracer{Tracer: otelpgx.NewTracer(
		otelpgx.WithTracerProvider(tracerProvider()),
		otelpgx.WithMeterProvider(meterProvider()),
	), query: newQueryMetric(meterProvider())}
}

// redactingTracer passes every event to otelpgx but removes password literals from the statement
// text and replaces the error of a statement before otelpgx records them. otelpgx writes err.Error() into the span status and an exception event,
// and the message of a PostgreSQL error can quote a parameter (invalid input syntax for type
// integer: "<value>"), so a failed statement would carry the value the parameter option keeps
// out. The span keeps the SQLSTATE (pgx.sql_state); the full error stays with the caller and its
// log. Connect and acquire errors carry no statement data and pass unchanged.
type redactingTracer struct {
	*otelpgx.Tracer
	// query records db.client.operation.duration; nil records nothing.
	query *queryMetric
	// onRejectedLogin, when set, runs after a connection was refused with SQLSTATE 28P01 (Open:
	// drop the cached password, #1360).
	onRejectedLogin func()
}

// TraceConnectEnd ends the connect span and, for a login refused with 28P01, calls
// onRejectedLogin.
func (t *redactingTracer) TraceConnectEnd(ctx context.Context, data pgx.TraceConnectEndData) {
	t.Tracer.TraceConnectEnd(ctx, data)
	if t.onRejectedLogin != nil && rejectedLogin(data.Err) {
		t.onRejectedLogin()
	}
}

// errStatementFailed replaces an error of a statement that is not a PostgreSQL error (an encode
// error can quote the value as well).
var errStatementFailed = errors.New("statement failed before the database answered")

// redactStatementError returns err without any text that could quote a value: a PostgreSQL
// error keeps severity and SQLSTATE, context errors and sql.ErrNoRows stay as they are (otelpgx
// does not record the latter), anything else becomes errStatementFailed.
func redactStatementError(err error) error {
	if err == nil || errors.Is(err, sql.ErrNoRows) || errors.Is(err, context.Canceled) ||
		errors.Is(err, context.DeadlineExceeded) {
		return err
	}
	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) {
		return &pgconn.PgError{
			Severity: pgErr.Severity, SeverityUnlocalized: pgErr.SeverityUnlocalized,
			Code: pgErr.Code, Message: "statement failed",
		}
	}
	return errStatementFailed
}

// passwordLiteral finds the password of CREATE ROLE and ALTER ROLE (pg.Bootstrap sends the
// SCRAM verifier as a literal, which DDL requires).
var passwordLiteral = regexp.MustCompile(`(?i)(\bPASSWORD\s+)'(?:[^']|'')*'`)

// redactStatement removes password literals from sql before otelpgx records it as
// db.query.text: a SCRAM verifier is enough for an offline guess of the password.
func redactStatement(sql string) string {
	return passwordLiteral.ReplaceAllString(sql, "${1}'[redacted]'")
}

// statementInfo is what the tracer derives from the text of a statement: the redacted text and
// the closed operation and table of db.client.operation.duration.
type statementInfo struct {
	text, op, table string
}

// statementCache keeps the statementInfo per statement text, so a statement is redacted and
// parsed once, not on every execution (#1361): the statements of sqlc are constant strings. It
// holds at most pgxCacheCapacity texts, the statements pgx prepares per connection; a full cache
// starts over, so texts that vary (a statement built at run time) cannot grow it without bound.
type statementCache struct {
	mu sync.RWMutex
	m  map[string]statementInfo
}

// statements is the cache of every tracer of the process.
var statements = &statementCache{m: map[string]statementInfo{}}

// info returns the statementInfo of sql.
func (c *statementCache) info(sql string) statementInfo {
	c.mu.RLock()
	si, ok := c.m[sql]
	c.mu.RUnlock()
	if ok {
		return si
	}
	si.text = redactStatement(sql)
	si.op, si.table = closedValues(operationOf(si.text))
	c.mu.Lock()
	if len(c.m) >= pgxCacheCapacity {
		clear(c.m)
	}
	c.m[sql] = si
	c.mu.Unlock()
	return si
}

// TraceQueryStart starts the query span with password literals redacted and the clock of
// db.client.operation.duration.
func (t *redactingTracer) TraceQueryStart(ctx context.Context, conn *pgx.Conn, data pgx.TraceQueryStartData) context.Context {
	si := statements.info(data.SQL)
	data.SQL = si.text
	return t.query.start(t.Tracer.TraceQueryStart(ctx, conn, data), si.op, si.table)
}

// TracePrepareStart starts the prepare span with password literals redacted.
func (t *redactingTracer) TracePrepareStart(ctx context.Context, conn *pgx.Conn, data pgx.TracePrepareStartData) context.Context {
	data.SQL = statements.info(data.SQL).text
	return t.Tracer.TracePrepareStart(ctx, conn, data)
}

// contextEndedKey marks in the custom data of a connection that an operation on it ended after
// its context had ended (markContextEnded).
const contextEndedKey = "bothy.context_ended"

// markContextEnded marks conn when ctx, the context of an operation that just finished on it, has
// ended. pgx sets a deadline on the socket when the context ends; when its background reader (it
// starts after a write slower than 15ms, as on a loaded host) is blocked in a read at that moment,
// the read fails, its deadline error stays queued, and the next operation on the connection fails
// with it at once, also on a live context (#238). The pool does not reuse a marked connection
// (reusable).
func markContextEnded(ctx context.Context, conn *pgx.Conn) {
	if ctx.Err() != nil && conn != nil {
		conn.PgConn().CustomData()[contextEndedKey] = true
	}
}

// reusable reports whether conn may serve the next caller of the pool (PrepareConn): a connection
// that markContextEnded marked is closed instead.
func reusable(conn *pgx.Conn) bool {
	_, ended := conn.PgConn().CustomData()[contextEndedKey]
	return !ended
}

// TraceQueryEnd ends the query span with the error redacted and records the query in
// db.client.operation.duration.
func (t *redactingTracer) TraceQueryEnd(ctx context.Context, conn *pgx.Conn, data pgx.TraceQueryEndData) {
	markContextEnded(ctx, conn)
	data.Err = redactStatementError(data.Err)
	t.Tracer.TraceQueryEnd(ctx, conn, data)
	t.query.end(ctx)
}

// TraceBatchQuery records one query of a batch with its error redacted.
func (t *redactingTracer) TraceBatchQuery(ctx context.Context, conn *pgx.Conn, data pgx.TraceBatchQueryData) {
	data.SQL = statements.info(data.SQL).text
	data.Err = redactStatementError(data.Err)
	t.Tracer.TraceBatchQuery(ctx, conn, data)
}

// TraceBatchEnd ends the batch span with the error redacted.
func (t *redactingTracer) TraceBatchEnd(ctx context.Context, conn *pgx.Conn, data pgx.TraceBatchEndData) {
	markContextEnded(ctx, conn)
	data.Err = redactStatementError(data.Err)
	t.Tracer.TraceBatchEnd(ctx, conn, data)
}

// TraceCopyFromEnd ends the copy span with the error redacted.
func (t *redactingTracer) TraceCopyFromEnd(ctx context.Context, conn *pgx.Conn, data pgx.TraceCopyFromEndData) {
	markContextEnded(ctx, conn)
	data.Err = redactStatementError(data.Err)
	t.Tracer.TraceCopyFromEnd(ctx, conn, data)
}

// TracePrepareEnd ends the prepare span with the error redacted.
func (t *redactingTracer) TracePrepareEnd(ctx context.Context, conn *pgx.Conn, data pgx.TracePrepareEndData) {
	markContextEnded(ctx, conn)
	data.Err = redactStatementError(data.Err)
	t.Tracer.TracePrepareEnd(ctx, conn, data)
}

// The interfaces pgx and pgxpool look for on ConnConfig.Tracer.
var (
	_ pgx.QueryTracer       = (*redactingTracer)(nil)
	_ pgx.BatchTracer       = (*redactingTracer)(nil)
	_ pgx.CopyFromTracer    = (*redactingTracer)(nil)
	_ pgx.PrepareTracer     = (*redactingTracer)(nil)
	_ pgx.ConnectTracer     = (*redactingTracer)(nil)
	_ pgxpool.AcquireTracer = (*redactingTracer)(nil)
)
