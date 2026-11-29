// SPDX-License-Identifier: Apache-2.0

//go:build platform

package platform

import (
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strconv"
	"strings"
	"testing"
	"time"

	hostdoctor "github.com/OWNER/bothy/services/host/internal/doctor"
	"github.com/OWNER/bothy/services/host/internal/platform/testkit"
)

// serviceExit returns the exit code of the stopped host service.
func serviceExit() (int, bool) {
	switch runtime.GOOS {
	case "linux":
		// Without --value each line is key=value, so the order of the properties does not matter.
		out, _ := try("/usr/bin/systemctl", "show", "--property=ActiveState,ExecMainStatus", "bothy-host.service")
		props := map[string]string{}
		for _, l := range strings.Split(out, "\n") {
			if k, v, ok := strings.Cut(strings.TrimSpace(l), "="); ok {
				props[k] = v
			}
		}
		if st := props["ActiveState"]; st == "failed" || st == "inactive" {
			if n, err := strconv.Atoi(props["ExecMainStatus"]); err == nil {
				return n, true
			}
		}
	case "darwin":
		out, _ := try("/bin/launchctl", "print", "system/bothy-host")
		return launchdExitCode(out)
	case "windows":
		out, _ := try("sc.exe", "query", "bothy-host")
		if strings.Contains(out, "STOPPED") {
			if i := strings.Index(out, "SERVICE_EXIT_CODE"); i >= 0 {
				f := strings.Fields(out[i:])
				if len(f) >= 3 {
					n, _ := strconv.Atoi(f[2])
					return n, true
				}
			}
		}
	}
	return 0, false
}

// starts returns how often the host service started (Linux: NRestarts plus one).
func starts() int {
	switch runtime.GOOS {
	case "linux":
		out, _ := try("/usr/bin/systemctl", "show", "--property=NRestarts", "--value", "bothy-host.service")
		n, _ := strconv.Atoi(strings.TrimSpace(out))
		return n + 1
	case "darwin":
		out, _ := try("/bin/launchctl", "print", "system/bothy-host")
		for _, l := range strings.Split(out, "\n") {
			if v, ok := strings.CutPrefix(strings.TrimSpace(l), "runs = "); ok {
				n, _ := strconv.Atoi(v)
				return n
			}
		}
	}
	return 1
}

// asUser runs a command as a session user and returns output and exit code.
func asUser(user string, args ...string) (string, int) {
	switch runtime.GOOS {
	case "windows":
		return asWindowsUser(user, args)
	}
	return try("/usr/bin/sudo", append([]string{"-n", "-u", user, "--"}, args...)...)
}

// windowsPassword is the known password the suite gives a session user on its disposable runner;
// the helper service gets it too, so it keeps running.
const windowsPassword = "EXAMPLE-platform-pw-1!"

var windowsReady = map[string]bool{}

// asWindowsUser runs args as user through Start-Process with a credential and returns the output
// written to a file and the exit code.
func asWindowsUser(user string, args []string) (string, int) {
	if !windowsReady[user] {
		_, _ = try("net", "user", user, windowsPassword)
		_, _ = try("sc.exe", "config", "bothy-host-helper-"+user, "password=", windowsPassword)
		windowsReady[user] = true
	}
	out := filepath.Join(os.TempDir(), "bothy-platform-"+user+".out")
	quoted := make([]string, len(args)-1)
	for i, a := range args[1:] {
		quoted[i] = "'" + strings.ReplaceAll(a, "'", "''") + "'"
	}
	script := "$p = ConvertTo-SecureString '" + windowsPassword + "' -AsPlainText -Force; " +
		"$c = New-Object System.Management.Automation.PSCredential('" + user + "', $p); " +
		"$r = Start-Process -Wait -PassThru -NoNewWindow -Credential $c -FilePath '" + args[0] + "'"
	if len(quoted) > 0 {
		script += " -ArgumentList " + strings.Join(quoted, ",")
	}
	script += " -RedirectStandardOutput '" + out + "'; exit $r.ExitCode"
	_, code := try("powershell", "-NoProfile", "-Command", script)
	b, _ := os.ReadFile(out)
	_ = os.Remove(out)
	return string(b), code
}

// home returns the home of a session user.
func home(user string) string {
	switch runtime.GOOS {
	case "darwin":
		return "/Users/" + user
	case "windows":
		return `C:\Users\` + user
	}
	return "/home/" + user
}

// addToGroup puts user into group (creating the group).
func addToGroup(t *testing.T, user, group string) {
	t.Helper()
	switch runtime.GOOS {
	case "linux":
		_, _ = try("/usr/sbin/groupadd", "-f", group)
		sh(t, "/usr/sbin/usermod", "-aG", group, user)
		t.Cleanup(func() { _, _ = try("/usr/bin/gpasswd", "-d", user, group) })
	case "darwin":
		sh(t, "/usr/sbin/dseditgroup", "-o", "edit", "-a", user, "-t", "user", group)
		t.Cleanup(func() { _, _ = try("/usr/sbin/dseditgroup", "-o", "edit", "-d", user, "-t", "user", group) })
	case "windows":
		sh(t, "net", "localgroup", group, user, "/add")
		t.Cleanup(func() { _, _ = try("net", "localgroup", group, user, "/delete") })
	}
}

// sudoRule gives user passwordless sudo (Linux and macOS).
func sudoRule(t *testing.T, user string) {
	t.Helper()
	p := filepath.Join("/etc/sudoers.d", "bothy-platform-"+user)
	if err := os.WriteFile(p, []byte(user+" ALL=(ALL) NOPASSWD: ALL\n"), 0o440); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = os.Remove(p) })
}

// uninstall removes the services, the users and the state of the suite.
func uninstall(t *testing.T, users []string) {
	switch runtime.GOOS {
	case "linux":
		_, _ = try("/usr/bin/systemctl", "disable", "--now", "bothy-host.service")
		for _, u := range users {
			_, _ = try("/usr/bin/systemctl", "disable", "--now", "bothy-host-helper-"+u+".socket", "bothy-host-helper-"+u+".service")
			_ = os.Remove("/etc/systemd/system/bothy-host-helper-" + u + ".socket")
			_ = os.Remove("/etc/systemd/system/bothy-host-helper-" + u + ".service")
			_, _ = try("/usr/sbin/userdel", "-r", u)
		}
		_ = os.Remove("/etc/systemd/system/bothy-host.service")
		_, _ = try("/usr/bin/systemctl", "daemon-reload")
		_, _ = try("/usr/sbin/userdel", "bothy-host")
	case "darwin":
		_, _ = try("/bin/launchctl", "bootout", "system/bothy-host")
		_ = os.Remove("/Library/LaunchDaemons/bothy-host.plist")
		for _, u := range users {
			_, _ = try("/bin/launchctl", "bootout", "system/bothy-host.helper."+u)
			_ = os.Remove("/Library/LaunchDaemons/bothy-host.helper." + u + ".plist")
			_, _ = try("/usr/sbin/sysadminctl", "-deleteUser", u)
			_, _ = try("/usr/bin/dscl", ".", "-delete", "/Groups/"+u)
		}
		_, _ = try("/usr/bin/dscl", ".", "-delete", "/Users/"+"bothy-host")
		_, _ = try("/usr/bin/dscl", ".", "-delete", "/Groups/bothy-host")
	case "windows":
		if t.Failed() {
			windowsFailureState(t, users)
		}
		removeWindowsService(t, "bothy-host")
		for _, u := range users {
			removeWindowsService(t, "bothy-host-helper-"+u)
			removeWindowsAccount(t, u)
		}
	}
	if t.Failed() && runtime.GOOS != "linux" {
		// macOS and Windows keep the log of the host service in the state directory, which goes
		// next; the journal of Linux stays and track prints it.
		for _, l := range lastLines(filepath.Join(stateDir(), "bothy-host.log"), maxServiceLog) {
			t.Log(l)
		}
	}
	_ = os.RemoveAll(stateDir())
	_ = os.Remove(configPath())
}

// lastLines returns the last n lines of the file p that are not empty (none when it is missing).
func lastLines(p string, n int) []string {
	b, err := os.ReadFile(p) //nolint:gosec // the log of the host service under test
	if err != nil {
		return nil
	}
	return tailLines(string(b), n)
}

// windowsFailureState prints, for a failed test, the state of each helper service and the last
// lines the services of bothy-host wrote to the Application event log: a PTY helper has no log
// file and writes the reason it stopped there (serviceStderr), and the host service refused its
// start with helper_unreachable in run 46116195975 without a trace of the helper side.
func windowsFailureState(t *testing.T, users []string) {
	t.Helper()
	for _, u := range users {
		out, _ := try("sc.exe", "queryex", "bothy-host-helper-"+u)
		for _, l := range strings.Split(out, "\n") {
			if f := strings.TrimSpace(l); strings.HasPrefix(f, "STATE") || strings.HasPrefix(f, "WIN32_EXIT_CODE") || strings.HasPrefix(f, "SERVICE_EXIT_CODE") {
				t.Logf("bothy-host-helper-%s %s", u, f)
			}
		}
	}
	out, _ := try("powershell", "-NoProfile", "-Command",
		"Get-EventLog -LogName Application -Source bothy-host -Newest 10 -ErrorAction SilentlyContinue | "+
			"ForEach-Object { $_.TimeGenerated.ToString('o') + ' ' + ($_.ReplacementStrings -join ' ').Trim() }")
	for _, l := range tailLines(out, maxServiceLog) {
		t.Log("event log: " + l)
	}
	// HD11 shared_location names no path (24 2.2): the owner and ACL of each folder on the way to
	// the home and the working directories of the session users show which one another session
	// user owns or can write (run 46128962469, V1-13/11).
	places := []string{`C:\`, `C:\Users`}
	for _, u := range users {
		places = append(places, home(u))
	}
	work, _ := filepath.Glob(programDir("*"))
	for _, p := range append(places, work...) {
		out, _ := try("icacls", p)
		for _, l := range tailLines(out, 40) {
			t.Log("acl: " + l)
		}
		// icacls shows no owner, and HD11 refuses a folder another session user owns; the chain
		// files HD11 walks in the folder are listed with theirs (V1-13/13).
		owner, _ := try("powershell", "-NoProfile", "-Command", "(Get-Acl -LiteralPath '"+p+"').Owner")
		t.Logf("owner: %s %s", p, strings.TrimSpace(owner))
		for _, name := range hostdoctor.ChainFiles {
			if c := filepath.Join(p, name); fileExists(c) {
				o, _ := try("powershell", "-NoProfile", "-Command", "(Get-Acl -LiteralPath '"+c+"').Owner")
				t.Logf("chain file: %s owner %s", c, strings.TrimSpace(o))
			}
		}
	}
	// The profiles the system knows (folder, SID, loaded) and the free space of the system drive:
	// leftover profiles of earlier tests filled the drive (profile 80070070) in run 46131825212.
	out, _ = try("powershell", "-NoProfile", "-Command",
		"Get-CimInstance Win32_UserProfile | Where-Object { -not $_.Special } | "+
			"ForEach-Object { $_.LocalPath + ' ' + $_.SID + ' loaded=' + $_.Loaded }; "+
			"'free C: ' + [math]::Round((Get-PSDrive C).Free / 1GB, 1) + ' GB'")
	for _, l := range tailLines(out, 60) {
		t.Log("profile: " + l)
	}
	// The entry scan of HD11 walks the whole home; the number of entries below each top-level
	// entry of a home shows what a slow scan walked (homes kept by removeWindowsAccount).
	for _, u := range users {
		out, _ := try("powershell", "-NoProfile", "-Command",
			"Get-ChildItem -LiteralPath '"+home(u)+"' -Force -ErrorAction SilentlyContinue | ForEach-Object { "+
				"$_.Name + ' ' + (Get-ChildItem -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue | Measure-Object).Count }")
		for _, l := range tailLines(out, 40) {
			t.Logf("home %s: %s", u, strings.TrimSpace(l))
		}
	}
}

// tailLines returns the last n lines of out that are not empty.
func tailLines(out string, n int) []string {
	lines := slices.DeleteFunc(strings.Split(out, "\n"), func(l string) bool { return strings.TrimSpace(l) == "" })
	if len(lines) > n {
		lines = lines[len(lines)-n:]
	}
	return lines
}

// scMissing is the exit code of sc.exe for a service the service control manager does not know
// (ERROR_SERVICE_DOES_NOT_EXIST).
const scMissing = 1060

// removeWindowsService stops the service name, ends its process when it does not stop, deletes it
// and waits until the service control manager forgot it. "sc.exe delete" of a service whose
// process still runs only marks it for deletion, and the next install then failed with "The
// specified service has been marked for deletion" in every later test (run 46103059338,
// docs/decisions.d/V1-13.md).
func removeWindowsService(t *testing.T, name string) {
	t.Helper()
	if _, c := try("sc.exe", "query", name); c == scMissing {
		return
	}
	_, _ = try("sc.exe", "stop", name)
	if !waitSC(name, func(out string, c int) bool { return c == scMissing || strings.Contains(out, "STOPPED") }) {
		// Named, because several tests of run 46292477665 spent about three minutes in their
		// cleanup at a helper service and the suite ran into its bound of one hour
		// (AUD-misc-misc-01, "Open").
		t.Logf("the service %s did not stop within the bound of the suite; its process ends", name)
		if pid := windowsServicePID(name); pid > 0 {
			_, _ = try("taskkill", "/F", "/PID", strconv.Itoa(pid))
		}
	}
	_, _ = try("sc.exe", "delete", name)
	if !waitSC(name, func(_ string, c int) bool { return c == scMissing }) {
		t.Logf("the service %s is still installed after its delete", name)
	}
}

// waitSC polls "sc.exe query name" until done holds for its output and exit code or the bound
// of the suite passes.
func waitSC(name string, done func(out string, code int) bool) bool {
	deadline := testkit.Deadline()
	for {
		if out, c := try("sc.exe", "query", name); done(out, c) {
			return true
		}
		if time.Now().After(deadline) {
			return false
		}
		time.Sleep(pollEvery)
	}
}

// windowsServicePID returns the process ID of the service name (0 when none runs).
func windowsServicePID(name string) int {
	out, _ := try("sc.exe", "queryex", name)
	if i := strings.Index(out, "PID"); i >= 0 {
		if f := strings.Fields(out[i:]); len(f) >= 3 {
			n, _ := strconv.Atoi(f[2])
			return n
		}
	}
	return 0
}

// fileExists reports whether p exists (a link counts, whatever it points to).
func fileExists(p string) bool {
	_, err := os.Lstat(p)
	return err == nil
}
