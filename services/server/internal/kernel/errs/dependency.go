// SPDX-License-Identifier: Apache-2.0

package errs

import (
	"context"
	"errors"
	"io"
	"net"
	"strings"
)

// The SQLSTATE and its classes that DependencyUnavailable reads as database trouble.
const (
	sqlstateQueryCanceled       = "57014"
	sqlstateClassConnection     = "08"
	sqlstateClassOperatorAction = "57"
	driverConnClosed            = "conn closed"
)

// DependencyUnavailable reports whether err, anywhere in its chain, means that a dependency such as
// the database could not answer rather than that the operation itself is wrong: an ended context
// (canceled or past its deadline), a statement the database canceled (SQLSTATE 57014, for example
// at statement_timeout), a lost or refused connection (SQLSTATE classes 08 and 57), a connection
// the driver already closed, a network error (which includes a failed connect over the network and
// a driver timeout) or a connection that ended mid-message. It is the one classification of
// database trouble (AUD-Q17/2): the authz store maps it to unavailable and the permission check
// counts it as dependency_unavailable whatever module the failed source read belongs to. The
// package stays free of the driver: a database error is recognised by its SQLState method and the
// closed connection of pgx by its text, which TestDependencyUnavailable pins to the driver.
//
// Example:
//
//	if errs.DependencyUnavailable(err) {
//		reason = "dependency_unavailable"
//	}
func DependencyUnavailable(err error) bool {
	if err == nil {
		return false
	}
	var sqlErr interface{ SQLState() string }
	if errors.As(err, &sqlErr) {
		code := sqlErr.SQLState()
		if code == sqlstateQueryCanceled || strings.HasPrefix(code, sqlstateClassConnection) ||
			strings.HasPrefix(code, sqlstateClassOperatorAction) {
			return true
		}
	}
	var netErr net.Error
	return errors.Is(err, context.Canceled) || errors.Is(err, context.DeadlineExceeded) ||
		errors.As(err, &netErr) || errors.Is(err, io.ErrUnexpectedEOF) || errors.Is(err, io.EOF) ||
		connClosed(err)
}

// connClosed reports whether the chain of err, single and joined wraps, holds the closed-connection
// error of the driver.
func connClosed(err error) bool {
	if err == nil {
		return false
	}
	if err.Error() == driverConnClosed {
		return true
	}
	switch u := err.(type) { //nolint:errorlint // walks the chain itself, one link at a time
	case interface{ Unwrap() error }:
		return connClosed(u.Unwrap())
	case interface{ Unwrap() []error }:
		for _, e := range u.Unwrap() {
			if connClosed(e) {
				return true
			}
		}
	}
	return false
}
