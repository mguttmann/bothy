// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"github.com/OWNER/bothy/services/server/internal/notify/adapters/fcm"
	"github.com/OWNER/bothy/services/server/internal/platform/config"
)

// pushConfigKeys returns the keys of the job notify.push_send (13 "Configuration values of this
// chapter", 03 section 9 for push.max_consecutive_failures; M3-19) and of the APNs adapter
// (push.ttl and push.apns.*, M3-20), of the FCM adapter (push.fcm.*, M3-21) and of registerPush
// (push.registration_field_max_bytes, M3-22).
func pushConfigKeys() []config.Key {
	return append([]config.Key{
		{Name: "push.max_age", Kind: config.KindDuration, Default: "1h", Min: "1s", Chapter: chapter13,
			Doc: "A hint not yet accepted by the provider after this age is dropped."},
		{Name: "push.retry_base", Kind: config.KindDuration, Default: "2s", Min: minDeadline, Chapter: chapter13,
			Doc: "Base of the retry backoff of a push."},
		{Name: "push.retry_cap", Kind: config.KindDuration, Default: "5m", Min: minDeadline, Chapter: chapter13,
			Doc: "Largest retry backoff of a push."},
		{Name: "push.max_concurrent_requests", Kind: config.KindInt, Default: defaultPushWorkers, Min: "1", Max: "100000", Chapter: chapter13,
			Doc: "Concurrent provider requests per process; the default equals jobs.queue.push.max_workers."},
		{Name: "push.max_consecutive_failures", Kind: config.KindInt, Default: "0", Min: "0", Max: "100000", Chapter: chapter03,
			Doc: "Consecutive transient failures after which a push registration is deactivated; 0 never deactivates one for them."},
		{Name: "push.registration_field_max_bytes", Kind: config.KindInt, Default: "1024", Min: "64", Max: "2048", Chapter: chapter13,
			Doc: "Largest token and app_id of a push registration in bytes, so a token always fits the unique key (provider, token)."},
		{Name: fcm.KeyProjectID, Kind: config.KindString, Default: "", Chapter: chapter13,
			Doc: "Firebase project of the FCM adapter; empty disables FCM."},
		{Name: fcm.KeyServiceAccountRef, Kind: config.KindSecretRef, Default: "file:<secrets.dir>/fcm_service_account.json", Chapter: chapter13,
			Doc: "Reference of the service account JSON of the FCM adapter; read only when push.fcm.project_id is set."},
	}, apnsConfigKeys()...)
}

// apnsConfigKeys returns push.ttl and the keys push.apns.* of the APNs adapter (13 5.1, 11 and
// 17; brief M3-20 design note 2). The bounds of push.apns.jwt_refresh_interval are Apple's rule
// for token updates (13 5.1): the loader refuses a value outside them in every role, so the
// server does not start.
func apnsConfigKeys() []config.Key {
	return []config.Key{
		// The bounds of push.ttl hold in every role: Min makes android.ttl at least one whole
		// second, Max is the FCM limit of 28 days (13 5.2 [Q11]; docs/DECISIONS.md D-M3-21-2).
		{Name: "push.ttl", Kind: config.KindDuration, Default: defaultDay, Min: "1s", Max: "672h", Chapter: chapter13,
			Doc: "Lifetime of a push at the provider (APNs expiration, FCM android.ttl), between 1 second and 28 days."},
		{Name: "push.apns.team_id", Kind: config.KindString, Default: "", Chapter: chapter13,
			Doc: "Apple team ID of the APNs key; APNs is enabled when team ID, key ID and topics are set."},
		{Name: "push.apns.key_id", Kind: config.KindString, Default: "", Chapter: chapter13,
			Doc: "Key ID of the APNs .p8 key."},
		{Name: "push.apns.private_key_ref", Kind: config.KindSecretRef, Default: "", Chapter: chapter13,
			Doc: "Reference to the APNs .p8 key in the secret provider; required when APNs is enabled."},
		{Name: "push.apns.topics", Kind: config.KindStringList, Default: "", Chapter: chapter13,
			Doc: "Allowed bundle IDs (apns-topic) of the apps of this instance."},
		{Name: "push.apns.jwt_refresh_interval", Kind: config.KindDuration, Default: "40m", Min: "20m", Max: "60m", Chapter: chapter13,
			Doc: "Renewal interval of the APNs provider JWT; Apple requires 20 to 60 minutes."},
		// The pause after an APNs configuration error is its own key (srv-notify-4): hints that meet
		// it are retried at its end, so it bounds how long a passing 403 delays them.
		{Name: "push.apns.config_error_pause", Kind: config.KindDuration, Default: "5m", Min: defaultTenSeconds, Max: "60m", Chapter: chapter13,
			Doc: "Pause of APNs sending in one environment after a configuration error; hints that meet it are retried at its end."},
		{Name: "push.apns.retry_5xx_delay", Kind: config.KindDuration, Default: defaultQuarterHour, Min: "1s", Chapter: chapter13,
			Doc: "Wait before a push is retried after an APNs 500 or 503."},
		{Name: "push.apns.time_sensitive_enabled", Kind: config.KindBool, Default: defaultFalse, Chapter: chapter13,
			Doc: "Send input_needed hints with interruption-level time-sensitive."},
	}
}
