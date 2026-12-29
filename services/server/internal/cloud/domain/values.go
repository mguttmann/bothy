// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"regexp"
	"time"
)

// earliest is before every report: the cloud agents are younger.
var earliest = time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC)

// farthest is how far ahead a reset or an expiry may lie.
const farthest = 10 * 365 * 24 * time.Hour

// PlausibleTime reports whether a reported time lies between 2020 and ten years after now.
func PlausibleTime(t, now time.Time) bool {
	return !t.Before(earliest) && !t.After(now.Add(farthest))
}

// secretForm matches the known forms of a credential: keys of Anthropic and OpenAI, tokens of
// GitHub, GitLab, Slack, AWS and Bothy, webhook secrets, JSON Web Tokens and PEM blocks. A form
// starts at a word, so the branch work/task-cleanup is none.
var secretForm = regexp.MustCompile(`(?i)(^|[^a-z0-9])(sk-(ant|proj|svcacct|admin)-|sk-[a-z0-9]{20}|gh[pousr]_[a-z0-9]{8}|github_pat_|glpat-|xox[abeprs]-|bothy_[a-z]+_[a-z0-9]{6}|` +
	`wh(sec|sk)_|akia[0-9a-z]{12}|eyj[a-z0-9_-]{8,}\.[a-z0-9_-]+)|-----begin`)

// LooksLikeSecret reports whether s contains a known form of a credential.
func LooksLikeSecret(s string) bool { return secretForm.MatchString(s) }
