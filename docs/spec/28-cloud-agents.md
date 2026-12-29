# 28 Cloud agents

Status: normative, built (CA-03, CA-04), planned (CA-05, CA-06). Normative for work that Bothy
runs in a cloud session of the owner's own Claude account instead of on the host. Built is the
layer below the service: the client layer (5), sending (6), the transcript copy and the turn state
(7). Everything else here binds the tickets of section 14. Decision:
[ADR 0080](../adr/0080-cloud-sessions-through-a-local-cloud-service.md). Rulings:
[CA-02](../decisions.d/CA-02.md), [CA-03](../decisions.d/CA-03.md),
[CA-04](../decisions.d/CA-04.md). Terms: [00-glossary.md](00-glossary.md). Runs and the runner:
[09-agents.md](09-agents.md). Backend policy: [10-backend-policy.md](10-backend-policy.md).

All limits are named configuration values. Their default values are only in section 12.

## 1. Purpose and limits

1. **Only the place changes.** A run that would work on the host works in a cloud session. How
   agents work, their rules, reviews and teams stay as they are.
2. **Owner only.** The accounts are personal subscriptions, so I1 and I2 of
   [10](10-backend-policy.md) apply: a cloud session starts only for a run that the owner
   triggered, and serves nobody else.
3. **The host only controls.** It starts sessions, sends messages, reads transcripts and fetches
   results. No cloud session reaches the host.
4. **Bothy brokers no login.** The Claude Code client signs in and keeps its login in a folder
   of the owner. Bothy names that folder to the client and never reads what is in it.
5. **A cloud session cannot be ended.** The client has no command for it. Section 8 says what a
   stop means then.

## 2. Terms

| Term | Meaning |
|---|---|
| Cloud session | a Claude Code session on a machine of the provider, named by a session ID `session_...` |
| Cloud service | the local program that owns orders, cloud sessions, their messages and transcript copies (`plugins/cloud-service`) |
| Client | the installed Claude Code command line program; the only way to a cloud session |
| Order | the work one cloud session gets, with its limits |
| Marker | the random ID that makes one message unique (6.1) |
| Transcript copy | the entries of a session as the cloud service read them (7.1) |

## 3. Building blocks

| No | Building block | Task | Ticket |
|---|---|---|---|
| A1 | Client layer | starts the client, always with a clean environment and an upper bound (5) | CA-03 |
| A2 | Conversation | messages, transcript copy and turn state of one session (6, 7) | CA-04 |
| A3 | Launch folder and work repository | what goes into the cloud and how results come back | CA-05 |
| A4 | Service | orders, places, limits, loop and a Unix socket of the same user | CA-06 |
| A5 | Account interface | names the account for a session and says whether it may be used; the product ships a provider for one account | CA-06 |

The cloud service is a program of its own and no part of the runner: an orderly stop of the runner
ends its turns ([09](09-agents.md) 18.6), and a cloud session must outlive that.

## 4. Life of a run

Each step is on disk before it is taken.

| Phase | What happens |
|---|---|
| Waiting | no place, no account with room, or starts are paused |
| Launch | the client starts the session with the first message (5.3); the session ID is stored |
| Work | new entries are read and stored (7.1); follow-ups go out in their order (6) |
| End | the turn is over (7.2); the result is handed over |
| Next message | the same session gets it and goes on |

## 5. The client

The facts of this section were read from the client's help text and program text, version 2.1.358,
or measured with it or an earlier one. The first part of the live proof CA-07 recorded the launch,
follow-ups, background work and stop hooks with 2.1.358 (2026-12-29); the tests use these
recordings. What is not recorded yet, for example a compaction or a second page, is tested against
constructed entries that say so.

### 5.1 Environment

The environment of the client is built from nothing. It holds exactly: `PATH` with the system
folders, `HOME`, `USER` and `LOGNAME` from the user database (without the user name the client does
not find its login), `LANG`, `TERM`, `DISABLE_AUTOUPDATER=1` and `CLAUDE_CONFIG_DIR` with the login
folder of the account. The launch adds `CLAUDE_CODE_ASK_BEFORE_CLOUD_UPLOAD=0`, because its folder
holds only what is meant for the session. Nothing is inherited: a variable of another session would
make the client that session's child, and an inherited key would replace the login. The everyday
login folder `~/.claude` is refused, also through a link or in another spelling: another program may
renew that login, and a renewal makes the other copy worthless.

### 5.2 Upper bounds

No wait on a client is without a limit. Each client runs in its own process group. At its limit the
group is killed and awaited for `cloud.kill_grace`; a process that is still there is left behind
and named to the caller. The client also carries the limit itself as an alarm of the operating
system, so it ends when the cloud service died in the meantime.

**Never started** is a proof of its own. The program that sets the alarm and then becomes the client
writes a random word to the standard error when it could not become the client, or when the limit
was over before that. The client never sees the word. An exit code proves nothing: a client that
handed a message over can end with any code, also with 124 or 127.

### 5.3 Launch

The client creates a session only in a terminal, so it runs in a pseudo terminal:

`--setting-sources user --forward-home-settings false --settings <environment ID> --model <model>
--effort <effort> --name <title> --permission-mode <mode> --cloud <first message>`

1. A value that is empty, starts with a dash or holds a NUL byte is refused before the start.
2. The one dialog that is answered is the trust in the launch folder. The service moves to "Yes, I
   trust this folder" and confirms only once the client shows that choice as selected. A key in the
   first moment can get lost, or the client draws the dialog again with "No" selected. So each key
   follows the newest whole drawing, and the arrow key is pressed again when nothing is drawn after
   it, at most ten times. The confirming key is never repeated without a new drawing: a client that
   stalls takes it later, and a second one would answer the next dialog. When it is lost, the
   launch ends at `cloud.launch_timeout`, and the service of the orders tries again (step 5).
3. **Every other dialog ends the launch without a key.** An answer nobody chose could upload, buy
   or allow something. A dialog is recognised by its closing line, compared without spaces and
   case, since the client may draw spaces as cursor moves.
4. The session ID comes from the line `View: https://claude.ai/code/session_...`, or from
   `--teleport session_...` when that line is missing. It counts only when the character after it
   was read too: output arrives in pieces, and half an ID is a wrong ID. The title above may name
   another session and is never searched.
5. A launch without an ID **may still have created a session**, except when the client never
   started (5.2). It is repeated only on purpose, with the same marker.

The first message is an argument of the client and can be seen in the process list of the host by
its user and by an administrator. It names the order and carries no secret.

### 5.4 Sending

`-p --cloud <session ID> --output-format json`, with the message on the standard input. The message
counts as taken only on exit code 0 with `{"ok": true, "session_id": <the same ID>}`. Every other
outcome proves nothing: the service may have the message although the client failed. The one
exception is a client that never started (5.2).

### 5.5 Reading

`-p --input-format stream-json --output-format stream-json --verbose --setting-sources user`, and on
its standard input one line per page:

```json
{"type": "control_request", "request_id": "r1",
 "request": {"subtype": "get_cloud_session_transcript", "session_id": "session_...",
             "limit": 1000, "cursor": "..."}}
```

The answer is a `control_response` with the same `request_id`, `subtype` `success` or `error`, and
in `response` the members `status` (`ok`), `entries` and `next_cursor`. No user message is ever
sent on this way, so a read starts no model turn and costs nothing. The request is internal to the
client and can change: an answer of another form, a repeated cursor, too many bytes or no answer in
time ends the read as incomplete, with a reason.

Sending and reading run in an empty private folder that is removed afterwards.

## 6. Messages

### 6.1 Marker

Every message starts with the line `[bothy-message <32 hex digits>]`, random per message. So a
second "ja" differs from the first. The marker stands first, because then no text can be read as an
option or as a command of the client.

The client may join messages that waited together into one prompt, so a marker counts at the start
of any line of a prompt. No text can carry a foreign one: a marker that the owner quotes is sent
with a space after its bracket. The tag `task-notification` is treated the same way, so nothing the
owner quotes looks like a report of background work (7.3); real reports are left out before the
search.

### 6.2 Never twice, never lost

| State on disk | Meaning |
|---|---|
| `stored` | not handed to a client, or proven not to have arrived |
| `sending` | handed to a client; whether it arrived is unknown |
| `taken` | the service took it |

`sending` is on disk before the client starts. Messages go out one after the other. A message that
is found in `sending`, after an error, a timeout or a crash, goes through the steps below. Only when
the client never started (5.2) is it `stored` again at once, with the reason.

1. **Wait** until `cloud.send_timeout` plus `cloud.kill_grace` have passed since the hand-over.
   Before that the old client may still deliver it.
2. **Read** the transcript. While it cannot be read to its end, nothing is sent, and after
   `cloud.arrival_timeout` since the hand-over **the owner decides**.
3. The marker is there: the message is `taken`.
4. The marker is missing and the transcript was compacted since the hand-over (with one minute for
   different clocks, or at an unknown time): the message may have arrived and been dropped. **The
   owner decides**; nothing is sent.
5. The marker is missing, and **a turn of the session ended after the last moment at which the old
   client could deliver** (with one minute for different clocks, and at least one minute before the
   read): the message did not arrive. It is sent again, with the same marker. A missing marker
   alone proves nothing. A message was in the transcript after 1 to 2 seconds, also in a busy
   session, where the client moves a running command to the background for it, and after 4 seconds
   in one that had been idle for ten minutes. An earlier client took minutes, and nothing promises
   a time.
6. The marker is missing and no turn ended: nothing is sent, and the steps start again later. After
   `cloud.arrival_timeout` since the hand-over **the owner decides**. A message that shows up later
   is still found.

The first message is proven by the session ID of its launch: it is `taken` with the ID, also when
the service crashed in between. All times count with the clock of the running process, so a system
clock that is set back prolongs no wait.

A session belongs to the login folder it was launched or adopted with; the next message wakes a
sleeping session on that account only.

A marker counts only in a prompt or in a prompt queued during a turn. Text of the session, tool
results, hook texts, summaries and entries of subagents are quotes.

## 7. Transcript and turn

### 7.1 Copy

After a compaction the provider returns only the entries it kept. So each page is appended to the
copy as soon as it is read, also when a later page fails. An entry is known by its `uuid`, or by a
digest without one, and counts as known only once it is on disk: after a failed write the copy is as
before, and the next read brings the entry again. The copy only grows; a last line that a crash cut
off is dropped and read again, any other damage is an error. All files belong to the user alone.

### 7.2 End of a turn

| Entry | Members that matter |
|---|---|
| Prompt | `type: user`, text in `message.content` |
| Prompt during a turn | `type: attachment`, `attachment.type: queued_command`, `commandMode: prompt` |
| Report of background work | a prompt, or as above with `commandMode: task-notification`, whose text is `<task-notification>`; what it says about the work: 7.3 |
| Final text of an agent | `type: user`, `origin.kind: peer`, `origin.handback`, `origin.senderTaskId` |
| Stop summary | `type: system`, `subtype: stop_hook_summary`, `preventedContinuation` |
| Compaction | `type: system`, `subtype: compact_boundary` |

The turn of the last message is over when all of this holds:

1. every message is `taken`, and the last one is in the copy, or a compaction after it is;
2. the session answered after the message and stopped after its last answer, and the last stop
   summary has `preventedContinuation` false;
3. nothing after the last answer wants another one: no message, text of an agent, stop hook or
   report of background work. An entry of the client with `isMeta` and without `origin`, for
   example around a local command, does not hold the turn. Whatever else the client writes there
   does not count;
4. no background work is open (7.3), or it was silent for longer than its limit;
5. two complete reads, at least `cloud.turn_settle` apart, show the same last entry. A stop hook can
   make the session go on some seconds after a stop summary.

A report whose outcome the session had before wants no answer: that of an agent that handed over its
final text, or of work that the session stopped. The client writes it even after the last stop
summary. Any other report, also one that names no work, mostly gets its answer within seconds, but
not always; when it is the only thing without one, the two reads of step 5 are
`cloud.report_timeout` apart. The same holds for a command by name and for an `isMeta` text of a
form that is not known; a reminder and the output of a local command want nothing.

A turn that ends although work is open (step 4) still names that work: **its outcome is not known**,
and CA-06 tells the owner so together with the result. When the work reports later after all, the
turn reads as "working" again. Until then every later turn names it too, after work that still
counts.

A limit or a refused model without a stop summary reads as "working". The
limits of the order end such a run (CA-06).

### 7.3 Background work

A result has its facts in the member `toolUseResult`; many entries lack it, then the text of the
result counts. A task has several IDs, and any of them, or the ID of its call, names it.

| Form | Entry | Kind |
|---|---|---|
| Starts | result of `Agent` or `Task` with `status: async_launched` or `remote_launched` | agent |
| Starts | result of `Workflow` with `status: async_launched` and `taskId` | workflow |
| Starts | result of `Bash` with `backgroundTaskId`, also when a slow command, or one that a message or a person interrupted, was moved there | command |
| Starts | result of `Monitor` with `taskId`; `timeoutMs` is its time limit | watch |
| Starts | result of an MCP tool whose text says that the call was moved to the background as a task | tool |
| Starts | a call of these tools without a result yet, `Bash` only with `run_in_background`; the same with a result that is "not in this copy" | as above |
| Wakes | result of `SendMessage` with `resumedAgentId`, also with a new ID in `revivedAgentId` | agent |
| Wakes | report without a status that a person resumed the agent, that another agent sent it a message, or that it was restarted after the previous session ended | agent |
| Goes on | report with a `<status>` whose `<note>` says that the agent stopped with background work of its own still running; it reports again | agent |
| Ends | any other report with a `<status>`, whatever it says; one report can name several tasks | all |
| Ends | report without a status whose whole `<event>` is one line of the client in brackets: `[Monitor expired ...]`, `[Monitor timed out ...]`, `[Monitor stopped ...]`, `[Subscription ended: ...]` or `stopped`, `[WebSocket closed: ...]`, `error` or `upgrade rejected`, `[Dropped N-byte frame ...]` | watch |
| Ends | report without a status that the client stopped tracking, or stopped checking on, an MCP task | tool |
| Ends | second result of the same call | tool |
| Ends | report without a status that another agent resumed this one, which now reports there | agent |
| Ends | any report that names the previous session: the client was started anew | command, watch, tool |
| Ends | successful result of `TaskStop` or `KillShell` | all |
| Ends | result of `TaskOutput` with a finished `task.status` | all |
| Given up | no new entry for `cloud.command_silence`, and no agent or workflow is open | command, watch, tool |
| Given up | no new entry for `cloud.agent_silence` | all |

The forms of reports are those in the program text of client 2.1.358 and in local transcripts of it;
the recordings of cloud sessions hold only those with a status. The client escapes `<` in what it
quotes, so an output cannot add a member to a report. An event counts only as a whole: a line that
quotes such an end, or has text around it, is output. A time limit counts only once it is reached
by the time of the start. An output line that repeats a `[Monitor stopped ...]` exactly cannot be
told apart; then the turn ends early, and the next report opens it again.

Refused calls, reports of progress, `TaskOutput` of a running task and the entries of subagents
start and end nothing.

All work counts across turns, since a follow-up can come while it runs, and moves a running command
to the background itself. Only a call without a result that an **earlier** turn left open does not
count. The machine went about 7.5 minutes after the end of a turn in the one measurement, and a
command goes with it without a report. The client also may tell only with the next message that a
watch stopped, and an end can have a form that nobody saw yet. So **no work holds a turn open
without a limit**: once the session has stopped and its transcript shows nothing new for the time
in the table, the work no longer counts, for the end of the turn and for a message that comes
later. So that the owner can see why a run goes on, or what never reported, the turn state names
the oldest open work: its kind, its start and its age.

### 7.4 Tools of the platform

The platform adds its own server `claude-code-remote` to every session. With its tools a session
could start other sessions or give itself another repository. A rule in the settings of the launch
folder denies them; a rule in the managed settings has no effect when the organisation of the
account manages settings itself. The transcript shows whether the rule holds. A tool counts as

- **offered** when the client names it in a list of tools (`attachment` with `tools`, `entries`,
  `leadingTools`, `addedNames`, `readdedNames`) or in an answer of its tool search
  (`tool_reference`);
- **called** when an answer of the model holds a `tool_use` with its name, whatever came of it.

A text that names a tool never counts. The conversation passes on only the name of the tool, the
use and the ID of the entry. The service must stop an order that shows any (CA-06). The full list
came with the first tool result in the recordings, so the first call can be over before the signal.

## 8. Stop

This is an exception to [09](09-agents.md) 18.6, where a run is `cancelled` only when no process of
it is left. On a stop request the cloud service stores the stop, sends one message "stop now", takes
no more output for the run and finishes it `cancelled`. **The cloud session may still work for a
moment**, and the owner reads exactly that. Its place stays occupied until its turn is over (7.2).

## 9. Account data

Of an account the owner, and only the owner, may see: a label the owner chose, the used share of
each usage window in percent, the time of its reset, and the day the login expires. Never shown,
stored on the server or logged: the email address, the organization, the account ID and anything of
the login. The rule of [09](09-agents.md) 18.4 stays: entries that name the account are not
evaluated. They stand in the transcript copy like every other entry, and the copy never leaves the
host as a whole.

## 10. States

Every state names who has to act, `nobody` or `owner`, and has one sentence for the owner. No state
may be added without both.

| State | Run state | Actor | Sentence |
|---|---|---|---|
| `waiting_place` | `queued` | `nobody` | Waits for a free place in the cloud. |
| `waiting_account` | `queued` | `nobody` | Waits until an account has room again. |
| `starts_paused` | `queued` | `owner` | Starts are paused. Switch them on to continue. |
| `launching` | `running` | `nobody` | The cloud session is being started. |
| `launch_failed` | `failed` | `owner` | The cloud session did not start. Look on claude.ai whether one exists, then order again. |
| `unknown_dialog` | `failed` | `owner` | The Claude client asks something that Bothy does not answer. Look at the question in the log. |
| `starting` | `running` | `nobody` | The cloud session has the order and prepares its machine. |
| `working` | `running` | `nobody` | The cloud session works. |
| `sending` | `running` | `nobody` | Your message is on its way. |
| `message_unclear` | `running` | `owner` | It is not certain that your message arrived. Say whether to send it again. |
| `unreadable` | `running` | `nobody` | The cloud session cannot be read at the moment. Bothy tries again and sends nothing until then. |
| `settling` | `running` | `nobody` | The cloud session seems to be finished. Bothy checks once more. |
| `limit_reached` | `running` | `nobody` | The account is at its limit. Work goes on after the reset. |
| `login_expired` | `running` | `owner` | The login of the account has expired. Sign in again. |
| `machine_lost` | `running` | `nobody` | The machine is gone. Bothy goes on in a new session. |
| `finished` | `completed` | `nobody` | The cloud session is finished. |
| `finished_without_marker` | `completed` | `nobody` | The cloud session stopped without a final report. This is what it left. |
| `stopping` | `cancelled` | `nobody` | Stopped. The cloud session may still work for a moment. |
| `stopped` | `cancelled` | `nobody` | Stopped. |
| `out_of_time` | `failed` | `owner` | The order took too long and was stopped. Decide whether to go on. |

## 11. Risks

| Risk | Answer |
|---|---|
| A page or file steers the session | it holds no login of the owner and no access to the host; what it can read in its environment can leak |
| Text of a transcript steers Bothy | entries decide only where a message stands and whether a turn is over; no text is run or trusted as the owner's word |
| Transcript copies hold the content of the work | files of the user alone, on the host; periods in [20](20-privacy.md) 4.7 |
| The client changes | its version is pinned per release of the cloud service and checked by a live smoke test (CA-07); an unknown form ends a step instead of being guessed |
| Two processes write one conversation | one service per user holds the lock (CA-06); the layer of CA-04 relies on it |

## 12. Configuration values of this chapter

Column "Place": Cloud service = configuration of the cloud service on the host.

| Name | Place | Default | Meaning |
|---|---|---|---|
| `cloud.launch_timeout` | Cloud service | `180s` | longest launch (5.3) |
| `cloud.send_timeout` | Cloud service | `120s` | longest sending of one message (5.4) |
| `cloud.read_timeout` | Cloud service | `180s` | longest read of one transcript, all pages (5.5) |
| `cloud.kill_grace` | Cloud service | `10s` | wait for a killed client (5.2) |
| `cloud.arrival_timeout` | Cloud service | `1800s` | after that the owner decides about a message without a trace (6.2) |
| `cloud.turn_settle` | Cloud service | `10s` | shortest time between the two reads that end a turn (7.2) |
| `cloud.report_timeout` | Cloud service | `900s` | the same when a report of ended work has no answer (7.2) |
| `cloud.command_silence` | Cloud service | `3600s` | silence after which open commands, watches and tool calls no longer hold a turn (7.3) |
| `cloud.agent_silence` | Cloud service | `14400s` | the same for agents and workflows, and for all other work beside them (7.3) |
| `cloud.message_max_bytes` | Cloud service | `48000` | longest message with its marker |
| `cloud.transcript_max_bytes` | Cloud service | `67108864` | longest answer of one read |
| `cloud.transcript_page_entries` | Cloud service | `1000` | entries asked for per page (5.5) |

## 13. Tests

| ID | Test | Expected |
|---|---|---|
| CA-T01 | Environment of the client while the service has foreign variables | exactly the variables of 5.1; the everyday login folder refused |
| CA-T02 | A client that hangs, one that cannot be killed, a service that dies | every wait ends; the client ends without the service |
| CA-T03 | Launch with the trust dialog, in pieces | the one key sequence of 5.3; the whole ID of the `View:` line |
| CA-T04 | Unknown dialog, also after the trust dialog | no key; launch ended with the screen as reason |
| CA-T05 | "ja" twice, the second one refused | two markers; only the second is sent again, after a finished turn |
| CA-T06 | Crash between sending and answer, message arrived or not | waits, reads, then `taken` without a second sending, or, after a finished turn, sent once more |
| CA-T07 | Transcript unreadable in any way during a repeat | nothing is sent (CA-T18 for the end of the wait) |
| CA-T08 | Compaction between sending and look-up | the owner decides |
| CA-T09 | Compaction after a message was read | entries stay in the copy; the turn still ends |
| CA-T10 | End of a turn with hooks, agents, background work and follow-ups, also after every entry of the recordings | the rows of 7.2 |
| CA-T11 | Read | control requests only, in an empty folder |
| CA-T12 | No trace of a message: it waits in a busy session, a turn ended, none ends, crash after the session ID | waits; repeats only after the turn; the owner decides; never sent into its own launch |
| CA-T13 | Disk full or half a line written while entries are stored | copy as before; the next read brings them |
| CA-T14 | Every start of 7.3 with every end, also across turns; a stopped workflow | the turn goes on until the work ended, and names the oldest |
| CA-T15 | Agent woken by a message or a person | open work |
| CA-T16 | Two messages in one prompt; a text that quotes a marker or a report | both `taken` and the turn ends; the quote is neither |
| CA-T17 | Client that never started; one that ran and ended with 124 or 127 | `stored` again at once; looked up as in 6.2 |
| CA-T18 | Transcript that stays unreadable | after `cloud.arrival_timeout` the owner decides |
| CA-T91 | Tools of the platform listed, found, called, or only named in a text | a signal with the name for the first three; none for the text |
| CA-T92 | Trust dialog that loses a key or is drawn again with "No" | the keys follow the drawing, with a bound; Enter is never repeated over silence, also when the client stalls; no other dialog gets one |
| CA-T93 | Watch that reaches its limit, in its own turn and before a follow-up; output that imitates an end; a very large report | both turns end; the work goes on; read in linear time |
| CA-T94 | Work of each kind that never reports; a late report | the turn ends after the limit of 7.3 and names the work, as does the next one; then it works again |
| CA-T95 | Entries of a local command, or an unknown `isMeta` text, after a stop | the turn ends, for the unknown ones after `cloud.report_timeout` |

## 14. Tickets

| Ticket | Content | State |
|---|---|---|
| CA-02 | this chapter and ADR 0080 | built |
| CA-03 | client layer | built |
| CA-04 | sending, reading, transcript copy, turn state | built |
| CA-05 | launch folder, work repository, import of results | open |
| CA-06 | service: orders, limits, loop, socket | open |
| CA-07 | live proof with recorded screens and transcripts | open |

Before CA-07 no real work goes to the cloud.

## 15. Decisions of this chapter

| No. | Decision | Reason |
|---|---|---|
| R-CA-01 | The cloud service is a program of its own. | It must outlive a restart of the runner and serve more than one kind of agent. |
| R-CA-02 | Unknown dialogs are never answered. | An answer nobody chose may cost money or give data away. |
| R-CA-03 | Every wait on the client has a limit, and the client carries it itself. | A client can hang, and the service can die. |
| R-CA-04 | A marker per message, and look-up before a repeat. | A comparison of texts cannot tell two equal messages apart. |
| R-CA-05 | A message without a trace is repeated only after a later turn ended; after a compaction, or when no turn ends in time, the owner decides. | A guess would send twice or lose it. |
| R-CA-06 | Entries are stored as they are read. | After a compaction the provider returns only a part. |
| R-CA-07 | A turn is over only after two equal reads. | A stop hook can let the turn go on. |
| R-CA-08 | A stopped run ends although the session may still work. | Nothing on the host can end it, and a run that never ends is worse. |
| R-CA-09 | Of an account only label, percent, reset and expiry are shown, to the owner. | That is enough to choose and renew it. |
| R-CA-10 | Every state has an actor and a sentence. | The owner must see at once whether anything is expected of them. |
