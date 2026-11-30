// SPDX-License-Identifier: Apache-2.0

package computer

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"math"
	"os"
	"path/filepath"
	"strings"
	"sync"

	"github.com/OWNER/bothy/services/host/internal/hostos"
)

// The enablement record of the host service (docs/spec/27-computer-use.md section 4,
// decisions.d/FIX-CU-ENABLE-PROOF.md): the helper starts with its switch off and switches on only
// after a click of the person or by the op enable of the host service, which the host service
// sends only from this record. The record lives in the state folder of the host service, which
// only the service user and an administrator can write, so a process of the console user cannot
// make it say on. The administrator's requests (bothy-host computer enable|disable) live in the
// grants file next to the configuration file, which only an administrator can write and every
// account can read; the helper reads it too before it obeys an enable of the administrator.

// File names of the enablement.
const (
	// EnablementFile is the record in the host service's state folder.
	EnablementFile = "computer-enablement.json"
	// GrantsFileName is the administrator's requests next to the configuration file.
	GrantsFileName = "computer-enable.json"
)

// Values of AccountRecord.By.
const (
	ByClick = "click"
	ByAdmin = "admin"
)

// Log codes of the enablement record.
const (
	LogEnablementRecorded    = "computer_enablement_recorded"
	LogEnablementGranted     = "computer_enablement_granted"
	LogEnablementRevoked     = "computer_enablement_revoked"
	LogEnablementRestored    = "computer_enablement_restored"
	LogEnablementUnconfirmed = "computer_enablement_unconfirmed"
	LogEnablementGrantStale  = "computer_enablement_grant_stale"
	LogEnablementNotSaved    = "computer_enablement_not_saved"
	msgEnablement            = "computer enablement"
	attrAccount              = "os_user"
	attrGeneration           = "generation"
	attrBy                   = "by"
)

// AccountRecord is the record of one operating system account.
type AccountRecord struct {
	// On is the switch as the host service last confirmed it.
	On bool `json:"on"`
	// Generation is the generation of that state.
	Generation int64 `json:"generation"`
	// By says what switched on: click or admin; empty while off.
	By string `json:"by,omitempty"`
	// Seen is the highest generation any message of the helper or a disable named, so a request of
	// the administrator gets a higher one.
	Seen int64 `json:"seen,omitempty"`
	// Grant is the generation of the last request of the administrator applied.
	Grant int64 `json:"grant,omitempty"`
	// Disabled is the generation of the last remote disable: a helper process that missed it and
	// reports a switch-on at that generation or below is switched off, not recorded.
	Disabled int64 `json:"disabled,omitempty"`
}

// Record is the content of EnablementFile.
type Record struct {
	V        int                      `json:"v"`
	Accounts map[string]AccountRecord `json:"accounts"`
}

// Grant is one request of the administrator: switch on (Enabled) or off, with its generation.
type Grant struct {
	Enabled    bool  `json:"enabled"`
	Generation int64 `json:"generation"`
}

// Grants is the content of the grants file.
type Grants struct {
	V        int              `json:"v"`
	Accounts map[string]Grant `json:"accounts"`
}

// ErrEnablementFile is a record or grants file that is not of the version or shape this build
// writes.
var ErrEnablementFile = errors.New("computer: enablement file malformed")

// ParseRecord reads a record; empty input is the empty record.
func ParseRecord(b []byte) (Record, error) {
	r := Record{V: 1, Accounts: map[string]AccountRecord{}}
	if len(b) == 0 {
		return r, nil
	}
	if err := json.Unmarshal(b, &r); err != nil || r.V != 1 {
		return Record{V: 1, Accounts: map[string]AccountRecord{}}, ErrEnablementFile
	}
	if r.Accounts == nil {
		r.Accounts = map[string]AccountRecord{}
	}
	return r, nil
}

// ParseGrants reads a grants file; empty input has no request. Entries with a generation below 1
// are dropped.
func ParseGrants(b []byte) (Grants, error) {
	g := Grants{V: 1, Accounts: map[string]Grant{}}
	if len(b) == 0 {
		return g, nil
	}
	if err := json.Unmarshal(b, &g); err != nil || g.V != 1 {
		return Grants{V: 1, Accounts: map[string]Grant{}}, ErrEnablementFile
	}
	if g.Accounts == nil {
		g.Accounts = map[string]Grant{}
	}
	for name, e := range g.Accounts {
		if e.Generation < 1 {
			delete(g.Accounts, name)
		}
	}
	return g, nil
}

// ErrGenerationExhausted is a generation that cannot be raised any more: a helper reported the
// largest one (its state file can say anything).
var ErrGenerationExhausted = errors.New("computer: no higher enablement generation is left")

// NextGrantGeneration returns the generation of a new request of the administrator for account: one
// above every generation the record and the earlier request know. Errors: ErrGenerationExhausted.
func NextGrantGeneration(r Record, g Grants, account string) (int64, error) {
	top := int64(0)
	for name, a := range r.Accounts {
		if strings.EqualFold(name, account) {
			top = max(top, a.Generation, a.Seen, a.Grant, a.Disabled)
		}
	}
	if req, ok := LookupGrant(g, account); ok {
		top = max(top, req.Generation)
	}
	if top == math.MaxInt64 {
		return 0, ErrGenerationExhausted
	}
	return top + 1, nil
}

// LookupGrant returns the request for account; account names match without regard to case, as
// Windows treats them (the helper reports its own spelling). Of several spellings the highest
// generation counts.
func LookupGrant(g Grants, account string) (Grant, bool) {
	var out Grant
	found := false
	for name, v := range g.Accounts {
		if strings.EqualFold(name, account) && (!found || v.Generation > out.Generation) {
			out, found = v, true
		}
	}
	return out, found
}

// GrantsPath returns the path of the grants file of goos: next to the configuration file of
// config.DefaultPath (macOS /Library/Application Support/bothy-host, Windows
// %ProgramFiles%\bothy-host, Linux /etc/bothy-host). The helpers read the same fixed path.
func GrantsPath(goos, programFiles string) string {
	switch goos {
	case hostos.Darwin:
		return "/Library/Application Support/bothy-host/" + GrantsFileName
	case hostos.Windows:
		return programFiles + `\bothy-host\` + GrantsFileName
	}
	return "/etc/bothy-host/" + GrantsFileName
}

// ReadFileOrEmpty reads path; a missing file reads as empty.
func ReadFileOrEmpty(path string) ([]byte, error) {
	b, err := os.ReadFile(path) //nolint:gosec // G304: a fixed path of the host service
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	return b, err
}

// WriteGrantsFile replaces the grants file at path atomically, readable by every account (the
// helper runs as the console user) and writable only by its owner, the administrator.
func WriteGrantsFile(path string, g Grants) error {
	b, err := json.Marshal(g)
	if err != nil {
		return err
	}
	dir := filepath.Dir(path)
	f, err := os.CreateTemp(dir, "."+GrantsFileName+"-*.tmp")
	if err != nil {
		return fmt.Errorf("computer grants: %w", err)
	}
	tmp := f.Name()
	ok := false
	defer func() {
		if !ok {
			_ = os.Remove(tmp)
		}
	}()
	if err := f.Chmod(0o644); err != nil {
		_ = f.Close()
		return fmt.Errorf("computer grants: %w", err)
	}
	if _, err := f.Write(append(b, '\n')); err != nil {
		_ = f.Close()
		return fmt.Errorf("computer grants: %w", err)
	}
	if err := f.Sync(); err != nil {
		_ = f.Close()
		return fmt.Errorf("computer grants: %w", err)
	}
	if err := f.Close(); err != nil {
		return fmt.Errorf("computer grants: %w", err)
	}
	if err := os.Rename(tmp, path); err != nil {
		return fmt.Errorf("computer grants: %w", err)
	}
	ok = true
	return nil
}

// EnablementOptions configures NewEnablement.
type EnablementOptions struct {
	// ReadRecord and WriteRecord access EnablementFile in the state folder; a missing file reads as
	// empty.
	ReadRecord  func() ([]byte, error)
	WriteRecord func([]byte) error
	// ReadGrants reads the grants file; a missing file reads as empty.
	ReadGrants func() ([]byte, error)
	// Log receives codes, the account and generations; nil discards.
	Log *slog.Logger
}

// Enablement is the host service's record of the helper's switch. It is safe for concurrent use.
type Enablement struct {
	o   EnablementOptions
	log *slog.Logger

	mu     sync.Mutex
	rec    Record
	loaded bool
	// dirty is a change in memory whose save failed or had to wait for a readable file.
	dirty bool
	// pendingDisable is the generation of a remote disable that could not be applied to the
	// record or to the grants file because one of them could not be read; it is applied at the
	// next use that can read both, before any decision.
	pendingDisable int64
	pendingSet     bool
}

// NewEnablement returns the record of o; it reads the file at the first use.
func NewEnablement(o EnablementOptions) *Enablement {
	log := o.Log
	if log == nil {
		log = slog.New(slog.DiscardHandler)
	}
	return &Enablement{o: o, log: log}
}

// HelloDecision is what the host service does with a hello: the enablement the mirror takes, and
// at most one message to send to the helper right after the hello (Enable or Disable).
type HelloDecision struct {
	Enabled bool
	Send    any
}

// load reads the record once; a file that cannot be read or parsed counts as empty, which only
// keeps switches off.
func (e *Enablement) load() {
	if e.loaded {
		return
	}
	if e.rec.Accounts == nil {
		e.rec = Record{V: 1, Accounts: map[string]AccountRecord{}}
	}
	if e.o.ReadRecord == nil {
		e.loaded = true
		return
	}
	b, err := e.o.ReadRecord()
	if err != nil {
		// Fail closed: decide on what is in memory (nothing restores from it), never write it over
		// the file, and read again at the next use.
		e.log.LogAttrs(context.Background(), slog.LevelWarn, LogEnablementNotSaved, slog.String(attrCode, LogEnablementNotSaved))
		return
	}
	rec, err := ParseRecord(b)
	if err != nil {
		e.log.LogAttrs(context.Background(), slog.LevelWarn, LogEnablementNotSaved, slog.String(attrCode, LogEnablementNotSaved))
	}
	e.rec, e.loaded = rec, true
}

// grant returns the request of the administrator for account, if any.
func (e *Enablement) grant(account string) (Grant, bool) {
	if e.o.ReadGrants == nil {
		return Grant{}, false
	}
	b, err := e.o.ReadGrants()
	if err != nil {
		return Grant{}, false
	}
	g, err := ParseGrants(b)
	if err != nil {
		return Grant{}, false
	}
	return LookupGrant(g, account)
}

// key returns the record's spelling of account: an existing entry that matches without regard to
// case, else account itself. The caller holds e.mu.
func (e *Enablement) key(account string) string {
	if _, ok := e.rec.Accounts[account]; ok {
		return account
	}
	for name := range e.rec.Accounts {
		if strings.EqualFold(name, account) {
			return name
		}
	}
	return account
}

// save writes the record; a failure is logged and the record in memory stays.
func (e *Enablement) save() {
	if e.o.WriteRecord == nil || !e.loaded {
		e.dirty = e.o.WriteRecord != nil
		return
	}
	b, err := json.Marshal(e.rec)
	if err == nil {
		err = e.o.WriteRecord(b)
	}
	e.dirty = err != nil
	if err != nil {
		e.log.LogAttrs(context.Background(), slog.LevelError, LogEnablementNotSaved, slog.String(attrCode, LogEnablementNotSaved))
	}
}

// retry writes a record whose last save failed; every use of the record calls it first.
func (e *Enablement) retry() {
	if e.dirty {
		e.save()
	}
}

func (e *Enablement) logEvent(code, account string, gen int64, by string) {
	attrs := []slog.Attr{slog.String(attrCode, code), slog.String(attrAccount, account), slog.Int64(attrGeneration, gen)}
	if by != "" {
		attrs = append(attrs, slog.String(attrBy, by))
	}
	e.log.LogAttrs(context.Background(), slog.LevelInfo, msgEnablement, attrs...)
}

// Hello decides on the hello of a trusted helper (section 4 item 1 of 27):
//
//   - a new request of the administrator for the account is applied first: on with its
//     generation, or off;
//   - a helper of this version (it sends stored_on) that says enabled switched on in its running
//     process, by a click or an earlier enable: the record takes it;
//   - an older helper that says enabled read its state file at start: that counts only when the
//     record says on with the same generation, otherwise the helper gets a disable;
//   - a helper that is off gets an enable with the record's generation when the record says on and
//     either its own state file says on (stored_on) or the administrator's request was just
//     applied; when its own file says off, the person switched off while the host service did not
//     hear it, and the record goes off;
//   - a helper whose file says on without a record that says on is logged as unconfirmed: it stays
//     off until a click or `bothy-host computer enable`.
func (e *Enablement) Hello(h Hello) HelloDecision {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.load()
	e.retry()
	e.applyPendingDisable()
	if e.pendingSet {
		// A remote disable waits for a readable record or grants file: nothing is on until then.
		var d HelloDecision
		if h.Enabled {
			d.Send = Disable{Op: OpDisable, Generation: h.Generation}
		}
		return d
	}
	account := e.key(h.OSAccount)
	before := e.rec.Accounts[account]
	r := before
	r.Seen = max(r.Seen, h.Generation)
	granted, revoked := e.applyGrant(account, &r, h)
	d := e.decide(account, &r, h, granted, revoked)
	if r != before {
		e.rec.Accounts[account] = r
		e.save()
	}
	return d
}

// applyGrant applies a request of the administrator for account that is newer than the last one
// applied; it reports whether it switched on or off. A request to switch on whose generation is not
// above the generation of a helper that is off and whose file says off would be refused by the
// helper (FIX-CU-ENABLE-PROOF/1); it is left unapplied and logged, and the generation the hello
// named is in the record, so the next `bothy-host computer enable` picks a higher one.
func (e *Enablement) applyGrant(account string, r *AccountRecord, h Hello) (granted, revoked bool) {
	g, ok := e.grant(account)
	if !ok || g.Generation <= r.Grant {
		return false, false
	}
	if g.Enabled && !h.Enabled && g.Generation <= h.Generation {
		e.logEvent(LogEnablementGrantStale, account, h.Generation, ByAdmin)
		return false, false
	}
	helloGen := h.Generation
	r.Grant = g.Generation
	r.Seen = max(r.Seen, g.Generation)
	if g.Enabled {
		r.On, r.Generation, r.By = true, g.Generation, ByAdmin
		e.logEvent(LogEnablementGranted, account, g.Generation, ByAdmin)
		return true, false
	}
	r.On, r.By = false, ""
	r.Generation = max(r.Generation, helloGen)
	// Like a remote disable: a process that does not get the disable and reconnects on is
	// switched off again.
	r.Disabled = max(r.Disabled, r.Generation)
	e.logEvent(LogEnablementRevoked, account, r.Generation, ByAdmin)
	return false, true
}

// decide is the rest of Hello once a request is applied.
func (e *Enablement) decide(account string, r *AccountRecord, h Hello, granted, revoked bool) HelloDecision {
	current := h.StoredOn != nil
	storedOn := current && *h.StoredOn
	var d HelloDecision
	switch {
	case h.Enabled && !current:
		// An older helper read its state file at start, which any process of the account can write.
		if r.On && r.Generation == h.Generation {
			d.Enabled = true
		} else {
			d.Send = Disable{Op: OpDisable, Generation: h.Generation}
			e.logEvent(LogEnablementUnconfirmed, account, h.Generation, "")
		}
	case h.Enabled && revoked:
		d.Send = Disable{Op: OpDisable, Generation: h.Generation}
	case h.Enabled && !granted && r.Disabled > 0 && h.Generation <= r.Disabled:
		// A process that missed a remote disable reconnects still on: the disable holds.
		d.Send = Disable{Op: OpDisable, Generation: h.Generation}
		e.logEvent(LogEnablementUnconfirmed, account, h.Generation, "")
	case h.Enabled:
		e.enabledInProcess(account, r, h.Generation, granted)
		d.Enabled = true
	case r.On && current && granted:
		d.Send = Enable{Op: OpEnable, Generation: r.Generation}
	case r.On && current && storedOn:
		// A restore never lowers the helper's generation (its file can be ahead of the record
		// after a click the host service did not hear).
		r.Generation = max(r.Generation, h.Generation)
		d.Send = Enable{Op: OpEnable, Generation: r.Generation}
		e.logEvent(LogEnablementRestored, account, r.Generation, r.By)
	case r.On && current:
		// The helper's own file says off: the person switched off while the host service did not hear.
		r.On, r.By = false, ""
		r.Generation = max(r.Generation, h.Generation)
		e.logEvent(LogEnablementRecorded, account, r.Generation, "")
	case storedOn:
		e.logEvent(LogEnablementUnconfirmed, account, h.Generation, "")
	}
	return d
}

// enabledInProcess records a helper of this version that says enabled: it switched on in its
// running process, by a click or an earlier enable.
func (e *Enablement) enabledInProcess(account string, r *AccountRecord, gen int64, granted bool) {
	switch {
	case granted:
		// Already on in its process: the request holds, at the helper's generation.
		r.Generation = gen
	case !r.On || r.Generation != gen:
		r.On, r.Generation, r.By = true, gen, ByClick
		e.logEvent(LogEnablementRecorded, account, gen, ByClick)
	}
}

// State takes a change of the switch the helper reported while connected: on is a click of the
// person (or the helper's answer to an enable, which keeps who switched on), off any switch-off.
func (e *Enablement) State(account string, enabled bool, gen int64) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.load()
	e.retry()
	e.applyPendingDisable()
	if e.pendingSet && enabled {
		return // a remote disable waits; no switch-on is recorded before it applies
	}
	account = e.key(account)
	before := e.rec.Accounts[account]
	r := before
	r.Seen = max(r.Seen, gen)
	switch {
	case enabled && r.Disabled > 0 && gen <= r.Disabled && (!r.On || r.Generation != gen):
		// A switch-on at a remotely disabled generation is no click (a click raises it).
	case enabled && (!r.On || r.Generation != gen):
		r.On, r.Generation, r.By = true, gen, ByClick
		e.logEvent(LogEnablementRecorded, account, gen, ByClick)
	case !enabled && r.On:
		r.On, r.Generation, r.By = false, gen, ""
		e.logEvent(LogEnablementRecorded, account, gen, "")
	}
	if r != before {
		e.rec.Accounts[account] = r
		e.save()
	}
}

// Disable takes a disable of the server (27 4 item 4): every account of the record goes off, also
// while no helper is connected, so a later start of the helper is not switched on again; a request
// of the administrator written before it counts as applied, so it cannot switch on afterwards.
func (e *Enablement) Disable(gen int64) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.load()
	e.retry()
	e.pendingDisable, e.pendingSet = max(e.pendingDisable, gen), true
	e.applyPendingDisable()
}

// applyPendingDisable applies a remote disable once the record and the grants file can be read;
// until then it stays pending and keeps every switch off in the decisions. The caller holds e.mu
// and has called load.
func (e *Enablement) applyPendingDisable() {
	if !e.pendingSet {
		return
	}
	gen := e.pendingDisable
	consumed, ok := e.consumeGrants()
	if !e.loaded || !ok {
		// Keep it pending and off in memory: nothing restores while a disable waits.
		for name, r := range e.rec.Accounts {
			r.On, r.By = false, ""
			r.Disabled = max(r.Disabled, gen)
			e.rec.Accounts[name] = r
		}
		return
	}
	changed := consumed
	for name, r := range e.rec.Accounts {
		before := r
		r.Seen = max(r.Seen, gen)
		r.Disabled = max(r.Disabled, gen, r.Generation)
		if r.On {
			r.On, r.By = false, ""
			r.Generation = max(r.Generation, gen)
		}
		if r != before {
			e.rec.Accounts[name] = r
			changed = true
		}
	}
	e.pendingDisable, e.pendingSet = 0, false
	if changed {
		e.save()
	}
}

// consumeGrants counts every request of the administrator in the grants file as applied; it
// reports whether the record changed and whether the grants file could be read (a missing file
// counts as read). The caller holds e.mu.
func (e *Enablement) consumeGrants() (bool, bool) {
	if e.o.ReadGrants == nil {
		return false, true
	}
	b, err := e.o.ReadGrants()
	if err != nil {
		return false, false
	}
	g, err := ParseGrants(b)
	if err != nil {
		return false, true
	}
	changed := false
	for spelled, req := range g.Accounts {
		name := e.key(spelled)
		if r := e.rec.Accounts[name]; req.Generation > r.Grant {
			r.Grant = req.Generation
			r.Seen = max(r.Seen, req.Generation)
			e.rec.Accounts[name] = r
			changed = true
		}
	}
	return changed, true
}

// Snapshot returns a copy of the record, for tests and the command line.
func (e *Enablement) Snapshot() Record {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.load()
	out := Record{V: 1, Accounts: map[string]AccountRecord{}}
	for k, v := range e.rec.Accounts {
		out.Accounts[k] = v
	}
	return out
}
