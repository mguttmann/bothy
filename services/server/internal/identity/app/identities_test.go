// SPDX-License-Identifier: Apache-2.0

package app_test

import (
	"testing"

	"github.com/OWNER/bothy/services/server/internal/identity"
	"github.com/OWNER/bothy/services/server/internal/identity/app"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// unusedAuthorizer, unusedRecorder and unusedAuth stand for collaborators a test never reaches:
// the constructor checks only that they are present.
type (
	unusedAuthorizer struct{ authorize.Authorizer }
	unusedRecorder   struct{ auditing.Recorder }
	unusedAuth       struct{ identity.Auth }
)

// TestNewProvidersAndIdentities_Refuse checks the constructor errors.
func TestNewProvidersAndIdentities_Refuse(t *testing.T) {
	t.Parallel()
	if _, err := app.NewProviders(app.Config{DisplayNameMaxChars: 64}, app.ProvidersDeps{}); err == nil {
		t.Error("NewProviders without collaborators")
	}
	f := newFixture(t)
	deps := app.ProvidersDeps{
		Store: f.repo, Rules: app.DefaultProviderRules(nil), UoW: f.uow, Authorizer: unusedAuthorizer{},
		Audit: unusedRecorder{}, Auth: unusedAuth{},
	}
	if _, err := app.NewProviders(app.Config{}, deps); err == nil {
		t.Error("NewProviders with a display name limit of 0")
	}
	if _, err := app.NewIdentities(app.IdentitiesDeps{}); err == nil {
		t.Error("NewIdentities without collaborators")
	}
}

// link inserts an active identity of userID at providerID with subject (and issuer, empty for
// NULL) the way the login paths do and returns its id.
func link(f *fixture, userID, providerID ids.ID, issuer, subject string) ids.ID {
	id := ids.New()
	f.sql(`INSERT INTO user_identities (id, user_id, provider_id, subject, issuer) VALUES ($1, $2, $3, $4, NULLIF($5, ''))`,
		id.String(), userID.String(), providerID.String(), subject, issuer)
	return id
}

// errCode returns the public code of err, or "" when err is no *errs.Error.
func errCode(err error) errs.Code {
	if e, ok := errs.As(err); ok {
		return e.Code
	}
	return ""
}
