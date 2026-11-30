// SPDX-License-Identifier: Apache-2.0

package egress_test

import (
	"go/ast"
	"go/parser"
	"go/token"
	"io/fs"
	"path/filepath"
	"strings"
	"testing"
)

// guardFields are the fields of the *http.Client of Client.HTTPClient that carry the checks:
// without the transport nothing is checked, without CheckRedirect the redirect mode is lost.
var guardFields = map[string]bool{"Transport": true, "CheckRedirect": true}

// guardBypasses reports whether f calls HTTPClient() and, if so, the positions where it names a
// guard field: an assignment to it, a read of it (to build another client around the transport)
// or a composite literal key.
func guardBypasses(fset *token.FileSet, f *ast.File) (calls bool, out []string) {
	ast.Inspect(f, func(n ast.Node) bool {
		if c, ok := n.(*ast.CallExpr); ok {
			if s, ok := c.Fun.(*ast.SelectorExpr); ok && s.Sel.Name == "HTTPClient" && len(c.Args) == 0 {
				calls = true
			}
		}
		return !calls
	})
	if !calls {
		return false, nil
	}
	ast.Inspect(f, func(n ast.Node) bool {
		switch n := n.(type) {
		case *ast.SelectorExpr:
			if guardFields[n.Sel.Name] {
				out = append(out, fset.Position(n.Pos()).String())
			}
		case *ast.KeyValueExpr:
			if k, ok := n.Key.(*ast.Ident); ok && guardFields[k.Name] {
				out = append(out, fset.Position(n.Pos()).String())
			}
		}
		return true
	})
	return true, out
}

// TestHTTPClientCallersKeepTheGuard: no production file of the server that takes the client of
// egress.Client.HTTPClient names its Transport or CheckRedirect, so no caller replaces them or
// builds a client around the bare transport (finding srv-platform-http-16, #1414). The Semgrep
// rule bothy-go-egress-only keeps net/http clients out of the modules; this test holds the one
// way out of it.
func TestHTTPClientCallersKeepTheGuard(t *testing.T) {
	t.Parallel()
	root, err := filepath.Abs(filepath.Join("..", "..", ".."))
	if err != nil {
		t.Fatal(err)
	}
	fset := token.NewFileSet()
	callers := 0
	err = filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			if d.Name() == "testdata" || d.Name() == "node_modules" {
				return filepath.SkipDir
			}
			return nil
		}
		if !strings.HasSuffix(path, ".go") || strings.HasSuffix(path, "_test.go") {
			return nil
		}
		f, err := parser.ParseFile(fset, path, nil, parser.SkipObjectResolution)
		if err != nil {
			return err
		}
		calls, bypasses := guardBypasses(fset, f)
		if calls {
			callers++
		}
		for _, b := range bypasses {
			t.Errorf("%s names a guard field of the egress client", b)
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if callers == 0 {
		t.Fatalf("found no caller of HTTPClient() under %s; the walk looks in the wrong place", root)
	}
}

// TestHTTPClientCallersCheckFindsBypasses: the check of TestHTTPClientCallersKeepTheGuard reports
// each way to drop a guard field, and nothing in a file that does not call HTTPClient.
func TestHTTPClientCallersCheckFindsBypasses(t *testing.T) {
	t.Parallel()
	cases := map[string]int{
		`package p; func f(c C) { hc := c.HTTPClient(); hc.Transport = nil }`:                     1,
		`package p; func f(c C) { hc := c.HTTPClient(); hc.CheckRedirect = nil }`:                 1,
		`package p; func f(c C) any { return &http.Client{Transport: c.HTTPClient().Transport} }`: 2,
		`package p; func f(c C) any { return use(c.HTTPClient()) }`:                               0,
		`package p; func f(t T) { t.Transport = nil }`:                                            0,
	}
	for src, want := range cases {
		fset := token.NewFileSet()
		f, err := parser.ParseFile(fset, "x.go", src, parser.SkipObjectResolution)
		if err != nil {
			t.Fatal(err)
		}
		if _, got := guardBypasses(fset, f); len(got) != want {
			t.Errorf("%s: %d findings %v, want %d", src, len(got), got, want)
		}
	}
}
