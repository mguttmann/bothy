// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

// directoryBuilders are the files of wire that may call the constructor of the principal
// directory of identity: identity.go builds the one Directory of the process with its search
// languages (NewSearchDirectory), and agents.go builds the directory of the agent policy source,
// which the authz step needs before the identity step exists (NewAgentPolicySource,
// newAgentDirectory). Every other part takes Identity.Directory (srv-wire-15).
var directoryBuilders = []string{"agents.go", "identity.go"}

// TestDirectoryBuiltOnce: no file of wire outside directoryBuilders calls NewDirectory, so every
// consumer gets the one directory of the process with its search languages.
func TestDirectoryBuiltOnce(t *testing.T) {
	t.Parallel()
	files, err := filepath.Glob("*.go")
	if err != nil {
		t.Fatal(err)
	}
	for _, f := range files {
		if strings.HasSuffix(f, "_test.go") || slices.Contains(directoryBuilders, f) {
			continue
		}
		src, err := os.ReadFile(f) // #nosec G304 -- a source file of this package
		if err != nil {
			t.Fatal(err)
		}
		if strings.Contains(string(src), "NewDirectory(") {
			t.Errorf("%s builds a principal directory (NewDirectory); take Identity.Directory instead", f)
		}
	}
}
