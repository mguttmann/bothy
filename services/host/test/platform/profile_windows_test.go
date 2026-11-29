// SPDX-License-Identifier: Apache-2.0

//go:build platform && windows

package platform

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
	"unsafe"

	"golang.org/x/sys/windows"

	"github.com/OWNER/bothy/services/host/internal/hostos"
)

var (
	userenv = windows.NewLazySystemDLL("userenv.dll")
	// userenv exports CreateProfile only (Unicode), but DeleteProfileW with its suffix; the
	// product calls the same name (internal/install/ops_windows.go).
	procCreateProfile    = userenv.NewProc("CreateProfile")
	procDeleteProfile    = userenv.NewProc("DeleteProfileW")
	errorAlreadyExistsHR = uintptr(0x800700b7)
)

// createWindowsProfile creates the profile of the local account name, as the first logon would:
// "net user /add" creates the account without a home, and TM-T24 opens the home of a person.
func createWindowsProfile(name string) error {
	sid, _, _, err := windows.LookupSID("", name)
	if err != nil {
		return err
	}
	s, _ := windows.UTF16PtrFromString(sid.String())
	n, _ := windows.UTF16PtrFromString(name)
	buf := make([]uint16, windows.MAX_PATH)
	r, _, _ := procCreateProfile.Call(uintptr(unsafe.Pointer(s)), uintptr(unsafe.Pointer(n)), uintptr(unsafe.Pointer(&buf[0])), uintptr(len(buf))) //nolint:gosec // documented signature
	if r != 0 && r != errorAlreadyExistsHR {
		return fmt.Errorf("profile %x", r)
	}
	return nil
}

// profileUnloadWait bounds the wait for an unloaded profile in the cleanup of a test, after the
// processes of the account ended: a give-up bound, after which the account stays for the next test
// (removeWindowsAccount), not a wait for a result under test.
const profileUnloadWait = 5 * time.Second

// deleteWindowsProfile removes the profile folder and registry entry of the local account name
// before the account goes. "net user /delete" leaves both behind, and the profiles of the earlier
// tests filled the system drive of the hosted runner until CreateProfile of install failed with
// 80070070 (ERROR_DISK_FULL, run 45770587799). The processes of the account end first; a profile
// that stays loaded fails with a sharing violation (see removeWindowsAccount).
func deleteWindowsProfile(name string) error {
	sid, _, _, err := windows.LookupSID("", name)
	if err != nil {
		return nil // no account, no profile of it
	}
	_, _ = try("powershell", "-NoProfile", "-Command",
		"Get-Process -IncludeUserName -ErrorAction SilentlyContinue | Where-Object { $_.UserName -like '*\\"+name+"' } | Stop-Process -Force -ErrorAction SilentlyContinue")
	s, _ := windows.UTF16PtrFromString(sid.String())
	deadline := time.Now().Add(profileUnloadWait) // nosemgrep: bothy-go-test-wall-clock-wait -- a bounded give-up of the cleanup, logged when it ends
	for {
		ok, _, err := procDeleteProfile.Call(uintptr(unsafe.Pointer(s)), 0, 0) //nolint:gosec // documented signature
		switch {
		case ok != 0, errors.Is(err, windows.ERROR_FILE_NOT_FOUND):
			return nil // deleted, or the account never had a profile
		case !errors.Is(err, windows.ERROR_SHARING_VIOLATION) || time.Now().After(deadline):
			held, _ := try("powershell", "-NoProfile", "-Command",
				"Get-Process -IncludeUserName -ErrorAction SilentlyContinue | Where-Object { $_.UserName -like '*\\"+name+"' } | ForEach-Object { $_.ProcessName + ':' + $_.Id }")
			return fmt.Errorf("DeleteProfile %s: %w (processes of the account: %s)", name, err, strings.Join(strings.Fields(held), " "))
		}
		time.Sleep(time.Second)
	}
}

// removeWindowsAccount removes the profile and the account name at the end of a test, or keeps
// both for the next test when the profile stays loaded.
//
// The service control manager loads the profile of the account a helper service logs on as, and
// on the hosted Windows Server 2025 runner the hive stays loaded after the service is stopped and
// deleted: no process of the account is left, Handle (Sysinternals) finds no handle on a key of
// the hive, "reg unload" answers "Access is denied" and DeleteProfile fails with a sharing
// violation (run 46277332967). Deleting the account anyway gave the next account of the same name
// a new SID and the folder C:\Users\<name>.000, .001 and so on: the suite wrote the folders and
// logins of its persons to C:\Users\<name>, which was no longer their home, and the copies of the
// default profile filled the system drive (V1-13/15, run 46164562499). Keeping the account keeps
// its SID, so install finds it (NetUserAdd answers NERR_UserExists and resets the password) and
// its profile in C:\Users\<name>, which every test expects; what the test left in the home goes
// (clearKeptHome) and the account is enabled again (lockUser disables it).
func removeWindowsAccount(t *testing.T, name string) {
	t.Helper()
	if err := deleteWindowsProfile(name); err != nil {
		t.Logf("the account %s stays for the next test, its profile is still loaded: %v", name, err)
		_, _ = try("net", "user", name, "/active:yes")
		clearKeptHome(t, name)
		return
	}
	_, _ = try("net", "user", name, "/delete")
}

// forgetWindowsProfile does for a profile that stays loaded what DeleteProfile does as far as the
// host can see: it removes the entry of the profile list and what of the profile folder can go.
// A test that deletes an account (TM-T24) expects its home gone with it, as userdel -r and a
// DeleteProfile of an unloaded profile do; an entry of a deleted account left in the profile list
// counts as a person account for HD9 (hostos.WindowsUsers.Accounts, fail closed), and the home
// the test had opened made every later start fail with foreign_home_listable (run 46287376073).
func forgetWindowsProfile(t *testing.T, name string) {
	t.Helper()
	sid, _, _, err := windows.LookupSID("", name)
	if err != nil {
		return
	}
	a, _ := (hostos.WindowsUsers{}).Lookup(name)
	if out, c := try("reg", "delete", `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList\`+sid.String(), "/f"); c != 0 {
		t.Logf("profile list entry of %s stays: %s", name, strings.TrimSpace(out))
	}
	if a.Home != "" {
		_ = os.RemoveAll(a.Home) // the loaded hive files stay; everything else goes
	}
}

// clearKeptHome removes from the home of a kept account every top-level entry that the default
// profile does not have: what the product and the test created there. The files of the loaded
// profile (ntuser.dat and its logs, AppData and the folders of the default profile) stay.
func clearKeptHome(t *testing.T, name string) {
	t.Helper()
	a, err := (hostos.WindowsUsers{}).Lookup(name)
	if err != nil || a.Home == "" {
		t.Logf("home of the kept account %s not found: %v", name, err)
		return
	}
	keep := map[string]bool{}
	def, _ := os.ReadDir(filepath.Join(filepath.Dir(a.Home), "Default"))
	for _, e := range def {
		keep[strings.ToLower(e.Name())] = true
	}
	entries, err := os.ReadDir(a.Home)
	if err != nil {
		t.Logf("home of the kept account %s: %v", name, err)
		return
	}
	for _, e := range entries {
		n := strings.ToLower(e.Name())
		if keep[n] || strings.HasPrefix(n, "ntuser") {
			continue
		}
		if err := os.RemoveAll(filepath.Join(a.Home, e.Name())); err != nil {
			t.Logf("home of the kept account %s: %v", name, err)
		}
	}
}

// closeToOwner gives the folder p the protected ACL a folder of mode 0700 has on Linux and macOS:
// SYSTEM, Administrators and user, nothing inherited. A folder below %ProgramFiles% otherwise
// inherits a read grant for Users, which every other session user holds, so HD11 rightly refused
// each working directory of a test with two session users as shared_location (run 46277332967).
func closeToOwner(t *testing.T, p, user string) {
	t.Helper()
	sh(t, "icacls", p, "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", user+":(OI)(CI)F")
}

// adminOwned gives path and each of its folders below the program files folder the owner
// Administrators, as files that an administrator creates under UAC get. The hosted runner has
// no UAC, so a file of the elevated suite belongs to the account runneradmin, which HD10 and HD11
// rightly do not trust (hostos.TrustedOwner); a person who installs as administrator gets the
// group. install sets the owner of its own files itself (internal/install).
func adminOwned(path string) error {
	ba, err := windows.CreateWellKnownSid(windows.WinBuiltinAdministratorsSid)
	if err != nil {
		return err
	}
	root := strings.ToLower(filepath.Clean(os.Getenv("ProgramFiles")))
	for p := filepath.Clean(path); strings.HasPrefix(strings.ToLower(p), root+`\`); p = filepath.Dir(p) {
		if err := windows.SetNamedSecurityInfo(p, windows.SE_FILE_OBJECT, windows.OWNER_SECURITY_INFORMATION, ba, nil, nil, nil); err != nil {
			return fmt.Errorf("owner of %s: %w", p, err)
		}
	}
	return nil
}
