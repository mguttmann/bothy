// SPDX-License-Identifier: Apache-2.0

package app

import (
	"github.com/OWNER/bothy/services/server/internal/kernel/clock"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
)

// PrincipalWrites is the name internal/wire still gives the principal writer of the apps module.
// Since AUD-PKG-Q17-server-identity-authz-audit agents and apps share one port,
// identity.PrincipalWriter, and one implementation, PrincipalWriter: every status change locks
// the row and checks the current status, so a deleted principal stays deleted.
type PrincipalWrites = PrincipalWriter

// NewPrincipalWrites returns NewPrincipalWriter(cfg, store). The clock is not read: disabled_at
// is the transaction time of the database, as for agents.
func NewPrincipalWrites(cfg Config, store PrincipalStore, _ clock.Clock) (*PrincipalWriter, error) {
	return NewPrincipalWriter(cfg, store)
}

// errOutsideUnit is the misuse of a write outside the caller's unit of work.
func errOutsideUnit() error {
	return errs.New(errs.CodeInternalError, "identity: principal writes run inside the caller's unit of work")
}
