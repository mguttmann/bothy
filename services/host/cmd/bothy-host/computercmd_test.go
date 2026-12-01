// SPDX-License-Identifier: Apache-2.0

package main

import (
	"math"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/host/internal/computer"
)

// computerFake is the fake system of newFake with host_service.computer_use on and the grants
// file in a temporary folder.
func computerFake(t *testing.T) (*fakeSys, string) {
	t.Helper()
	f := newFake(t)
	if err := os.WriteFile(f.cfg, []byte("host_service:\n  state_dir: "+f.state+"\n  session_users: [bothy-s-alex]\n  computer_use: true\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	grants := filepath.Join(t.TempDir(), computer.GrantsFileName)
	old := computerGrantsPath
	t.Cleanup(func() { computerGrantsPath = old })
	computerGrantsPath = func() string { return grants }
	return f, grants
}

func readGrants(t *testing.T, path string) computer.Grants {
	t.Helper()
	b, err := computer.ReadFileOrEmpty(path)
	if err != nil {
		t.Fatal(err)
	}
	g, err := computer.ParseGrants(b)
	if err != nil {
		t.Fatal(err)
	}
	return g
}

func TestComputerEnableNeedsAnAdministrator(t *testing.T) {
	f, grants := computerFake(t)
	code, _, stderr := runCmd("computer", "enable", "--account", "alex", "--config", f.cfg)
	if code != 2 || stderr != "bothy-host computer: administrator rights required\n" {
		t.Fatalf("%d %q", code, stderr)
	}
	if _, err := os.Stat(grants); !os.IsNotExist(err) {
		t.Fatal("a process without administrator rights wrote the grants file")
	}
	if len(f.applied) != 0 {
		t.Fatal("restarted without administrator rights")
	}
}

func TestComputerEnableWritesTheRequestAndRestarts(t *testing.T) {
	f, grants := computerFake(t)
	sys.isAdmin = func() bool { return true }
	code, out, stderr := runCmd("computer", "enable", "--account", "alex", "--config", f.cfg)
	if code != 0 || !strings.Contains(out, "computer enable: request for alex with generation 1 saved") {
		t.Fatalf("%d %q %q", code, out, stderr)
	}
	if g := readGrants(t, grants).Accounts["alex"]; !g.Enabled || g.Generation != 1 {
		t.Fatalf("grant = %+v", g)
	}
	if len(f.applied) != 1 {
		t.Fatalf("restarts = %d, want 1", len(f.applied))
	}
	// The record of the host service saw generation 6; the next request goes above it.
	if err := os.WriteFile(filepath.Join(f.state, computer.EnablementFile),
		[]byte(`{"v":1,"accounts":{"alex":{"on":false,"generation":6,"seen":6,"grant":1}}}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if code, _, _ := runCmd("computer", "disable", "--account", "alex", "--config", f.cfg); code != 0 {
		t.Fatal(code)
	}
	if g := readGrants(t, grants).Accounts["alex"]; g.Enabled || g.Generation != 7 {
		t.Fatalf("grant = %+v, want off with generation 7", g)
	}
}

func TestComputerRequestKeepsOneSpelling(t *testing.T) {
	f, grants := computerFake(t)
	sys.isAdmin = func() bool { return true }
	if code, _, _ := runCmd("computer", "enable", "--account", "Alex", "--config", f.cfg); code != 0 {
		t.Fatal(code)
	}
	if code, _, _ := runCmd("computer", "disable", "--account", "alex", "--config", f.cfg); code != 0 {
		t.Fatal(code)
	}
	g := readGrants(t, grants)
	if len(g.Accounts) != 1 || g.Accounts["alex"].Enabled || g.Accounts["alex"].Generation != 2 {
		t.Fatalf("grants = %+v, want only the later request of alex", g.Accounts)
	}
}

func TestComputerEnableRefusals(t *testing.T) {
	f, grants := computerFake(t)
	sys.isAdmin = func() bool { return true }
	for _, args := range [][]string{
		{"computer"},
		{"computer", "on", "--account", "alex"},
		{"computer", "enable"},
		{"computer", "enable", "--account", "../alex"},
		{"computer", "enable", "--account", " alex"},
		{"computer", "enable", "--account", "alex", "extra"},
	} {
		if code, _, _ := runCmd(append(args, "--config", f.cfg)...); code != 2 {
			t.Errorf("%v: %d, want 2", args, code)
		}
	}
	// computer_use off: nothing is written.
	if err := os.WriteFile(f.cfg, []byte("host_service:\n  state_dir: "+f.state+"\n  session_users: [bothy-s-alex]\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if code, _, stderr := runCmd("computer", "enable", "--account", "alex", "--config", f.cfg); code != 2 || !strings.Contains(stderr, "computer_use is off") {
		t.Fatalf("%d %q", code, stderr)
	}
	if _, err := os.Stat(grants); !os.IsNotExist(err) {
		t.Fatal("grants file written with computer_use off")
	}
}

func TestComputerEnableWithoutAHigherGeneration(t *testing.T) {
	f, grants := computerFake(t)
	sys.isAdmin = func() bool { return true }
	// A helper reported the largest generation (its state file can say anything).
	record := `{"v":1,"accounts":{"alex":{"on":false,"generation":0,"seen":` + strconv.FormatInt(math.MaxInt64, 10) + `}}}`
	if err := os.WriteFile(filepath.Join(f.state, computer.EnablementFile), []byte(record), 0o600); err != nil {
		t.Fatal(err)
	}
	if code, _, stderr := runCmd("computer", "enable", "--account", "alex", "--config", f.cfg); code != 1 || !strings.Contains(stderr, "no higher") {
		t.Fatalf("%d %q", code, stderr)
	}
	if _, err := os.Stat(grants); !os.IsNotExist(err) {
		t.Fatal("grants file written without a generation")
	}
	if len(f.applied) != 0 {
		t.Fatal("restarted without a request")
	}
}

func TestComputerEnableRestartFailure(t *testing.T) {
	f, _ := computerFake(t)
	sys.isAdmin = func() bool { return true }
	f.applyErr = os.ErrPermission
	if code, _, _ := runCmd("computer", "enable", "--account", "alex", "--config", f.cfg); code != 1 {
		t.Fatalf("code %d, want 1", code)
	}
}
