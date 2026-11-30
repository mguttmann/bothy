// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"errors"

	"github.com/jackc/pgx/v5/pgconn"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// The SQLSTATEs the adapter maps to client errors.
const (
	sqlstateUniqueViolation     = "23505"
	sqlstateCheckViolation      = "23514"
	sqlstateForeignKeyViolation = "23503"
	sqlstateNotNullViolation    = "23502"
	// sqlstateCharacterNotInRepertoire is invalid UTF-8 or NUL in a text parameter.
	sqlstateCharacterNotInRepertoire = "22021"
)

// Field error codes of a mapped violation.
const (
	fieldTaken   = "taken"
	fieldInvalid = "invalid"
)

// Field pointers that several maps name.
const (
	fieldUserID    = "/user_id"
	fieldRevokedBy = "/revoked_by"
	fieldKind      = "/kind"
)

// uniqueFields maps the unique indexes and primary keys of the migration to the field a
// conflict names. A primary key conflict means a reused id, which only a programming error
// produces, so it is not in the list and stays internal.
var uniqueFields = map[string]string{ //nolint:gosec // G101: constraint names and field pointers, no secret
	"principals_handle_lower_key": "/handle",
	"users_email_lower_key":       "/email",
	"owners_active_user_key":      fieldUserID,
	"users_pkey":                  "/principal_id",
	// M1-33: the device id comes from the client (03 devices.id), so a reused one is a conflict,
	// and a thumbprint belongs to one key for good.
	"devices_pkey":        "/device_id",
	"device_keys_jkt_key": "/public_jwk",
	// M1-36: names are unique without regard to case, trusted_header and local exist once, and a
	// subject has one active link per provider.
	"identity_providers_name_lower_key":  "/name",
	"identity_providers_single_kind_key": fieldKind,
	"user_identities_active_subject_key": "/subject",
	// M1-40: a credential ID belongs to one passkey for good (409 conflict on a duplicate).
	"passkey_credentials_credential_id_key": "/credential",
}

// constraintFields maps checks and foreign keys to the column they guard. Triggers raise with
// the column set (COLUMN in RAISE), so they need no entry.
var constraintFields = map[string]string{
	"principals_kind_check":   fieldKind,
	"principals_status_check": "/status",
	"principals_handle_check": "/handle",
	"users_principal_id_fkey": "/principal_id",
	"owners_user_id_fkey":     fieldUserID,
	"owners_granted_by_fkey":  "/granted_by",
	"owners_revoked_by_fkey":  fieldRevokedBy,
	// M1-33
	"devices_user_id_fkey":              "/user_id",
	"devices_approved_by_fkey":          "/approved_by",
	"devices_revoked_by_fkey":           "/revoked_by",
	"devices_platform_check":            "/platform",
	"devices_state_check":               "/state",
	"devices_revoke_reason_check":       "/revoke_reason",
	"devices_revoked_at_check":          "/revoked_at",
	"devices_revoke_reason_state_check": "/revoke_reason",
	"device_keys_purpose_check":         "/purpose",
	"device_keys_alg_check":             "/alg",
	"device_keys_device_id_fkey":        "/device_id",
	// M1-36
	"identity_providers_kind_check":    "/kind",
	"user_identities_user_id_fkey":     fieldUserID,
	"user_identities_provider_id_fkey": "/provider_id",
	"auth_sessions_identity_id_fkey":   "/identity_id",
}

// mapError turns a database error of the operation what into a kernel/errs error (brief M1-26
// "Error mapping"): a unique violation becomes kind conflict with the field, a check, trigger,
// foreign key or not null violation becomes validation_failed with the column as field. The
// text never contains SQL, constraint names or values; the driver error stays wrapped for the
// log only. A nil error stays nil. An error that already is a kernel/errs error (for example the unavailable error of
// an exhausted pool) passes unchanged; anything else is internal.
func mapError(err error, what string) error {
	if err == nil {
		return nil
	}
	if _, ok := errs.As(err); ok {
		return err
	}
	var pgErr *pgconn.PgError
	if !errors.As(err, &pgErr) {
		return errs.Wrap(errs.CodeInternalError, err, "identity: "+what+" failed")
	}
	switch pgErr.Code {
	case sqlstateCharacterNotInRepertoire:
		// The use cases check text input first; this keeps a missed parameter at 400, never 500
		// (red team M1-31).
		return errs.Wrap(errs.CodeValidationFailed, err, "a text value is not valid UTF-8")
	case sqlstateUniqueViolation:
		if field, ok := uniqueFields[pgErr.ConstraintName]; ok {
			return errs.Wrap(errs.CodeConflict, err, "the value of "+field[1:]+" is already taken").
				WithFields(errs.FieldError{Pointer: field, Code: fieldTaken, Detail: "already taken"})
		}
	case sqlstateCheckViolation, sqlstateForeignKeyViolation, sqlstateNotNullViolation:
		// A named check or foreign key maps only through constraintFields (an unmapped one stays
		// internal, TestMapError_EveryConstraintAssigned); the column names the field only for a
		// NOT NULL violation and for a trigger that raises with COLUMN and no constraint name.
		field := constraintFields[pgErr.ConstraintName]
		if pgErr.ColumnName != "" && (pgErr.Code == sqlstateNotNullViolation || pgErr.ConstraintName == "") {
			field = "/" + pgErr.ColumnName
		}
		if field != "" {
			return errs.Wrap(errs.CodeValidationFailed, err, "the value of "+field[1:]+" is not allowed").
				WithFields(errs.FieldError{Pointer: field, Code: fieldInvalid, Detail: "not allowed"})
		}
	}
	return errs.Wrap(errs.CodeInternalError, err, "identity: "+what+" failed")
}
