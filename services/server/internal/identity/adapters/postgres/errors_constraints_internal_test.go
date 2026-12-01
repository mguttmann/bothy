// SPDX-License-Identifier: Apache-2.0

package postgres

import (
	"context"
	"slices"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/platform/pg"
	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// identityTables are the tables the identity migrations create (migrations/*identity*.sql).
var identityTables = []string{
	"api_tokens", "auth_challenges", "auth_login_flows", "auth_sessions", "device_keys", "device_pairings", "devices",
	"enrollment_codes", "identity_providers", "local_credentials", "owners", "passkey_credentials", "principals",
	"refresh_token_families", "refresh_tokens", "user_identities", "users",
}

// internalConstraints are the constraints of the identity tables whose violation only a
// programming error or a server-chosen value produces (generated ids and hashes, state columns the
// use cases set, references the use cases resolve and lock first): they stay 500 internal_error on
// purpose. A new constraint that client input can reach belongs into uniqueFields or
// constraintFields instead.
var internalConstraints = []string{
	"api_tokens_created_by_fkey", "api_tokens_pkey", "api_tokens_principal_id_fkey",
	"api_tokens_revoked_by_fkey", "api_tokens_token_hash_key",
	"auth_challenges_challenge_hash_key", "auth_challenges_enrollment_check",
	"auth_challenges_enrollment_code_id_fkey", "auth_challenges_finished_check",
	"auth_challenges_pkey", "auth_challenges_purpose_check", "auth_challenges_session_check",
	"auth_challenges_session_id_fkey", "auth_challenges_status_check",
	"auth_login_flows_check", "auth_login_flows_check1", "auth_login_flows_enrollment_code_id_fkey",
	"auth_login_flows_login_code_hash_key", "auth_login_flows_mode_check",
	"auth_login_flows_oidc_state_hash_key", "auth_login_flows_pkey",
	"auth_login_flows_provider_id_fkey", "auth_login_flows_status_check",
	"auth_login_flows_user_id_fkey",
	"auth_sessions_auth_method_check", "auth_sessions_client_component_check",
	"auth_sessions_cookie_hash_check", "auth_sessions_cookie_hash_key",
	"auth_sessions_device_id_fkey", "auth_sessions_parent_check",
	"auth_sessions_parent_session_id_fkey", "auth_sessions_pkey", "auth_sessions_revoke_reason_check",
	"auth_sessions_step_up_check", "auth_sessions_step_up_consumed_check",
	"auth_sessions_step_up_method_check", "auth_sessions_user_id_fkey", "auth_sessions_view_as_check",
	"auth_sessions_view_as_console_check", "auth_sessions_view_as_user_id_fkey",
	"device_keys_active_purpose_key", "device_keys_pkey",
	"device_pairings_approved_by_device_id_fkey", "device_pairings_code_hash_requested_key",
	"device_pairings_device_check", "device_pairings_device_id_fkey", "device_pairings_pkey",
	"device_pairings_status_check", "device_pairings_user_check", "device_pairings_user_id_fkey",
	"enrollment_codes_code_hash_key", "enrollment_codes_created_by_fkey", "enrollment_codes_pkey",
	"enrollment_codes_purpose_check", "enrollment_codes_used_by_device_id_fkey",
	"enrollment_codes_user_id_fkey",
	"identity_providers_pkey",
	"local_credentials_fail_window_check", "local_credentials_identity_id_fkey",
	"local_credentials_pkey", "local_credentials_totp_key_check",
	"owners_pkey", "passkey_credentials_pkey", "passkey_credentials_user_id_fkey",
	"principals_avatar_file_id_fkey", "principals_pkey",
	"refresh_token_families_active_session_key", "refresh_token_families_pkey",
	"refresh_token_families_revoke_reason_check", "refresh_token_families_session_id_fkey",
	"refresh_tokens_family_id_fkey", "refresh_tokens_family_id_generation_key", "refresh_tokens_pkey",
	"refresh_tokens_token_hash_key",
	"user_identities_pkey",
}

// TestMapError_EveryConstraintAssigned holds the hand-kept tables of mapError against the
// migrated schema: every constraint and unique index of an identity table is a conflict field, a
// validation field or deliberately internal, and every name in the tables exists. NOT NULL
// constraints map through their column and are left out
// (AUD-PKG-Q17-server-identity-authz-audit, #1003).
func TestMapError_EveryConstraintAssigned(t *testing.T) {
	t.Parallel()
	pool := pgtest.New(t).Pool(t, pg.RoleOwner)
	rows, err := pool.Query(context.Background(), `
		SELECT conname FROM pg_constraint WHERE conrelid::regclass::text = ANY($1) AND contype <> 'n'
		UNION
		SELECT i.relname FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid
		WHERE x.indisunique AND x.indrelid::regclass::text = ANY($1)
		ORDER BY 1`, identityTables)
	if err != nil {
		t.Fatal(err)
	}
	defer rows.Close()
	var names []string
	for rows.Next() {
		var n string
		if err := rows.Scan(&n); err != nil {
			t.Fatal(err)
		}
		names = append(names, n)
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
	for _, n := range names {
		_, unique := uniqueFields[n]
		_, field := constraintFields[n]
		if !unique && !field && !slices.Contains(internalConstraints, n) {
			t.Errorf("constraint %s is neither mapped nor deliberately internal", n)
		}
	}
	for _, list := range []map[string]string{uniqueFields, constraintFields} {
		for n := range list {
			if !slices.Contains(names, n) {
				t.Errorf("mapped constraint %s does not exist", n)
			}
		}
	}
	for _, n := range internalConstraints {
		if !slices.Contains(names, n) {
			t.Errorf("internal constraint %s does not exist", n)
		}
	}
}
