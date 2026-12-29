// SPDX-License-Identifier: Apache-2.0

package main

import (
	"bytes"
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/OWNER/bothy/services/server/internal/platform/config"
	statsdomain "github.com/OWNER/bothy/services/server/internal/stats/domain"
	"github.com/OWNER/bothy/services/server/internal/wire"
)

// runConfig runs "bothy config <args>" against schema with env and returns exit code, stdout and
// stderr.
func runConfig(t *testing.T, schema func() (*config.Schema, error), env []string, args ...string) (int, string, string) {
	t.Helper()
	if s, err := schema(); err == nil && slices.ContainsFunc(s.Keys(), func(k config.Key) bool { return k.Name == "server.public_url" }) {
		env = withPublicURL(env)
	}
	var stdout, stderr bytes.Buffer
	code := configCommand(t.Context(), args, env, schema, &stdout, &stderr)
	return code, stdout.String(), stderr.String()
}

// secretSchema is the test schema of the brief: a reference key whose default names an env
// variable, next to the role.
func secretSchema() (*config.Schema, error) {
	return config.NewSchema([]config.Key{
		{Name: "server.role", Kind: config.KindEnum, Default: "all", Enum: []string{"api", "worker", "all"}, Doc: "Role.", Chapter: "16-operations.md"},
		{Name: "database.password_ref", Kind: config.KindSecretRef, Default: "env:BOTHY_SECRET_TEST", Doc: "Password reference.", Chapter: "16-operations.md"},
		{Name: "database.name", Kind: config.KindString, Default: "bothy", Doc: "Database name.", Chapter: "16-operations.md"},
	})
}

// offsiteWarning is what config check prints on stderr while backup.offsite.target is empty
// (docs/spec/16-operations.md 8.1): the backups stay on the host.
const offsiteWarning = "warning: backup.offsite.target is empty: local backup only (16-operations.md 8.1)\n"

func TestConfigCheckOK(t *testing.T) {
	t.Parallel()
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, []string{"PATH=/usr/bin"}, "check")
	if code != 0 || stdout != "configuration ok\n" || stderr != offsiteWarning+retentionContentWarning {
		t.Fatalf("exit %d, stdout %q, stderr %q; want 0, %q, %q", code, stdout, stderr, "configuration ok\n", offsiteWarning+retentionContentWarning)
	}

	// Registered in the command table: the same through run.
	var out, errOut bytes.Buffer
	if code := run(context.Background(), []string{"config", "check", "--role", "worker"}, withPublicURL(nil), &out, &errOut); code != 0 || out.String() != "configuration ok\n" {
		t.Fatalf("run config check: exit %d, stdout %q, stderr %q", code, out.String(), errOut.String())
	}
}

// TestConfigCheckRefusesShutdownBudgetsAboveTotal: config check fails when the stop step budgets
// of the role exceed shutdown.total_timeout, the sum bothy serve refuses at its start with exit
// code 2; the role decides which budgets count (srv-wire-12).
func TestConfigCheckRefusesShutdownBudgetsAboveTotal(t *testing.T) {
	t.Parallel()
	// api: drain 30s, HTTP 30s, telemetry 5s and twice 2s for the database flushes.
	env := []string{"BOTHY_SHUTDOWN__DRAIN_DELAY=30s", "BOTHY_SHUTDOWN__HTTP_GRACE=30s", "BOTHY_SHUTDOWN__TOTAL_TIMEOUT=60s", reasonEnv}
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, env, "check", "--role", "api")
	if code != 1 || stdout != "" || !strings.Contains(stderr, "role api add up to 1m9s, more than shutdown.total_timeout 1m0s") {
		t.Fatalf("api: exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
	// worker: no drain and no HTTP step, so the same values pass.
	if code, stdout, stderr := runConfig(t, wire.ConfigSchema, env, "check", "--role", "worker"); code != 0 || stdout != "configuration ok\n" {
		t.Fatalf("worker: exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
}

// TestConfigCheckWarnsOnEmptyOffsiteTarget: config check warns while backup.offsite.target is
// empty and stays quiet once a target is set; the warning does not fail the check, and a schema
// without the key gets none.
func TestConfigCheckWarnsOnEmptyOffsiteTarget(t *testing.T) {
	t.Parallel()
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, []string{"BOTHY_BACKUP__OFFSITE__TARGET=", reasonEnv}, "check")
	if code != 0 || stdout != "configuration ok\n" || stderr != offsiteWarning {
		t.Errorf("empty target: exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
	code, stdout, stderr = runConfig(t, wire.ConfigSchema, []string{"BOTHY_BACKUP__OFFSITE__TARGET=s3:https://s3.example.com/bothy-backup", reasonEnv}, "check")
	if code != 0 || stdout != "configuration ok\n" || stderr != "" {
		t.Errorf("target set: exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
	if code, _, stderr := runConfig(t, secretSchema, []string{"BOTHY_SECRET_TEST=unused-EXAMPLE"}, "check"); code != 0 || strings.Contains(stderr, "backup.offsite.target") {
		t.Errorf("schema without the key: exit %d, stderr %q", code, stderr)
	}
	// print shows the value and never warns.
	if code, stdout, stderr := runConfig(t, wire.ConfigSchema, nil, "print"); code != 0 || stderr != "" ||
		!strings.Contains(stdout, "backup.offsite.target =   # default\n") {
		t.Errorf("print: exit %d, stderr %q", code, stderr)
	}
}

// reasonEnv states a reason for retention.content = none, so a test of another warning sees only
// that one.
const reasonEnv = "BOTHY_RETENTION__CONTENT_NONE_REASON=kept as the team record"

// TestConfigCheck_DPT13 (20 DP-T13): config check warns for retention.content = none without
// retention.content_none_reason and only then; a reason or a period ends the warning, a value
// that is neither none nor a duration is a problem, and the warning never fails the check.
func TestConfigCheck_DPT13(t *testing.T) {
	t.Parallel()
	offsite := "BOTHY_BACKUP__OFFSITE__TARGET=s3:https://s3.example.com/bothy-backup"
	for _, c := range []struct {
		name string
		env  []string
		warn bool
	}{
		{"none without a reason", []string{offsite}, true},
		{"none with a reason", []string{offsite, reasonEnv}, false},
		{"a period", []string{offsite, "BOTHY_RETENTION__CONTENT=730d"}, false},
	} {
		code, stdout, stderr := runConfig(t, wire.ConfigSchema, c.env, "check")
		if code != 0 || stdout != "configuration ok\n" {
			t.Errorf("%s: exit %d, stdout %q, stderr %q", c.name, code, stdout, stderr)
		}
		if got := strings.Contains(stderr, retentionContentWarning); got != c.warn {
			t.Errorf("%s: warning %v, want %v (stderr %q)", c.name, got, c.warn, stderr)
		}
	}
	for _, bad := range []string{"forever", "12m"} {
		code, _, stderr := runConfig(t, wire.ConfigSchema, []string{offsite, "BOTHY_RETENTION__CONTENT=" + bad}, "check")
		if code != 1 || !strings.Contains(stderr, "retention.content must be none or a duration of at least 1d") {
			t.Errorf("retention.content = %s: exit %d, stderr %q", bad, code, stderr)
		}
	}
	code, _, stderr := runConfig(t, wire.ConfigSchema, []string{offsite, "BOTHY_RETENTION__CONTENT_NONE_REASON=   "}, "check")
	if code != 0 || !strings.Contains(stderr, retentionContentWarning) {
		t.Errorf("a reason of spaces: exit %d, stderr %q; want the warning", code, stderr)
	}
}

func TestConfigCheckReportsProblemsExit1(t *testing.T) {
	t.Parallel()
	env := []string{"BOTHY_SERVER__ROLE=canary-9b1c", "BOTHY_SERVER__LISTEN_ADR=127.0.0.1:1"}
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, env, "check")
	want := "config: unknown variable BOTHY_SERVER__LISTEN_ADR (source: environment)\n" +
		"config: server.role: must be one of api, worker, all (source: env BOTHY_SERVER__ROLE)\n"
	if code != 1 || stdout != "" || stderr != want {
		t.Fatalf("exit %d, stdout %q, stderr\n%s\nwant 1, empty and\n%s", code, stdout, stderr, want)
	}
	if strings.Contains(stderr, "canary-9b1c") {
		t.Fatal("stderr echoes the invalid value")
	}

	// A file problem names the file; the flag is checked like every source.
	path := filepath.Join(t.TempDir(), "bothy.yaml")
	if err := os.WriteFile(path, []byte("server:\n  rol: api\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	code, _, stderr = runConfig(t, wire.ConfigSchema, nil, "check", "--config", path, "--role", "nobody")
	want = `config: unknown key "server.rol" (source: file ` + path + ")\n" +
		"config: server.role: must be one of api, worker, all (source: flag --role)\n"
	if code != 1 || stderr != want {
		t.Fatalf("exit %d, stderr\n%s\nwant 1 and\n%s", code, stderr, want)
	}
}

func TestConfigUsageExit2(t *testing.T) {
	t.Parallel()
	for _, args := range [][]string{
		{},
		{"frobnicate"},
		{"check", "--nope"},
		{"check", "extra"},
		{"check", "--redacted"},
		{"print", "--role"},
		{"print", "--config"},
		{"print", "--redacted=maybe"},
		{"print", "--redacted=false"},
		{"check", "--config", ""},
		{"print", "--config="},
	} {
		code, stdout, stderr := runConfig(t, wire.ConfigSchema, nil, args...)
		if code != 2 || stdout != "" || !strings.Contains(stderr, configUsage) {
			t.Errorf("config %q: exit %d, stdout %q, stderr %q; want 2, empty, usage", args, code, stdout, stderr)
		}
		if len(args) > 0 && !strings.HasPrefix(stderr, "bothy config: ") {
			t.Errorf("config %q: stderr does not start with an error line: %q", args, stderr)
		}
	}
}

func TestConfigUsageErrorStaysOneLine(t *testing.T) {
	t.Parallel()
	// The flag package quotes no flag name. A name with a line break would forge a problem line,
	// one with an escape sequence would reach the terminal (docs/DECISIONS.md M1-07/19).
	for _, arg := range []string{
		"-x\nconfig: server.role: forged (source: flag --role)",
		"-\x1b[31mx",
		"---x\nforged",
	} {
		code, _, stderr := runConfig(t, wire.ConfigSchema, nil, "check", arg)
		first, rest, _ := strings.Cut(stderr, "\n")
		if code != 2 || !strings.HasPrefix(first, "bothy config: \"") || !strings.HasPrefix(rest, configUsage) ||
			strings.Contains(stderr, "\x1b") {
			t.Errorf("config check %q: exit %d, stderr %q; want 2, one quoted error line, usage", arg, code, stderr)
		}
	}
	// A plain flag name stays readable.
	_, _, stderr := runConfig(t, wire.ConfigSchema, nil, "check", "--nope")
	if first, _, _ := strings.Cut(stderr, "\n"); first != "bothy config: flag provided but not defined: -nope" {
		t.Errorf("error line %q", first)
	}
}

// TestConfigCheckSecretsOnPrintIsUsage holds that --secrets belongs to check only: print never
// resolves a reference, so the flag there is a usage error, not a silent no-op.
func TestConfigCheckSecretsOnPrintIsUsage(t *testing.T) {
	t.Parallel()
	for _, args := range [][]string{{"print", "--secrets"}, {"print", "--secrets=false"}, {"check", "--secrets=maybe"}} {
		code, stdout, stderr := runConfig(t, wire.ConfigSchema, nil, args...)
		if code != 2 || stdout != "" || !strings.HasPrefix(stderr, "bothy config: ") || !strings.Contains(stderr, configUsage) {
			t.Errorf("config %q: exit %d, stdout %q, stderr %q; want 2, empty, error line and usage", args, code, stdout, stderr)
		}
	}
}

func TestConfigHelpExit0(t *testing.T) {
	t.Parallel()
	for _, args := range [][]string{{"help"}, {"-h"}, {"--help"}, {"check", "-h"}, {"print", "--help"}} {
		code, stdout, stderr := runConfig(t, wire.ConfigSchema, nil, args...)
		if code != 0 || stdout != configUsage || stderr != "" {
			t.Errorf("config %q: exit %d, stdout %q, stderr %q", args, code, stdout, stderr)
		}
	}
}

func TestConfigPrintShowsSourcePerKey(t *testing.T) {
	t.Parallel()
	path := filepath.Join(t.TempDir(), "bothy.yaml")
	if err := os.WriteFile(path, []byte("server:\n  listen_addr: 127.0.0.1:9080\nmessage:\n  max_content_bytes: 1024\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	env := []string{"BOTHY_CONFIG_FILE=" + path, "BOTHY_MESSAGE__MAX_CONTENT_BYTES=2048"}
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, env, "print", "--role", "worker")
	want := "# configuration file: " + path + "\n" +
		"agent.ack_persist_interval = 1s  # default\n" +
		"agent.ack_timeout = 30s  # default\n" +
		"agent.cancel_grace = 30s  # default\n" +
		"agent.context_max_bytes = 262144  # default\n" +
		"agent.context_message_max_bytes = 32768  # default\n" +
		"agent.heartbeat_persist_interval = 1m  # default\n" +
		"agent.invocation_token_ttl = 1m  # default\n" +
		"agent.jwks_max_age = 1h  # default\n" +
		"agent.max_consumers = 16  # default\n" +
		"agent.max_inflight_events = 100  # default\n" +
		"agent.presence_timeout = 90s  # default\n" +
		"agent.session_ref_max_bytes = 1024  # default\n" +
		"agents.builder_agent_id =   # default\n" +
		"agents.definition.instructions_max_bytes = 65536  # default\n" +
		"agents.definition.max_allowed_tools = 64  # default\n" +
		"agents.definition.max_cost_usd_per_run = 50  # default\n" +
		"agents.definition.max_mcp_servers = 16  # default\n" +
		"agents.definition.max_skill_files = 8  # default\n" +
		"agents.definition.max_skills = 32  # default\n" +
		"agents.definition.skill_body_max_bytes = 65536  # default\n" +
		"agents.definition.skill_description_max_chars = 300  # default\n" +
		"agents.hosted_token_ttl = 1d  # default\n" +
		"agents.interview.answer_max_chars = 4000  # default\n" +
		"agents.interview.max_turns = 12  # default\n" +
		"agents.interview.timeout = 90s  # default\n" +
		"agents.mcp_stdio_runners = npx, uvx  # default\n" +
		"agents.templates_dir =   # default\n" +
		"api.cors_allowed_origins =   # default\n" +
		"api.page_size_default = 50  # default\n" +
		"api.page_size_max = 200  # default\n" +
		"api.stats_max_buckets = 1000  # default\n" +
		"app.interaction_timeout = 3s  # default\n" +
		"app.manifest_max_bytes = 65536  # default\n" +
		"audit.checkpoint_interval = 1h  # default\n" +
		"audit.checkpoint_s3_access_key_ref = file:/run/bothy/secrets/audit_checkpoint_s3_access_key  # default\n" +
		"audit.checkpoint_s3_endpoint =   # default\n" +
		"audit.checkpoint_s3_region = us-east-1  # default\n" +
		"audit.checkpoint_s3_secret_key_ref = file:/run/bothy/secrets/audit_checkpoint_s3_secret_key  # default\n" +
		"audit.checkpoint_s3_use_path_style = true  # default\n" +
		"audit.checkpoint_sink =   # default\n" +
		"audit.deny_aggregate_max_keys = 10000  # default\n" +
		"audit.deny_aggregate_window = 1m  # default\n" +
		"audit.reason_max_chars = 500  # default\n" +
		"auth.access_token_ttl = 10m  # default\n" +
		"auth.api_token_max_ttl = 365d  # default\n" +
		"auth.argon2id_iterations = 3  # default\n" +
		"auth.argon2id_max_concurrent = 4  # default\n" +
		"auth.argon2id_memory_kib = 65536  # default\n" +
		"auth.argon2id_parallelism = 1  # default\n" +
		"auth.cleanup_interval = 1h  # default\n" +
		"auth.clock_leeway = 30s  # default\n" +
		"auth.console_session_idle_timeout = 30m  # default\n" +
		"auth.console_session_max_age = 12h  # default\n" +
		"auth.device_inactive_revoke_after = 180d  # default\n" +
		"auth.device_pending_ttl = 1d  # default\n" +
		"auth.device_verification_code_digits = 6  # default\n" +
		"auth.dpop_nonce_ttl = 5m  # default\n" +
		"auth.dpop_proof_max_age = 1m  # default\n" +
		"auth.dpop_required_for = agent  # default\n" +
		"auth.enrollment_code_max_attempts = 5  # default\n" +
		"auth.enrollment_code_ttl = 3d  # default\n" +
		"auth.group_claim_max_age = 30d  # default\n" +
		"auth.idp_recheck_interval = 30d  # default\n" +
		"auth.local_password_enabled = true  # default\n" +
		"auth.login_fail_limit = 10  # default\n" +
		"auth.login_fail_window = 15m  # default\n" +
		"auth.login_flow_ttl = 10m  # default\n" +
		"auth.login_lock_duration = 15m  # default\n" +
		"auth.oidc_client_assertion_ttl = 2m  # default\n" +
		"auth.oidc_jwks_cache_ttl = 1h  # default\n" +
		"auth.pairing_code_chars = 8  # default\n" +
		"auth.pairing_code_ttl = 5m  # default\n" +
		"auth.password_min_length = 12  # default\n" +
		"auth.personal_token_max_ttl = 90d  # default\n" +
		"auth.refresh_reuse_grace = 30s  # default\n" +
		"auth.refresh_token_ttl = 14d  # default\n" +
		"auth.server_code_ttl = 1m  # default\n" +
		"auth.session_max_age = 30d  # default\n" +
		"auth.step_up_challenge_ttl = 2m  # default\n" +
		"auth.step_up_fail_limit = 5  # default\n" +
		"auth.step_up_max_age = 5m  # default\n" +
		"auth.token_pepper_ref = file:/run/bothy/secrets/token_pepper  # default\n" +
		"auth.totp_key_ref = file:/run/bothy/secrets/totp_key  # default\n" +
		"auth.trusted_header_bind_requests = true  # default\n" +
		"auth.webauthn_origins =   # default\n" +
		"auth.webauthn_rp_id =   # default\n" +
		"authz.expiry_reminder_lead = 2d  # default\n" +
		"authz.expiry_sweep_batch_max = 500  # default\n" +
		"authz.expiry_sweep_interval = 1m  # default\n" +
		"authz.snapshot_cache_max_entries = 10000  # default\n" +
		"authz.view_as_max_duration = 15m  # default\n" +
		"backup.logical.retention = 30d  # default\n" +
		"backup.logical.schedule = 0 3 * * *  # default\n" +
		"backup.objects.retention = 90d  # default\n" +
		"backup.objects.schedule = 30 3 * * *  # default\n" +
		"backup.offsite.region = us-east-1  # default\n" +
		"backup.offsite.target =   # default\n" +
		"backup.offsite.use_path_style = true  # default\n" +
		"backup.pg.diff_schedule = 0 2 * * 1-6  # default\n" +
		"backup.pg.full_schedule = 0 2 * * 0  # default\n" +
		"backup.pg.local_retention_full = 1  # default\n" +
		"backup.pg.retention_full = 4  # default\n" +
		"backup.restore_test.sample_files = 200  # default\n" +
		"backup.restore_test.sample_threads = 200  # default\n" +
		"backup.restore_test.schedule = 0 5 * * 6  # default\n" +
		"billing.mismatch_alert_after = 5m  # default\n" +
		"billing.show_personal_estimates = true  # default\n" +
		"branding.product_name_max_chars = 64  # default\n" +
		"channel.history_backfill_limit_default = 20  # default\n" +
		"channel.history_backfill_limit_max = 200  # default\n" +
		"channel.max_skills = 128  # default\n" +
		"channel.name_max_chars = 100  # default\n" +
		"channel.prompt_max_bytes = 32768  # default\n" +
		"channel.skill_ref_max_bytes = 1024  # default\n" +
		"channel.topic_max_chars = 1024  # default\n" +
		"chat.delete_purge_interval = 30s  # default\n" +
		"chat.delete_undo_window = 30s  # default\n" +
		"client.app_lock_after = 5m  # default\n" +
		"client.cache_max_age = 30d  # default\n" +
		"client.min_version.android =   # default\n" +
		"client.min_version.ios =   # default\n" +
		"client.min_version.macos =   # default\n" +
		"client.min_version.windows =   # default\n" +
		"client.recommended_version.android =   # default\n" +
		"client.recommended_version.ios =   # default\n" +
		"client.recommended_version.macos =   # default\n" +
		"client.recommended_version.windows =   # default\n" +
		"cloud.account_task_answer_max_age = 5m  # default\n" +
		"cloud.account_task_answers = 5  # default\n" +
		"cloud.account_task_max_age = 15m  # default\n" +
		"cluster.mode = single  # default\n" +
		"cluster.presence_flush_interval = 2s  # default\n" +
		"cluster.presence_ttl = 10s  # default\n" +
		"command.autocomplete_max_choices = 25  # default\n" +
		"command.autocomplete_timeout = 2500ms  # default\n" +
		"command.description_max_chars = 100  # default\n" +
		"command.max_per_principal = 100  # default\n" +
		"component.custom_id_max_chars = 100  # default\n" +
		"component.default_ttl = 1d  # default\n" +
		"component.form_max_fields = 10  # default\n" +
		"component.max_per_message = 25  # default\n" +
		"computer.attach_token_ttl = 30s  # default\n" +
		"computer.audit_apps_max = 32  # default\n" +
		"computer.auto_screenshot = true  # default\n" +
		"computer.image_max_edge = 1280  # default\n" +
		"computer.jpeg_quality = 80  # default\n" +
		"computer.key_repeat_max = 50  # default\n" +
		"computer.open_timeout = 20s  # default\n" +
		"computer.scroll_amount_max = 50  # default\n" +
		"computer.settle = 500ms  # default\n" +
		"computer.status_interval = 2s  # default\n" +
		"computer.wait_max = 1m  # default\n" +
		"console.assets_dir =   # default\n" +
		"console.csp_report_max_records = 20  # default\n" +
		"console.grafana_embed_url =   # default\n" +
		"consumer.batch_size = 500  # default\n" +
		"consumer.pending_alert_after = 15m  # default\n" +
		"consumer.poll_interval = 1s  # default\n" +
		"database.acquire_timeout = 2s  # default\n" +
		"database.health_check_period = 1m  # default\n" +
		"database.host = localhost  # default\n" +
		"database.idle_in_tx_timeout = 10s  # default\n" +
		"database.listen_reconnect_backoff_cap = 10s  # default\n" +
		"database.lock_timeout = 2s  # default\n" +
		"database.max_conn_idle_time = 30m  # default\n" +
		"database.max_conn_lifetime = 1h  # default\n" +
		"database.max_conns = 20  # default\n" +
		"database.name = bothy  # default\n" +
		"database.password_ref = file:/run/bothy/secrets/db_app_password  # default\n" +
		"database.port = 5432  # default\n" +
		"database.restore_guard = on  # default\n" +
		"database.sslmode = verify-full  # default\n" +
		"database.sslrootcert =   # default\n" +
		"database.statement_timeout = 5s  # default\n" +
		"database.tx_retry_max = 2  # default\n" +
		"database.user = bothy_app  # default\n" +
		"dr.rto_target = 4h  # default\n" +
		"egress.allowed_hosts =   # default\n" +
		"egress.max_response_bytes = 1048576  # default\n" +
		"egress.timeout = 15s  # default\n" +
		"file.denied_mime_types =   # default\n" +
		"file.failed_row_ttl = 7d  # default\n" +
		"file.fs.min_free_bytes = 2147483648  # default\n" +
		"file.fs.root = /var/lib/bothy/files  # default\n" +
		"file.gc_batch_size = 500  # default\n" +
		"file.gc_interval = 10m  # default\n" +
		"file.image.jpeg_quality = 90  # default\n" +
		"file.image.max_concurrent = 2  # default\n" +
		"file.image.max_pixels = 50000000  # default\n" +
		"file.image.processing_timeout = 1m  # default\n" +
		"file.invocation_hold_max = 2m  # default\n" +
		"file.max_upload_bytes = 104857600  # default\n" +
		"file.name_max_bytes = 255  # default\n" +
		"file.not_ready_retry_after = 5s  # default\n" +
		"file.quota_bytes_per_principal = 0  # default\n" +
		"file.s3.access_key_ref = file:/run/bothy/secrets/s3_access_key  # default\n" +
		"file.s3.bucket =   # default\n" +
		"file.s3.checksum_mode = when_required  # default\n" +
		"file.s3.endpoint =   # default\n" +
		"file.s3.prefix =   # default\n" +
		"file.s3.presigned_upload = false  # default\n" +
		"file.s3.region = us-east-1  # default\n" +
		"file.s3.secret_key_ref = file:/run/bothy/secrets/s3_secret_key  # default\n" +
		"file.s3.use_path_style = true  # default\n" +
		"file.scan.chunk_bytes = 65536  # default\n" +
		"file.scan.clamd_address = unix:///run/clamav/clamd.sock  # default\n" +
		"file.scan.clamd_stream_max_bytes = 104857600  # default\n" +
		"file.scan.health_interval = 30s  # default\n" +
		"file.scan.max_concurrent = 2  # default\n" +
		"file.scan.mode = required  # default\n" +
		"file.scan.retry_backoff_cap = 5m  # default\n" +
		"file.scan.signatures_max_age = 3d  # default\n" +
		"file.scan.timeout = 2m  # default\n" +
		"file.sniff_bytes = 1048576  # default\n" +
		"file.storage.driver = fs  # default\n" +
		"file.thumbnail.jpeg_quality = 82  # default\n" +
		"file.thumbnail.large_px = 2048  # default\n" +
		"file.thumbnail.medium_px = 1024  # default\n" +
		"file.thumbnail.small_px = 320  # default\n" +
		"file.ticket_key_ref = file:/run/bothy/secrets/file_ticket_key  # default\n" +
		"file.ticket_ttl = 5m  # default\n" +
		"file.unattached_ttl = 1d  # default\n" +
		"file.upload_max_open_sessions = 20  # default\n" +
		"file.upload_part_bytes = 8388608  # default\n" +
		"file.upload_session_ttl = 1d  # default\n" +
		"forum_tag.name_max_chars = 50  # default\n" +
		"gateway.write_timeout = 10s  # default\n" +
		"group.description_max_chars = 500  # default\n" +
		"group.name_max_chars = 100  # default\n" +
		"host.name_max_chars = 100  # default\n" +
		"host.os_user_max_chars = 64  # default\n" +
		"http.hsts_max_age = 365d  # default\n" +
		"http.idle_timeout = 2m  # default\n" +
		"http.max_header_bytes = 65536  # default\n" +
		"http.max_json_body_bytes = 1048576  # default\n" +
		"http.max_json_depth = 32  # default\n" +
		"http.read_header_timeout = 5s  # default\n" +
		"http.request_timeout = 15s  # default\n" +
		"http.transfer_timeout = 10m  # default\n" +
		"http.unavailable_retry_after = 5s  # default\n" +
		"identity.last_active_granularity = 5m  # default\n" +
		"instance.environment = prod  # default\n" +
		"jobs.queue.default.max_workers = 8  # default\n" +
		"jobs.queue.delivery.max_workers = 16  # default\n" +
		"jobs.queue.files.max_workers = 2  # default\n" +
		"jobs.queue.files_text.max_workers = 2  # default\n" +
		"jobs.queue.maintenance.max_workers = 2  # default\n" +
		"jobs.queue.privacy.max_workers = 1  # default\n" +
		"jobs.queue.push.max_workers = 16  # default\n" +
		"jobs.schema = jobs  # default\n" +
		"message.list_content_max_bytes = 16384  # default\n" +
		"message.max_attachments = 10  # default\n" +
		"message.max_content_bytes = 2048  # env BOTHY_MESSAGE__MAX_CONTENT_BYTES\n" +
		"message.max_mentions = 50  # default\n" +
		"migrate.app_password_ref = file:/run/bothy/secrets/db_app_password  # default\n" +
		"migrate.backup_password_ref = file:/run/bothy/secrets/db_backup_password  # default\n" +
		"migrate.bootstrap_password_ref = file:/run/bothy/secrets/db_superuser_password  # default\n" +
		"migrate.bootstrap_user = postgres  # default\n" +
		"migrate.lock_timeout = 5s  # default\n" +
		"migrate.maint_password_ref = file:/run/bothy/secrets/db_maint_password  # default\n" +
		"migrate.monitor_password_ref = file:/run/bothy/secrets/db_monitor_password  # default\n" +
		"migrate.owner_password_ref = file:/run/bothy/secrets/db_owner_password  # default\n" +
		"migrate.recent_backup_max_age = 1d  # default\n" +
		"migrate.require_recent_backup = true  # default\n" +
		"notify.badge_sync_min_interval = 1m  # default\n" +
		"notify.coalesce_window = 1m  # default\n" +
		"notify.default_admin_enabled = true  # default\n" +
		"notify.default_input_needed_breaks_quiet_hours = false  # default\n" +
		"notify.default_preview_mode = full  # default\n" +
		"notify.fallback_push_after = 5s  # default\n" +
		"notify.mobile_delay_when_desktop_active = 1m  # default\n" +
		"notify.preview_max_chars = 240  # default\n" +
		"notify.user_default_level = mentions  # default\n" +
		"pin.max_per_thread = 50  # default\n" +
		"principal.display_name_max_chars = 64  # default\n" +
		"principal.handle_max_chars = 32  # default\n" +
		"privacy.account_deletion_content = keep_pseudonymized  # default\n" +
		"privacy.audit_ip_kek_ref = file:/run/bothy/secrets/audit_ip_kek  # default\n" +
		"privacy.audit_ip_key_period = 30d  # default\n" +
		"privacy.audit_ip_key_retention = 90d  # default\n" +
		"privacy.deletion_journal_retention = 400d  # default\n" +
		"privacy.export_requires_approval = false  # default\n" +
		"privacy.export_ttl = 7d  # default\n" +
		"privacy.export_work_dir =   # default\n" +
		"privacy.object_delete_delay = 1d  # default\n" +
		"privacy.per_person_stats_enabled = false  # default\n" +
		"privacy.request_reminder_lead = 7d  # default\n" +
		"privacy.stats_min_group_size = 5  # default\n" +
		"privacy.telemetry_pseudonym_rotation = 30d  # default\n" +
		"project.binding_text_max_chars = 512  # default\n" +
		"push.apns.config_error_pause = 5m  # default\n" +
		"push.apns.jwt_refresh_interval = 40m  # default\n" +
		"push.apns.key_id =   # default\n" +
		"push.apns.private_key_ref =   # default\n" +
		"push.apns.retry_5xx_delay = 15m  # default\n" +
		"push.apns.team_id =   # default\n" +
		"push.apns.time_sensitive_enabled = false  # default\n" +
		"push.apns.topics =   # default\n" +
		"push.fcm.project_id =   # default\n" +
		"push.fcm.service_account_ref = file:/run/bothy/secrets/fcm_service_account.json  # default\n" +
		"push.max_age = 1h  # default\n" +
		"push.max_concurrent_requests = 16  # default\n" +
		"push.max_consecutive_failures = 0  # default\n" +
		"push.registration_field_max_bytes = 1024  # default\n" +
		"push.retry_base = 2s  # default\n" +
		"push.retry_cap = 5m  # default\n" +
		"push.ttl = 1d  # default\n" +
		"ratelimit.max_tracked_keys = 100000  # default\n" +
		"ratelimit.rl.admin.burst = 20  # default\n" +
		"ratelimit.rl.admin.per_minute = 60  # default\n" +
		"ratelimit.rl.agent_runtime.burst = 200  # default\n" +
		"ratelimit.rl.agent_runtime.per_minute = 1200  # default\n" +
		"ratelimit.rl.export.burst = 2  # default\n" +
		"ratelimit.rl.export.per_minute = 2  # default\n" +
		"ratelimit.rl.gateway_connect.burst = 4  # default\n" +
		"ratelimit.rl.gateway_connect.per_minute = 12  # default\n" +
		"ratelimit.rl.host.burst = 30  # default\n" +
		"ratelimit.rl.host.per_minute = 120  # default\n" +
		"ratelimit.rl.import.burst = 30  # default\n" +
		"ratelimit.rl.import.per_minute = 120  # default\n" +
		"ratelimit.rl.interaction.burst = 20  # default\n" +
		"ratelimit.rl.interaction.per_minute = 60  # default\n" +
		"ratelimit.rl.message.burst = 20  # default\n" +
		"ratelimit.rl.message.per_minute = 60  # default\n" +
		"ratelimit.rl.public_auth.burst = 10  # default\n" +
		"ratelimit.rl.public_auth.per_minute = 30  # default\n" +
		"ratelimit.rl.read.burst = 100  # default\n" +
		"ratelimit.rl.read.per_minute = 600  # default\n" +
		"ratelimit.rl.search.burst = 20  # default\n" +
		"ratelimit.rl.search.per_minute = 60  # default\n" +
		"ratelimit.rl.terminal.burst = 5  # default\n" +
		"ratelimit.rl.terminal.per_minute = 20  # default\n" +
		"ratelimit.rl.trigger.burst = 10  # default\n" +
		"ratelimit.rl.trigger.per_minute = 30  # default\n" +
		"ratelimit.rl.typing.burst = 5  # default\n" +
		"ratelimit.rl.typing.per_minute = 30  # default\n" +
		"ratelimit.rl.upload.burst = 60  # default\n" +
		"ratelimit.rl.upload.per_minute = 300  # default\n" +
		"ratelimit.rl.webhook_in.burst = 20  # default\n" +
		"ratelimit.rl.webhook_in.per_minute = 60  # default\n" +
		"ratelimit.rl.write.burst = 30  # default\n" +
		"ratelimit.rl.write.per_minute = 120  # default\n" +
		"ratelimit.sweep_interval = 1m  # default\n" +
		"reaction.emoji_max_bytes = 64  # default\n" +
		"reaction.max_distinct_per_message = 20  # default\n" +
		"retention.audit = 365d  # default\n" +
		"retention.batch_size = 500  # default\n" +
		"retention.cloud = 90d  # default\n" +
		"retention.content = none  # default\n" +
		"retention.content_none_reason =   # default\n" +
		"retention.cost = 395d  # default\n" +
		"retention.import_after_completion = 90d  # default\n" +
		"retention.job_interval = 1h  # default\n" +
		"retention.ops = 395d  # default\n" +
		"retention.privacy_job = 1095d  # default\n" +
		"retention.security_after_end = 90d  # default\n" +
		"retention.stats_minutes = 90d  # default\n" +
		"retention.webhook_deliveries = 30d  # default\n" +
		"run.autonomous_chain_max = 25  # default\n" +
		"run.autonomous_idle_max = 3  # default\n" +
		"run.excerpt_max_chars = 500  # default\n" +
		"run.max_steps_persisted = 2000  # default\n" +
		"run.orphan_timeout = 15m  # default\n" +
		"run.queued_max_age = 2d  # default\n" +
		"run.stall_after = 10m  # default\n" +
		"run.status_line_max_chars = 500  # default\n" +
		"run.step_detail_max_bytes = 16384  # default\n" +
		"run.summary_max_chars = 2000  # default\n" +
		"run.usage_wake_max = 20  # default\n" +
		"run.wake_label_max_chars = 120  # default\n" +
		"run.wake_max_pending = 5  # default\n" +
		"run.wake_max_wait = 7d  # default\n" +
		"run.wake_min_delay = 1m  # default\n" +
		"search.assist.agent_id =   # default\n" +
		"search.assist.excerpt_max_chars = 300  # default\n" +
		"search.assist.max_candidates = 20  # default\n" +
		"search.assist.max_hits = 8  # default\n" +
		"search.assist.max_terms = 12  # default\n" +
		"search.assist.max_turns = 6  # default\n" +
		"search.assist.reason_max_chars = 200  # default\n" +
		"search.assist.timeout = 10s  # default\n" +
		"search.extract.max_archive_entries = 10000  # default\n" +
		"search.extract.max_input_bytes = 52428800  # default\n" +
		"search.extract.max_text_bytes = 1048576  # default\n" +
		"search.extract.max_uncompressed_bytes = 209715200  # default\n" +
		"search.extract.max_xml_depth = 256  # default\n" +
		"search.extract.refresh_batch_size = 500  # default\n" +
		"search.extract.refresh_interval = 1d  # default\n" +
		"search.extract.timeout = 1m  # default\n" +
		"search.headline_input_max_chars = 20000  # default\n" +
		"search.headline_max_fragments = 2  # default\n" +
		"search.headline_max_words = 30  # default\n" +
		"search.headline_min_words = 10  # default\n" +
		"search.languages = german, english  # default\n" +
		"search.locale_map = {\"de\":\"german\",\"en\":\"english\"}  # default\n" +
		"search.max_candidates = 2000  # default\n" +
		"search.page_size_default = 20  # default\n" +
		"search.page_size_max = 50  # default\n" +
		"search.prefix_min_chars = 2  # default\n" +
		"search.query_max_chars = 256  # default\n" +
		"search.rank_normalization = 1  # default\n" +
		"search.recency_scale = 30d  # default\n" +
		"search.statement_timeout = 3s  # default\n" +
		"secrets.cache_ttl = 5m  # default\n" +
		"secrets.dir = /run/bothy/secrets  # default\n" +
		"secrets.signing_key_dir = /var/lib/bothy/signing-keys  # default\n" +
		"security.app_lock_required = false  # default\n" +
		"server.internal_listen_addr = 127.0.0.1:8081  # default\n" +
		"server.listen_addr = 127.0.0.1:9080  # file " + path + "\n" +
		"server.maintenance_mode = off  # default\n" +
		"server.maintenance_retry_after = 1m  # default\n" +
		"server.public_url = https://chat.example.com  # env BOTHY_SERVER__PUBLIC_URL\n" +
		"server.role = worker  # flag --role\n" +
		"server.tls_cert_ref =   # default\n" +
		"server.tls_key_ref =   # default\n" +
		"server.trusted_proxies = 127.0.0.1/32, ::1/128  # default\n" +
		"shutdown.database_flush_timeout = 2s  # default\n" +
		"shutdown.drain_delay = 5s  # default\n" +
		"shutdown.http_grace = 20s  # default\n" +
		"shutdown.jobs_soft_timeout = 20s  # default\n" +
		"shutdown.telemetry_flush_timeout = 5s  # default\n" +
		"shutdown.total_timeout = 1m  # default\n" +
		"sidebar.order_max_items = 1000  # default\n" +
		"signing_key.accept_lost_keys = false  # default\n" +
		"signing_key.access_token_rotation_interval = 30d  # default\n" +
		"signing_key.cache_ttl = 30s  # default\n" +
		"signing_key.invocation_rotation_interval = 30d  # default\n" +
		"signing_key.rotation_check_interval = 1m  # default\n" +
		"space.name_max_chars = 100  # default\n" +
		"startup.dependency_wait = 1m  # default\n" +
		"stats.cache_max_entries = 1000  # default\n" +
		"stats.cache_ttl = 5m  # default\n" +
		"stats.flush_interval = 10s  # default\n" +
		"stats.flush_queue_max = 20000  # default\n" +
		"stats.live_enabled = true  # default\n" +
		"stats.live_interval = 1s  # default\n" +
		"stats.live_max_runs = 200  # default\n" +
		"stats.live_max_subscribers = 200  # default\n" +
		"stats.live_max_tasks = 25  # default\n" +
		"stats.live_sli_window = 5m  # default\n" +
		"stats.live_task_keep = 2m  # default\n" +
		"stats.live_task_max_depth = 4  # default\n" +
		"stats.max_range = 400d  # default\n" +
		"stats.slo_min_events = 100  # default\n" +
		"stats.slo_warn_budget_ratio = 0.25  # default\n" +
		"stats.time_zone = UTC  # default\n" +
		"stats.timeline_max_range = 1d  # default\n" +
		"stats.timeline_max_runs = 5000  # default\n" +
		"status.check_interval = 30s  # default\n" +
		"status.degrade_after = 2m  # default\n" +
		"status.error_ratio_degraded = 0.05  # default\n" +
		"status.error_ratio_outage = 0.5  # default\n" +
		"status.fanout_lag_degraded = 5s  # default\n" +
		"status.history_window = 7d  # default\n" +
		"status.incident_after = 5m  # default\n" +
		"status.public_enabled = false  # default\n" +
		"status.resolve_after = 10m  # default\n" +
		"sync.catchup_max_events = 50000  # default\n" +
		"sync.catchup_page_size = 500  # default\n" +
		"sync.cursor_advance_every = 1000  # default\n" +
		"sync.event_log_partition_size = 1000000  # default\n" +
		"sync.event_log_partitions_ahead = 3  # default\n" +
		"sync.event_payload_max_bytes = 65536  # default\n" +
		"sync.event_retention = 30d  # default\n" +
		"sync.heartbeat_interval = 30s  # default\n" +
		"sync.heartbeat_miss_limit = 2  # default\n" +
		"sync.idempotency_cleanup_batch_size = 1000  # default\n" +
		"sync.idempotency_cleanup_interval = 1h  # default\n" +
		"sync.idempotency_key_ttl = 1d  # default\n" +
		"sync.identify_timeout = 10s  # default\n" +
		"sync.log_poll_interval = 1s  # default\n" +
		"sync.max_focused_threads = 20  # default\n" +
		"sync.outbound_queue_max = 10000  # default\n" +
		"sync.partition_maintenance_interval = 10m  # default\n" +
		"sync.reauth_lead_time = 1m  # default\n" +
		"sync.resume_window = 5m  # default\n" +
		"sync.run_patch_coalesce_interval = 250ms  # default\n" +
		"sync.snapshot_thread_window = 7d  # default\n" +
		"sync.snapshot_threads_per_channel = 20  # default\n" +
		"sync.tail_batch_size = 1000  # default\n" +
		"sync.typing_min_interval = 5s  # default\n" +
		"sync.typing_ttl = 8s  # default\n" +
		"sync.ws_max_frame_bytes = 1048576  # default\n" +
		"team.handle_max_chars = 32  # default\n" +
		"team.max_members = 20  # default\n" +
		"team.pingpong_max = 40  # default\n" +
		"team.turn_budget = 200  # default\n" +
		"telemetry.dashboard_url =   # default\n" +
		"telemetry.enabled = true  # default\n" +
		"telemetry.logs.exporter = both  # default\n" +
		"telemetry.logs.level = info  # default\n" +
		"telemetry.pseudonym_key_ref = file:/run/bothy/secrets/telemetry_pseudonym_key  # default\n" +
		"telemetry.traces.sampler_ratio = 1  # default\n" +
		"telemetry.traces.trust_remote_parent = false  # default\n" +
		"template.max_per_scope = 100  # default\n" +
		"template.name_max_chars = 100  # default\n" +
		"terminal.detach_grace = 15m  # default\n" +
		"terminal.fingerprint_confirm_chars = 8  # default\n" +
		"terminal.fingerprint_max_attempts = 3  # default\n" +
		"terminal.host_auth_timeout = 10s  # default\n" +
		"terminal.host_duplicate_probe_timeout = 5s  # default\n" +
		"terminal.host_heartbeat_interval = 20s  # default\n" +
		"terminal.host_heartbeat_miss_limit = 3  # default\n" +
		"terminal.idle_grace = 2m  # default\n" +
		"terminal.idle_timeout = 30m  # default\n" +
		"terminal.max_session_duration = 12h  # default\n" +
		"terminal.max_sessions_per_host = 10  # default\n" +
		"terminal.max_sessions_per_person = 5  # default\n" +
		"terminal.open_timeout = 20s  # default\n" +
		"terminal.owner_account_detach_grace = 1d  # default\n" +
		"terminal.owner_account_max_session_duration = 7d  # default\n" +
		"terminal.pairing_code_ttl = 15m  # default\n" +
		"terminal.quick_reattach_window = 1m  # default\n" +
		"terminal.relay_buffer_max_bytes = 262144  # default\n" +
		"terminal.relay_ping_interval = 30s  # default\n" +
		"terminal.relay_pong_timeout = 20s  # default\n" +
		"terminal.relay_stall_timeout = 10s  # default\n" +
		"terminal.report_label_max_chars = 100  # default\n" +
		"terminal.report_max_entries = 64  # default\n" +
		"terminal.session_token_ttl = 30s  # default\n" +
		"terminal.step_up_max_age = 1m  # default\n" +
		"terminal.sweep_interval = 30s  # default\n" +
		"thread.max_tags = 5  # default\n" +
		"thread.placeholder_titles = Neuer Chat, Chat, Ohne Titel, Test, New chat, Untitled  # default\n" +
		"thread.title_max_chars = 200  # default\n" +
		"voice.max_duration = 15m  # default\n" +
		"voice.transcript_hold_max = 1m  # default\n" +
		"voice.transcription_api_key_ref =   # default\n" +
		"voice.transcription_max_attempts = 5  # default\n" +
		"voice.transcription_mode = agent  # default\n" +
		"voice.transcription_model =   # default\n" +
		"voice.transcription_timeout = 2m  # default\n" +
		"voice.transcription_url =   # default\n" +
		"webhook.allowed_hosts =   # default\n" +
		"webhook.delivery_timeout = 15s  # default\n" +
		"webhook.hmac_master_key_ref = file:/run/bothy/secrets/webhook_hmac_master_key  # default\n" +
		"webhook.max_consecutive_failures = 20  # default\n" +
		"webhook.max_pending_per_subscription = 10000  # default\n" +
		"webhook.retry_backoff_base = 10s  # default\n" +
		"webhook.retry_backoff_cap = 1h  # default\n" +
		"webhook.retry_max_age = 3d  # default\n" +
		"webhook.secret_rotation_overlap = 1d  # default\n" +
		"webhook_in.formats_enabled = native, alertmanager  # default\n" +
		"webhook_in.max_body_bytes = 1048576  # default\n"
	if code != 0 || stdout != want || stderr != "" {
		t.Fatalf("exit %d, stderr %q, stdout\n%s\nwant\n%s", code, stderr, stdout, want)
	}

	code, stdout, _ = runConfig(t, wire.ConfigSchema, nil, "print")
	if code != 0 || !strings.HasPrefix(stdout, "# configuration file: none\n") {
		t.Fatalf("without a file: exit %d, stdout\n%s", code, stdout)
	}

	// Problems go to stderr with exit 1, nothing to stdout.
	code, stdout, stderr = runConfig(t, wire.ConfigSchema, []string{"BOTHY_HTTP__MAX_JSON_BODY_BYTES=1"}, "print")
	if code != 1 || stdout != "" || !strings.Contains(stderr, "json_limit_above_message") {
		t.Fatalf("exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
}

func TestConfigPrintShowsReferenceOnly(t *testing.T) {
	t.Parallel()
	env := []string{"BOTHY_SECRET_TEST=canary-9b1c"}
	code, stdout, stderr := runConfig(t, secretSchema, env, "print", "--redacted")
	if code != 0 || !strings.Contains(stdout, "database.password_ref = env:BOTHY_SECRET_TEST  # default\n") {
		t.Fatalf("exit %d, stderr %q, stdout\n%s", code, stderr, stdout)
	}
	// Set from the environment as well; check prints nothing about the secret either.
	env = append(env, "BOTHY_DATABASE__PASSWORD_REF=env:BOTHY_SECRET_TEST")
	code2, stdout2, stderr2 := runConfig(t, secretSchema, env, "print")
	code3, stdout3, stderr3 := runConfig(t, secretSchema, env, "check")
	if code2 != 0 || code3 != 0 || !strings.Contains(stdout2, "database.password_ref = env:BOTHY_SECRET_TEST  # env BOTHY_DATABASE__PASSWORD_REF\n") {
		t.Fatalf("exit %d/%d, stdout\n%s", code2, code3, stdout2)
	}
	for _, out := range []string{stdout, stderr, stdout2, stderr2, stdout3, stderr3} {
		if strings.Contains(out, "canary-9b1c") {
			t.Fatalf("output contains the secret:\n%s", out)
		}
	}
}

func TestConfigPrintRedactedFlagAccepted(t *testing.T) {
	t.Parallel()
	env := []string{"BOTHY_SERVER__ROLE=api"}
	code1, plain, _ := runConfig(t, wire.ConfigSchema, env, "print")
	code2, redacted, stderr := runConfig(t, wire.ConfigSchema, env, "print", "--redacted")
	if code1 != 0 || code2 != 0 || stderr != "" || plain != redacted {
		t.Fatalf("print and print --redacted differ: exit %d/%d\n%s\n---\n%s", code1, code2, plain, redacted)
	}
}

func TestConfigPrintQuotesUnprintableText(t *testing.T) {
	t.Parallel()
	env := []string{"BOTHY_DATABASE__NAME=bothy\nserver.role = api  # flag --role"}
	code, stdout, _ := runConfig(t, secretSchema, env, "print")
	want := `database.name = "bothy\nserver.role = api  # flag --role"  # env BOTHY_DATABASE__NAME` + "\n"
	if code != 0 || !strings.Contains(stdout, want) || strings.Count(stdout, "\n") != 4 {
		t.Fatalf("exit %d, stdout\n%s\nwant a line\n%s", code, stdout, want)
	}
	for text, quoted := range map[string]bool{"plain": false, " lead": true, "trail ": true, `"q"`: true, "tab\t": true, "": false, "ñïçé": false, "bad\xffbyte": true} {
		if got := printable(text) != text; got != quoted {
			t.Errorf("printable(%q) quoted = %v, want %v", text, got, quoted)
		}
	}
}

func TestConfigSchemaErrorExit1(t *testing.T) {
	t.Parallel()
	broken := func() (*config.Schema, error) { return nil, errors.New("config schema: key \"x\": broken") }
	code, stdout, stderr := runConfig(t, broken, nil, "check")
	if code != 1 || stdout != "" || stderr != "bothy config: config schema: key \"x\": broken\n" {
		t.Fatalf("exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
}

// testPublicURL sets server.public_url, the one key of the server schema without a default.
const testPublicURL = "BOTHY_SERVER__PUBLIC_URL=https://chat.example.com"

// withPublicURL returns env with server.public_url set unless env sets it already.
func withPublicURL(env []string) []string {
	if slices.ContainsFunc(env, func(e string) bool { return strings.HasPrefix(e, "BOTHY_SERVER__PUBLIC_URL=") }) {
		return env
	}
	return append([]string{testPublicURL}, env...)
}

// TestSinkConfigRejectsUnknownScheme: bothy config check refuses an audit.checkpoint_sink with a
// scheme other than file:// and s3:// and names the supported schemes, never the value (19
// section 16, M1-50, M7-22); file:// with an absolute path and the empty value pass.
func TestSinkConfigRejectsUnknownScheme(t *testing.T) {
	t.Parallel()
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, []string{"BOTHY_AUDIT__CHECKPOINT_SINK=gs://bucket/prefix"}, "check")
	if code != 1 || stdout != "" || !strings.Contains(stderr, "audit.checkpoint_sink") || !strings.Contains(stderr, "file://") || !strings.Contains(stderr, "s3://") {
		t.Fatalf("exit %d, stdout %q, stderr %q; want 1 and a problem naming audit.checkpoint_sink, file:// and s3://", code, stdout, stderr)
	}
	if strings.Contains(stderr, "gs://") {
		t.Errorf("the problem echoes the value: %q", stderr)
	}
	for _, ok := range []string{"file:///var/lib/bothy-checkpoints", ""} {
		if code, _, stderr := runConfig(t, wire.ConfigSchema, []string{"BOTHY_AUDIT__CHECKPOINT_SINK=" + ok}, "check"); code != 0 {
			t.Errorf("%q: exit %d, stderr %q", ok, code, stderr)
		}
	}
}

// lockFake is an S3 endpoint that answers GetObjectLockConfiguration of the bucket bothy-audit
// with status and body, and 404 to everything else. It binds 127.0.0.1 on a random port
// (httptest).
func lockFake(t *testing.T, status int, body string) *httptest.Server {
	t.Helper()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodGet && r.URL.Path == "/bothy-audit" && r.URL.Query().Has("object-lock") {
			w.Header().Set("Content-Type", "application/xml")
			w.WriteHeader(status)
			_, _ = io.WriteString(w, body)
			return
		}
		http.NotFound(w, r)
	}))
	t.Cleanup(srv.Close)
	return srv
}

// lockBody is the answer of GetObjectLockConfiguration with a default retention.
func lockBody(mode string, days int) string {
	return `<?xml version="1.0" encoding="UTF-8"?><ObjectLockConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">` +
		`<ObjectLockEnabled>Enabled</ObjectLockEnabled><Rule><DefaultRetention><Mode>` + mode + `</Mode><Days>` +
		strconv.Itoa(days) + `</Days></DefaultRetention></Rule></ObjectLockConfiguration>`
}

// noLockBody is the S3 error of a bucket without Object Lock.
const noLockBody = `<?xml version="1.0" encoding="UTF-8"?><Error><Code>ObjectLockConfigurationNotFoundError</Code>` +
	`<Message>Object Lock configuration does not exist for this bucket</Message></Error>`

// sinkEnv is the configuration of an object store sink on srv with the key files in a fresh
// secrets directory.
func sinkEnv(t *testing.T, srv *httptest.Server) []string {
	t.Helper()
	dir := t.TempDir()
	writeSecret(t, dir, "audit_checkpoint_s3_access_key", "AKSINKEXAMPLE", 0o600)
	writeSecret(t, dir, "audit_checkpoint_s3_secret_key", "SINKSECRETEXAMPLE", 0o600)
	host := strings.TrimPrefix(srv.URL, "http://")
	return []string{
		"BOTHY_SECRETS__DIR=" + dir,
		"BOTHY_AUDIT__CHECKPOINT_SINK=s3://bothy-audit",
		"BOTHY_AUDIT__CHECKPOINT_S3_ENDPOINT=" + srv.URL,
		"BOTHY_EGRESS__ALLOWED_HOSTS=" + host + ";allow_private",
	}
}

// TestConfigCheck_CheckpointSinkWithoutLock: bothy config check reads the Object Lock
// configuration of an object store target and fails, naming audit.checkpoint_sink, when the
// bucket has no lock, a Governance lock or a Compliance lock shorter than retention.audit (M7-22,
// runbook backup-restore 8). The endpoint and the keys never appear in the output.
func TestConfigCheck_CheckpointSinkWithoutLock(t *testing.T) {
	t.Parallel()
	for name, fake := range map[string]struct {
		status int
		body   string
		want   string
	}{
		"no lock":    {http.StatusNotFound, noLockBody, "Object Lock"},
		"governance": {http.StatusOK, lockBody("GOVERNANCE", 400), "COMPLIANCE"},
		"too short":  {http.StatusOK, lockBody("COMPLIANCE", 30), "retention.audit"},
	} {
		t.Run(name, func(t *testing.T) {
			t.Parallel()
			srv := lockFake(t, fake.status, fake.body)
			code, stdout, stderr := runConfig(t, wire.ConfigSchema, sinkEnv(t, srv), "check")
			if code != 1 || strings.Contains(stdout, "configuration ok") || !strings.Contains(stderr, "audit.checkpoint_sink") || !strings.Contains(stderr, fake.want) {
				t.Fatalf("exit %d, stdout %q, stderr %q; want 1 naming audit.checkpoint_sink and %q", code, stdout, stderr, fake.want)
			}
			noCanary(t, []string{srv.URL, strings.TrimPrefix(srv.URL, "http://"), "AKSINKEXAMPLE", "SINKSECRETEXAMPLE"}, stdout, stderr)
		})
	}
}

// TestConfigCheck_CheckpointSinkWithLock: a bucket with Object Lock and a default retention in
// mode Compliance of at least retention.audit passes bothy config check.
func TestConfigCheck_CheckpointSinkWithLock(t *testing.T) {
	t.Parallel()
	srv := lockFake(t, http.StatusOK, lockBody("COMPLIANCE", 400))
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, sinkEnv(t, srv), "check")
	if code != 0 || stdout != "configuration ok\n" {
		t.Fatalf("exit %d, stdout %q, stderr %q; want 0 and configuration ok", code, stdout, stderr)
	}
	// retention.audit above the period of the lock fails the same bucket.
	env := append(sinkEnv(t, srv), "BOTHY_RETENTION__AUDIT=500d")
	if code, _, stderr := runConfig(t, wire.ConfigSchema, env, "check"); code != 1 || !strings.Contains(stderr, "retention.audit") {
		t.Errorf("retention.audit above the lock: exit %d, stderr %q", code, stderr)
	}
	// An http endpoint without an allow_private entry fails at load, before any request.
	env = slices.DeleteFunc(sinkEnv(t, srv), func(e string) bool { return strings.HasPrefix(e, "BOTHY_EGRESS__ALLOWED_HOSTS=") })
	if code, _, stderr := runConfig(t, wire.ConfigSchema, env, "check"); code != 1 || !strings.Contains(stderr, "egress.allowed_hosts") {
		t.Errorf("http endpoint without allow_private: exit %d, stderr %q", code, stderr)
	}
}

// TestConfigCheck_RetentionShorterThanSLO is VZ-T14 (M6-13): bothy config check fails with exit 1
// when retention.stats_minutes is shorter than the longest SLO period of slibounds.gen.go, the
// problem names the key and the SLO period and never the value; the default and a retention of
// exactly the period pass.
func TestConfigCheck_RetentionShorterThanSLO(t *testing.T) {
	t.Parallel()
	period := statsdomain.LongestSLOPeriod()
	hours := int64(period / time.Hour)
	short := strconv.FormatInt(hours-1, 10) + "h"
	code, stdout, stderr := runConfig(t, wire.ConfigSchema, []string{"BOTHY_RETENTION__STATS_MINUTES=" + short}, "check")
	if code != 1 || stdout != "" || !strings.Contains(stderr, "retention.stats_minutes must be at least the longest SLO period") ||
		strings.Contains(stderr, short) {
		t.Fatalf("shorter retention: exit %d, stdout %q, stderr %q", code, stdout, stderr)
	}
	for _, env := range [][]string{nil, {"BOTHY_RETENTION__STATS_MINUTES=" + strconv.FormatInt(hours, 10) + "h"}} {
		if code, stdout, stderr := runConfig(t, wire.ConfigSchema, env, "check"); code != 0 || stdout != "configuration ok\n" {
			t.Fatalf("%v: exit %d, stdout %q, stderr %q", env, code, stdout, stderr)
		}
	}
}

// TestConfigCheck_GrafanaEmbed (VZ-T12, SEC-T19, brief M6-17 Design note 2): config check fails
// for an embed URL with the origin of the console (an iframe of the same origin lifts the sandbox)
// or on another port of its host (cookies are not separated by port, so the console's cookie
// would reach Grafana) and for one that is not https, naming the keys and never the value; it warns for another site
// (the registrable domain of the public suffix list, never the last two labels) and is quiet for
// another origin on the same site.
func TestConfigCheck_GrafanaEmbed(t *testing.T) {
	t.Parallel()
	const key = "BOTHY_CONSOLE__GRAFANA_EMBED_URL="
	public := func(u string) string { return "BOTHY_SERVER__PUBLIC_URL=" + u }
	offsite := "BOTHY_BACKUP__OFFSITE__TARGET=s3:https://s3.example.com/bothy-backup"
	fails := []struct{ name, publicURL, embed, want string }{
		{"same origin", "https://chat.example.com", "https://chat.example.com/grafana/d/ops", "server.public_url"},
		{"same origin, default port and case", "https://chat.example.com", "https://CHAT.example.com:443/d/ops", "server.public_url"},
		{"same origin with a port", "https://chat.example.com:8443", "https://chat.example.com:8443/d/ops", "server.public_url"},
		{"same host, other port", "https://chat.example.com", "https://chat.example.com:3443/d/ops", "server.public_url"},
		{"same host, trailing dot", "https://chat.example.com", "https://chat.example.com./d/ops", "server.public_url"},
		{"http", "https://chat.example.com", "http://grafana.example.com/d/ops", "https"},
		{"user information", "https://chat.example.com", "https://alex:pw@grafana.example.com/d/ops", "user information"},
	}
	for _, c := range fails {
		code, stdout, stderr := runConfig(t, wire.ConfigSchema, []string{public(c.publicURL), offsite, reasonEnv, key + c.embed}, "check")
		if code != 1 || stdout != "" || !strings.Contains(stderr, "console.grafana_embed_url") || !strings.Contains(stderr, c.want) {
			t.Errorf("%s: exit %d, stdout %q, stderr %q; want 1 naming console.grafana_embed_url and %q", c.name, code, stdout, stderr, c.want)
		}
		if strings.Contains(stderr, c.embed) {
			t.Errorf("%s: stderr repeats the value: %q", c.name, stderr)
		}
	}
	passes := []struct {
		name, publicURL, embed string
		warn                   bool
	}{
		{"empty", "https://chat.example.com", "", false},
		{"own subdomain on the same site", "https://chat.example.com", "https://grafana.example.com/d/ops?orgId=1", false},
		{"same registrable domain below a public suffix", "https://chat.example.co.uk", "https://grafana.example.co.uk/d/ops", false},
		{"another site", "https://chat.example.com", "https://grafana.example.net/d/ops", true},
		{"two sites below one public suffix", "https://a.example.co.uk", "https://b.other.co.uk/d/ops", true},
		{"http console", "http://chat.example.com", "https://grafana.example.com/d/ops", true},
		{"loopback names of the console E2E test", "https://localhost:8443", "https://grafana.localhost:9444/d/ops", true},
	}
	for _, c := range passes {
		code, stdout, stderr := runConfig(t, wire.ConfigSchema, []string{public(c.publicURL), offsite, reasonEnv, key + c.embed}, "check")
		if code != 0 || stdout != "configuration ok\n" {
			t.Errorf("%s: exit %d, stdout %q, stderr %q; want 0", c.name, code, stdout, stderr)
		}
		if got := strings.Contains(stderr, grafanaCrossSiteWarning); got != c.warn {
			t.Errorf("%s: warning %v, want %v (stderr %q)", c.name, got, c.warn, stderr)
		}
	}
}
