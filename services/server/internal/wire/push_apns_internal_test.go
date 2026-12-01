// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"crypto/x509"
	"go/ast"
	"go/parser"
	"go/token"
	"io"
	"maps"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/platform/egress"
)

// TestProductionWiringHasNoTestOverrides (brief M3-24 design note 3 b): the APNs adapter of a
// process built the way cmd/bothy builds it gets no endpoint override (the adapter then targets
// the two Apple hosts) and no extra TLS roots (the egress client then uses the system pool); the
// overrides of a test server reach the adapter unchanged; cmd/bothy names neither field and sets
// no field of Deps outside productionDepsFields (srv-wire-10).
func TestProductionWiringHasNoTestOverrides(t *testing.T) {
	t.Parallel()
	prod := (&server{role: RoleAll, deps: Deps{Env: []string{}, Stdout: io.Discard, Version: "test"}}).apnsDeps(egress.Config{})
	if prod.Endpoints != nil || prod.EgressDeps.RootCAs != nil {
		t.Fatalf("production APNs deps carry test overrides: endpoints %v, root CAs set %v", prod.Endpoints, prod.EgressDeps.RootCAs != nil)
	}
	endpoints := map[string]string{"production": "https://127.0.0.1:1", "sandbox": "https://127.0.0.1:2"}
	pool := x509.NewCertPool()
	test := (&server{role: RoleAll, deps: Deps{APNsEndpoints: endpoints, APNsRootCAs: pool}}).apnsDeps(egress.Config{})
	if !maps.Equal(test.Endpoints, endpoints) || test.EgressDeps.RootCAs != pool {
		t.Fatalf("test APNs deps = endpoints %v, root CAs %p; want %v and %p", test.Endpoints, test.EgressDeps.RootCAs, endpoints, pool)
	}
	files, err := filepath.Glob(filepath.Join("..", "..", "cmd", "bothy", "*.go"))
	if err != nil || len(files) == 0 {
		t.Fatalf("cmd/bothy sources: %v, %v", files, err)
	}
	fset := token.NewFileSet()
	for _, f := range files {
		if strings.HasSuffix(f, "_test.go") {
			continue
		}
		src, err := os.ReadFile(f) // #nosec G304 -- a source file of this module
		if err != nil {
			t.Fatal(err)
		}
		file, err := parser.ParseFile(fset, f, src, 0)
		if err != nil {
			t.Fatal(err)
		}
		ast.Inspect(file, func(n ast.Node) bool {
			if id, ok := n.(*ast.Ident); ok && (id.Name == "APNsEndpoints" || id.Name == "APNsRootCAs" || id.Name == "FCMEndpoints") {
				t.Errorf("%s names the test override %s", fset.Position(id.Pos()), id.Name)
			}
			return true
		})
		for _, bad := range depsTestSeams(file) {
			t.Errorf("%s sets the field %s of wire.Deps, which is not in productionDepsFields", fset.Position(bad.Pos()), bad.Name)
		}
	}
}

// productionDepsFields are the fields of Deps that cmd/bothy may set: the process environment,
// the log output, the signal channel and the build version. Every other field of Deps is a test
// seam of the wire tests; the release build never sets one (srv-wire-10). The E2E server build
// sets its push endpoints in cmd/bothy/internal/e2epush, behind the build tag e2e.
var productionDepsFields = []string{"Env", "Stdout", "Signals", "Version"}

// depsTestSeams returns the field names of Deps outside productionDepsFields that file sets: a
// key of a composite literal wire.Deps{...}, or a selector on a name declared as wire.Deps or
// *wire.Deps (a parameter, a var) or assigned from such a literal.
func depsTestSeams(file *ast.File) []*ast.Ident {
	fields := map[string]bool{}
	for f := range reflect.TypeFor[Deps]().Fields() {
		fields[f.Name] = !slices.Contains(productionDepsFields, f.Name)
	}
	isDeps := func(e ast.Expr) bool {
		if st, ok := e.(*ast.StarExpr); ok {
			e = st.X
		}
		sel, ok := e.(*ast.SelectorExpr)
		if !ok {
			return false
		}
		pkg, ok := sel.X.(*ast.Ident)
		return ok && pkg.Name == "wire" && sel.Sel.Name == "Deps"
	}
	depsNames := map[string]bool{}
	var bad []*ast.Ident
	ast.Inspect(file, func(n ast.Node) bool {
		switch n := n.(type) {
		case *ast.Field:
			if isDeps(n.Type) {
				for _, name := range n.Names {
					depsNames[name.Name] = true
				}
			}
		case *ast.ValueSpec:
			if n.Type != nil && isDeps(n.Type) {
				for _, name := range n.Names {
					depsNames[name.Name] = true
				}
			}
		case *ast.AssignStmt:
			for i, rhs := range n.Rhs {
				if u, ok := rhs.(*ast.UnaryExpr); ok {
					rhs = u.X
				}
				if lit, ok := rhs.(*ast.CompositeLit); ok && isDeps(lit.Type) && i < len(n.Lhs) {
					if id, ok := n.Lhs[i].(*ast.Ident); ok {
						depsNames[id.Name] = true
					}
				}
			}
		case *ast.CompositeLit:
			if isDeps(n.Type) {
				for _, el := range n.Elts {
					if kv, ok := el.(*ast.KeyValueExpr); ok {
						if key, ok := kv.Key.(*ast.Ident); ok && fields[key.Name] {
							bad = append(bad, key)
						}
					}
				}
			}
		}
		return true
	})
	ast.Inspect(file, func(n ast.Node) bool {
		if sel, ok := n.(*ast.SelectorExpr); ok {
			if id, ok := sel.X.(*ast.Ident); ok && depsNames[id.Name] && fields[sel.Sel.Name] {
				bad = append(bad, sel.Sel)
			}
		}
		return true
	})
	return bad
}

// TestDepsTestSeamsFound: the guard of TestProductionWiringHasNoTestOverrides finds a test seam
// set in a literal, through a parameter and through a variable, and accepts the production fields.
func TestDepsTestSeamsFound(t *testing.T) {
	t.Parallel()
	src := `package main
func a(env []string) { d := wire.Deps{Env: env, MaintenanceWrites: nil}; d.PersonalData = nil; _ = d }
func b(d *wire.Deps) { d.EgressDenyAll = true; d.Version = "x" }
func c() { var d wire.Deps; d.Stdout = nil; d.Registrations = nil }
`
	file, err := parser.ParseFile(token.NewFileSet(), "x.go", src, 0)
	if err != nil {
		t.Fatal(err)
	}
	var got []string
	for _, id := range depsTestSeams(file) {
		got = append(got, id.Name)
	}
	slices.Sort(got)
	if want := []string{"EgressDenyAll", "MaintenanceWrites", "PersonalData", "Registrations"}; !slices.Equal(got, want) {
		t.Fatalf("depsTestSeams = %v, want %v", got, want)
	}
}
