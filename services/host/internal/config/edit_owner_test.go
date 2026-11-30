// SPDX-License-Identifier: Apache-2.0

package config

import (
	"errors"
	"os"
	"path/filepath"
	"testing"
)

// TestEditKeepsTheOldFileWhenTheOwnerFails: when the new file cannot get the owner of the old
// one (V1-13/24), the edit fails, the configuration stays as it was and no temporary file is
// left beside it.
func TestEditKeepsTheOldFileWhenTheOwnerFails(t *testing.T) {
	want := errors.New("owner refused")
	keepOwnerOf = func(string, string) error { return want }
	t.Cleanup(func() { keepOwnerOf = keepOwner })
	dir := t.TempDir()
	p := filepath.Join(dir, "config.yaml")
	body := []byte("host_service:\n  session_users: [bothy-s-alex, bothy-s-sam]\n")
	if err := os.WriteFile(p, body, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := RemoveSessionUser(p, "bothy-s-alex"); !errors.Is(err, want) {
		t.Fatalf("edit: %v, want %v", err, want)
	}
	if got, err := os.ReadFile(p); err != nil || string(got) != string(body) { //nolint:gosec // G304: the file of the test
		t.Errorf("configuration after the failed edit: %q, %v", got, err)
	}
	if left, _ := filepath.Glob(filepath.Join(dir, ".config-*.tmp")); len(left) != 0 {
		t.Errorf("temporary files left: %v", left)
	}
}
