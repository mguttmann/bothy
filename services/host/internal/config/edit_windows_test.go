// SPDX-License-Identifier: Apache-2.0

package config

import (
	"os"
	"path/filepath"
	"testing"

	"golang.org/x/sys/windows"
)

// TestEditKeepsTheOwnerOnWindows: session-user add and remove rewrite the configuration file
// through a new file. Without UAC (the built-in administrator, a hosted runner) that file
// belonged to the account that ran the command, which HD10 does not trust, so the host service
// refused its restart with helper_untrusted (TM-T21 (d), run 46327890230, #622). The rewritten
// file keeps the owner and the access list of the file it replaces.
func TestEditKeepsTheOwnerOnWindows(t *testing.T) {
	ba, err := windows.CreateWellKnownSid(windows.WinBuiltinAdministratorsSid)
	if err != nil {
		t.Fatal(err)
	}
	p := filepath.Join(t.TempDir(), "config.yaml")
	if err := os.WriteFile(p, []byte("host_service:\n  session_users: [bothy-s-alex, bothy-s-sam]\n"), 0o644); err != nil { //nolint:gosec // G306: a configuration file
		t.Fatal(err)
	}
	if err := windows.SetNamedSecurityInfo(p, windows.SE_FILE_OBJECT, windows.OWNER_SECURITY_INFORMATION, ba, nil, nil, nil); err != nil {
		t.Skipf("this account cannot give a file the owner Administrators: %v", err)
	}
	before := ownerOf(t, p)
	if err := RemoveSessionUser(p, "bothy-s-alex"); err != nil {
		t.Fatal(err)
	}
	if got := ownerOf(t, p); got != before {
		t.Errorf("owner after the edit %s, want %s", got, before)
	}
	if err := AddSessionUser(p, "bothy-s-kim"); err != nil {
		t.Fatal(err)
	}
	if got := ownerOf(t, p); got != before {
		t.Errorf("owner after the add %s, want %s", got, before)
	}
}

func ownerOf(t *testing.T, p string) string {
	t.Helper()
	sd, err := windows.GetNamedSecurityInfo(p, windows.SE_FILE_OBJECT, windows.OWNER_SECURITY_INFORMATION)
	if err != nil {
		t.Fatal(err)
	}
	o, _, err := sd.Owner()
	if err != nil {
		t.Fatal(err)
	}
	return o.String()
}
