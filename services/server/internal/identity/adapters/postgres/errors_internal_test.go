// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"testing"

	"github.com/jackc/pgx/v5/pgconn"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// TestMapError_InvalidText: invalid UTF-8 or NUL in a text parameter (SQLSTATE 22021) is 400,
// never 500 (red team M1-31).
func TestMapError_InvalidText(t *testing.T) {
	t.Parallel()
	e, ok := errs.As(mapError(&pgconn.PgError{Code: "22021"}, "listing people"))
	if !ok || e.Code != errs.CodeValidationFailed {
		t.Fatalf("mapError(22021) = %v", e)
	}
}

// TestMapError_ColumnOnlyWithoutConstraint: a named check that no table maps stays internal even
// when the driver names a column; NOT NULL and a trigger raise without a constraint name map to
// the column; a mapped check maps to its field (#1003).
func TestMapError_ColumnOnlyWithoutConstraint(t *testing.T) {
	t.Parallel()
	for _, c := range []struct {
		name  string
		err   *pgconn.PgError
		code  errs.Code
		field string
	}{
		{"unmapped check", &pgconn.PgError{Code: "23514", ConstraintName: "auth_sessions_step_up_check", ColumnName: "step_up_at"}, errs.CodeInternalError, ""},
		{"mapped check", &pgconn.PgError{Code: "23514", ConstraintName: "devices_state_check"}, errs.CodeValidationFailed, "/state"},
		{"not null", &pgconn.PgError{Code: "23502", ConstraintName: "devices_name_not_null", ColumnName: "name"}, errs.CodeValidationFailed, "/name"},
		{"trigger", &pgconn.PgError{Code: "23514", ColumnName: "kind"}, errs.CodeValidationFailed, "/kind"},
	} {
		e, ok := errs.As(mapError(c.err, "testing"))
		if !ok || e.Code != c.code {
			t.Errorf("%s: %v", c.name, e)
			continue
		}
		if got := ""; len(e.Fields) > 0 {
			got = e.Fields[0].Pointer
			if got != c.field {
				t.Errorf("%s: field %q, want %q", c.name, got, c.field)
			}
		} else if c.field != "" {
			t.Errorf("%s: no field, want %q", c.name, c.field)
		}
	}
}
