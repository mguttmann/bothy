// SPDX-License-Identifier: Apache-2.0

package identity

import (
	"context"
	"encoding/json"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// ProviderKind is identity_providers.kind, the sign-in driver (08 section 2.1, ADR 0019).
type ProviderKind string

// The three drivers. At most one trusted_header and one local provider exist per instance, any
// number of oidc providers.
const (
	// ProviderOIDC is an OpenID Connect provider (08 section 2.2).
	ProviderOIDC ProviderKind = "oidc"
	// ProviderTrustedHeader is a reverse proxy that sets the login in a header (08 section 2.4).
	ProviderTrustedHeader ProviderKind = "trusted_header"
	// ProviderLocal is the local account driver (08 section 2.5).
	ProviderLocal ProviderKind = "local"
)

// Valid reports whether k is one of the three drivers.
func (k ProviderKind) Valid() bool {
	return k == ProviderOIDC || k == ProviderTrustedHeader || k == ProviderLocal
}

// Provider is a configured identity provider (schema IdentityProvider). Config is the normalized
// configuration of schema identity_provider.<kind>.v1; secrets appear in it only as references.
type Provider struct {
	ID                ids.ID
	Kind              ProviderKind
	Name              string
	Config            json.RawMessage
	Enabled           bool
	AllowProvisioning bool
	CreatedAt         time.Time
	UpdatedAt         time.Time
}

// CreateProvider is the input of Providers.Create (schema IdentityProviderCreate). Enabled nil
// means true, AllowProvisioning nil means false (03 defaults).
type CreateProvider struct {
	Kind              ProviderKind
	Name              string
	Config            json.RawMessage
	Enabled           *bool
	AllowProvisioning *bool
}

// UpdateProvider is the input of Providers.Update (schema IdentityProviderUpdate) with PATCH
// semantics: a nil field stays unchanged. The kind never changes; Config, if given, is validated
// against the stored kind.
type UpdateProvider struct {
	Name              *string
	Config            *json.RawMessage
	Enabled           *bool
	AllowProvisioning *bool
}

// Providers manages the identity providers (05 section 4.2). List and Get authorize
// identity_provider.read, Create, Update and Delete identity_provider.manage (owner, step-up,
// audit).
//
// Errors are kernel/errs errors: validation_failed with pointers into /name and /config/...,
// conflict for a taken name, a second trusted_header or local provider and a delete while
// identities or claim groups reference the provider, not_found for an unknown id, and the
// decisions of authorize.
type Providers interface {
	// List returns every provider ordered by name without regard to case.
	List(ctx context.Context, a actor.Actor) ([]Provider, error)
	// Create validates and inserts a provider.
	Create(ctx context.Context, a actor.Actor, in CreateProvider) (Provider, error)
	// Get returns the provider id.
	Get(ctx context.Context, a actor.Actor, id ids.ID) (Provider, error)
	// Update changes the given members of the provider id. Disabling ends the live sessions of
	// its identities (08 section 3.3, R-ID-12) in the same unit of work.
	Update(ctx context.Context, a actor.Actor, id ids.ID, in UpdateProvider) (Provider, error)
	// Delete removes a provider no identity references.
	Delete(ctx context.Context, a actor.Actor, id ids.ID) error
}

// Identity is a linked identity of a person (schema Identity). Zero values stand for absent
// members.
type Identity struct {
	ID           ids.ID
	UserID       ids.ID
	ProviderID   ids.ID
	ProviderKind ProviderKind
	Subject      string
	Issuer       string
	EmailAtLink  string
	LinkedAt     time.Time
	LastLoginAt  time.Time
}

// Passkey is a passkey of a person (schema Passkey); M1-40 fills it.
type Passkey struct {
	ID             ids.ID
	Name           string
	AAGUID         ids.ID
	BackupEligible bool
	CreatedAt      time.Time
	LastUsedAt     time.Time
}

// CredentialOverview lists the sign-in methods of a person without secrets (schema
// CredentialOverview). Identities and Passkeys are never nil.
type CredentialOverview struct {
	Identities       []Identity
	Passkeys         []Passkey
	LocalPasswordSet bool
	TOTPEnrolled     bool
}

// Identities shows and unlinks the sign-in methods of a person (08 section 3.3): Credentials
// authorizes identity.read and Unlink identity.unlink. The login paths map and link external
// identities themselves inside their unit of work (08 section 3.1).
type Identities interface {
	// Credentials returns the sign-in methods of userID (self or owner, others not_found).
	Credentials(ctx context.Context, a actor.Actor, userID ids.ID) (CredentialOverview, error)
	// Unlink unlinks identityID of userID unless no sign-in method would remain (conflict with
	// reason no_login_method_left) and ends the sessions started with it.
	Unlink(ctx context.Context, a actor.Actor, userID, identityID ids.ID) error
}
