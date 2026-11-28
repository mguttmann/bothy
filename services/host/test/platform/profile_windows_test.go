// SPDX-License-Identifier: Apache-2.0

//go:build platform && windows

package platform

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"
	"unsafe"

	"golang.org/x/sys/windows"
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

// profileUnloadWait bounds the wait for an unloaded profile in the cleanup of a test: a give-up
// bound, after which the cleanup logs that the profile stays, not a wait for a result under test;
// three session users per test must not eat the hour of the suite.
const profileUnloadWait = 30 * time.Second

// deleteWindowsProfile removes the profile folder and registry entry of the local account name
// before the account goes. "net user /delete" leaves both behind, and the profiles of the earlier
// tests filled the system drive of the hosted runner until CreateProfile of install failed with
// 80070070 (ERROR_DISK_FULL, run 45770587799). In run 46160323416 every DeleteProfile failed with
// "being used by another process" while the profile was still loaded: each later account of the
// same name got a folder C:\Users\<name>.000 and so on, the suite wrote the logins and folders of
// its persons to C:\Users\<name> (home), which was no longer their home, and the drive filled
// (V1-13/15). So the processes of the account end first, and DeleteProfile is tried again until
// the profile is unloaded, at most profileUnloadWait.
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
			// Name the processes of the account that still run: one of another account (a scanner,
			// WMI) holding the profile would show here by its absence.
			held, _ := try("powershell", "-NoProfile", "-Command",
				"Get-Process -IncludeUserName -ErrorAction SilentlyContinue | Where-Object { $_.UserName -like '*\\"+name+"' } | ForEach-Object { $_.ProcessName + ':' + $_.Id }")
			return fmt.Errorf("DeleteProfile %s: %w (processes of the account: %s)", name, err, strings.Join(strings.Fields(held), " "))
		}
		time.Sleep(time.Second)
	}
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
