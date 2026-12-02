// SPDX-License-Identifier: Apache-2.0

package computermcp

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

// hermesToolsFile is the copy of the tools/list answer the Hermes adapter registers as Hermes
// tools (docs/spec/27-computer-use.md 10.6, CU-09): the adapter offers the tools before any
// bothy-computer-mcp runs, so it keeps the definitions in a file, and this test holds the file
// equal to toolDefs.
var hermesToolsFile = filepath.Join("..", "..", "..", "..", "plugins", "hermes-adapter", "src",
	"bothy_hermes_adapter", "computer_tools.json")

// TestHermesToolsFile fails when a tool, a description or a schema of toolDefs changes without
// the adapter's file; write the file anew from the tools/list answer, {"tools": toolDefs()}.
func TestHermesToolsFile(t *testing.T) {
	raw, err := os.ReadFile(hermesToolsFile)
	if err != nil {
		t.Fatalf("read %s: %v", hermesToolsFile, err)
	}
	var got any
	if err := json.Unmarshal(raw, &got); err != nil {
		t.Fatalf("decode %s: %v", hermesToolsFile, err)
	}
	encoded, err := json.Marshal(map[string]any{"tools": toolDefs()})
	if err != nil {
		t.Fatal(err)
	}
	var want any
	if err := json.Unmarshal(encoded, &want); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("%s differs from toolDefs(); its content must be:\n%s", hermesToolsFile, encoded)
	}
}
