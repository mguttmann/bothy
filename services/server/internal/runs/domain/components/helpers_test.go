// SPDX-License-Identifier: Apache-2.0

package components_test

import (
	"testing"

	"github.com/pb33f/libopenapi"
	"github.com/pb33f/libopenapi-validator/schema_validation"

	"github.com/OWNER/bothy/services/server/api/rest"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/platform/testkit"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// validateAgainst validates p against the schema name of the contract and refuses null.
func validateAgainst(t *testing.T, name string, p []byte) {
	t.Helper()
	doc, err := libopenapi.NewDocument(rest.Spec)
	if err != nil {
		t.Fatal(err)
	}
	model, err := doc.BuildV3Model()
	if err != nil {
		t.Fatal(err)
	}
	proxy, ok := model.Model.Components.Schemas.Get(name)
	if !ok {
		t.Fatalf("no schema %s", name)
	}
	if valid, problems := schema_validation.NewSchemaValidator().ValidateSchemaString(proxy.Schema(), string(p)); !valid {
		for _, pr := range problems {
			t.Errorf("schema: %s %s", pr.Message, pr.Reason)
		}
		t.Fatalf("payload does not match %s: %s", name, p)
	}
	if testkit.HasJSONNull(p) {
		t.Fatalf("null in %s", p)
	}
}

// grantOf returns a complete grant of kind with every ID set that the kind needs.
func grantOf(kind trigger.Kind) token.InvocationGrant {
	g := token.InvocationGrant{
		AgentID: ids.New(), TriggeredBy: ids.New(), TriggerKind: kind, RunID: ids.New(),
		ThreadID: ids.New(), ChannelID: ids.New(), SpaceID: ids.New(), Level: "trigger",
		BillingMode: "organization", ToolClass: "scoped", PermissionVersion: 7,
	}
	switch kind {
	case trigger.TriggerMessage, trigger.TriggerFollowup, trigger.TriggerTeam:
		g.MessageID = ids.New()
	case trigger.TriggerInteraction:
		g.InteractionID = ids.New()
	case trigger.TriggerCommand:
		g.CommandID = ids.New()
	case trigger.TriggerAutocomplete:
		g.CommandID, g.RunID = ids.New(), ids.ID{}
	case trigger.TriggerWake:
		g.WakeID = ids.New()
	}
	return g
}
