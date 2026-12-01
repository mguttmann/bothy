// SPDX-License-Identifier: Apache-2.0

package httpapi_test

import (
	"context"
	"testing"

	"github.com/OWNER/bothy/services/server/api/rest"
	"github.com/OWNER/bothy/services/server/internal/identity/adapters/httpapi"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// TestPeople_MissingBody: every people and owner handler with a required body answers a missing
// body with validation_failed before it reaches a port, never with a nil dereference
// (AUD-PKG-Q17-server-identity-authz-audit, #1000).
func TestPeople_MissingBody(t *testing.T) {
	t.Parallel()
	h := &httpapi.People{}
	ctx := context.Background()
	calls := map[string]func() error{
		"createUser":      func() error { _, err := h.CreateUser(ctx, rest.CreateUserRequestObject{}); return err },
		"updateUser":      func() error { _, err := h.UpdateUser(ctx, rest.UpdateUserRequestObject{}); return err },
		"enableUser":      func() error { _, err := h.EnableUser(ctx, rest.EnableUserRequestObject{}); return err },
		"addOwner":        func() error { _, err := h.AddOwner(ctx, rest.AddOwnerRequestObject{}); return err },
		"revokeOwner":     func() error { _, err := h.RevokeOwner(ctx, rest.RevokeOwnerRequestObject{}); return err },
		"updateMyProfile": func() error { _, err := h.UpdateMyProfile(ctx, rest.UpdateMyProfileRequestObject{}); return err },
	}
	for name, call := range calls {
		if e, ok := errs.As(call()); !ok || e.Code != errs.CodeValidationFailed {
			t.Errorf("%s without body: %v", name, e)
		}
	}
}
