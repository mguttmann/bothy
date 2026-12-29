// SPDX-License-Identifier: Apache-2.0

package app

import (
	"slices"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/cloud/domain"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/kernel/textcheck"
)

// subjectService is the log subject without an ID.
const subjectService = "service"

// noID refuses the zero UUID, which names nothing.
const noID = "not the zero UUID"

// maxLabel is the longest label in characters.
const maxLabel = 64

// checkLabel checks the name of an account.
func checkLabel(pointer, label string) error {
	if n := utf8.RuneCountInString(label); n == 0 || n > maxLabel {
		return invalid(pointer, "1 to 64 characters")
	}
	if strings.Contains(label, "@") {
		return invalid(pointer, "a name and no address")
	}
	return checkText(pointer, label)
}

// cleanLogin names a local login that cannot be stored and replaces it by the oldest possible
// none, so the stored one stays. It reports whether a is the active login. One was named before it
// when active is true.
func cleanLogin(at string, a *cloud.Account, active bool, bad *skipped) bool {
	err := checkPast(at+"/local_login_since", a.LocalLoginSince)
	switch a.LocalLogin {
	case cloud.LoginNone, cloud.LoginAvailable:
	case cloud.LoginActive:
		if active {
			err = invalid(at+"/local_login", "only one account can be the active login")
		}
	default:
		err = invalid(at+"/local_login", "none, available or active")
	}
	if bad.name(err) {
		a.LocalLogin, a.LocalLoginSince = cloud.LoginNone, domain.Earliest
	}
	return a.LocalLogin == cloud.LoginActive
}

// cleanUsage names the members of a reading and the expiry that cannot be stored and leaves them out.
func cleanUsage(at string, a *cloud.Account, now time.Time, bad *skipped) {
	if !a.Usage.ReadAt.IsZero() && bad.name(checkPast(at+"/usage/read_at", a.Usage.ReadAt)) {
		a.Usage = cloud.Usage{}
	}
	for _, w := range []struct {
		pointer string
		window  *cloud.Window
	}{{"/usage/five_hour", &a.Usage.FiveHour}, {"/usage/seven_day", &a.Usage.SevenDay}} {
		if p := w.window.Percent; p != nil && (*p < 0 || *p > 100) {
			bad.name(invalid(at+w.pointer+"/used_percent", "0 to 100"))
			*w.window = cloud.Window{}
		}
		cleanFuture(at+w.pointer+"/resets_at", &w.window.ResetsAt, now, bad)
	}
	cleanFuture(at+"/login_expires_at", &a.LoginExpiresAt, now, bad)
}

// cleanFuture names a time that is out of range and leaves it out; the zero time is an absent one.
func cleanFuture(pointer string, t *time.Time, now time.Time, bad *skipped) {
	if !t.IsZero() && !domain.PlausibleTime(*t, now) {
		bad.name(invalid(pointer, "the time is out of range"))
		*t = time.Time{}
	}
}

// cleanSession names the optional members of a session that cannot be stored and leaves them out:
// its state must arrive all the same.
func cleanSession(at string, c *cloud.SessionReport, bad *skipped) {
	if c.Branch != "" && bad.name(checkBranch(at+"/branch", c.Branch)) {
		c.Branch = ""
	}
	if c.SessionRef != "" && !domain.ValidSessionRef(c.SessionRef) {
		bad.name(invalid(at+"/session_ref", "no session ID"))
		c.SessionRef = ""
	}
	if c.PullRequestURL != "" && !domain.ValidPullRequestURL(c.PullRequestURL) {
		bad.name(invalid(at+"/pull_request_url", "no address of a pull request"))
		c.PullRequestURL = ""
	}
	if c.UnclearMessageID != "" && (c.State != domain.StateMessageUnclear || !domain.ValidMessageID(c.UnclearMessageID)) {
		bad.name(invalid(at+"/unclear_message_id", "32 hex digits, and only with the state message_unclear"))
		c.UnclearMessageID = ""
	}
	cleanID(at+"/thread_id", &c.ThreadID, bad)
	cleanID(at+"/account_id", &c.AccountID, bad)
}

// cleanID names the zero UUID and leaves it out.
func cleanID(pointer string, id **ids.ID, bad *skipped) {
	if *id != nil && (*id).IsZero() {
		bad.name(invalid(pointer, noID))
		*id = nil
	}
}

func checkBranch(pointer, branch string) error {
	if !domain.ValidBranch(branch) {
		return invalid(pointer, "no name of a branch")
	}
	return checkText(pointer, branch)
}

func checkLog(at string, e cloud.LogEntry) error {
	switch {
	case e.ID.IsZero():
		return invalid(at+"/id", noID)
	case !slices.Contains([]string{"started", "changed", "stopped"}, e.Action):
		return invalid(at+"/action", "started, changed or stopped")
	case !slices.Contains([]string{"session", "account", subjectService}, e.Subject):
		return invalid(at+"/subject", "session, account or service")
	case (e.Subject == subjectService) != e.SubjectID.IsZero():
		return invalid(at+"/subject_id", "present exactly when the subject is no service")
	case !domain.ValidCode(e.Code):
		return invalid(at+"/code", "no code")
	}
	return checkPast(at+"/occurred_at", e.OccurredAt)
}

// checkPast refuses a time before the first possible report. One ahead of the clock is no error:
// it counts as now.
func checkPast(pointer string, t time.Time) error {
	if !domain.PlausibleTime(t, t) {
		return invalid(pointer, "the time is out of range")
	}
	return nil
}

// checkText refuses control and bidi characters and the known forms of a secret, which must never
// be stored here (28 section 9). The answer never repeats the text.
func checkText(pointer, s string) error {
	if textcheck.DisplayText(s) != nil {
		return invalid(pointer, "control characters are not allowed")
	}
	if domain.LooksLikeSecret(s) {
		return invalid(pointer, "the text has the form of a token")
	}
	return nil
}

// checkTask checks what a service says about a task, without the task.
func checkTask(at string, r cloud.AccountTaskReport, now time.Time) error {
	switch r.State {
	case cloud.TaskLink:
		if !domain.ValidLink(r.Link) {
			return invalid(at+"/link", "no https address")
		}
		if !r.LinkExpiresAt.After(now) || !domain.PlausibleTime(r.LinkExpiresAt, now) {
			return invalid(at+"/link_expires_at", "the time is out of range")
		}
	case cloud.TaskRefused:
		if !domain.ValidCode(r.Code) {
			return invalid(at+"/code", "a refusal needs a code")
		}
	case cloud.TaskDone:
	default:
		return invalid(at+"/state", "link, done or refused")
	}
	return nil
}

// maxInterval is the longest time between two reports in seconds.
const maxInterval = 86400

func checkAlert(at string, a cloud.Alert) error {
	if !domain.ValidCode(a.Code) {
		return invalid(at+"/code", "no code")
	}
	return checkPast(at+"/since", a.Since)
}
