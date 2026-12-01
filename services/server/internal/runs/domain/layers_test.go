// SPDX-License-Identifier: Apache-2.0

package domain_test

import (
	"go/parser"
	"go/token"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"testing"
)

// layers is the order of the sub-packages of the runs domain (docs/design/runs-structure.md
// section 2): each may import the packages listed before it, never one after it. The Go compiler
// refuses a cycle; this test also refuses an import upwards that would not yet close one.
var layers = []string{"field", "trigger", "lifecycle", "wake", "token", "components", "patch"}

// domainImport is the import path prefix of the sub-packages.
const domainImport = "github.com/OWNER/bothy/services/server/internal/runs/domain/"

// TestDomainLayers reads the imports of every production file of every sub-package and refuses an
// import of a sub-package that is not below it, an import of another part of runs, and a
// sub-package directory that is not in the order.
func TestDomainLayers(t *testing.T) {
	t.Parallel()
	entries, err := os.ReadDir(".")
	if err != nil {
		t.Fatal(err)
	}
	for _, e := range entries {
		if e.IsDir() && e.Name() != "testdata" && !slices.Contains(layers, e.Name()) {
			t.Errorf("sub-package %s has no place in the layer order", e.Name())
		}
	}
	for i, pkg := range layers {
		files, err := filepath.Glob(filepath.Join(pkg, "*.go"))
		if err != nil || len(files) == 0 {
			t.Fatalf("no files in %s: %v", pkg, err)
		}
		for _, fn := range files {
			if strings.HasSuffix(fn, "_test.go") {
				continue
			}
			f, err := parser.ParseFile(token.NewFileSet(), fn, nil, parser.ImportsOnly)
			if err != nil {
				t.Fatal(err)
			}
			for _, imp := range f.Imports {
				path, _ := strconv.Unquote(imp.Path.Value)
				if !strings.Contains(path, "/internal/runs") {
					continue
				}
				dep, ok := strings.CutPrefix(path, domainImport)
				if !ok || !slices.Contains(layers[:i], dep) {
					t.Errorf("%s imports %s, which is not a domain package below %s", fn, path, pkg)
				}
			}
		}
	}
}
