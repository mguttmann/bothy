// SPDX-License-Identifier: Apache-2.0

package computer

import (
	"encoding/json"
	"errors"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"sync"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/host/internal/control"
	"github.com/OWNER/bothy/services/host/internal/platform/testkit"
)

// CU-T26: the enablement record (decisions.d/FIX-CU-ENABLE-PROOF.md): a switch-on counts only from a click
// in the running helper or a request of the administrator, never from the helper's state file,
// which any process of the console user can write.

// book is an enablement record on files in a temporary folder, as the host service keeps it.
type book struct {
	mu     sync.Mutex
	dir    string
	grants string
	saved  int
}

func newBook(t *testing.T) *book {
	t.Helper()
	d := t.TempDir()
	return &book{dir: d, grants: filepath.Join(d, GrantsFileName)}
}

func (b *book) open() *Enablement {
	return NewEnablement(EnablementOptions{
		ReadRecord: func() ([]byte, error) { return ReadFileOrEmpty(filepath.Join(b.dir, EnablementFile)) },
		WriteRecord: func(p []byte) error {
			b.mu.Lock()
			defer b.mu.Unlock()
			b.saved++
			return os.WriteFile(filepath.Join(b.dir, EnablementFile), p, 0o600)
		},
		ReadGrants: func() ([]byte, error) { return ReadFileOrEmpty(b.grants) },
	})
}

func (b *book) grant(t *testing.T, account string, enabled bool, gen int64) {
	t.Helper()
	g, err := ParseGrants(mustRead(t, b.grants))
	if err != nil {
		t.Fatal(err)
	}
	g.Accounts[account] = Grant{Enabled: enabled, Generation: gen}
	if err := WriteGrantsFile(b.grants, g); err != nil {
		t.Fatal(err)
	}
}

func mustRead(t *testing.T, path string) []byte {
	t.Helper()
	b, err := ReadFileOrEmpty(path)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func boolp(v bool) *bool { return &v }

// nextGen is the next request's generation for alex.
func nextGen(t *testing.T, r Record, g Grants) int64 {
	t.Helper()
	gen, err := NextGrantGeneration(r, g, "alex")
	if err != nil {
		t.Fatal(err)
	}
	return gen
}

// startHello is the hello of a helper of this version right after its start: off, with what its
// state file says.
func startHello(storedOn bool, gen int64) Hello {
	return Hello{Op: OpHello, Generation: gen, OSAccount: "alex", StoredOn: boolp(storedOn)}
}

func wantEnable(t *testing.T, d HelloDecision, gen int64) {
	t.Helper()
	e, ok := d.Send.(Enable)
	if !ok || e.Op != OpEnable || e.Generation != gen || d.Enabled {
		t.Fatalf("decision = %#v, want enable with generation %d and the mirror off until the helper answers", d, gen)
	}
}

func wantNothing(t *testing.T, d HelloDecision) {
	t.Helper()
	if d.Send != nil || d.Enabled {
		t.Fatalf("decision = %#v, want off and nothing sent", d)
	}
}

func TestForgedStateFileSwitchesNothingOn(t *testing.T) {
	// The finding of 30.11.: a process of the account writes {"enabled": true} and restarts the
	// helper. The helper of this version starts off and reports the file; no record says on.
	b := newBook(t)
	wantNothing(t, b.open().Hello(startHello(true, 1)))
	// An older helper reads the file at start and says enabled: the host service switches it off.
	d := b.open().Hello(Hello{Op: OpHello, Enabled: true, Generation: 1, OSAccount: "alex"})
	if dis, ok := d.Send.(Disable); !ok || d.Enabled || dis.Generation != 1 {
		t.Fatalf("decision = %#v, want a disable and the mirror off", d)
	}
	if r := b.open().Snapshot().Accounts["alex"]; r.On {
		t.Fatalf("record = %+v, want off", r)
	}
}

func TestClickIsRecordedAndRestoredAfterRestart(t *testing.T) {
	b := newBook(t)
	e := b.open()
	wantNothing(t, e.Hello(startHello(false, 0)))
	e.State("alex", true, 1) // the click
	r := b.open().Snapshot().Accounts["alex"]
	if !r.On || r.Generation != 1 || r.By != ByClick {
		t.Fatalf("record = %+v, want on with generation 1 by click", r)
	}
	// The helper restarts (login, update, crash): its file says on, the record confirms it.
	wantEnable(t, b.open().Hello(startHello(true, 1)), 1)
	// A reconnect of the same process that is on stays on without an op.
	d := b.open().Hello(Hello{Op: OpHello, Enabled: true, Generation: 1, OSAccount: "alex", StoredOn: boolp(true)})
	if !d.Enabled || d.Send != nil {
		t.Fatalf("decision = %#v, want enabled and nothing sent", d)
	}
}

func TestRestoreNeverLowersTheGeneration(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 2)
	// The person clicked on again while the host service was down (generation 3 in the file).
	wantEnable(t, b.open().Hello(startHello(true, 3)), 3)
}

func TestSwitchOffHolds(t *testing.T) {
	b := newBook(t)
	e := b.open()
	e.State("alex", true, 1)
	e.State("alex", false, 1)
	// A process of the account rewrites the file to on: the record says off, nothing goes on.
	wantNothing(t, b.open().Hello(startHello(true, 1)))
}

func TestSwitchOffTheHostMissedTurnsTheRecordOff(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 2)
	// The person switched off while the host service was down: the helper's own file says off.
	wantNothing(t, b.open().Hello(startHello(false, 2)))
	if r := b.open().Snapshot().Accounts["alex"]; r.On {
		t.Fatalf("record = %+v, want off", r)
	}
	// A forged file afterwards does not bring it back.
	wantNothing(t, b.open().Hello(startHello(true, 2)))
}

func TestRemoteDisableHoldsWithoutAHelper(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 4)
	// computer.disable arrives while no helper is connected.
	b.open().Disable(4)
	r := b.open().Snapshot().Accounts["alex"]
	if r.On || r.Seen != 4 {
		t.Fatalf("record = %+v, want off and seen 4", r)
	}
	wantNothing(t, b.open().Hello(startHello(true, 4)))
}

func TestAdministratorRequestSwitchesOnOnce(t *testing.T) {
	b := newBook(t)
	// A machine nobody sits at: the helper was never switched on.
	gen := nextGen(t, b.open().Snapshot(), Grants{})
	if gen != 1 {
		t.Fatalf("next generation = %d, want 1", gen)
	}
	b.grant(t, "alex", true, gen)
	wantEnable(t, b.open().Hello(startHello(false, 0)), 1)
	r := b.open().Snapshot().Accounts["alex"]
	if !r.On || r.By != ByAdmin || r.Grant != 1 {
		t.Fatalf("record = %+v, want on by admin with grant 1", r)
	}
	// The helper's answer to the enable keeps who switched on.
	b.open().State("alex", true, 1)
	if r := b.open().Snapshot().Accounts["alex"]; r.By != ByAdmin {
		t.Fatalf("record = %+v, want by admin", r)
	}
	// Switched off from a client: the same request is not applied again at the next start.
	b.open().Disable(1)
	wantNothing(t, b.open().Hello(startHello(false, 1)))
	// A new request gets a higher generation and switches on again.
	g, _ := ParseGrants(mustRead(t, b.grants))
	next := nextGen(t, b.open().Snapshot(), g)
	if next != 2 {
		t.Fatalf("next generation = %d, want 2", next)
	}
	b.grant(t, "alex", true, next)
	wantEnable(t, b.open().Hello(startHello(false, 1)), 2)
}

func TestStaleAdministratorRequestIsLeftForANewOne(t *testing.T) {
	b := newBook(t)
	// The request was written before the host service ever saw this helper, whose file says off
	// at generation 3: the helper would refuse generation 1.
	b.grant(t, "alex", true, 1)
	wantNothing(t, b.open().Hello(startHello(false, 3)))
	r := b.open().Snapshot().Accounts["alex"]
	if r.On || r.Grant != 0 || r.Seen != 3 {
		t.Fatalf("record = %+v, want off, the request unapplied and seen 3", r)
	}
	// The next request goes above the generation the hello named.
	g, _ := ParseGrants(mustRead(t, b.grants))
	next := nextGen(t, b.open().Snapshot(), g)
	if next != 4 {
		t.Fatalf("next generation = %d, want 4", next)
	}
	b.grant(t, "alex", true, next)
	wantEnable(t, b.open().Hello(startHello(false, 3)), 4)
}

func TestAdministratorRequestAboveEverySeenGeneration(t *testing.T) {
	b := newBook(t)
	// The helper's file names a high generation; the host service saw it in a hello.
	wantNothing(t, b.open().Hello(startHello(true, 41)))
	if gen := nextGen(t, b.open().Snapshot(), Grants{}); gen != 42 {
		t.Fatalf("next generation = %d, want 42", gen)
	}
}

func TestAdministratorRequestOff(t *testing.T) {
	b := newBook(t)
	b.grant(t, "alex", true, 1)
	wantEnable(t, b.open().Hello(startHello(false, 0)), 1)
	b.open().State("alex", true, 1)
	b.grant(t, "alex", false, 2)
	// The helper is on in its running process and reconnects after the restart of the host service.
	d := b.open().Hello(Hello{Op: OpHello, Enabled: true, Generation: 1, OSAccount: "alex", StoredOn: boolp(true)})
	if _, ok := d.Send.(Disable); !ok || d.Enabled {
		t.Fatalf("decision = %#v, want a disable and the mirror off", d)
	}
	if r := b.open().Snapshot().Accounts["alex"]; r.On {
		t.Fatalf("record = %+v, want off", r)
	}
}

func TestRemoteDisableCancelsAPendingRequest(t *testing.T) {
	b := newBook(t)
	// The administrator asked while no helper was connected; a client switched off before the
	// helper started.
	b.grant(t, "alex", true, 1)
	b.open().Disable(0)
	wantNothing(t, b.open().Hello(startHello(false, 0)))
	if r := b.open().Snapshot().Accounts["alex"]; r.On || r.Grant != 1 {
		t.Fatalf("record = %+v, want off with the request counted as applied", r)
	}
}

func TestNoGenerationAboveTheLargest(t *testing.T) {
	b := newBook(t)
	// A process of the account wrote the largest generation into the state file.
	wantNothing(t, b.open().Hello(startHello(true, math.MaxInt64)))
	if _, err := NextGrantGeneration(b.open().Snapshot(), Grants{}, "alex"); !errors.Is(err, ErrGenerationExhausted) {
		t.Fatalf("err = %v, want ErrGenerationExhausted", err)
	}
}

func TestReconnectAfterAMissedRemoteDisableIsSwitchedOff(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 4)
	// The helper lost its connection while on; the remote disable reaches only the record.
	b.open().Disable(4)
	d := b.open().Hello(Hello{Op: OpHello, Enabled: true, Generation: 4, OSAccount: "alex", StoredOn: boolp(true)})
	if _, ok := d.Send.(Disable); !ok || d.Enabled {
		t.Fatalf("decision = %#v, want a disable and the mirror off", d)
	}
	if r := b.open().Snapshot().Accounts["alex"]; r.On {
		t.Fatalf("record = %+v, want off", r)
	}
	// A click raises the generation and counts.
	b.open().State("alex", true, 5)
	if r := b.open().Snapshot().Accounts["alex"]; !r.On || r.Generation != 5 {
		t.Fatalf("record = %+v, want on at 5", r)
	}
}

func TestAnUnreadableRecordIsNeverOverwritten(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 2)
	want := mustRead(t, filepath.Join(b.dir, EnablementFile))
	fail := true
	e := NewEnablement(EnablementOptions{
		ReadRecord: func() ([]byte, error) {
			if fail {
				return nil, os.ErrPermission
			}
			return ReadFileOrEmpty(filepath.Join(b.dir, EnablementFile))
		},
		WriteRecord: func(p []byte) error { return os.WriteFile(filepath.Join(b.dir, EnablementFile), p, 0o600) },
	})
	wantNothing(t, e.Hello(startHello(false, 4)))
	if got := mustRead(t, filepath.Join(b.dir, EnablementFile)); string(got) != string(want) {
		t.Fatalf("record overwritten after a read error: %s", got)
	}
	fail = false
	wantEnable(t, e.Hello(startHello(true, 2)), 2)
}

func TestAccountNamesMatchWithoutCase(t *testing.T) {
	b := newBook(t)
	b.grant(t, "ALEX", true, 1)
	wantEnable(t, b.open().Hello(startHello(false, 0)), 1)
	if gen := nextGen(t, b.open().Snapshot(), Grants{}); gen != 2 {
		t.Fatalf("next generation = %d, want 2", gen)
	}
}

func TestALaterRequestInAnotherSpellingWins(t *testing.T) {
	b := newBook(t)
	b.grant(t, "Alex", true, 1)
	h := startHello(false, 0)
	h.OSAccount = "Alex"
	wantEnable(t, b.open().Hello(h), 1)
	b.open().State("Alex", true, 1)
	b.grant(t, "alex", false, 2)
	d := b.open().Hello(Hello{Op: OpHello, Enabled: true, Generation: 1, OSAccount: "Alex", StoredOn: boolp(true)})
	if _, ok := d.Send.(Disable); !ok || d.Enabled {
		t.Fatalf("decision = %#v, want a disable", d)
	}
}

func TestStaleRequestStaysUnappliedAlsoWithAStoredSwitchOn(t *testing.T) {
	b := newBook(t)
	b.grant(t, "alex", true, 3)
	wantNothing(t, b.open().Hello(startHello(true, 5)))
	if r := b.open().Snapshot().Accounts["alex"]; r.Grant != 0 {
		t.Fatalf("record = %+v, want the request unapplied", r)
	}
}

func TestRemoteDisableHoldsAcrossAnUnreadableRecord(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 4)
	failRecord := true
	e := NewEnablement(EnablementOptions{
		ReadRecord: func() ([]byte, error) {
			if failRecord {
				return nil, os.ErrPermission
			}
			return ReadFileOrEmpty(filepath.Join(b.dir, EnablementFile))
		},
		WriteRecord: func(p []byte) error { return os.WriteFile(filepath.Join(b.dir, EnablementFile), p, 0o600) },
		ReadGrants:  func() ([]byte, error) { return ReadFileOrEmpty(b.grants) },
	})
	e.Disable(4)
	failRecord = false
	wantNothing(t, e.Hello(startHello(true, 4)))
	if r := b.open().Snapshot().Accounts["alex"]; r.On {
		t.Fatalf("record = %+v, want off once it could be read", r)
	}
}

func TestAPendingRemoteDisableSwitchesOffAReconnect(t *testing.T) {
	b := newBook(t)
	b.open().State("alex", true, 4)
	e := NewEnablement(EnablementOptions{
		ReadRecord:  func() ([]byte, error) { return nil, os.ErrPermission },
		WriteRecord: func(p []byte) error { return os.WriteFile(filepath.Join(b.dir, EnablementFile), p, 0o600) },
	})
	e.Disable(4)
	// The helper process missed the disable and reconnects still on, the record still unreadable.
	d := e.Hello(Hello{Op: OpHello, Enabled: true, Generation: 4, OSAccount: "alex", StoredOn: boolp(true)})
	if _, ok := d.Send.(Disable); !ok || d.Enabled {
		t.Fatalf("decision = %#v, want a disable", d)
	}
	e.State("alex", true, 5)
	wantNothing(t, e.Hello(startHello(true, 5)))
}

func TestRemoteDisableHoldsAcrossAnUnreadableGrantsFile(t *testing.T) {
	b := newBook(t)
	b.grant(t, "alex", true, 5) // written before the disable
	failGrants := true
	e := NewEnablement(EnablementOptions{
		ReadRecord:  func() ([]byte, error) { return ReadFileOrEmpty(filepath.Join(b.dir, EnablementFile)) },
		WriteRecord: func(p []byte) error { return os.WriteFile(filepath.Join(b.dir, EnablementFile), p, 0o600) },
		ReadGrants: func() ([]byte, error) {
			if failGrants {
				return nil, os.ErrPermission
			}
			return ReadFileOrEmpty(b.grants)
		},
	})
	e.Disable(0)
	failGrants = false
	wantNothing(t, e.Hello(startHello(false, 0)))
}

func TestAnAdministratorsDisableHoldsForAProcessThatMissedIt(t *testing.T) {
	b := newBook(t)
	b.grant(t, "alex", true, 1)
	wantEnable(t, b.open().Hello(startHello(false, 0)), 1)
	b.open().State("alex", true, 1)
	b.grant(t, "alex", false, 2)
	on := Hello{Op: OpHello, Enabled: true, Generation: 1, OSAccount: "alex", StoredOn: boolp(true)}
	if _, ok := b.open().Hello(on).Send.(Disable); !ok {
		t.Fatal("want a disable at the revoke")
	}
	// The disable did not reach the helper; it reconnects still on.
	d := b.open().Hello(on)
	if _, ok := d.Send.(Disable); !ok || d.Enabled {
		t.Fatalf("decision = %#v, want a disable again", d)
	}
}

func TestRequestForAnotherAccountChangesNothing(t *testing.T) {
	b := newBook(t)
	b.grant(t, "sam", true, 1)
	wantNothing(t, b.open().Hello(startHello(false, 0)))
}

func TestMalformedFilesKeepEverythingOff(t *testing.T) {
	b := newBook(t)
	if err := os.WriteFile(filepath.Join(b.dir, EnablementFile), []byte(`{"v":2,"accounts":{"alex":{"on":true,"generation":1}}}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(b.grants, []byte(`{"v":1,"accounts":{"alex":{"enabled":true,"generation":0}}}`), 0o600); err != nil {
		t.Fatal(err)
	}
	wantNothing(t, b.open().Hello(startHello(true, 1)))
	if _, err := ParseGrants([]byte(`not json`)); err == nil {
		t.Fatal("a malformed grants file parsed")
	}
}

func TestGrantsFileIsReadableByEveryAccount(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("the mode bits apply to Unix; Windows inherits the ACL of the configuration folder")
	}
	b := newBook(t)
	b.grant(t, "alex", true, 1)
	fi, err := os.Stat(b.grants)
	if err != nil {
		t.Fatal(err)
	}
	if fi.Mode().Perm() != 0o644 {
		t.Fatalf("mode = %v, want 0644", fi.Mode().Perm())
	}
	var g Grants
	if err := json.Unmarshal(mustRead(t, b.grants), &g); err != nil || g.V != 1 || g.Accounts["alex"].Generation != 1 {
		t.Fatalf("grants file = %s", mustRead(t, b.grants))
	}
}

func TestGrantsPath(t *testing.T) {
	if p := GrantsPath("darwin", ""); p != "/Library/Application Support/bothy-host/computer-enable.json" {
		t.Fatal(p)
	}
	if p := GrantsPath("windows", `C:\Program Files`); p != `C:\Program Files\bothy-host\computer-enable.json` {
		t.Fatal(p)
	}
	if p := GrantsPath("linux", ""); p != "/etc/bothy-host/computer-enable.json" {
		t.Fatal(p)
	}
}

// The channel: the decision is taken before the mirror says enabled, and the op goes out right
// after hello.

func TestChannelRefusesSwitchOnFromAStateFile(t *testing.T) {
	r := newRig(t)
	h := hello()
	h.StoredOn = nil // an older helper that read {"enabled": true} from its file
	f := r.connect(h)
	f.waitOp(OpDisable)
	if st := r.h.State(); !st.Connected || st.Enabled {
		t.Fatalf("mirror = %+v, want connected and off", st)
	}
}

func TestChannelRestoresFromTheRecord(t *testing.T) {
	r := newRig(t)
	r.h.Enablement().State("alex", true, 3)
	h := hello()
	h.Enabled = false // a helper of this version after its start; its file says on
	f := r.connect(h)
	f.waitOp(OpEnable)
	if got := f.opsOf(OpEnable)[0].(*Enable); got.Generation != 3 {
		t.Fatalf("enable = %+v, want generation 3", got)
	}
	if r.h.State().Enabled {
		t.Fatal("the mirror is on before the helper answered")
	}
	on := true
	f.send(StateMsg{Op: OpState, Enabled: &on})
	r.waitState(func(s HelperState) bool { return s.Enabled })
}

func TestChannelRecordsTheClick(t *testing.T) {
	r := newRig(t)
	h := hello()
	h.Enabled, h.StoredOn = false, boolp(false)
	f := r.connect(h)
	r.waitState(func(s HelperState) bool { return s.Connected })
	on, gen := true, int64(4)
	f.send(StateMsg{Op: OpState, Enabled: &on, Generation: &gen})
	r.waitState(func(s HelperState) bool { return s.Enabled })
	deadline := testkit.Deadline()
	for time.Now().Before(deadline) {
		if rec := r.h.Enablement().Snapshot().Accounts["alex"]; rec.On && rec.Generation == 4 && rec.By == ByClick {
			return
		}
		time.Sleep(5 * time.Millisecond)
	}
	t.Fatalf("record = %+v, want on with generation 4 by click", r.h.Enablement().Snapshot().Accounts["alex"])
}

func TestRemoteDisableTurnsTheRecordOff(t *testing.T) {
	r := newRig(t)
	f := r.connect(hello())
	r.waitState(func(s HelperState) bool { return s.Enabled })
	r.m.Disable(t.Context(), control.ComputerDisable{Generation: 3})
	f.waitOp(OpDisable)
	if rec := r.h.Enablement().Snapshot().Accounts["alex"]; rec.On {
		t.Fatalf("record = %+v, want off", rec)
	}
}
