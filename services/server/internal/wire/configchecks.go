// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"errors"
	"fmt"
	"net"
	"net/netip"
	"net/url"
	"time"

	"github.com/OWNER/bothy/services/server/internal/audit/adapters/s3sink"
	auditdomain "github.com/OWNER/bothy/services/server/internal/audit/domain"
	identityapp "github.com/OWNER/bothy/services/server/internal/identity/app"
	identitydomain "github.com/OWNER/bothy/services/server/internal/identity/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/notify/adapters/fcm"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
	"github.com/OWNER/bothy/services/server/internal/platform/httpserver"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
	statsdomain "github.com/OWNER/bothy/services/server/internal/stats/domain"
	statusdomain "github.com/OWNER/bothy/services/server/internal/status/domain"
)

// configCheck is a cross-check of the configuration schema.
type configCheck struct {
	name string
	keys []string
	fn   func(*config.Values) error
}

// configChecks are the cross-checks of docs/spec/02-architecture.md "Configuration loading" item 4,
// and the check of a key whose entries a platform package parses (egress_allowed_hosts, in
// egress.go). Their errors become problem messages verbatim, so they name keys and never values.
var configChecks = []configCheck{
	{name: "listeners_distinct", keys: []string{"server.listen_addr", "server.internal_listen_addr"}, fn: listenersDistinct},
	{name: "json_limit_above_message", keys: []string{"http.max_json_body_bytes", "message.max_content_bytes"}, fn: jsonLimitAboveMessage},
	{name: "egress_allowed_hosts", keys: []string{keyEgressAllowedHosts}, fn: egressAllowedHosts},
	{name: "jobs_schema", keys: []string{"jobs.schema"}, fn: jobsSchema},
	{name: "public_url_origin", keys: []string{keyPublicURL}, fn: publicURLOrigin},
	{name: "cors_origins", keys: []string{"api.cors_allowed_origins"}, fn: corsOrigins},
	{name: "tls_pair", keys: []string{keyTLSCertRef, keyTLSKeyRef}, fn: tlsPair},
	{name: "tls_https", keys: []string{keyPublicURL, keyTLSCertRef, keyTLSKeyRef}, fn: tlsHTTPS},
	{name: "hsts_whole_seconds", keys: []string{"http.hsts_max_age"}, fn: hstsWholeSeconds},
	{name: "audit_ip_key_retention", keys: []string{"privacy.audit_ip_key_period", "privacy.audit_ip_key_retention"}, fn: auditIPKeyRetention},
	{name: "audit_checkpoint_sink", keys: []string{keyCheckpointSink, keyCheckpointS3Endpoint, keyCheckpointS3Region,
		keyCheckpointS3PathStyle, keyEgressAllowedHosts}, fn: auditCheckpointSink},
	{name: "file_fs_root_absolute", keys: []string{keyStorageDriver, "file.fs.root"}, fn: fileFSRootAbsolute},
	{name: "file_s3", keys: []string{keyStorageDriver, "file.s3.endpoint", "file.s3.region", "file.s3.bucket", "file.s3.prefix",
		"file.s3.use_path_style", "file.s3.checksum_mode", keyEgressAllowedHosts}, fn: fileS3},
	{name: "upload_part_plan", keys: []string{keyMaxUploadBytes, keyUploadPartBytes}, fn: uploadPartPlan},
	{name: "upload_part_size_s3", keys: []string{keyStorageDriver, keyUploadPartBytes}, fn: uploadPartSizeS3},
	{name: "presigned_mode_unavailable", keys: []string{keyPresignedUpload}, fn: presignedModeUnavailable},
	{name: "scan_stream_limit", keys: []string{keyScanMode, keyMaxUploadBytes, keyClamdStreamMaxByte}, fn: scanStreamLimit},
	{name: "clamd_address_unix", keys: []string{keyClamdAddress}, fn: clamdAddressUnix},
	{name: "object_delete_delay_gc", keys: []string{keyFileGCInterval, keyObjectDeleteDelay}, fn: objectDeleteDelayGC},
	{name: "thumbnail_sizes_ordered", keys: []string{keyThumbnailSmallPx, keyThumbnailMediumPx, keyThumbnailLargePx}, fn: thumbnailSizesOrdered},
	{name: "presence_ttl_above_flush", keys: []string{keyPresenceFlushInterval, keyPresenceTTL}, fn: presenceTTLAboveFlush},
	{name: "consumer_alert_below_retention", keys: []string{keyConsumerPendingAlertAfter, keySyncEventRetention}, fn: consumerAlertBelowRetention},
	{name: "dpop_required_for", keys: []string{keyDPoPRequiredFor}, fn: dpopRequiredFor},
	{name: "client_versions_semver", keys: clientVersionKeys, fn: clientVersionsSemVer},
	{name: "telemetry_dashboard_url", keys: []string{keyTelemetryDashboardURL}, fn: telemetryDashboardURL},
	{name: "grafana_embed_url", keys: []string{keyGrafanaEmbedURL, keyPublicURL}, fn: grafanaEmbedURL},
	{name: "jwks_max_age_below_rotation", keys: []string{keyJWKSMaxAge, keyInvocationRotation, keyAccessRotation}, fn: jwksMaxAgeBelowRotation},
	{name: "fingerprint_keys", keys: []string{keyFingerprintConfirmChars, keyFingerprintMaxAttempts}, fn: fingerprintKeys},
	{name: "webauthn_relying_party", keys: []string{keyPublicURL, keyWebAuthnRPID, keyWebAuthnOrigins}, fn: webAuthnRelyingParty},
	{name: "search_languages", keys: []string{keySearchLanguages}, fn: searchLanguagesCheck},
	{name: "search_page_size", keys: []string{keySearchPageSizeDefault, keySearchPageSizeMax}, fn: searchPageSizeCheck},
	{name: "search_headline_words", keys: []string{keySearchHeadlineMinWords, keySearchHeadlineMaxWords}, fn: searchHeadlineWordsCheck},
	{name: "search_assist_candidates", keys: []string{keySearchAssistMaxCandidates, keySearchPageSizeMax}, fn: searchAssistCandidatesCheck},
	{name: "search_locale_map", keys: []string{keySearchLanguages, keySearchLocaleMap}, fn: searchLocaleMapCheck},
	{name: "webhook_backoff_order", keys: []string{keyWebhookBackoffBase, keyWebhookBackoffCap}, fn: webhookBackoffOrder},
	{name: "webhook_retry_within_retention", keys: []string{keyWebhookRetryMaxAge, keySyncEventRetention}, fn: webhookRetryWithinRetention},
	{name: "presence_timeout_above_heartbeat_interval", keys: []string{keyPresenceTimeout, keyHeartbeatInterval}, fn: presenceTimeoutAboveHeartbeatInterval},
	{name: "backup_schedules", keys: backupScheduleKeys, fn: backupSchedules},
	{name: "backup_offsite_target", keys: []string{keyBackupOffsiteTarget}, fn: backupOffsiteTarget},
	{name: "export_work_dir_absolute", keys: []string{keyExportWorkDir}, fn: exportWorkDirAbsolute},
	{name: "webhook_in_formats", keys: []string{keyWebhookInFormatsEnabled}, fn: webhookInFormats},
	{name: "heartbeat_persist_below_orphan_timeout", keys: []string{keyHeartbeatPersistInterval, keyOrphanTimeout}, fn: heartbeatPersistBelowOrphanTimeout},
	{name: "autocomplete_below_request_timeout", keys: []string{keyAutocompleteTimeout, keyHTTPRequestTimeout}, fn: autocompleteBelowRequestTimeout},
	{name: "search_assist_below_request_timeout", keys: []string{keySearchAssistTimeout, keyHTTPRequestTimeout}, fn: searchAssistBelowRequestTimeout},
	{name: "hosted_token_ttl_within_api_token_max_ttl", keys: []string{keyHostedTokenTTL, keyAPITokenMaxTTL}, fn: hostedTokenTTLWithinMax},
	{name: "search_assist_agent_id", keys: []string{keySearchAssistAgentID}, fn: searchAssistAgentID},
	{name: "push_apns_complete", keys: apnsCheckKeys, fn: pushAPNsComplete},
	{name: "push_fcm_project_id", keys: []string{fcm.KeyProjectID}, fn: pushFCMProjectID},
	{name: "stats_retention_covers_slo_period", keys: []string{keyRetentionStatsMinute}, fn: statsRetentionCoversSLOPeriod},
	{name: "retention_content", keys: []string{keyRetentionContent}, fn: retentionContentCheck},
	{name: "voice_service_url", keys: []string{keyVoiceTranscriptionMode, keyVoiceTranscriptionURL}, fn: voiceServiceURL},
	{name: "status_error_ratios", keys: []string{keyStatusErrorRatioDegraded, keyStatusErrorRatioOutage}, fn: statusErrorRatios},
	{name: "deletion_journal_retention", keys: deletionJournalRetentionKeys, fn: deletionJournalRetention},
}

// statsRetentionCoversSLOPeriod requires retention.stats_minutes to be at least the longest Period
// of the SLOs in slibounds.gen.go (docs/spec/25-visualization.md 3.5, VZ-T14, M6-13): a shorter
// retention would leave the traffic light a period that is too short. The error names the key and
// the SLO period, never a value.
func statsRetentionCoversSLOPeriod(v *config.Values) error {
	if v.Duration(keyRetentionStatsMinute) < statsdomain.LongestSLOPeriod() {
		return errors.New(keyRetentionStatsMinute + " must be at least the longest SLO period (Period in internal/stats/domain/slibounds.gen.go, from the Sloth files)")
	}
	return nil
}

// pushFCMProjectID is the cross-check push_fcm_project_id (02 13 item 4, M3-21): a non-empty
// push.fcm.project_id holds only lower-case letters, digits and hyphens and starts with a letter,
// because it becomes a path segment of the FCM send URL. The error names the key.
func pushFCMProjectID(v *config.Values) error {
	return fcm.ValidateProjectID(v.String(fcm.KeyProjectID))
}

// keyHeartbeatPersistInterval is agent.heartbeat_persist_interval, how often the heartbeat is
// stored.
const keyHeartbeatPersistInterval = "agent.heartbeat_persist_interval"

// heartbeatPersistBelowOrphanTimeout requires agent.heartbeat_persist_interval to be below
// run.orphan_timeout (M2-09, ruling D-M2-09-21): the job runs.stall_check reads only the stored
// heartbeat, which lags by up to the persist interval, so a live adapter would otherwise look
// stale. The error names both keys.
func heartbeatPersistBelowOrphanTimeout(v *config.Values) error {
	if v.Duration(keyHeartbeatPersistInterval) >= v.Duration(keyOrphanTimeout) {
		return errors.New(keyHeartbeatPersistInterval + " must be below " + keyOrphanTimeout)
	}
	return nil
}

// keyHTTPRequestTimeout is http.request_timeout, the deadline of a REST request (02 section 14.2).
const keyHTTPRequestTimeout = "http.request_timeout"

// autocompleteBelowRequestTimeout requires command.autocomplete_timeout to be lower than
// http.request_timeout (M2-17, docs/DECISIONS.md D-M2-17): otherwise the request context ends
// before the empty answer of AG-23. The error names both keys.
func autocompleteBelowRequestTimeout(v *config.Values) error {
	if v.Duration(keyAutocompleteTimeout) >= v.Duration(keyHTTPRequestTimeout) {
		return errors.New(keyAutocompleteTimeout + " must be lower than " + keyHTTPRequestTimeout)
	}
	return nil
}

// hostedTokenTTLWithinMax requires agents.hosted_token_ttl at most auth.api_token_max_ttl (A1-03):
// a hosted token is an agent token, which identity refuses beyond that bound, so a larger value
// would fail every issueHostedAgentToken. The error names the keys, never a value.
func hostedTokenTTLWithinMax(v *config.Values) error {
	if v.Duration(keyHostedTokenTTL) > v.Duration(keyAPITokenMaxTTL) {
		return errors.New(keyHostedTokenTTL + " must not be above " + keyAPITokenMaxTTL)
	}
	return nil
}

// searchAssistBelowRequestTimeout requires search.assist.timeout below http.request_timeout
// (14 4.10): the request context must outlive the wait, so a slow assistant still ends
// in the full-text answer. The error names the keys, never a value.
func searchAssistBelowRequestTimeout(v *config.Values) error {
	if v.Duration(keySearchAssistTimeout) >= v.Duration(keyHTTPRequestTimeout) {
		return errors.New(keySearchAssistTimeout + " must be lower than " + keyHTTPRequestTimeout)
	}
	return nil
}

// searchAssistAgentID requires search.assist.agent_id to be empty or a UUID. The error names the
// key, never a value.
func searchAssistAgentID(v *config.Values) error {
	if s := v.String(keySearchAssistAgentID); s != "" {
		if _, err := ids.Parse(s); err != nil {
			return errors.New(keySearchAssistAgentID + " must be empty or the id of an agent")
		}
	}
	return nil
}

// webhookInFormats requires every entry of webhook_in.formats_enabled to be native or
// alertmanager and to appear once (M2-27); an empty list switches every format off. The error
// names the key, never a value.
func webhookInFormats(v *config.Values) error {
	seen := map[string]bool{}
	for _, f := range v.Strings(keyWebhookInFormatsEnabled) {
		if f != "native" && f != "alertmanager" || seen[f] {
			return errors.New(keyWebhookInFormatsEnabled + " must list native and alertmanager at most once each")
		}
		seen[f] = true
	}
	return nil
}

// backupSchedules requires every schedule of bothy-backupd to be a five-field cron expression
// (M7-02), so a typo stops the start instead of silently never running a backup. The error
// names the keys, never a value.
func backupSchedules(v *config.Values) error {
	var problems []error
	for _, key := range backupScheduleKeys {
		if _, err := statusdomain.ParseSchedule(v.String(key)); err != nil {
			problems = append(problems, errors.New(key+" must be a five-field cron schedule"))
		}
	}
	return errors.Join(problems...)
}

// backupOffsiteTarget requires backup.offsite.target to be empty (local backup only) or a target
// statusdomain.ParseOffsiteTarget accepts (M7-02). Its error names the key and the form, never
// the value.
func backupOffsiteTarget(v *config.Values) error {
	target := v.String(keyBackupOffsiteTarget)
	if target == "" {
		return nil
	}
	_, err := statusdomain.ParseOffsiteTarget(target)
	return err
}

// keyHeartbeatInterval is sync.heartbeat_interval, the interval the gateway announces in hello and
// sendHeartbeat in interval_ms.
const keyHeartbeatInterval = "sync.heartbeat_interval"

// presenceTimeoutAboveHeartbeatInterval requires agent.presence_timeout to be greater than
// sync.heartbeat_interval (M2-20, docs/DECISIONS.md D-M2-20-11): an adapter that follows
// interval_ms would otherwise flap to offline between two heartbeats. The error names both keys.
func presenceTimeoutAboveHeartbeatInterval(v *config.Values) error {
	if v.Duration(keyPresenceTimeout) <= v.Duration(keyHeartbeatInterval) {
		return errors.New(keyPresenceTimeout + " must be greater than " + keyHeartbeatInterval)
	}
	return nil
}

// webhookBackoffOrder requires webhook.retry_backoff_base to be at most webhook.retry_backoff_cap
// (M2-26): the backoff lies between them. The error names the keys, never a value.
func webhookBackoffOrder(v *config.Values) error {
	if v.Duration(keyWebhookBackoffBase) > v.Duration(keyWebhookBackoffCap) {
		return errors.New(keyWebhookBackoffBase + " must be at most " + keyWebhookBackoffCap)
	}
	return nil
}

// webhookRetryWithinRetention requires webhook.retry_max_age to be strictly below
// sync.event_retention (M2-26): a retry needs its event in the event log. The error names the
// keys, never a value.
func webhookRetryWithinRetention(v *config.Values) error {
	if v.Duration(keyWebhookRetryMaxAge) >= v.Duration(keySyncEventRetention) {
		return errors.New(keyWebhookRetryMaxAge + " must be less than " + keySyncEventRetention)
	}
	return nil
}

// webAuthnRelyingParty holds auth.webauthn_rp_id and auth.webauthn_origins to the rules of the
// relying party (M1-40, 08 "2.5"): the RP ID is a domain and the host or a registrable suffix of
// the host of every http(s) origin, http only for localhost. The error names keys, never values.
func webAuthnRelyingParty(v *config.Values) error {
	_, err := identitydomain.ResolveRelyingParty(v.String(keyPublicURL), v.String(keyWebAuthnRPID), v.Strings(keyWebAuthnOrigins))
	return err
}

// The keys of the cross-check jwks_max_age_below_rotation.
const (
	keyJWKSMaxAge         = "agent.jwks_max_age"
	keyInvocationRotation = "signing_key.invocation_rotation_interval"
	keyAccessRotation     = "signing_key.access_token_rotation_interval"
)

// jwksMaxAgeBelowRotation requires agent.jwks_max_age to be strictly below both scheduled
// rotation intervals (M1-32, 09 section 4.5): a next key is published that long before it signs,
// so an interval not above it would announce the following key before the last one ever signed.
func jwksMaxAgeBelowRotation(v *config.Values) error {
	maxAge := v.Duration(keyJWKSMaxAge)
	var problems []error
	for _, key := range []string{keyInvocationRotation, keyAccessRotation} {
		if maxAge >= v.Duration(key) {
			problems = append(problems, errors.New(keyJWKSMaxAge+" must be less than "+key))
		}
	}
	return errors.Join(problems...)
}

// dpopRequiredFor refuses a value of auth.dpop_required_for outside agent, app and personal (08
// section 18, M1-44); the error names the key, never the value.
func dpopRequiredFor(v *config.Values) error {
	return identityapp.CheckDPoPRequiredFor(v.Strings(keyDPoPRequiredFor))
}

// consumerAlertBelowRetention requires consumer.pending_alert_after to be strictly below
// sync.event_retention (M2-01, D-M2-01-6): the alarm BothyEventConsumerLag must fire while a
// stalled worker consumer can still catch up, before its events fall out of the retained log.
func consumerAlertBelowRetention(v *config.Values) error {
	if v.Duration(keyConsumerPendingAlertAfter) >= v.Duration(keySyncEventRetention) {
		return errors.New("consumer.pending_alert_after must be less than sync.event_retention")
	}
	return nil
}

// tlsPair requires server.tls_cert_ref and server.tls_key_ref to be both set or both empty
// (SEC-TLS-2): one of them alone is a half switched on TLS that the start could only guess.
func tlsPair(v *config.Values) error {
	if (v.String(keyTLSCertRef) == "") != (v.String(keyTLSKeyRef) == "") {
		return errors.New("server.tls_cert_ref and server.tls_key_ref must both be set or both be empty")
	}
	return nil
}

// tlsHTTPS requires an https server.public_url when the server terminates TLS itself (SEC-TLS-2):
// the apps reach the server under that URL, and HSTS follows its scheme (SEC-TLS-3).
func tlsHTTPS(v *config.Values) error {
	if v.String(keyTLSCertRef) == "" || v.String(keyTLSKeyRef) == "" {
		return nil
	}
	if u, err := url.Parse(v.String(keyPublicURL)); err != nil || u.Scheme != "https" {
		return errors.New("with server.tls_cert_ref and server.tls_key_ref set, server.public_url must use https")
	}
	return nil
}

// hstsWholeSeconds requires http.hsts_max_age in whole seconds: Strict-Transport-Security
// carries max-age as a whole number of seconds (RFC 6797 6.1.1), and rounding would send another
// value than the operator configured.
func hstsWholeSeconds(v *config.Values) error {
	if v.Duration("http.hsts_max_age")%time.Second != 0 {
		return errors.New("http.hsts_max_age must be a whole number of seconds")
	}
	return nil
}

// auditIPKeyRetention requires privacy.audit_ip_key_retention to be at least
// privacy.audit_ip_key_period (M1-24): a key must outlive its own period, or the destruction job
// of M7-05 would destroy the key that the current entries still use.
func auditIPKeyRetention(v *config.Values) error {
	if v.Duration("privacy.audit_ip_key_retention") < v.Duration("privacy.audit_ip_key_period") {
		return errors.New("privacy.audit_ip_key_retention must be at least privacy.audit_ip_key_period")
	}
	return nil
}

// auditCheckpointSink requires audit.checkpoint_sink to be empty, file://<absolute path> or
// s3://<bucket>[/<prefix>] (19 section 16); with s3:// it fills s3sink.Config from the three
// non-secret keys audit.checkpoint_s3_* and runs Config.Validate against the parsed entries of
// egress.allowed_hosts (M7-22), so an http endpoint without an allow_private entry fails at load.
// The lock of the bucket needs a request; CheckCheckpointSink and the start check it. Entries of
// egress.allowed_hosts that do not parse are the problem of the check egress_allowed_hosts.
func auditCheckpointSink(v *config.Values) error {
	target, err := auditdomain.ParseSink(v.String(keyCheckpointSink))
	if err != nil || target.Kind != auditdomain.SinkS3 {
		return err
	}
	cfg := s3sink.Config{
		Bucket: target.Bucket, Prefix: target.Prefix, Endpoint: v.String(keyCheckpointS3Endpoint),
		Region: v.String(keyCheckpointS3Region), UsePathStyle: v.Bool(keyCheckpointS3PathStyle),
	}
	rules, err := egressRules(v.Strings(keyEgressAllowedHosts))
	if err != nil {
		return nil //nolint:nilerr // reported by egress_allowed_hosts
	}
	return cfg.Validate(rules)
}

// publicURLOrigin requires server.public_url to be an origin: scheme, host, optional port and
// nothing else (16 "Configuration values of this chapter"), because the DPoP htu is this origin plus the path.
func publicURLOrigin(v *config.Values) error {
	if err := httpserver.CheckOrigin(v.String(keyPublicURL)); err != nil {
		return errors.New("server.public_url must be an origin (scheme://host[:port], no path, query or fragment): " + err.Error())
	}
	return nil
}

// corsOrigins requires every entry of api.cors_allowed_origins to be an origin; the chain
// compares the Origin header with the entries exactly.
func corsOrigins(v *config.Values) error {
	for i, o := range v.Strings("api.cors_allowed_origins") {
		if err := httpserver.CheckOrigin(o); err != nil {
			return fmt.Errorf("api.cors_allowed_origins entry %d must be an origin (scheme://host[:port]): %w", i+1, err)
		}
	}
	return nil
}

// jobsSchema holds jobs.schema to an unquoted identifier other than public and pg_* (M1-14):
// River puts the name into its statements as it is, and the domain schema stays free of River's
// tables (R-AR-09).
func jobsSchema(v *config.Values) error { return jobs.ValidateSchema(v.String("jobs.schema")) }

// listenersDistinct rejects a public and an internal listener that would bind the same socket:
// equal ports other than 0 on equal hosts, or when either host is empty, 0.0.0.0 or ::. Port 0
// may repeat because tests bind port 0 (PLAN P-10). IPv4-mapped IPv6 addresses count as their
// IPv4 address, and an unspecified address with an IPv6 zone counts as unspecified.
func listenersDistinct(v *config.Values) error {
	if listenersConflict(v.String("server.listen_addr"), v.String("server.internal_listen_addr")) {
		return errors.New("the public and the internal listener must not share a port on the same or an unspecified address; only port 0 may repeat")
	}
	return nil
}

// listenersConflict compares two canonical listen addresses (config.KindListenAddr).
func listenersConflict(a, b string) bool {
	hostA, portA, errA := net.SplitHostPort(a)
	hostB, portB, errB := net.SplitHostPort(b)
	if errA != nil || errB != nil || portA != portB || portA == "0" {
		return false
	}
	if hostA == "" || hostB == "" {
		return true
	}
	addrA, errA := netip.ParseAddr(hostA)
	addrB, errB := netip.ParseAddr(hostB)
	if errA != nil || errB != nil {
		return false
	}
	addrA, addrB = addrA.Unmap(), addrB.Unmap()
	return unspecified(addrA) || unspecified(addrB) || addrA == addrB
}

// unspecified reports 0.0.0.0 and ::, also with an IPv6 zone: the kernel binds the wildcard for
// "::%eth0" as for "::".
func unspecified(a netip.Addr) bool { return a.WithZone("").IsUnspecified() }

// jsonLimitAboveMessage requires the JSON body limit to be strictly greater than the message
// size: the envelope of a message is small against the gap of the defaults, and a separate value
// for it would be a guess without measurement (02 "Configuration loading" item 4).
func jsonLimitAboveMessage(v *config.Values) error {
	if v.Int("http.max_json_body_bytes") <= v.Int("message.max_content_bytes") {
		return errors.New("http.max_json_body_bytes must be greater than message.max_content_bytes")
	}
	return nil
}
