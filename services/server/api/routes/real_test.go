// SPDX-License-Identifier: Apache-2.0

package routes_test

import (
	"os"
	"slices"
	"strings"
	"testing"

	"go.yaml.in/yaml/v3"

	"github.com/OWNER/bothy/services/server/api/routes"
)

// stubServer implements every enabled operation through the embedded generated interface without
// a hand-written method per operation (audit finding api-contract-codegen-13): Build only
// registers the handlers and never calls one, so the nil interface is never reached.
type stubServer struct{ routes.Server }

// publicOperations are the enabled operations with operation-level `security: []`: the route
// flag Public lets their requests through without a credential (05 "Public operations", 06
// "Authentication"). The list is pinned on purpose: a new public operation fails
// TestRealTable_PublicOperations until it is added here knowingly in the same change.
var publicOperations = []string{
	"beginEnrollment",
	"beginOidcLogin",
	"beginPairing",
	"beginPasskeyLogin",
	"completeEnrollment",
	"completeOidcLogin",
	"completePairing",
	"completePasskeyLogin",
	"getBrandingLogo",
	"getDiscovery",
	"getJwks",
	"getProblemType",
	"getPublicStatus",
	"getWebhookKeys",
	"handleOidcCallback",
	"loginWithPassword",
	"loginWithTrustedHeader",
	"pairHost",
	"postIncomingWebhook",
	"redeemEnrollmentCode",
	"refreshToken",
	"submitCspReport",
}

// TestRealTable_Enabled builds the real surface (P-04, AZ-P1): every enabled operation of the
// generated table is registered by the generated server under exactly its pattern, Verify accepts
// the result against the generated catalogue, and lookups find no operation outside the enable
// list. Pattern, action and rate-limit class of each operation come from docs/api/openapi.yaml
// through the generator, which make codegen-check holds; Build and Verify check them against the
// registered patterns and the catalogue, so this test does not copy them.
func TestRealTable_Enabled(t *testing.T) {
	ops := routes.Enabled()
	if len(ops) == 0 {
		t.Fatal("Enabled() is empty")
	}
	for _, op := range ops {
		// Only the exports (M1-50, M3-11), the file downloads (M3-05), the logo (M3-10) and the
		// export package of a privacy request (M7-06) stream a body that is not JSON (route class
		// of downloads).
		if op.Download != (op.ID == "exportAuditEvents" || op.ID == "exportChannel" || op.ID == "downloadFile" ||
			op.ID == "downloadThumbnail" || op.ID == "getBrandingLogo" || op.ID == "downloadGdprExport") {
			t.Errorf("%s: Download = %v", op.ID, op.Download)
		}
		if got, ok := routes.ByPattern(op.Pattern); !ok || got.ID != op.ID {
			t.Errorf("ByPattern(%s) = %+v, %v", op.Pattern, got, ok)
		}
		if got, ok := routes.ByID(op.ID); !ok || got.Pattern != op.Pattern {
			t.Errorf("ByID(%s) = %+v, %v", op.ID, got, ok)
		}
	}
	got, err := routes.Build(stubServer{}, routes.Options{}, routes.SpecCatalog())
	if err != nil || len(got) != len(ops) {
		t.Fatalf("Build = %d routes, %v, want %d", len(got), err, len(ops))
	}
	for i, r := range got {
		if r.Operation.ID != ops[i].ID || r.Handler == nil {
			t.Errorf("route %d = %s (handler %v), want %s", i, r.Operation.ID, r.Handler != nil, ops[i].ID)
		}
	}
	if err := routes.Verify(nil, routes.SpecCatalog()); err == nil {
		t.Error("Verify(nothing) passed although operations are enabled")
	}
	if err := routes.Verify([]string{"GET /api/v1/discovery"}, routes.SpecCatalog()); err == nil {
		t.Error("Verify accepted a pattern of no enabled operation")
	}
	if _, ok := routes.ByID("createDm"); ok {
		t.Error("ByID found an operation that is not enabled")
	}
	if _, ok := routes.ByPattern("GET /api/v1/discovery"); ok {
		t.Error("ByPattern found an operation that is not enabled")
	}
}

// TestRealTable_PublicOperations holds the security-relevant set of the table (audit finding
// api-contract-codegen-13): exactly the operations of publicOperations are reachable without a
// credential, and none of them takes its own credential instead.
func TestRealTable_PublicOperations(t *testing.T) {
	var public []string
	for _, op := range routes.Enabled() {
		if op.Public {
			public = append(public, op.ID)
			if op.OwnCredential {
				t.Errorf("%s is public and has its own credential", op.ID)
			}
		}
	}
	if !slices.Equal(public, publicOperations) {
		t.Fatalf("public operations = %q\nwant %q\nA change of security: [] in docs/api/openapi.yaml updates publicOperations knowingly.", public, publicOperations)
	}
}

// TestOperations_BinaryResponseFlag: the route flag Download marks the operations whose success
// streams bytes (downloadFile, downloadThumbnail; M3-05) or NDJSON lines (exportChannel, M3-11;
// exportAuditEvents, M1-50), so StageRoute gives them
// http.transfer_timeout (02 14.2); getTranscript answers JSON and keeps http.request_timeout.
func TestOperations_BinaryResponseFlag(t *testing.T) {
	for id, want := range map[string]bool{"downloadFile": true, "downloadThumbnail": true, "getTranscript": false, "createFileTicket": false, "getFile": false,
		"exportChannel": true, "exportAuditEvents": true, "downloadGdprExport": true} {
		op, ok := routes.ByID(id)
		if !ok || op.Download != want {
			t.Errorf("%s: found %v, Download %v, want %v", id, ok, op.Download, want)
		}
	}
}

// TestRealTable_PathsBelowBaseURL holds W6 for every enabled operation.
func TestRealTable_PathsBelowBaseURL(t *testing.T) {
	for _, op := range routes.Enabled() {
		if !strings.HasPrefix(op.Path, routes.BaseURL+"/") || !strings.Contains(op.Pattern, " "+routes.BaseURL+"/") {
			t.Errorf("%s: path %q, pattern %q not below %s", op.ID, op.Path, op.Pattern, routes.BaseURL)
		}
	}
}

// TestSpecCatalog_MatchesActionsYAML: the generated catalogue knows every action of
// docs/spec/actions.yaml that a route may carry, with its class, and no system action and no
// action without a class.
func TestSpecCatalog_MatchesActionsYAML(t *testing.T) {
	data, err := os.ReadFile("../../../../docs/spec/actions.yaml")
	if err != nil {
		t.Fatal(err)
	}
	var file struct {
		Actions []struct {
			ID      string `yaml:"id"`
			Right   string `yaml:"right"`
			RLClass string `yaml:"rl_class"`
		} `yaml:"actions"`
	}
	if err := yaml.Unmarshal(data, &file); err != nil {
		t.Fatal(err)
	}
	if len(file.Actions) == 0 {
		t.Fatal("no actions read")
	}
	cat := routes.SpecCatalog()
	for _, a := range file.Actions {
		class, ok := cat.Class(a.ID)
		unreachable := a.Right == "system" || a.RLClass == "none"
		switch {
		case unreachable && ok:
			t.Errorf("action %s (right %q, class %q) is known to the route catalogue", a.ID, a.Right, a.RLClass)
		case !unreachable && (!ok || class != a.RLClass):
			t.Errorf("action %s: catalogue gives %q (known %v), actions.yaml %q", a.ID, class, ok, a.RLClass)
		}
	}
}

// TestOperations_OwnCredentialFlag (M3-22 design note 12 a): the route flag OwnCredential is set
// exactly for the operations whose only security scheme is pushPreviewToken, which is
// getPushPreview alone.
func TestOperations_OwnCredentialFlag(t *testing.T) {
	var flagged []string
	for _, op := range routes.Enabled() {
		if op.OwnCredential {
			flagged = append(flagged, op.ID)
		}
	}
	if len(flagged) != 1 || flagged[0] != "getPushPreview" {
		t.Fatalf("OwnCredential on %v, want only getPushPreview", flagged)
	}
	if op, ok := routes.ByID("getPushPreview"); !ok || op.Public {
		t.Fatalf("getPushPreview: found %v, public %v", ok, op.Public)
	}
}
