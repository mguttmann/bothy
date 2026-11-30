// SPDX-License-Identifier: Apache-2.0

package pg_test

import (
	"bytes"
	"context"
	"net"
	"strconv"
	"sync/atomic"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
	"github.com/OWNER/bothy/services/server/internal/platform/secrets"
)

// stallConn is a connection whose writer stalls after each write while armed, as a descheduled
// goroutine on a loaded host does, so pgx starts its background reader (a write over 15ms), and
// which cancels the armed context once a read returns ReadyForQuery, that is right after the
// database answered.
type stallConn struct {
	net.Conn
	armed  atomic.Bool
	cancel atomic.Pointer[context.CancelFunc]
}

// readyForQuery is the ReadyForQuery message of an idle session: 'Z', length 5, status 'I'.
var readyForQuery = []byte{'Z', 0, 0, 0, 5, 'I'}

func (c *stallConn) Write(b []byte) (int, error) {
	n, err := c.Conn.Write(b)
	if c.armed.Load() {
		time.Sleep(40 * time.Millisecond)
	}
	return n, err
}

func (c *stallConn) Read(b []byte) (int, error) {
	n, err := c.Conn.Read(b)
	if n > 0 && c.armed.Load() && bytes.Contains(b[:n], readyForQuery) {
		if f := c.cancel.Swap(nil); f != nil {
			(*f)()
		}
	}
	return n, err
}

// TestPool_ContextEndedAtTheAnswerDropsTheConnection: a statement whose context ends right when
// the database has answered must not hand its connection to the next caller. pgx sets a deadline
// on the socket when the context ends; with its background reader blocked in a read (after a slow
// write) that read fails, the error stays queued, and the next statement on the connection, with
// a live context, failed at once with "timeout: read tcp ...: i/o timeout" (#238: the wire tests
// got 500 internal_error and 503 unavailable right after a gateway consumer connection closed).
func TestPool_ContextEndedAtTheAnswerDropsTheConnection(t *testing.T) {
	t.Parallel()
	db := pgtest.New(t)
	cfg := db.Config(pg.RoleApp)
	cfg.MaxConns = 1
	sp, err := secrets.NewProvider(secrets.Options{Dir: db.SecretsDir()})
	if err != nil {
		t.Fatal(err)
	}
	var conn atomic.Pointer[stallConn]
	var d net.Dialer
	pool, err := pg.OpenWithDialForTest(context.Background(), cfg, sp, func(ctx context.Context, network, addr string) (net.Conn, error) {
		c, err := d.DialContext(ctx, network, addr)
		if err != nil {
			return nil, err
		}
		sc := &stallConn{Conn: c}
		conn.Store(sc)
		return sc, nil
	})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(pool.Close)
	for i := range 20 {
		var v int
		if err := pool.PGX().QueryRow(context.Background(), "SELECT 1").Scan(&v); err != nil {
			t.Fatalf("iteration %d: warm up: %v", i, err)
		}
		ctx, cancel := context.WithCancel(context.Background())
		sc := conn.Load()
		sc.cancel.Store(&cancel)
		sc.armed.Store(true)
		// A statement text of its own per iteration, so pgx prepares it: the context ends at the
		// answer of the prepare, and the execute finds it ended.
		_ = pool.PGX().QueryRow(ctx, "SELECT "+strconv.Itoa(i+2)).Scan(&v)
		sc.armed.Store(false)
		cancel()
		if err := pool.PGX().QueryRow(context.Background(), "SELECT 1").Scan(&v); err != nil {
			t.Fatalf("iteration %d: the next statement on a live context: %v", i, err)
		}
	}
}
