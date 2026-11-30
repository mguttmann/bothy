// SPDX-License-Identifier: Apache-2.0

package pg

import (
	"context"
	"errors"
	"io/fs"
	"strings"
	"testing"
	"testing/fstest"

	"github.com/jackc/pgx/v5"
)

// TestStatementCache (#1361): a statement is redacted and parsed once and then served from the
// cache with the same result; the cache never holds more than pgxCacheCapacity texts.
func TestStatementCache(t *testing.T) {
	t.Parallel()
	c := &statementCache{m: map[string]statementInfo{}}
	sql := "ALTER ROLE x PASSWORD 'secret-EXAMPLE'"
	first := c.info(sql)
	if strings.Contains(first.text, "secret-EXAMPLE") || first.op != "ALTER" && first.op != "other" {
		t.Fatalf("info = %+v, want the redacted text and the closed operation", first)
	}
	if again := c.info(sql); again != first {
		t.Fatalf("second info = %+v, want %+v", again, first)
	}
	for i := range 2 * pgxCacheCapacity {
		c.info("SELECT " + strings.Repeat("x", i+1) + " FROM instance")
		if n := len(c.m); n > pgxCacheCapacity {
			t.Fatalf("cache holds %d texts, more than %d", n, pgxCacheCapacity)
		}
	}
	if si := c.info("SELECT * FROM instance"); si.op != "SELECT" || si.table != "instance" {
		t.Fatalf("info after a full cache = %+v", si)
	}
}

// failingFS fails every read.
type failingFS struct{}

func (failingFS) Open(string) (fs.File, error) { return nil, errors.New("read failed") }

// TestTableNamesFrom (#1369): a read error or migrations without a table are an error, never a
// silently empty set; the embedded migrations give tables.
func TestTableNamesFrom(t *testing.T) {
	t.Parallel()
	if _, err := tableNamesFrom(failingFS{}); err == nil {
		t.Error("a read error gave no error")
	}
	if _, err := tableNamesFrom(fstest.MapFS{"0001_x.sql": {Data: []byte("SELECT 1;")}}); err == nil {
		t.Error("migrations without a table gave no error")
	}
	got, err := tableNamesFrom(fstest.MapFS{"0001_x.sql": {Data: []byte("CREATE TABLE b (x int); CREATE TABLE IF NOT EXISTS public.a (y int); CREATE TABLE b2 (z int);")}})
	if err != nil || strings.Join(got, ",") != "a,b,b2" {
		t.Errorf("tableNamesFrom = %v, %v; want a,b,b2", got, err)
	}
	if names, err := tableNames(); err != nil || len(names) == 0 {
		t.Errorf("tables of the embedded migrations = %v, %v", names, err)
	}
}

// BenchmarkTraceQueryStart measures the tracer's work at the start of a query (#1361): with the
// statement cache, a repeated statement is neither redacted nor parsed again.
func BenchmarkTraceQueryStart(b *testing.B) {
	tr := newTracer()
	ctx := context.Background()
	data := pgx.TraceQueryStartData{SQL: "-- name: GetMessage :one\nSELECT id, chat_id, body FROM messages WHERE id = $1 AND deleted_at IS NULL"}
	b.ReportAllocs()
	for b.Loop() {
		tr.TraceQueryStart(ctx, nil, data)
	}
}
