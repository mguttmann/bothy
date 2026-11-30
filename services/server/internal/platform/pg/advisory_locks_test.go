// SPDX-License-Identifier: Apache-2.0

package pg_test

import (
	"bufio"
	"context"
	"io/fs"
	"math"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"testing"

	"github.com/pressly/goose/v3/lock"

	"github.com/OWNER/bothy/services/server/internal/platform/pg/pgtest"
)

// serverRoot is services/server, seen from this package.
var serverRoot = filepath.Join("..", "..", "..")

// lockEntry is one row of the advisory lock register of 03 section 6.3.
type lockEntry struct {
	key, scheme, holder string
}

// readLockRegister returns the rows of "Advisory lock register" in 03 section 6.3.
func readLockRegister(t *testing.T) []lockEntry {
	t.Helper()
	f, err := os.Open(filepath.Join(serverRoot, "..", "..", "docs", "spec", "03-data-model.md")) // #nosec G304 -- a fixed file of the repository
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = f.Close() }()
	var out []lockEntry
	in := false
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := sc.Text()
		switch {
		case line == "#### Advisory lock register":
			in = true
		case in && strings.HasPrefix(line, "#"):
			return out
		case in && strings.HasPrefix(line, "| ") && !strings.HasPrefix(line, "| Key "):
			cells := strings.Split(strings.ReplaceAll(line, `\|`, "\x00"), "|")
			if len(cells) < 5 {
				t.Fatalf("register row %q has fewer than four cells", line)
			}
			cell := func(i int) string {
				return strings.Trim(strings.TrimSpace(strings.ReplaceAll(cells[i], "\x00", "|")), "`")
			}
			holder := cell(3)
			if i := strings.Index(holder, "`"); i >= 0 {
				holder = holder[:i] // "library `...` (`...`)" keeps its first word
			}
			out = append(out, lockEntry{key: cell(1), scheme: cell(2), holder: strings.TrimSpace(holder)})
		}
	}
	if err := sc.Err(); err != nil {
		t.Fatal(err)
	}
	return out
}

// lockCall matches the start of a call of an advisory lock function.
var lockCall = regexp.MustCompile(`pg_(?:try_)?advisory_(?:xact_)?(?:un)?lock(?:_shared)?\(`)

// goArg matches the Go argument of a lock statement with a placeholder.
var goArg = regexp.MustCompile(`\(\$1\)",\s*(\w+)\)`)

// lockSite is one call of an advisory lock function in the code.
type lockSite struct {
	file, key string
}

// lockSites returns every call of an advisory lock function in the code of services/server,
// tests and generated code excluded, with the key as the call passes it.
func lockSites(t *testing.T) []lockSite {
	t.Helper()
	var out []lockSite
	err := filepath.WalkDir(serverRoot, func(path string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		if strings.HasSuffix(path, "_test.go") || strings.HasSuffix(path, ".gen.go") ||
			!strings.HasSuffix(path, ".go") && !strings.HasSuffix(path, ".sql") {
			return nil
		}
		b, err := os.ReadFile(path) // #nosec G304 -- a file of the repository
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(serverRoot, path)
		if err != nil {
			return err
		}
		for line := range strings.SplitSeq(string(b), "\n") {
			trimmed := strings.TrimSpace(line)
			if strings.HasPrefix(trimmed, "//") || strings.HasPrefix(trimmed, "--") {
				continue
			}
			for _, loc := range lockCall.FindAllStringIndex(line, -1) {
				out = append(out, lockSite{file: filepath.ToSlash(rel), key: callArgs(t, line, loc[1])})
			}
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return out
}

// callArgs returns the arguments of the call whose opening parenthesis ends at start; a
// placeholder $1 is replaced by the Go argument that follows the statement.
func callArgs(t *testing.T, line string, start int) string {
	t.Helper()
	depth := 1
	for i := start; i < len(line); i++ {
		switch line[i] {
		case '(':
			depth++
		case ')':
			depth--
			if depth == 0 {
				args := line[start:i]
				if args == "$1" {
					if m := goArg.FindStringSubmatch(line); m != nil {
						return m[1]
					}
				}
				return args
			}
		}
	}
	t.Fatalf("call without its closing parenthesis on one line: %s", line)
	return ""
}

// goConst returns the value of the int64 constant name declared in file.
func goConst(t *testing.T, file, name string) int64 {
	t.Helper()
	b, err := os.ReadFile(filepath.Join(serverRoot, file)) // #nosec G304 -- a file of the repository
	if err != nil {
		t.Fatal(err)
	}
	m := regexp.MustCompile(`const ` + name + ` int64 = (0x[0-9a-f]+|\d+)`).FindSubmatch(b)
	if m == nil {
		t.Fatalf("%s declares no int64 constant %s", file, name)
	}
	v, err := strconv.ParseInt(string(m[1]), 0, 64)
	if err != nil {
		t.Fatal(err)
	}
	return v
}

// TestAdvisoryLockRegister (#1103) holds the advisory lock register of 03 section 6.3 against the
// code: every call site passes a registered key in its registered file, every registered key of
// the code has a call site, and no two fixed keys of the single-key space are equal.
func TestAdvisoryLockRegister(t *testing.T) {
	t.Parallel()
	reg := readLockRegister(t)
	if len(reg) == 0 {
		t.Fatal("03 section 6.3 has no advisory lock register")
	}
	used := map[lockEntry]bool{}
	for _, s := range lockSites(t) {
		found := false
		for _, e := range reg {
			if e.key == s.key && s.file == e.holder {
				used[e], found = true, true
			}
		}
		if !found {
			t.Errorf("%s takes the advisory lock %q, which the register of 03 section 6.3 does not list for this file", s.file, s.key)
		}
	}
	for _, e := range reg {
		if !used[e] && e.holder != "library" {
			t.Errorf("the register of 03 section 6.3 lists %q in %s, which takes no such lock", e.key, e.holder)
		}
	}

	// The fixed keys of the single-key space: the constants of the code, the key of goose and the
	// keys of hashtext over a fixed text.
	fixed := map[string]int64{
		"orderLockKey":       goConst(t, "internal/chat/adapters/postgres/repository.go", "orderLockKey"),
		"bootstrapLockID":    goConst(t, "internal/platform/pg/roles.go", "bootstrapLockID"),
		"migrateLockID":      goConst(t, "internal/platform/jobs/migrate.go", "migrateLockID"),
		"lock.DefaultLockID": lock.DefaultLockID,
	}
	db := pgtest.New(t)
	conn := db.SuperConn(t)
	hashtext := regexp.MustCompile(`^hashtext\('([^']+)'\)$`)
	for _, e := range reg {
		m := hashtext.FindStringSubmatch(e.key)
		if m == nil {
			continue
		}
		var v int32
		if err := conn.QueryRow(context.Background(), "SELECT hashtext($1)", m[1]).Scan(&v); err != nil {
			t.Fatal(err)
		}
		fixed[e.key] = int64(v)
	}
	seen := map[int64]string{}
	for name, v := range fixed {
		if other, ok := seen[v]; ok {
			t.Errorf("the advisory lock keys %s and %s are both %d", name, other, v)
		}
		seen[v] = name
	}
	for _, name := range []string{"orderLockKey", "bootstrapLockID", "migrateLockID", "lock.DefaultLockID"} {
		if v := fixed[name]; v >= math.MinInt32 && v <= math.MaxInt32 {
			t.Errorf("%s = %d lies in the range of the 32-bit hashtext keys", name, v)
		}
	}
}
