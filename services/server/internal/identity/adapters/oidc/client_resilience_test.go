// SPDX-License-Identifier: Apache-2.0

package oidc_test

import (
	"context"
	"errors"
	"sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/identity/adapters/oidc"
	"github.com/OWNER/bothy/services/server/internal/identity/adapters/oidc/oidctest"
)

// resilienceEnv is a client over a fake provider for the tests of a slow or failing provider.
func resilienceEnv(t *testing.T) *env {
	t.Helper()
	return newEnv(t, oidctest.Options{ClientID: "chat", Secret: "EXAMPLE"}, basicConf(),
		secrets{"env:BOTHY_IDP_S": []byte("EXAMPLE")}, true)
}

// waitCount waits until endpoint of idp got n requests.
func waitCount(t *testing.T, idp *oidctest.IDP, endpoint string, n int) {
	t.Helper()
	deadline := time.Now().Add(5 * time.Second)
	for idp.Count(endpoint) < n {
		if time.Now().After(deadline) {
			t.Fatalf("%s got %d requests, want %d", endpoint, idp.Count(endpoint), n)
		}
		time.Sleep(5 * time.Millisecond)
	}
}

// TestMetadata_WaitersHonourContext: while one login loads a discovery document from a provider
// that does not answer, a parallel login waits only as long as its own context lasts and sends no
// request of its own; the first load still completes (AUD-PKG-Q17-server-identity-authz-audit,
// #998).
func TestMetadata_WaitersHonourContext(t *testing.T) {
	t.Parallel()
	e := resilienceEnv(t)
	release := e.idp.Hold("discovery")
	defer release()
	first := make(chan error, 1)
	go func() {
		_, err := e.client.Metadata(context.Background(), e.id)
		first <- err
	}()
	waitCount(t, e.idp, "discovery", 1)
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel()
	start := time.Now()
	if _, err := e.client.Metadata(ctx, e.id); !errors.Is(err, context.DeadlineExceeded) || !errors.Is(err, oidc.ErrProvider) {
		t.Fatalf("waiting login: %v", err)
	}
	if waited := time.Since(start); waited > 2*time.Second {
		t.Fatalf("the waiting login took %v", waited)
	}
	release()
	if err := <-first; err != nil {
		t.Fatalf("first load: %v", err)
	}
	if n := e.idp.Count("discovery"); n != 1 {
		t.Fatalf("discovery requested %d times", n)
	}
}

// TestMetadata_FailureSharedAndStaleUsed: parallel logins against a failing discovery endpoint
// send one request; a document past its TTL keeps serving while loads fail, for one more TTL, and
// a failed load is retried only after egress.timeout (#998).
func TestMetadata_FailureSharedAndStaleUsed(t *testing.T) {
	t.Parallel()
	e := resilienceEnv(t)
	ctx := context.Background()
	e.idp.Down("discovery", true)
	var wg sync.WaitGroup
	for range 8 {
		wg.Go(func() {
			if _, err := e.client.Metadata(ctx, e.id); !errors.Is(err, oidc.ErrProvider) {
				t.Errorf("down provider: %v", err)
			}
		})
	}
	wg.Wait()
	if n := e.idp.Count("discovery"); n != 1 {
		t.Fatalf("parallel logins sent %d requests, want 1", n)
	}
	e.idp.Down("discovery", false)
	e.clk.Advance(5 * time.Second)
	if _, err := e.client.Metadata(ctx, e.id); err != nil || e.idp.Count("discovery") != 2 {
		t.Fatalf("after egress.timeout: %v, discovery %d", err, e.idp.Count("discovery"))
	}
	// Past the TTL with a failing provider: the stale document serves, retried after the timeout.
	e.idp.Down("discovery", true)
	e.clk.Advance(time.Hour)
	for i := range 2 {
		if _, err := e.client.Metadata(ctx, e.id); err != nil {
			t.Fatalf("stale document, call %d: %v", i, err)
		}
	}
	if n := e.idp.Count("discovery"); n != 3 {
		t.Fatalf("discovery requested %d times, want 3", n)
	}
	// Two TTLs after the last load the stale document is gone.
	e.clk.Advance(time.Hour)
	if _, err := e.client.Metadata(ctx, e.id); !errors.Is(err, oidc.ErrProvider) {
		t.Fatalf("document past two TTLs: %v", err)
	}
}

// TestJWKS_StaleKeysWhileDown: the key set past its TTL verifies ID tokens while the JWKS
// endpoint fails (#998).
func TestJWKS_StaleKeysWhileDown(t *testing.T) {
	t.Parallel()
	e := resilienceEnv(t)
	ctx := context.Background()
	e.idp.NextLogin(oidctest.Login{Subject: "a"})
	if _, err := e.client.ExchangeCode(ctx, e.id, e.code(t, "n"), verifier, callback); err != nil {
		t.Fatal(err)
	}
	e.clk.Advance(time.Hour + time.Second)
	e.idp.Down("jwks", true)
	if _, err := e.client.ExchangeCode(ctx, e.id, e.code(t, "n"), verifier, callback); err != nil {
		t.Fatalf("stale keys: %v", err)
	}
	if n := e.idp.Count("jwks"); n != 2 {
		t.Fatalf("jwks requested %d times, want 2", n)
	}
}

// TestMetadata_CanceledLoadNotShared (AUD-PKG-Q17-server-identity-authz-audit): a login that
// gives up while it loads the discovery document leaves no failure behind; the next login loads
// the document at once instead of failing until egress.timeout has passed.
func TestMetadata_CanceledLoadNotShared(t *testing.T) {
	t.Parallel()
	e := resilienceEnv(t)
	release := e.idp.Hold("discovery")
	defer release()
	ctx, cancel := context.WithCancel(context.Background())
	first := make(chan error, 1)
	go func() {
		_, err := e.client.Metadata(ctx, e.id)
		first <- err
	}()
	waitCount(t, e.idp, "discovery", 1)
	cancel()
	if err := <-first; !errors.Is(err, context.Canceled) {
		t.Fatalf("canceled login: %v", err)
	}
	release()
	if _, err := e.client.Metadata(context.Background(), e.id); err != nil {
		t.Fatalf("next login: %v", err)
	}
	if n := e.idp.Count("discovery"); n != 2 {
		t.Fatalf("discovery requested %d times, want 2", n)
	}
}

// TestJWKS_CanceledLoadNotShared (AUD-PKG-Q17-server-identity-authz-audit): a login that gives
// up while it loads the key set leaves no failure behind; the next login loads the set at once.
func TestJWKS_CanceledLoadNotShared(t *testing.T) {
	t.Parallel()
	e := resilienceEnv(t)
	release := e.idp.Hold("jwks")
	defer release()
	ctx, cancel := context.WithCancel(context.Background())
	e.idp.NextLogin(oidctest.Login{Subject: "a"})
	code := e.code(t, "n")
	first := make(chan error, 1)
	go func() {
		_, err := e.client.ExchangeCode(ctx, e.id, code, verifier, callback)
		first <- err
	}()
	waitCount(t, e.idp, "jwks", 1)
	cancel()
	if err := <-first; !errors.Is(err, context.Canceled) {
		t.Fatalf("canceled login: %v", err)
	}
	release()
	e.idp.NextLogin(oidctest.Login{Subject: "a"})
	if _, err := e.client.ExchangeCode(context.Background(), e.id, e.code(t, "n"), verifier, callback); err != nil {
		t.Fatalf("next login: %v", err)
	}
	if n := e.idp.Count("jwks"); n != 2 {
		t.Fatalf("jwks requested %d times, want 2", n)
	}
}

// TestJWKS_NewURIForgetsFailure (AUD-PKG-Q17-server-identity-authz-audit): a discovery document
// with a new jwks_uri drops the failure of a key set load from the old one, so the next login
// loads the set from the new address at once.
func TestJWKS_NewURIForgetsFailure(t *testing.T) {
	t.Parallel()
	e := resilienceEnv(t)
	ctx := context.Background()
	e.idp.NextLogin(oidctest.Login{Subject: "a"})
	if _, err := e.client.ExchangeCode(ctx, e.id, e.code(t, "n"), verifier, callback); err != nil {
		t.Fatal(err)
	}
	// A new key while the key set endpoint fails: the reload fails and is remembered.
	e.clk.Advance(time.Hour - 2*time.Second)
	e.idp.RotateKey("k2", false)
	e.idp.Down("jwks", true)
	e.idp.NextLogin(oidctest.Login{Subject: "a"})
	if _, err := e.client.ExchangeCode(ctx, e.id, e.code(t, "n"), verifier, callback); !errors.Is(err, oidc.ErrProvider) {
		t.Fatalf("failing key set: %v", err)
	}
	// The provider moves its key set; the document past its TTL names the new address.
	e.idp.Down("jwks", false)
	e.idp.SetJWKSURI(e.idp.URL() + "/jwks?v=2")
	e.clk.Advance(2 * time.Second)
	if _, err := e.client.Metadata(ctx, e.id); err != nil {
		t.Fatal(err)
	}
	e.idp.NextLogin(oidctest.Login{Subject: "a"})
	if _, err := e.client.ExchangeCode(ctx, e.id, e.code(t, "n"), verifier, callback); err != nil {
		t.Fatalf("key set at the new address: %v", err)
	}
	if n := e.idp.Count("jwks"); n != 3 {
		t.Fatalf("jwks requested %d times, want 3", n)
	}
}
