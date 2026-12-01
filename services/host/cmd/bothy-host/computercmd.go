// SPDX-License-Identifier: Apache-2.0

package main

import (
	"context"
	"fmt"
	"io"
	"strings"
	"unicode"
	"unicode/utf8"

	"github.com/OWNER/bothy/services/host/internal/computer"
	"github.com/OWNER/bothy/services/host/internal/install"
	"github.com/OWNER/bothy/services/host/internal/state"
)

// computerGrantsPath returns the path of the administrator's grants file; tests replace it.
var computerGrantsPath = func() string { return computer.GrantsPath(sys.goos, sys.getenv("ProgramFiles")) }

// accountNameMax bounds the operating system account name of computer enable.
const accountNameMax = 256

// validAccountName accepts an operating system account name as the helper reports it in hello
// (os_account): printable, without a path separator or a quote, at most accountNameMax runes.
func validAccountName(s string) bool {
	if s == "" || s == "." || s == ".." || utf8.RuneCountInString(s) > accountNameMax || strings.TrimSpace(s) != s {
		return false
	}
	for _, r := range s {
		if !unicode.IsPrint(r) || strings.ContainsRune(`/\"`, r) {
			return false
		}
	}
	return true
}

// setGrant puts the request for account into g; an older request under another spelling of the
// account goes, so one spelling per account stays (FIX-CU-ENABLE-PROOF).
func setGrant(g computer.Grants, account string, req computer.Grant) {
	for name := range g.Accounts {
		if strings.EqualFold(name, account) {
			delete(g.Accounts, name)
		}
	}
	g.Accounts[account] = req
}

// cmdComputer is "computer enable --account <name>" and "computer disable --account <name>"
// (decisions.d/FIX-CU-ENABLE-PROOF.md): the administrator's way to switch computer control on or
// off for an account on a machine nobody sits at. It writes the request into the grants file next
// to the configuration file, which only an administrator can write, and restarts the host service;
// the host service applies the request when the helper of that account connects, and the helper
// checks the same file before it obeys. The host service logs the request
// (computer_enablement_granted or computer_enablement_revoked), and the server sees the switch in
// the reported computer object and audits the change with host.connect.
func cmdComputer(ctx context.Context, args []string, stdout, stderr io.Writer) int {
	usage := func() int {
		_, _ = fmt.Fprintln(stderr, "usage: bothy-host computer enable|disable --account <name> [--config <file>]")
		return exitUsage
	}
	if len(args) == 0 || (args[0] != "enable" && args[0] != "disable") {
		return usage()
	}
	verb := args[0]
	fl := newFlags("computer "+verb, stderr)
	cfgPath := fl.String("config", "", "path of the configuration file")
	account := fl.String("account", "", "operating system account the helper runs in")
	if err := fl.Parse(args[1:]); err != nil || fl.NArg() != 0 {
		return usage()
	}
	if !validAccountName(*account) {
		_, _ = fmt.Fprintln(stderr, "bothy-host computer: --account needs the name of an operating system account")
		return exitUsage
	}
	if !sys.isAdmin() {
		return adminRequired(stderr, "computer")
	}
	c, err := sys.loadConfig(*cfgPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: %v\n", err)
		return exitUsage
	}
	if !c.ComputerUse {
		_, _ = fmt.Fprintln(stderr, "bothy-host computer: host_service.computer_use is off on this host")
		return exitUsage
	}
	rec, err := computer.ReadFileOrEmpty(state.Open(c.StateDir, sys.protector).File(computer.EnablementFile))
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: %v\n", err)
		return exitFailed
	}
	record, _ := computer.ParseRecord(rec) // a damaged record counts as empty; the generation still rises
	path := computerGrantsPath()
	raw, err := computer.ReadFileOrEmpty(path)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: %v\n", err)
		return exitFailed
	}
	grants, _ := computer.ParseGrants(raw) // a damaged file is replaced
	gen, err := computer.NextGrantGeneration(record, grants, *account)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: %v\n", err)
		return exitFailed
	}
	setGrant(grants, *account, computer.Grant{Enabled: verb == "enable", Generation: gen})
	if err := computer.WriteGrantsFile(path, grants); err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: %v\n", err)
		return exitFailed
	}
	steps, err := install.Restart(install.Target{GOOS: sys.goos})
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: %v\n", err)
		return exitUsage
	}
	if code := applyOrFail(ctx, stderr, "computer", steps); code != 0 {
		_, _ = fmt.Fprintf(stderr, "bothy-host computer: the request for %s with generation %d is saved and applies when the host service starts next\n", *account, gen)
		return code
	}
	_, _ = fmt.Fprintf(stdout, "computer %s: request for %s with generation %d saved; the host service restarted and evaluates it when the helper of %s connects (the log line computer_enablement_grant_stale means: run this command again)\n",
		verb, *account, gen, *account)
	return exitOK
}
