// SPDX-License-Identifier: Apache-2.0

package errs_test

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net"
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgconn"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// refusedConnectError returns the real error of pgconn.Connect to a loopback port nobody listens
// on: a *pgconn.ConnectError around the refused dial.
func refusedConnectError(t *testing.T) error {
	t.Helper()
	var lc net.ListenConfig
	l, err := lc.Listen(context.Background(), "tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	addr := l.Addr().(*net.TCPAddr)
	if err := l.Close(); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	conn, err := pgconn.Connect(ctx, fmt.Sprintf("postgres://u@127.0.0.1:%d/db?sslmode=disable&connect_timeout=5", addr.Port))
	if err == nil {
		_ = conn.Close(ctx)
		t.Fatal("connected to a closed port")
	}
	var connErr *pgconn.ConnectError
	if !errors.As(err, &connErr) {
		t.Fatalf("error %T %v, want a *pgconn.ConnectError", err, err)
	}
	return err
}

// TestDependencyUnavailable (AUD-PKG-Q17-server-identity-authz-audit): the classifier names the
// database trouble of the real driver values anywhere in the chain, also below an internal_error
// of a module's error mapping, and nothing else.
func TestDependencyUnavailable(t *testing.T) {
	t.Parallel()
	internal := func(err error) error { return errs.Wrap(errs.CodeInternalError, err, "module: read failed") }
	cases := []struct {
		name string
		err  error
		want bool
	}{
		{"nil", nil, false},
		{"statement canceled", &pgconn.PgError{Code: "57014"}, true},
		{"statement canceled below internal_error", internal(&pgconn.PgError{Code: "57014"}), true},
		{"connection failure", internal(&pgconn.PgError{Code: "08006"}), true},
		{"administrator shutdown", internal(&pgconn.PgError{Code: "57P01"}), true},
		{"closed connection", internal(fmt.Errorf("query: %w", pgconn.ErrConnClosed)), true},
		{"joined closed connection", errors.Join(errors.New("rollback"), pgconn.ErrConnClosed), true},
		{"refused connect", internal(refusedConnectError(t)), true},
		{"network error", internal(&net.OpError{Op: "read", Net: "tcp", Err: errors.New("connection reset")}), true},
		{"message cut off", internal(fmt.Errorf("receive: %w", io.ErrUnexpectedEOF)), true},
		{"canceled", internal(context.Canceled), true},
		{"deadline", internal(context.DeadlineExceeded), true},
		{"unique violation", internal(&pgconn.PgError{Code: "23505"}), false},
		{"serialization failure", internal(&pgconn.PgError{Code: "40001"}), false},
		{"plain internal", errs.New(errs.CodeInternalError, "a fact is missing"), false},
		{"plain error", errors.New("conn closed soon"), false},
	}
	for _, tc := range cases {
		if got := errs.DependencyUnavailable(tc.err); got != tc.want {
			t.Errorf("%s: DependencyUnavailable(%v) = %v, want %v", tc.name, tc.err, got, tc.want)
		}
	}
}
