// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"net/netip"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

// Earliest is before every report: the cloud agents are younger.
var Earliest = time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC)

// branchForm refuses the characters git refuses in a branch, @, and a first character /, . or -. The
// check of cloud_sessions.branch names the same characters, and none by a class.
var branchForm = regexp.MustCompile(`^[^\x00-\x20\x7f~^:?*\[\\@/.-][^\x00-\x20\x7f~^:?*\[\\@]{0,254}$`)

var (
	refForm     = regexp.MustCompile(`^session_[A-Za-z0-9_-]{1,128}$`)
	messageForm = regexp.MustCompile(`^[0-9a-f]{32}$`)
	codeForm    = regexp.MustCompile(`^[a-z][a-z0-9_]{0,63}$`)
)

// ValidBranch reports whether s can be the name of a branch.
func ValidBranch(s string) bool { return utf8.ValidString(s) && branchForm.MatchString(s) }

// ValidSessionRef reports whether s is a session ID of the provider.
func ValidSessionRef(s string) bool { return refForm.MatchString(s) }

// ValidMessageID reports whether s is the random ID of a message (28 section 6.1).
func ValidMessageID(s string) bool { return messageForm.MatchString(s) }

// ValidCode reports whether s is a code of a service.
func ValidCode(s string) bool { return codeForm.MatchString(s) }

var (
	versionForm = regexp.MustCompile(`^[0-9A-Za-z.+_-]{1,64}$`)
	pullForm    = regexp.MustCompile(`^https://([A-Za-z0-9.-]{1,253})(?::([0-9]{1,5}))?/[A-Za-z0-9._/-]{1,400}/(pull|merge_requests)/[0-9]{1,9}$`)
	linkForm    = regexp.MustCompile(`^https://([A-Za-z0-9.-]{1,253})(?::([0-9]{1,5}))?(?:[/?][!-~]*)?$`)
	labelForm   = regexp.MustCompile(`^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$`)
)

// maxLink is the longest link of a sign-in in bytes.
const maxLink = 2048

// ValidVersion reports whether s can be the version of a service.
func ValidVersion(s string) bool { return versionForm.MatchString(s) }

// ValidPullRequestURL reports whether s is the address of a pull or merge request and nothing else.
func ValidPullRequestURL(s string) bool { return validOrigin(pullForm.FindStringSubmatch(s)) }

// ValidLink reports whether s is an https address without a user name, in printable ASCII.
func ValidLink(s string) bool {
	return len(s) <= maxLink && validOrigin(linkForm.FindStringSubmatch(s))
}

// validOrigin checks the host and the port that a form found: a name of labels or an IPv4 address in
// its usual form, not the device that opens the address, and a port in range.
func validOrigin(found []string) bool {
	if found == nil {
		return false
	}
	labels := strings.Split(strings.ToLower(found[1]), ".")
	for _, l := range labels {
		if !labelForm.MatchString(l) {
			return false
		}
	}
	last := labels[len(labels)-1]
	if last == "localhost" {
		return false
	}
	// A browser takes a host that ends with a number for an address, whatever its form: 127.1, 0x7f000001.
	if strings.HasPrefix(last, "0x") || strings.Trim(last, "0123456789") == "" {
		a, err := netip.ParseAddr(found[1])
		if err != nil || a.IsLoopback() || a.IsUnspecified() {
			return false
		}
	}
	port, err := strconv.Atoi(found[2])
	return found[2] == "" || (err == nil && port >= 1 && port <= 65535)
}

// farthest is how far ahead a reset or an expiry may lie.
const farthest = 10 * 365 * 24 * time.Hour

// PlausibleTime reports whether a reported time lies between 2020 and ten years after now.
func PlausibleTime(t, now time.Time) bool {
	return !t.Before(Earliest) && !t.After(now.Add(farthest))
}

// secretForm matches the known forms of a credential: keys of Anthropic and OpenAI, tokens of
// GitHub, GitLab, Slack, AWS and this server, webhook secrets, JSON Web Tokens and PEM blocks. A form
// starts at a word, so the branch work/task-cleanup is none.
var secretForm = regexp.MustCompile(`(?i)(^|[^a-z0-9])(sk-(ant|proj|svcacct|admin)-|sk-[a-z0-9]{20}|gh[pousr]_[a-z0-9]{8}|github_pat_|glpat-|xox[abeprs]-|bothy_(agt|app|pat|whi|hpc|pvw)_[a-z0-9]{16}|` +
	`wh(sec|sk)_|akia[0-9a-z]{12}|eyj[a-z0-9_-]{8,}\.[a-z0-9_-]+)|-----begin`)

// LooksLikeSecret reports whether s contains a known form of a credential.
func LooksLikeSecret(s string) bool { return secretForm.MatchString(s) }
