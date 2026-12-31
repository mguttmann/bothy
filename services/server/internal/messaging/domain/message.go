// SPDX-License-Identifier: Apache-2.0

package domain

import (
	"crypto/sha256"
	"encoding/binary"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// Field error codes of the message rules (brief M1-56 D2, D5, D8).
const (
	// FieldNotUUIDv7 marks a client_msg_id that is not a UUIDv7.
	FieldNotUUIDv7 = "not_uuid_v7"
	// FieldNotEnabled marks a member whose function this server version does not build yet (06
	// section 5 item 3).
	FieldNotEnabled = "not_enabled"
	// FieldEmpty marks a text message without a non-space character.
	FieldEmpty = "empty"
	// FieldInvalid marks content PostgreSQL cannot store (U+0000).
	FieldInvalid = "invalid"
	// FieldNotInThread marks a reply to a message outside the thread, or to an unknown one.
	FieldNotInThread = "not_in_thread"
	// FieldMentionMismatch marks mention_ids that differ from the resolved set.
	FieldMentionMismatch = "mention_mismatch"
	// FieldTooManyMentions marks more than message.max_mentions distinct handles.
	FieldTooManyMentions = "too_many_mentions"
	// FieldRequiredForForumPost marks a forum post without first_message.
	FieldRequiredForForumPost = "required_for_forum_post"
	// FieldRunMismatch marks a run_id that does not name an active run of the calling agent in the
	// target thread (M2-19 design notes 3 to 5).
	FieldRunMismatch = "run_mismatch"
)

// RunMismatchDetail is the one detail of every run_mismatch, here and in the answer check of runs,
// so the answers of a person, an unknown run, a run of another thread and one of another agent
// are equal (M2-19 design note 4 b).
const RunMismatchDetail = "run_id does not name an active run of the calling agent in this thread"

// CheckRunID is the body rule of MessageCreate.run_id for a principal of kind (M2-19 design note
// 3): absent passes; an agent's run_id passes unchanged to runs, which checks the run; any other
// principal gets 400 validation_failed on /run_id with run_mismatch, because a run belongs to an
// agent.
func CheckRunID(kind string, runID *ids.ID) error {
	if runID == nil || kind == "agent" {
		return nil
	}
	return fieldError("/run_id", FieldRunMismatch, RunMismatchDetail)
}

// CheckFirstMessageRunID refuses first_message.run_id and first_message.result_of_run_id of
// createThread for every principal (M2-19 design note 5): a thread created by the request has no
// run.
func CheckFirstMessageRunID(runID, resultOf *ids.ID) error {
	if runID != nil {
		return fieldError("/first_message/run_id", FieldRunMismatch, RunMismatchDetail)
	}
	if resultOf != nil {
		return fieldError("/first_message/result_of_run_id", FieldRunMismatch, ResultMismatchDetail)
	}
	return nil
}

// ResultMismatchDetail is the one detail of every run_mismatch of result_of_run_id, here and in the
// check of runs, so the answers tell no run apart.
const ResultMismatchDetail = "result_of_run_id does not name the ended run of the calling agent in this thread whose invocation token the request carries"

// CheckResultOfRunID is the body rule of MessageCreate.result_of_run_id (CA-TEAM-RESULT) for a
// principal and a message of kind: absent passes; otherwise the principal is an agent
// (run_mismatch), the message a text without run_id (invalid). runs checks the run.
func CheckResultOfRunID(principal string, kind Kind, runID, resultOf *ids.ID) error {
	const pointer = "/result_of_run_id"
	switch {
	case resultOf == nil:
		return nil
	case principal != string(OriginAgent):
		return fieldError(pointer, FieldRunMismatch, ResultMismatchDetail)
	case runID != nil:
		return fieldError(pointer, FieldInvalid, "result_of_run_id does not go together with run_id")
	case kind != KindText:
		return fieldError(pointer, FieldInvalid, "result_of_run_id needs kind text")
	}
	return nil
}

// Origin is messages.origin (09 section 3.2): set by the server, never by a client.
type Origin string

// The origins of a message; import is written only by the import interface (M8-11).
const (
	OriginHuman  Origin = "human"
	OriginAgent  Origin = "agent"
	OriginApp    Origin = "app"
	OriginImport Origin = "import"
	OriginSystem Origin = "system"
)

// Kind is messages.kind (03 messages).
type Kind string

// The kinds; text and system since M1, run since M2-05 (voice M3-09, card M2-15).
const (
	KindText   Kind = "text"
	KindVoice  Kind = "voice"
	KindCard   Kind = "card"
	KindRun    Kind = "run"
	KindSystem Kind = "system"
)

// SystemThreadReopened is the system_code of the line a reopening message leaves (03 messages,
// R-DM-34). The column CHECK holds every code of 03.
const SystemThreadReopened = "thread.reopened"

// SystemAgentSessionResumeFailed is the system_code of the fail-open line of an agent session
// (03 messages, R-DM-42, 09 9.5 item 4): the runtime no longer knew the bound session and the
// adapter started a new one. Its author is the run's agent; it never reopens a closed thread.
const SystemAgentSessionResumeFailed = "agent_session.resume_failed"

// systemCodes are the values of the CHECK on messages.system_code (03 messages).
var systemCodes = map[string]bool{SystemThreadReopened: true, SystemAgentSessionResumeFailed: true}

// IsSystemCode reports whether code is a system_code of 03, so a caller never writes a line the
// CHECK would refuse with a database error.
func IsSystemCode(code string) bool { return systemCodes[code] }

// ContentFormat is content_format 1: CommonMark 0.31.2 without raw HTML, with mention tokens.
const ContentFormat = 1

// Message is one row of messages as M1 writes and reads it. Zero values are NULL.
type Message struct {
	ID, ThreadID, ChannelID ids.ID
	// ThreadSeq is the gapless position in the thread.
	ThreadSeq int64
	// AuthorID is the author; for a system line the principal whose message caused it.
	AuthorID ids.ID
	// ClientMsgID is the idempotency key of the author; generated by the server for a system line.
	ClientMsgID ids.ID
	// PayloadSHA256 is the canonical request hash (RequestHash).
	PayloadSHA256 []byte
	Origin        Origin
	Kind          Kind
	// SystemCode is set exactly for KindSystem.
	SystemCode string
	// ContentMD is the content byte for byte; empty for a system line.
	ContentMD string
	// ContentFormat is the dialect version (smallint).
	ContentFormat int16
	// ReplyToID is the quoted message of the same thread; zero for none.
	ReplyToID ids.ID
	// Silent suppresses notifications.
	Silent bool
	// HasAttachments is messages.has_attachments (M3-07): true exactly when the message was
	// created with at least one attachment and is not deleted (the CHECK
	// messages_has_attachments_deleted_check holds the second half).
	HasAttachments bool
	// TeamHandle is messages.team_handle (FIX-TEAM-MEMBER-ATTRIBUTION, 09 3.9.2): the handle of the
	// team member whose reply a team copy carries; empty for every other message. One agent can
	// be several members, so the author alone does not name the member.
	TeamHandle string
	// RunID is the run of a live box anchor (KindRun, M2-05); zero for every other message.
	RunID ids.ID
	// ImportItemID is the import_items row of an imported message (origin import, M8-11); zero for
	// every other message.
	ImportItemID ids.ID
	// TriggerState is trigger_state of a message of a person (09 section 6), "" while NULL;
	// TriggerStateReason is set for failed and cancelled; TriggerStateAt is zero while NULL. They
	// are not content: a tombstone keeps them (03 messages).
	TriggerState, TriggerStateReason string
	TriggerStateAt                   time.Time
	// Version is the row version, 1 at creation.
	Version int64
	// EditedAt, DeletedAt and DeletedBy are zero until M1-58 edits or deletes.
	EditedAt, DeletedAt time.Time
	DeletedBy           ids.ID
	// CreatedAt is the creation time.
	CreatedAt time.Time
	// SearchLanguage is the text search configuration of the content (messages.search_language,
	// docs/spec/14-search.md 3.1): the use case sets it before the insert; the store writes it once
	// and never reads it back, so a loaded message has "" (docs/DECISIONS.md D-M3-13-10).
	SearchLanguage string
}

// OriginFor returns the origin of a message by a principal of kind (user, agent or app; 09
// section 3.2). Errors: internal for a kind that never writes messages (host, anonymous).
func OriginFor(kind string) (Origin, error) {
	switch kind {
	case "user":
		return OriginHuman, nil
	case "agent":
		return OriginAgent, nil
	case "app":
		return OriginApp, nil
	}
	return "", errs.New(errs.CodeInternalError, "messaging: a principal of this kind writes no messages")
}

// fieldError is a validation_failed with one field error.
func fieldError(pointer, code, detail string) error {
	return errs.New(errs.CodeValidationFailed, detail).WithFields(errs.FieldError{Pointer: pointer, Code: code, Detail: detail})
}

// CheckClientMsgID refuses an id that is not a UUIDv7 with the RFC variant; the time inside is
// not checked, so an outbox may send old entries (04 section 5.1 point 5).
func CheckClientMsgID(id [16]byte) error {
	if id[6]>>4 != 7 || id[8]>>6 != 0b10 {
		return fieldError("/client_msg_id", FieldNotUUIDv7, "client_msg_id is not a UUIDv7")
	}
	return nil
}

// CheckContent checks the content of a text message (brief D2): a non-space character, no
// U+0000 (PostgreSQL text cannot hold it), at most maxBytes UTF-8 bytes. The content itself is
// stored unchanged (SEC-IN-4). Errors: validation_failed on /content_md, payload_too_large naming
// message.max_content_bytes.
func CheckContent(content string, maxBytes int) error {
	if len(content) > maxBytes {
		return errs.New(errs.CodePayloadTooLarge, "content_md is larger than message.max_content_bytes")
	}
	if strings.IndexByte(content, 0) >= 0 {
		return fieldError("/content_md", FieldInvalid, "content_md contains U+0000")
	}
	if strings.IndexFunc(content, func(r rune) bool { return !unicode.IsSpace(r) }) < 0 {
		return fieldError("/content_md", FieldEmpty, "content_md has no visible character")
	}
	return nil
}

// CheckMentionCount refuses more than maxMentions distinct handles (03 messages, content format
// item 5).
func CheckMentionCount(handles []string, maxMentions int) error {
	if len(handles) > maxMentions {
		return fieldError("/content_md", FieldTooManyMentions, "content_md names more handles than message.max_mentions")
	}
	return nil
}

// NotEnabled is the 400 of a member whose function M1 does not build (brief D2).
func NotEnabled(pointer string) error {
	return fieldError(pointer, FieldNotEnabled, "this member is not enabled in this server version")
}

// NotInThread is the 400 of a reply target outside the thread; an unknown id gets the same.
func NotInThread() error {
	return fieldError("/reply_to_message_id", FieldNotInThread, "the message is not in this thread")
}

// MentionMismatch is the 400 of mention_ids that differ from the resolved set.
func MentionMismatch() error {
	return fieldError("/mention_ids", FieldMentionMismatch, "mention_ids differ from the mentions of content_md")
}

// RequiredForForumPost is the 400 of a forum post without first_message.
func RequiredForForumPost() error {
	return fieldError("/first_message", FieldRequiredForForumPost, "a forum post needs its first message")
}

// HashInput are the fields of the canonical request (04 section 5.1 point 3).
type HashInput struct {
	// Context is "thread:<id>" for createMessage, "new-thread:..." for createThread (brief D8).
	Context string
	// Kind is the message kind; an absent kind is "text".
	Kind string
	// Content is content_md.
	Content string
	// ReplyTo is the reply target id, "" for none.
	ReplyTo string
	// AttachmentIDs are the attachment ids in request order.
	AttachmentIDs []string
	// RunID is run_id, "" when absent (M2-15).
	RunID string
	// Card is the canonical form of the components (messaging.CheckedCard.Canonical); nil
	// without components (M2-15).
	Card []byte
}

// hashVersion starts the encoding; a new encoding gets a new prefix, never an edit.
// hashVersionCard is the encoding of a request with components or run_id (M2-15 design note
// 6 c): the fields of v1 in v1 order, then run_id and the canonical card.
const (
	hashVersion     = "bothy-msg-v1"
	hashVersionCard = "bothy-msg-v2"
)

// RequestHash returns client_payload_sha256 (brief D3): SHA-256 over the version prefix, then each
// field as uvarint(length) and its bytes, so JSON key order and white space cannot change it and
// no field boundary can move. A request with neither RunID nor Card keeps bothy-msg-v1 byte for
// byte, so a message stored before M2-15 still replays; one with either uses bothy-msg-v2 (ruling
// D-M2-15-7).
func RequestHash(in HashInput) []byte {
	h := sha256.New()
	fields := [][]byte{[]byte(in.Context), []byte(in.Kind), []byte(in.Content), []byte(in.ReplyTo),
		[]byte(strings.Join(in.AttachmentIDs, ","))}
	if in.RunID == "" && in.Card == nil {
		h.Write([]byte(hashVersion))
	} else {
		h.Write([]byte(hashVersionCard))
		fields = append(fields, []byte(in.RunID), in.Card)
	}
	for _, f := range fields {
		var n [binary.MaxVarintLen64]byte
		h.Write(n[:binary.PutUvarint(n[:], uint64(len(f)))])
		h.Write(f)
	}
	return h.Sum(nil)
}

// SystemLine returns the system line code leaves at seq in the thread (brief D6): kind system,
// origin system, empty content, silent, author the principal whose message caused it, a new
// server client_msg_id and the hash of its own canonical form.
func SystemLine(code string, thread, channel, author ids.ID, seq int64) Message {
	return Message{
		ID: ids.New(), ThreadID: thread, ChannelID: channel, ThreadSeq: seq, AuthorID: author, ClientMsgID: ids.New(),
		PayloadSHA256: RequestHash(HashInput{Context: "system:" + code, Kind: string(KindSystem)}),
		Origin:        OriginSystem, Kind: KindSystem, SystemCode: code, ContentFormat: ContentFormat, Silent: true, Version: 1,
	}
}

// SystemNote returns a note of the server with text in the thread at seq (stage AR, 09 5.8.4):
// origin system, kind text, silent, a new server client_msg_id and the hash of its own canonical
// form; it never triggers and creates no hint.
func SystemNote(text string, thread, channel, author ids.ID, seq int64) Message {
	return Message{
		ID: ids.New(), ThreadID: thread, ChannelID: channel, ThreadSeq: seq, AuthorID: author, ClientMsgID: ids.New(),
		PayloadSHA256: RequestHash(HashInput{Context: "system-note", Kind: string(KindText), Content: text}),
		Origin:        OriginSystem, Kind: KindText, ContentMD: text, ContentFormat: ContentFormat, Silent: true, Version: 1,
	}
}

// TeamCopy returns the copy of a message's content by author with origin at seq in the thread (a
// team input in a member's work thread or the mirror of a member's reply in the team channel,
// docs/spec/09-agents.md 3.9.2 and 3.9.4): kind text, silent, no reply and no attachments, a new
// server client_msg_id and the hash of its own canonical form, whose context names the source.
// The acceptance of runs never decides it as a trigger (MessagePosted.Relay). It is always silent:
// the Claude Code runner tells an owner's message written in the work thread from a copy by that
// (09 18.5, FIX-RUNNER-TEAM-OWNER-CODES).
func TeamCopy(text string, source, thread, channel, author ids.ID, origin Origin, seq int64, handle string) Message {
	return Message{
		ID: ids.New(), ThreadID: thread, ChannelID: channel, ThreadSeq: seq, AuthorID: author, ClientMsgID: ids.New(),
		PayloadSHA256: RequestHash(HashInput{Context: "team-copy:" + source.String(), Kind: string(KindText), Content: text}),
		Origin:        origin, Kind: KindText, ContentMD: text, ContentFormat: ContentFormat, Silent: true, Version: 1, TeamHandle: handle,
	}
}

// RunAnchor returns the live box anchor of run by agent at seq in the thread (09 section 5.4,
// M2-05): kind run, origin agent, empty content, silent (the anchor notifies nobody), a new server
// client_msg_id and the hash of its own canonical form, whose context names the run.
func RunAnchor(run, thread, channel, agent ids.ID, seq int64) Message {
	return Message{
		ID: ids.New(), ThreadID: thread, ChannelID: channel, ThreadSeq: seq, AuthorID: agent, ClientMsgID: ids.New(),
		PayloadSHA256: RequestHash(HashInput{Context: "run-anchor:" + run.String(), Kind: string(KindRun)}),
		Origin:        OriginAgent, Kind: KindRun, ContentFormat: ContentFormat, RunID: run, Silent: true, Version: 1,
	}
}

// triggerStates are the values of schema TriggerState (09 section 6); true marks the states that
// carry a reason (03 messages_trigger_reason_check).
var triggerStates = map[string]bool{
	"received": false, "queued": false, "working": false, "done": false, "failed": true, "cancelled": true,
	"followup_delivered": false,
}

// CheckTriggerState accepts a value of schema TriggerState with a non-empty reason exactly for
// failed and cancelled. The caller (runs) builds both, so a refusal is a programming error.
// Errors: internal.
func CheckTriggerState(state, reason string) error {
	withReason, ok := triggerStates[state]
	if !ok {
		return errs.New(errs.CodeInternalError, "messaging: an unknown trigger state")
	}
	if withReason != (reason != "") {
		return errs.New(errs.CodeInternalError, "messaging: a trigger state reason that does not fit the state")
	}
	return nil
}

// TruncateForEvent returns content cut to the longest prefix at a character boundary for which
// fits reports true, and whether it cut (04 payload rule 2, brief D7). fits must be monotonic:
// a shorter prefix never fits worse. When not even the empty prefix fits it returns "" and true.
func TruncateForEvent(content string, fits func(prefix string) bool) (string, bool) {
	if fits(content) {
		return content, false
	}
	// P(n) = fits(content[:runeStart(n)]) is monotonic in n, true at lo and false at hi.
	lo, hi := 0, len(content)
	for hi-lo > 1 {
		mid := lo + (hi-lo)/2
		if fits(content[:runeStart(content, mid)]) {
			lo = mid
		} else {
			hi = mid
		}
	}
	return content[:runeStart(content, lo)], true
}

// runeStart returns the largest character boundary at or below i.
func runeStart(s string, i int) int {
	if i >= len(s) {
		return len(s)
	}
	for i > 0 && !utf8.RuneStart(s[i]) {
		i--
	}
	return i
}
