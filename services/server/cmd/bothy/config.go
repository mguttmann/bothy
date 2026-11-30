// SPDX-License-Identifier: Apache-2.0

package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"slices"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"

	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/secrets"
	"github.com/OWNER/bothy/services/server/internal/wire"
)

// configUsage is the help of "bothy config" (docs/spec/02-architecture.md "Commands of the binary",
// "Configuration loading" item 7).
const configUsage = `Usage: bothy config check [--secrets] [--config FILE] [--role ROLE]
       bothy config print [--redacted] [--config FILE] [--role ROLE]

check  loads the configuration as the server start does, without starting, and prints
       "configuration ok" or every problem on stderr. With an s3:// audit.checkpoint_sink it
       reads the Object Lock configuration of the bucket and fails unless it has a default
       retention in mode COMPLIANCE of at least retention.audit. Every secret reference that
       uses env: adds a warning on stderr, because file: is the recommended form
       (16-operations.md 5.2), and so does an empty backup.offsite.target (local backup
       only, 16-operations.md 8.1) and a console.grafana_embed_url on another site
       than server.public_url (25-visualization.md 9.2). It fails when the stop step
       budgets of the role add up to more than shutdown.total_timeout, which bothy serve
       refuses with exit code 2.
print  prints the effective value and the source of every key, sorted by name. Secret
       references are shown as references; nothing is resolved. The output is always
       redacted; --redacted only states it, and --redacted=false is a usage error.

--secrets      check only: also resolve every secret reference (*_ref key) through the
               secret provider and print "secret <key>: ok" or "secret <key>: <code>" per
               key, never a value; codes are invalid_ref, unsupported_scheme, not_found,
               insecure_file and read_failed. The reason of a failure goes to stderr.
               References of migrate.* keys print "skipped": only bothy migrate up
               --bootstrap reads them, in its own container. References of file.s3.*
               keys print "skipped" unless file.storage.driver is s3, references of
               audit.checkpoint_s3_* keys unless audit.checkpoint_sink is s3://.
               An optional reference without a value (server.tls_cert_ref) prints
               "not set".
               "configuration ok" follows only when every reference resolved.
--config FILE  configuration file, not empty (default: BOTHY_CONFIG_FILE, else none)
--role ROLE    process role (api, worker or all) as bothy serve --role sets it

Exit codes: 0 ok, 1 the configuration has problems or a secret cannot be read, 2 usage error.
`

// The subcommands of bothy config.
const (
	subcommandCheck = "check"
	subcommandPrint = "print"
)

// configCommand runs "bothy config <check|print> [flags]" with the arguments after "config".
// env is the process environment and schema builds the configuration schema; both are parameters
// so that tests pass their own. ctx bounds the reads of check --secrets. check warns on stderr
// about every env: reference, with or without --secrets. It returns 0 when the configuration
// loads (and with --secrets every reference resolves), 1 when it has problems (each printed on
// stderr), a secret cannot be read or the schema is invalid, and 2 for a usage error.
func configCommand(ctx context.Context, args, env []string, schema func() (*config.Schema, error), stdout, stderr io.Writer) int {
	if len(args) == 0 {
		return configUsageError(stderr, "")
	}
	sub := args[0]
	if isHelpArg(sub) {
		_, _ = io.WriteString(stdout, configUsage)
		return exitOK
	}
	switch sub {
	case subcommandCheck, subcommandPrint:
	default:
		return configUsageError(stderr, fmt.Sprintf("unknown subcommand %q", sub))
	}

	o, err := parseConfigFlags(sub, args[1:])
	if errors.Is(err, flag.ErrHelp) {
		_, _ = io.WriteString(stdout, configUsage)
		return exitOK
	}
	if err != nil {
		return configUsageError(stderr, err.Error())
	}

	s, values, ok := loadConfig(env, schema, o, stderr)
	if !ok {
		return exitFailure
	}
	if sub == subcommandPrint {
		writeConfig(stdout, s, values)
		return exitOK
	}
	warnEnvRefs(s, values, stderr)
	warnLocalBackup(s, values, stderr)
	warnRetentionContent(s, values, stderr)
	warnGrafanaCrossSite(s, values, stderr)
	if o.resolve && !checkSecretRefs(ctx, s, values, env, stdout, stderr) {
		return exitFailure
	}
	// The stop step budgets of the role must fit into shutdown.total_timeout, as bothy serve
	// checks at its start (srv-wire-12).
	if hasKey(s, "shutdown.total_timeout") {
		if err := wire.CheckShutdownBudgets(values); err != nil {
			_, _ = fmt.Fprintln(stderr, err)
			return exitFailure
		}
	}
	// An object store target of audit.checkpoint_sink is immutable only with a retention lock;
	// reading the lock needs its keys and a request (M7-22).
	if hasKey(s, "audit.checkpoint_sink") {
		if err := wire.CheckCheckpointSink(ctx, values, env, commandLogger(stderr, s, values)); err != nil {
			_, _ = fmt.Fprintln(stderr, err)
			return exitFailure
		}
	}
	_, _ = io.WriteString(stdout, "configuration ok\n")
	return exitOK
}

// configOptions holds the flags of config check and print.
type configOptions struct {
	file, role string
	roleGiven  bool // --role was set, also to an empty value
	resolve    bool // check --secrets
}

// parseConfigFlags parses and checks the flags of config check or print (sub): no argument
// besides the flags, print stays redacted, and --config names a file. It returns flag.ErrHelp for
// -h and --help; the message of any other error is the line configUsageError prints.
func parseConfigFlags(sub string, args []string) (configOptions, error) {
	fs := flag.NewFlagSet("bothy config "+sub, flag.ContinueOnError)
	fs.SetOutput(io.Discard)
	file := fs.String("config", "", "configuration file")
	role := fs.String("role", "", "process role")
	redacted, resolve := true, false
	if sub == subcommandPrint {
		// Accepted so that scripts can state it; print never shows more than this.
		fs.BoolVar(&redacted, "redacted", true, "redacted output")
	} else {
		// Only check reads secrets; print shows references and never resolves them.
		fs.BoolVar(&resolve, "secrets", false, "resolve every secret reference")
	}
	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return configOptions{}, err
		}
		// The flag package puts the flag name into the message unquoted; printable keeps a name
		// with a line break or an escape sequence on one line (docs/DECISIONS.md M1-07/26).
		return configOptions{}, errors.New(printable(err.Error()))
	}
	if fs.NArg() > 0 {
		return configOptions{}, fmt.Errorf("unexpected argument %q", fs.Arg(0))
	}
	if !redacted {
		return configOptions{}, errors.New("the output of print is always redacted; --redacted=false is not available")
	}
	if *file == "" && flagGiven(fs, "config") {
		// An empty path would silently fall back to BOTHY_CONFIG_FILE; a script with an unset
		// variable must not get another file than it named.
		return configOptions{}, errors.New("--config needs a file path")
	}
	return configOptions{file: *file, role: *role, roleGiven: flagGiven(fs, "role"), resolve: resolve}, nil
}

// loadConfig builds the schema and loads the configuration as the server start does, from env,
// the --config file and --role. On failure it prints the error on stderr and reports false; the
// caller picks the exit code: 1 for bothy config check (a negative check result), 2 for every
// other command (02 section 3.3).
func loadConfig(env []string, schema func() (*config.Schema, error), o configOptions, stderr io.Writer) (*config.Schema, *config.Values, bool) {
	s, err := schema()
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy config: %v\n", err)
		return nil, nil, false
	}
	src := config.Sources{Env: env, File: o.file}
	if o.roleGiven {
		src.Flags = map[string]string{"server.role": o.role}
	}
	values, err := config.Load(s, src)
	if err != nil {
		_, _ = fmt.Fprintln(stderr, err)
		return nil, nil, false
	}
	return s, values, true
}

// warnEnvRefs prints one warning on stderr for every secret_ref key of s, in name order, whose
// effective reference uses env:. Brief D2 and 16 5.2 allow env: but recommend file:; the warning
// is about the configuration, so it needs no read and comes with or without --secrets.
func warnEnvRefs(s *config.Schema, values *config.Values, stderr io.Writer) {
	for _, k := range s.Keys() {
		if k.Kind == config.KindSecretRef && strings.HasPrefix(values.String(k.Name), "env:") {
			_, _ = fmt.Fprintf(stderr, "warning: %s uses an env: reference; prefer file: (16-operations.md 5.2)\n", k.Name)
		}
	}
}

// keyOffsiteTarget is the off-site target of bothy-backupd (M7-02).
const keyOffsiteTarget = "backup.offsite.target"

// warnLocalBackup prints a warning on stderr when s has backup.offsite.target and its effective
// value is empty: the backups then stay on the host and are lost with it (16-operations.md 8.1).
// It is a warning, not a problem, because a local backup is a valid start.
func warnLocalBackup(s *config.Schema, values *config.Values, stderr io.Writer) {
	if hasKey(s, keyOffsiteTarget) && values.String(keyOffsiteTarget) == "" {
		_, _ = fmt.Fprintf(stderr, "warning: %s is empty: local backup only (16-operations.md 8.1)\n", keyOffsiteTarget)
	}
}

// retentionContentWarning is the warning of 20 section 4.1 (R-DP-01, DP-T13).
const retentionContentWarning = "warning: retention.content = none and retention.content_none_reason is empty: contents are never deleted automatically (20-privacy.md 4.1)\n"

// warnRetentionContent prints the warning of 20 section 4.1 on stderr when s has retention.content
// and its effective value is none while retention.content_none_reason is empty (DP-T13). A reason
// or a period ends the warning; it is a warning, not a problem, because keeping contents is a
// valid decision of the controller once it is stated.
func warnRetentionContent(s *config.Schema, values *config.Values, stderr io.Writer) {
	if !hasKey(s, "retention.content") {
		return
	}
	if c, err := wire.RetentionConfigFrom(values); err == nil && c.ContentWarning() {
		_, _ = io.WriteString(stderr, retentionContentWarning)
	}
}

// grafanaCrossSiteWarning is the warning of 25 9.2 item 4 (VZ-T12, brief M6-17 Design note 2).
const grafanaCrossSiteWarning = "warning: console.grafana_embed_url is on another site than server.public_url: " +
	"browsers may not send the cookie of the auth proxy in the embedded dashboard (25-visualization.md 9.2)\n"

// warnGrafanaCrossSite prints the warning of 25 9.2 item 4 on stderr when s has
// console.grafana_embed_url and its value is on another site than server.public_url
// (wire.GrafanaEmbedCrossSite). It is a warning, not a problem: the embedding may still work, but
// the auth proxy's cookie is a third-party cookie in the iframe then.
func warnGrafanaCrossSite(s *config.Schema, values *config.Values, stderr io.Writer) {
	if hasKey(s, "console.grafana_embed_url") && wire.GrafanaEmbedCrossSite(values) {
		_, _ = io.WriteString(stderr, grafanaCrossSiteWarning)
	}
}

// checkSecretRefs resolves the reference of every secret_ref key of s through the provider of
// the process, in name order, and reports whether all of them resolved. Per key it prints
// "secret <key>: ok" or "secret <key>: <code>" (secrets.ErrorCode) on stdout and the error on
// stderr; the error names the reference, never the value (SEC-SEC-2). The values that were read
// are dropped at once.
func checkSecretRefs(ctx context.Context, s *config.Schema, values *config.Values, env []string, stdout, stderr io.Writer) bool {
	p, err := wire.NewSecretsProvider(values, env, commandLogger(stderr, s, values))
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "bothy config: %v\n", err)
		return false
	}
	ok := true
	for _, k := range s.Keys() {
		if k.Kind != config.KindSecretRef {
			continue
		}
		if reason := skipReason(k.Name, values); reason != "" {
			_, _ = fmt.Fprintf(stdout, "secret %s: skipped (%s)\n", k.Name, reason)
			continue
		}
		if values.String(k.Name) == "" {
			// An optional reference (empty default) without a value switches its feature off,
			// for example TLS in the server (docs/DECISIONS.md M1-21/1); there is nothing to read.
			_, _ = fmt.Fprintf(stdout, "secret %s: not set\n", k.Name)
			continue
		}
		if _, _, err := p.Resolve(ctx, values.String(k.Name)); err != nil {
			ok = false
			_, _ = fmt.Fprintf(stdout, "secret %s: %s\n", k.Name, secrets.ErrorCode(err))
			_, _ = fmt.Fprintf(stderr, "config: %s: %v\n", k.Name, err)
			continue
		}
		_, _ = fmt.Fprintf(stdout, "secret %s: ok\n", k.Name)
	}
	return ok
}

// skipReason returns why check --secrets does not resolve the reference of key, or "" when it
// does: only bothy migrate up --bootstrap reads the migrate.* keys and the api and worker
// containers do not get their files (docs/DECISIONS.md M1-12); the keys of the S3 driver are read
// only with file.storage.driver = s3 (12 "18.", docs/DECISIONS.md M3-02/6), those of the object
// store sink only with an s3:// audit.checkpoint_sink (M7-22), push.apns.private_key_ref only
// with APNs enabled (M3-20), and the FCM service account only with push.fcm.project_id set
// (D-M3-21-2).
func skipReason(key string, values *config.Values) string {
	switch {
	case strings.HasPrefix(key, migrateSection):
		return "read only by bothy migrate up --bootstrap"
	case strings.HasPrefix(key, checkpointS3Section) && !strings.HasPrefix(values.String("audit.checkpoint_sink"), "s3://"):
		return "read only with audit.checkpoint_sink = s3://"
	case strings.HasPrefix(key, s3Section) && values.String("file.storage.driver") != "s3":
		return "read only with file.storage.driver = s3"
	case key == apnsKeyRef && !apnsEnabled(values):
		return "read only with APNs enabled"
	case key == keyFCMServiceAccount && values.String(keyFCMProjectID) == "":
		return "read only with push.fcm.project_id set"
	}
	return ""
}

// apnsKeyRef is the reference of the APNs key; check --secrets resolves it only with APNs
// enabled, that is push.apns.team_id, push.apns.key_id and push.apns.topics set (M3-20).
const apnsKeyRef = "push.apns.private_key_ref"

// apnsEnabled reports whether the configuration enables APNs (apns.Config.Enabled).
func apnsEnabled(values *config.Values) bool {
	return values.String("push.apns.team_id") != "" && values.String("push.apns.key_id") != "" &&
		len(values.Strings("push.apns.topics")) > 0
}

// The FCM keys: check --secrets resolves the service account only when FCM is enabled, because
// the default reference names a file an instance without FCM does not have (M3-21).
const (
	keyFCMServiceAccount = "push.fcm.service_account_ref"
	keyFCMProjectID      = "push.fcm.project_id"
)

// migrateSection prefixes the keys of bothy migrate; check --secrets does not resolve their
// references (checkSecretRefs).
const migrateSection = "migrate."

// hasKey reports whether schema s has the key name; test schemas of the command lack most keys.
func hasKey(s *config.Schema, name string) bool {
	return slices.ContainsFunc(s.Keys(), func(k config.Key) bool { return k.Name == name })
}

// checkpointS3Section prefixes the keys of the object store sink of the audit checkpoints; check
// --secrets resolves their references only with an s3:// audit.checkpoint_sink (checkSecretRefs).
const checkpointS3Section = "audit.checkpoint_s3_"

// s3Section prefixes the keys of the S3 driver; check --secrets resolves their references only
// with file.storage.driver = s3 (checkSecretRefs).
const s3Section = "file.s3."

// flagGiven reports whether the command line set the flag, also to an empty value.
func flagGiven(fs *flag.FlagSet, name string) bool {
	given := false
	fs.Visit(func(f *flag.Flag) { given = given || f.Name == name })
	return given
}

// configUsageError prints msg (when set) and the usage on stderr and returns the usage exit code.
func configUsageError(stderr io.Writer, msg string) int {
	if msg != "" {
		_, _ = fmt.Fprintf(stderr, "bothy config: %s\n", msg)
	}
	_, _ = io.WriteString(stderr, configUsage)
	return exitUsage
}

// writeConfig prints the header line with the file and one line per key:
// "<key> = <canonical text>  # <source>". Secret references are printed as they are; this
// command never resolves them.
func writeConfig(w io.Writer, s *config.Schema, v *config.Values) {
	var b strings.Builder
	file := "none"
	if v.File() != "" {
		file = printable(v.File())
	}
	b.WriteString("# configuration file: " + file + "\n")
	for _, k := range s.Keys() {
		fmt.Fprintf(&b, "%s = %s  # %s\n", k.Name, printable(v.Text(k.Name)), printable(v.Source(k.Name).String()))
	}
	_, _ = io.WriteString(w, b.String())
}

// printable returns text as it is, or Go-quoted when it would not read back as one unambiguous
// line: with invalid UTF-8 or a character that is not printable (a newline would forge a line of
// its own), with leading or trailing white space, or starting with a quote.
func printable(text string) string {
	if !utf8.ValidString(text) || strings.TrimSpace(text) != text || strings.HasPrefix(text, `"`) ||
		strings.IndexFunc(text, func(r rune) bool { return !unicode.IsPrint(r) }) >= 0 {
		return strconv.Quote(text)
	}
	return text
}
