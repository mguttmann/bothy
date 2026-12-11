// SPDX-License-Identifier: Apache-2.0

package main

import (
	"bytes"
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"

	"github.com/OWNER/bothy/services/host/internal/buildinfo"
)

func TestRunFlags(t *testing.T) {
	var out, errOut bytes.Buffer
	if code := run(context.Background(), []string{"--version"}, func(string) string { return "" }, strings.NewReader(""), &out, &errOut); code != exitOK || strings.TrimSpace(out.String()) != buildinfo.Version {
		t.Errorf("--version: %d %q", code, out.String())
	}
	out.Reset()
	if code := run(context.Background(), []string{"--help"}, func(string) string { return "" }, strings.NewReader(""), &out, &errOut); code != exitOK || !strings.Contains(out.String(), "usage") {
		t.Errorf("--help: %d %q", code, out.String())
	}
	errOut.Reset()
	if code := run(context.Background(), []string{"serve"}, func(string) string { return "" }, strings.NewReader(""), &out, &errOut); code != exitUsage || !strings.Contains(errOut.String(), "usage") {
		t.Errorf("unknown argument: %d %q", code, errOut.String())
	}
}

func TestRunNeedsTheEnvironment(t *testing.T) {
	var out, errOut bytes.Buffer
	env := map[string]string{"BOTHY_COMPUTER_NONCE": "nonce-of-alex"}
	code := run(context.Background(), nil, func(k string) string { return env[k] }, strings.NewReader(""), &out, &errOut)
	if code != exitUsage || !strings.Contains(errOut.String(), "BOTHY_COMPUTER_DIR") || strings.Contains(errOut.String(), "nonce-of-alex") {
		t.Errorf("missing environment: %d %q", code, errOut.String())
	}
}

// TestRunServesStdio answers initialize and tools/list on stdin and ends at EOF with 0.
func TestRunServesStdio(t *testing.T) {
	dir := t.TempDir()
	env := map[string]string{
		"BOTHY_COMPUTER_DIR": dir, "BOTHY_COMPUTER_NONCE": "nonce-of-alex", "BOTHY_COMPUTER_TIMEOUT_MS": "1000",
		"BOTHY_COMPUTER_PINS": dir + "/pins.json", "BOTHY_COMPUTER_SERVER": "https://bothy.example.com",
	}
	in := strings.NewReader(`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}` + "\n" +
		`{"jsonrpc":"2.0","method":"notifications/initialized"}` + "\n" +
		`{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}` + "\n")
	var out, errOut bytes.Buffer
	if code := run(context.Background(), nil, func(k string) string { return env[k] }, in, &out, &errOut); code != exitOK {
		t.Fatalf("exit %d: %s", code, errOut.String())
	}
	lines := strings.Split(strings.TrimSpace(out.String()), "\n")
	if len(lines) != 2 {
		t.Fatalf("%d answer lines: %q", len(lines), out.String())
	}
	var init struct {
		Result struct {
			ProtocolVersion string `json:"protocolVersion"`
		} `json:"result"`
	}
	if err := json.Unmarshal([]byte(lines[0]), &init); err != nil || init.Result.ProtocolVersion != "2025-06-18" {
		t.Errorf("initialize answer %s", lines[0])
	}
	if !strings.Contains(lines[1], `"name":"batch"`) {
		t.Errorf("tools/list answer %s", lines[1])
	}
}

// TestRunWritesTheTimingLog: with BOTHY_COMPUTER_TIMING_LOG every tool call adds one line with the
// tool, the code and the duration to that file (mode 0600, appended), never an argument: no typed
// text, no key, no coordinate (27 10.5, 13.1, decisions.d/CU-speed-3.md).
func TestRunWritesTheTimingLog(t *testing.T) {
	dir := t.TempDir()
	logPath := filepath.Join(dir, "run.computer-timing.jsonl")
	if err := os.WriteFile(logPath, []byte(`{"earlier":"line"}`+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	env := map[string]string{
		"BOTHY_COMPUTER_DIR": dir, "BOTHY_COMPUTER_NONCE": "nonce-of-alex", "BOTHY_COMPUTER_TIMEOUT_MS": "1000",
		"BOTHY_COMPUTER_PINS": dir + "/pins.json", "BOTHY_COMPUTER_SERVER": "https://bothy.example.com",
		"BOTHY_COMPUTER_TIMING_LOG": logPath,
	}
	in := strings.NewReader(`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}` + "\n" +
		`{"jsonrpc":"2.0","method":"notifications/initialized"}` + "\n" +
		`{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"type","arguments":{"text":"secret words of alex"}}}` + "\n" +
		`{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"left_click","arguments":{"coordinate":[417,233]}}}` + "\n" +
		`{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"key","arguments":{"keys":"cmd+shift+q"}}}` + "\n")
	var out, errOut bytes.Buffer
	if code := run(context.Background(), nil, func(k string) string { return env[k] }, in, &out, &errOut); code != exitOK {
		t.Fatalf("exit %d: %s", code, errOut.String())
	}
	b, err := os.ReadFile(logPath)
	if err != nil {
		t.Fatal(err)
	}
	// The mode bits apply to Unix; on Windows the file inherits the ACL of its folder.
	if info, err := os.Stat(logPath); err != nil || (runtime.GOOS != "windows" && info.Mode().Perm() != 0o600) {
		t.Errorf("mode %v: %v", info.Mode(), err)
	}
	lines := strings.Split(strings.TrimSpace(string(b)), "\n")
	if len(lines) != 4 || lines[0] != `{"earlier":"line"}` {
		t.Fatalf("timing log %q", b)
	}
	for i, tool := range []string{"type", "left_click", "key"} {
		var l map[string]any
		if err := json.Unmarshal([]byte(lines[i+1]), &l); err != nil {
			t.Fatal(err)
		}
		if l["tool"] != tool || l["code"] != "no_session" || l["duration_ms"] == nil || l["time"] == nil || len(l) != 6 {
			t.Errorf("line %d: %v", i+1, l)
		}
	}
	for _, secret := range []string{"secret", "alex", "417", "233", "cmd+shift"} {
		if strings.Contains(string(b), secret) || strings.Contains(errOut.String(), secret) {
			t.Errorf("the logs carry %q", secret)
		}
	}
}

// TestRunWithoutTheTimingLogFolder: a timing log that cannot be opened costs only the file; the
// server still serves.
func TestRunWithoutTheTimingLogFolder(t *testing.T) {
	dir := t.TempDir()
	env := map[string]string{
		"BOTHY_COMPUTER_DIR": dir, "BOTHY_COMPUTER_NONCE": "nonce-of-alex", "BOTHY_COMPUTER_TIMEOUT_MS": "1000",
		"BOTHY_COMPUTER_PINS": dir + "/pins.json", "BOTHY_COMPUTER_SERVER": "https://bothy.example.com",
		"BOTHY_COMPUTER_TIMING_LOG": filepath.Join(dir, "missing", "timing.jsonl"),
	}
	in := strings.NewReader(`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}` + "\n")
	var out, errOut bytes.Buffer
	if code := run(context.Background(), nil, func(k string) string { return env[k] }, in, &out, &errOut); code != exitOK || !strings.Contains(out.String(), "protocolVersion") {
		t.Errorf("exit %d: %s %s", code, out.String(), errOut.String())
	}
}
