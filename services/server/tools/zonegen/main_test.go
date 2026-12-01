// SPDX-License-Identifier: Apache-2.0

package main

import (
	"archive/zip"
	"bytes"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/server/internal/identity/domain"
)

// writeUpdateBash writes the update.bash with the tzdata release data next to a test zip.
func writeUpdateBash(t *testing.T, dir, data string) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(dir, "update.bash"), []byte("#!/bin/bash\nCODE="+data+"\nDATA="+data+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
}

func TestNamesAndRender(t *testing.T) {
	dir := t.TempDir()
	zp := filepath.Join(dir, "z.zip")
	f, err := os.Create(zp) //nolint:gosec // G304: a file in the test's own temporary directory
	if err != nil {
		t.Fatal(err)
	}
	w := zip.NewWriter(f)
	for _, n := range []string{"UTC", "Europe/", "Europe/Berlin", "Factory"} {
		if _, err := w.Create(n); err != nil {
			t.Fatal(err)
		}
	}
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	names, err := Names(zp)
	if err != nil || strings.Join(names, ",") != "Europe/Berlin,UTC" {
		t.Fatalf("Names = %v, %v", names, err)
	}
	if src := string(Render("2099a", names)); !strings.Contains(src, `"Europe/Berlin": true`) || !strings.Contains(src, "DO NOT EDIT") ||
		!strings.Contains(src, `const ZoneDataVersion = "2099a"`) {
		t.Fatalf("Render:\n%s", src)
	}
	out := filepath.Join(dir, "out.go")
	var stderr bytes.Buffer
	// Without an update.bash next to the zip the tzdata release is unknown: no file without its mark.
	if code := run([]string{"-zip", zp, "-out", out}, &stderr); code != 1 || !strings.Contains(stderr.String(), "update.bash") {
		t.Fatalf("run without update.bash = %d: %s", code, stderr.String())
	}
	writeUpdateBash(t, dir, "2099a")
	if code := run([]string{"-zip", zp, "-out", out}, &stderr); code != 0 {
		t.Fatalf("run = %d: %s", code, stderr.String())
	}
	if src, err := os.ReadFile(out); err != nil || !strings.Contains(string(src), `const ZoneDataVersion = "2099a"`) { //nolint:gosec // G304: the test's own temporary directory
		t.Fatalf("written file: %v\n%s", err, src)
	}
	if code := run(nil, &stderr); code != 2 {
		t.Fatalf("run without -out = %d", code)
	}
	if code := run([]string{"-zip", filepath.Join(dir, "missing.zip"), "-out", out}, &stderr); code != 1 {
		t.Fatalf("run with a missing zip = %d", code)
	}
}

// TestDefaultZipFromGOROOT: without -zip the zip comes from $GOROOT, which go generate sets for
// the generator; without GOROOT the run is a usage error and starts no command.
func TestDefaultZipFromGOROOT(t *testing.T) {
	root := t.TempDir()
	if err := os.MkdirAll(filepath.Join(root, "lib", "time"), 0o700); err != nil {
		t.Fatal(err)
	}
	f, err := os.Create(filepath.Join(root, "lib", "time", "zoneinfo.zip")) //nolint:gosec // G304: the test's own temporary directory
	if err != nil {
		t.Fatal(err)
	}
	w := zip.NewWriter(f)
	if _, err := w.Create("UTC"); err != nil {
		t.Fatal(err)
	}
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	writeUpdateBash(t, filepath.Join(root, "lib", "time"), "2099a")
	out := filepath.Join(t.TempDir(), "out.go")
	var stderr bytes.Buffer
	t.Setenv("GOROOT", root)
	if code := run([]string{"-out", out}, &stderr); code != 0 {
		t.Fatalf("run with GOROOT = %d: %s", code, stderr.String())
	}
	t.Setenv("GOROOT", "")
	if code := run([]string{"-out", out}, &stderr); code != 2 {
		t.Fatalf("run without GOROOT and -zip = %d, want 2", code)
	}
}

// TestVersionWithoutDataLine: an update.bash without a DATA= line names no release.
func TestVersionWithoutDataLine(t *testing.T) {
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "update.bash"), []byte("CODE=2099a\nDATA=\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if v, err := Version(dir); err == nil {
		t.Fatalf("Version = %q, want an error", v)
	}
}

// TestGeneratedVersionMatchesToolchain: the zone list of users.time_zone (zones.gen.go) carries the
// tzdata release it was generated from; a toolchain with another release (a Go update, a newer
// local Go) would change the accepted zones silently at the next generation (#1229). The test runs
// the same `go` that go generate runs.
func TestGeneratedVersionMatchesToolchain(t *testing.T) {
	out, err := exec.CommandContext(t.Context(), "go", "env", "GOROOT").Output()
	if err != nil {
		t.Fatalf("go env GOROOT: %v", err)
	}
	have, err := Version(filepath.Join(strings.TrimSpace(string(out)), "lib", "time"))
	if err != nil {
		t.Fatal(err)
	}
	if have != domain.ZoneDataVersion {
		t.Fatalf("internal/identity/domain/zones.gen.go comes from tzdata %s, the Go toolchain carries tzdata %s: "+
			"run go generate ./internal/identity/domain/... and add a changelog line naming the zones users.time_zone now accepts or refuses",
			domain.ZoneDataVersion, have)
	}
}
