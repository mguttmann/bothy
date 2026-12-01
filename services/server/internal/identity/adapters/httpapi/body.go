// SPDX-License-Identifier: Apache-2.0

package httpapi

import "github.com/OWNER/bothy/services/server/internal/kernel/errs"

// requireBody answers a missing required JSON body with validation_failed. The strict server
// decodes every body before the handler, so only a direct caller of a handler passes nil; every
// handler with a required body checks it here, so none dereferences nil
// (AUD-PKG-Q17-server-identity-authz-audit).
func requireBody[T any](b *T) error {
	if b == nil {
		return errs.New(errs.CodeValidationFailed, "")
	}
	return nil
}
