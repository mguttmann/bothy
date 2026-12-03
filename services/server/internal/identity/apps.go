// SPDX-License-Identifier: Apache-2.0

package identity

import (
	"context"

	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// ActiveAppInstallation is the active installation of an app as identity needs it: its id and
// app_installations.granted_scopes (M2-24 design note 10).
type ActiveAppInstallation struct {
	ID            ids.ID
	GrantedScopes []string
	// CardsCutoffID is apps.cards_cutoff_id (V3-RUNS-BOUNDS/8), zero for none; ActiveInstallation
	// sets it, LockActiveInstallation leaves it zero.
	CardsCutoffID ids.ID
}

// AppInstallations is the consumer port through which identity reads the installation of an app
// principal; the module apps implements it (apps/adapters/identitysource) and internal/wire binds
// it, so identity never imports apps (02 section 4.4, M2-24 design note 12). The installation is
// part of the credential of an app: an app whose installation is not active is unauthenticated
// with reason app_not_installed (07 section 4.1), gets no API token and has an empty rights
// snapshot. Both methods join the ambient unit of work of ctx when there is one.
type AppInstallations interface {
	// ActiveInstallation returns the installation of appID with state active; found is false
	// when there is none (no installation, suspended or uninstalled). It reads on every call, no
	// cache (AZ-P9).
	ActiveInstallation(ctx context.Context, appID ids.ID) (inst ActiveAppInstallation, found bool, err error)
	// LockActiveInstallation is ActiveInstallation with a FOR SHARE lock on the row in the
	// ambient unit of work, so an uninstall that holds the row FOR UPDATE and a token creation
	// serialize (M2-24 design note 10 a). Outside a unit of work it fails with internal.
	LockActiveInstallation(ctx context.Context, appID ids.ID) (inst ActiveAppInstallation, found bool, err error)
}

// NoAppInstallations is the AppInstallations of a process or test without the module apps: no app
// is ever installed, so app tokens are refused and apps have no rights (fail closed).
type NoAppInstallations struct{}

// Compile-time check: NoAppInstallations is the port.
var _ AppInstallations = NoAppInstallations{}

// ActiveInstallation implements AppInstallations: never found.
func (NoAppInstallations) ActiveInstallation(context.Context, ids.ID) (ActiveAppInstallation, bool, error) {
	return ActiveAppInstallation{}, false, nil
}

// LockActiveInstallation implements AppInstallations: never found.
func (NoAppInstallations) LockActiveInstallation(context.Context, ids.ID) (ActiveAppInstallation, bool, error) {
	return ActiveAppInstallation{}, false, nil
}
