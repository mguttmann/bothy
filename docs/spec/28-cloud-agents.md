# 28 Cloud agents

Status: normative, built (CA-03 to CA-06, CA-08, CA-10, CA-11, CA-17 to CA-21, CA-25). Normative for
work that Bothy runs in a cloud session of the owner's own Claude account instead of on the host.
Built are the client layer (5), sending (6), the transcript copy and the turn state (7), the work
repository (18), the service around them (20), the server side, which is the switch cloud or local
(16) and what the owner sees and wishes (17), the area Cloud of the apps (21), and the tool of
the runner's sessions with its hook and the tools of Hermes (19). Everything
else here binds the tickets of section 14. Decision:
[ADR 0080](../adr/0080-cloud-sessions-through-a-local-cloud-service.md). Rulings:
[CA-02](../decisions.d/CA-02.md), [CA-03](../decisions.d/CA-03.md),
[CA-04](../decisions.d/CA-04.md), [CA-05](../decisions.d/CA-05.md),
[CA-06](../decisions.d/CA-06.md), [CA-08](../decisions.d/CA-08.md),
[CA-10](../decisions.d/CA-10.md), [CA-11](../decisions.d/CA-11.md),
[CA-17](../decisions.d/CA-17.md), [CA-18](../decisions.d/CA-18.md),
[CA-19](../decisions.d/CA-19.md), [CA-20](../decisions.d/CA-20.md),
[CA-21](../decisions.d/CA-21.md),
[CA-25](../decisions.d/CA-25.md). Terms: [00-glossary.md](00-glossary.md). Runs and the runner:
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
| Work repository | a private repository between host and cloud sessions; only transit, never the home of code (18) |
| Launch folder | the small repository a session starts from instead of the target repository (18.3) |

## 3. Building blocks

| No | Building block | Task | Ticket |
|---|---|---|---|
| A1 | Client layer | starts the client, always with a clean environment and an upper bound (5) | CA-03 |
| A2 | Conversation | messages, transcript copy and turn state of one session (6, 7) | CA-04 |
| A3 | Launch folder and work repository | what goes into the cloud and how results come back (18) | CA-05 |
| A4 | Service | orders, places, limits, loop and a Unix socket of the same user | CA-06 |
| A5 | Account interface | names the account for a new session and says whether a message may go out (20.5); the product ships a provider for one account | CA-06 |
| A6 | Tool of the runner's sessions | the MCP server `bothy_cloud`, open orders of a run, the way of the end into the run or the thread (19.1 to 19.3) | CA-08 |
| A7 | Hook on local agents | notes or refuses local agents that could work in the cloud (19.4) | CA-10 |

The cloud service is a program of its own and no part of the runner: an orderly stop of the runner
ends its turns ([09](09-agents.md) 18.6), and a cloud session must outlive that.

## 4. Life of a run

Each step is on disk before it is taken.

| Phase | What happens |
|---|---|
| Waiting | no place, no account with room, or starts are paused |
| Launch | the client starts the session with the first message (5.3); the session ID is stored |
| Work | new entries are read and stored (7.1); follow-ups go out in their order (6) |
| End | the turn is over (7.2); the named result is checked and kept for the caller (20.4) |
| Next message | the same session on the same account gets it and goes on, also after a long pause; it waits for a place and for the account like a start |

## 5. The client

The facts of this section were read from the client's help text and program text, version 2.1.358,
or measured with it or an earlier one. The live proofs CA-07 recorded the launch, follow-ups,
background work and stop hooks with 2.1.358 (2026-12-29); the tests use these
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
system, so it ends when the cloud service died in the meantime. The output of a program that is read
to its end has a limit too, and reaching it ends the program in the same way. After an orderly end
the rest of the group is killed as well, so no child outlives the program that started it.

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
| `dropped` | never handed over when its order was stopped (8); it is never sent |
| `doubt` | handed over before a stop, without a trace; it is never sent again |

`sending` is on disk before the client starts. Messages go out one after the other. A message that
is found in `sending`, after an error, a timeout or a crash, goes through the steps below. Only when
the client never started (5.2) is it `stored` again at once, with the reason. The service then tries
again with growing pauses; after `cloud.send_start_attempts` tries the order says `client_missing`,
and one try per `cloud.retry_max` follows until the client is back or the time of the order is over.

1. **Wait** until `cloud.send_timeout` plus `cloud.kill_grace` have passed since the hand-over.
   Before that the old client may still deliver it.
2. **Read** the transcript. While it cannot be read to its end, nothing is sent, and after
   `cloud.arrival_timeout` since the hand-over **the owner decides**, but not before
   `cloud.unreadable_reads` looks in a row failed: one failed read after a long pause says nothing.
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
and its order stays open, because the work may still run (20.4). When it reports after all, the
turn reads as "working" again. Until then every later turn names it too, after work that still
counts.

A turn that stopped **at a usage limit** is its own case: the last answer is an `assistant` entry
with `isApiErrorMessage: true` and `error: rate_limit`, and nothing behind it wants another one. The
form comes from the program text of the client: no account reached a limit in the live proofs (14).
What happens then:
20.4.

A refused model without a stop summary reads as "working". The limits of the order end such a run
(20.4).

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
| Starts | result of `ScheduleWakeup` with `scheduledFor`, or whose text names the seconds until then | wakeup |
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
| Ends | successful result of `TaskStop` or `KillShell`, or a failed one that says the task is unknown or not running | all but wakeup |
| Ends | an `isMeta` entry or a queued prompt whose whole text is the prompt of the wake-up; of several alike the one that is due first | wakeup |
| Ends | successful result of `ScheduleWakeup` with `stop: true` | every wakeup |
| Ends | no new entry for 10 minutes after its time, or after a later last entry | wakeup |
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

A **wake-up** is a turn that the session planned for itself. It holds the turn until it came and that
turn ended; one that is lost or cancelled leaves nothing behind that an order would have to wait
for. That a wake-up comes when the machine was gone meanwhile, and that a cancelled one stays away,
is not proven. While the clock is in doubt (20.4) no silence counts, so no wake-up is taken for lost.
A stop asks the session to cancel its wake-up, and the guard still allows that one call then. A
repeated job (`CronCreate`) has no last run, so it cannot be followed; the launch
folder denies the tool (18.3).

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
use and the ID of the entry. The service stops an order that shows any (8). The full list
came with the first tool result in the recordings, so the first call can be over before the signal.

## 8. Stop

This is an exception to [09](09-agents.md) 18.6, where a run is `cancelled` only when no process of
it is left. On a stop request the cloud service stores the stop, sends one message "stop now", takes
no more output for the run and finishes it `cancelled`. **The cloud session may still work for a
moment**, and the owner reads exactly that. Its place stays occupied until its turn is over (7.2),
or until nothing new came from it for `cloud.stop_quiet`. A session that goes on working all the same
is given up `cloud.stop_longest` after the stop, with the reason `stop_ignored`.

**After a stop nothing is sent but the stop.** Follow-ups that were not handed over are dropped
(`dropped` names their keys), also when they already wait at the client layer. One whose sending is
under way is looked for once its client is gone; without a trace it stays in doubt, visible in
`in_doubt`, and is not repeated. A stop message that did not go out before the order ended is
withdrawn, so it does not meet the next message. The work repository gets a stop mark that the
session looks at while it works.

**Tools of the provider's server.** When the transcript shows that the session has or called a tool
of `claude-code-remote` (7.4), the deny rule did not hold. The service then stops the order by itself
in the same way: the stop mark lets the session push its work first, the last commit it named stays
with the order as unchecked, and no result is taken over. The order ends `platform_tools`,
`explanation` names the tools, and `send` refuses every further message to that session. A session
whose turn already looks over is not woken for the stop: it gets the stop mark only. The signal can
come after the first call, so the owner is asked to look at the sessions of the account.

## 9. Account data

Of an account the owner, and only the owner, may see: a label the owner chose, the used share of
each usage window in percent, the time of its reset, the day the login expires, and an ID that the
service chose. Never shown,
stored on the server or logged: the email address, the organization, the account ID and anything of
the login. A sign-in that the owner starts passes one link and one code through the server (17.8);
the code stays in memory only. The rule of [09](09-agents.md) 18.4 stays: entries that name the account are not
evaluated. They stand in the transcript copy like every other entry, and the copy never leaves the
host as a whole.

## 10. States

Every state names who has to act, `nobody` or `owner`, and has one sentence for the owner. No state
may be added without both.

| State | Run state | Actor | Sentence |
|---|---|---|---|
| `waiting_place` | `queued` | `nobody` | Waits for a free place in the cloud. |
| `waiting_account` | `queued` | `nobody` | Waits until an account has room again. |
| `account_blocked` | `queued` | `owner` | The account cannot be used. Sign in again, or switch paid usage off. |
| `clock_unknown` | `queued` | `owner` | The clock of the host is wrong. Set it right to continue. |
| `starts_paused` | `queued` | `owner` | Starts are paused. Switch them on to continue. |
| `not_prepared` | `failed` | `owner` | The order could not be prepared. Check the order, then order again. |
| `launching` | `running` | `nobody` | The cloud session is being started. |
| `launch_failed` | `failed` | `owner` | The cloud session did not start. Look on claude.ai whether one exists, then order again. |
| `unknown_dialog` | `failed` | `owner` | The Claude client asks something that the cloud service does not answer. Look at the question in the folder of the order. |
| `starting` | `running` | `nobody` | The cloud session has the order and prepares its machine. |
| `working` | `running` | `nobody` | The cloud session works. |
| `sending` | `running` | `nobody` | Your message is on its way. |
| `message_unclear` | `running` | `owner` | It is not certain that your message arrived. Say whether to send it again. |
| `unreadable` | `running` | `nobody` | The cloud session cannot be read at the moment. The cloud service tries again and sends nothing until then. |
| `settling` | `running` | `nobody` | The cloud session seems to be finished. The cloud service checks once more. |
| `importing` | `running` | `nobody` | The result is being fetched and checked. |
| `waiting_agent` | `running` | `nobody` | Something that the session started in the background has not reported for a long time. |
| `client_missing` | `running` | `owner` | The Claude client cannot be started on the host. Set it right there; your message is kept and goes out afterwards. |
| `limit_reached` | `running` | `nobody` | The account is at its limit. Work goes on after the reset. |
| `login_expired` | `running` | `owner` | The login of the account has expired. Sign in again. |
| `paid_usage_on` | `running` | `owner` | Paid usage is on for the account. Switch it off to continue. |
| `machine_lost` | `running` | `nobody` | The machine is gone. The cloud service goes on in a new session. |
| `finished` | `completed` | `nobody` | The cloud session is finished. |
| `finished_without_marker` | `completed` | `nobody` | The cloud session stopped without a final report. This is what it left. |
| `import_failed` | `failed` | `owner` | The result could not be fetched in time. The commit is named and not checked. |
| `limit_too_long` | `failed` | `owner` | The account stayed at its limit for too long. Send a new message to go on. |
| `records_broken` | `failed` | `owner` | What the host stored of this session cannot be read. Look at the session on claude.ai. |
| `result_refused` | `failed` | `owner` | The result did not pass the checks. Look at the session on claude.ai. |
| `stopping` | `cancelled` | `nobody` | Stopped. The cloud session may still work for a moment. |
| `stopped` | `cancelled` | `nobody` | Stopped. |
| `platform_tools` | `failed` | `owner` | The session had tools that can start other sessions, so it was stopped. Look at your sessions on claude.ai, then order again. |
| `out_of_time` | `failed` | `owner` | The order took too long and was stopped. Decide whether to go on. |

`machine_lost` is not recognised yet: no transcript of a lost machine was seen, in the live proofs
(14) neither. With
`unknown_dialog` the drawn screen lies in the folder of the order and not in the log, because it may
name the account.

`detail` names the reason: with `client_missing` the word of the operating system, with
`waiting_agent` the kind of the work (7.3), and with an end by a limit of time `preparing_time`,
`launching_time`, `importing_time`, `not_seen_idle` (nothing new came after the stop) or
`stop_ignored` (the session went on working after it).

The server has one more state, `unknown`, `running` and `nobody`: it stands for a state that a newer
service reports and this server does not know (17.5). Its sentence: The cloud service reports a state
that this version of Bothy does not know. It is not in the table, because no service reports it.

## 11. Risks

| Risk | Answer |
|---|---|
| A page or file steers the session | it holds no login of the owner and no access to the host; what it can read in its environment can leak |
| Text of a transcript steers Bothy | entries decide only where a message stands and whether a turn is over; no text is run or trusted as the owner's word |
| Transcript copies hold the content of the work | files of the user alone, on the host; periods in [20](20-privacy.md) 4.7 |
| The client changes | its version is pinned per release of the cloud service and checked by a live proof (14); an unknown form ends a step instead of being guessed |
| Two processes write one conversation | one service per user holds the lock (CA-06); the layer of CA-04 relies on it |

## 12. Configuration values of this chapter

Column "Place": Cloud service = configuration of the cloud service on the host; Runner =
`config.toml` of the Claude Code runner; Server = schema of the server. The server has one more
value for this chapter, `retention.cloud` ([20](20-privacy.md) 13).

| Name | Place | Default | Meaning |
|---|---|---|---|
| `cloud.launch_timeout` | Cloud service | `180s` | longest launch (5.3) |
| `cloud.send_timeout` | Cloud service | `120s` | longest sending of one message (5.4) |
| `cloud.read_timeout` | Cloud service | `180s` | longest read of one transcript, all pages (5.5) |
| `cloud.kill_grace` | Cloud service | `10s` | wait for a killed client (5.2) |
| `cloud.arrival_timeout` | Cloud service | `1800s` | after that the owner decides about a message without a trace (6.2) |
| `cloud.unreadable_reads` | Cloud service | `3` | failed looks for a message in a row before the owner is asked (6.2) |
| `cloud.turn_settle` | Cloud service | `10s` | shortest time between the two reads that end a turn (7.2) |
| `cloud.report_timeout` | Cloud service | `900s` | the same when a report of ended work has no answer (7.2) |
| `cloud.command_silence` | Cloud service | `3600s` | silence after which open commands, watches and tool calls no longer hold a turn (7.3) |
| `cloud.agent_silence` | Cloud service | `14400s` | the same for agents and workflows, and for all other work beside them (7.3) |
| `cloud.message_max_bytes` | Cloud service | `48000` | longest message with its marker |
| `cloud.transcript_max_bytes` | Cloud service | `67108864` | longest answer of one read |
| `cloud.transcript_page_entries` | Cloud service | `1000` | entries asked for per page (5.5) |
| `cloud.places_per_account` | Cloud service | `15` | sessions at once on one account that names no number of its own; there is no limit on all together (20.4) |
| `cloud.orders_per_run` | Cloud service | `200` | all orders of one run; only there to stop a run that orders without end (20.3) |
| `cloud.orders_per_day` | Cloud service | `0` | all orders of any 24 hours; 0 is no limit |
| `cloud.order_max_depth` | Cloud service | `1` | 1: an ordered session cannot order |
| `cloud.order_wrap_up_after` | Cloud service | `7200s` | then the session is told to commit and finish |
| `cloud.order_stop_after` | Cloud service | `14400s` | then the order is stopped with a notice; also the longest time for preparing, launching and importing |
| `cloud.order_text_max_bytes` | Cloud service | `32768` | longest text of an order and of a follow-up |
| `cloud.report_max_bytes` | Cloud service | `1048576` | largest report |
| `cloud.order_max_files` | Cloud service | `200` | most files of an order, those in its folders included |
| `cloud.order_files_max_bytes` | Cloud service | `268435456` | all files of an order together |
| `cloud.launch_attempts` | Cloud service | `2` | launches of one order; a refusal for lack of room does not count |
| `cloud.start_headroom` | Cloud service | `10` | percent that must be free in both windows for a new session |
| `cloud.usage_max_age` | Cloud service | `600s` | oldest reading of the usage that allows a paid turn |
| `cloud.usage_timeout` | Cloud service | `60s` | longest reading of the usage |
| `cloud.read_interval` | Cloud service | `60s` | shortest pause between two reads of a working session, except to check its end (20.4) |
| `cloud.read_interval_longest` | Cloud service | `300s` | pause for a session without anything new for a long time (20.4) |
| `cloud.reads_per_minute` | Cloud service | `40` | regular reads of all sessions together; with more sessions the pause grows (20.4) |
| `cloud.retry_min` | Cloud service | `15s` | first pause after a failure; it doubles each time |
| `cloud.retry_max` | Cloud service | `900s` | longest pause after a failure |
| `cloud.send_start_attempts` | Cloud service | `5` | sendings without a client before the owner is told (6.2) |
| `cloud.agent_silent_after` | Cloud service | `1800s` | then the state names background work that has not reported |
| `cloud.limit_wait_longest` | Cloud service | `691200s` | all waiting for resets of one piece of work; longer than the weekly window |
| `cloud.stop_quiet` | Cloud service | `1800s` | a stopped session without a new entry for so long gives its place back |
| `cloud.stop_longest` | Cloud service | `3600s` | then a stopped order ends whatever its session does |
| `cloud.order_retention` | Cloud service | `2592000s` | then an ended order is deleted with its messages and its transcript copy |
| `cloud.workers` | Cloud service | `8` | steps at the same time; not the number of sessions |
| `cloud.client_processes` | Cloud service | `4` | clients at the same time, each about 160 MB; not the number of sessions (20.4) |
| `cloud.client` | Cloud service | no default, required | absolute path of the client |
| `cloud.state_dir` | Cloud service | no default, required | private folder of the service with its socket |
| `cloud.model` | Cloud service | no default, required | model of every session |
| `cloud.effort` | Cloud service | `medium` | effort of every session |
| `cloud.permission_mode` | Cloud service | `auto` | permission mode of every session |
| `cloud.starts_paused` | Cloud service | `false` | no new session is started |
| `cloud.account_label` | Cloud service | empty | label of the account of the shipped provider |
| `cloud.account_login` | Cloud service | empty | its login folder |
| `cloud.environment` | Cloud service | empty | ID of its cloud environment |
| `cloud.accounts` | Cloud service | empty | `module:function` of another account provider (20.5) |
| `cloud.run_check` | Cloud service | empty | `module:function` of the check of a run (20.3); without it every order is refused; the product ships `bothy_cloud_service.runcheck:server_run_check` |
| `cloud.server_url` | Cloud service | empty | address of the Bothy server for the check of a run and the report (20.8): `https`, or `http` on the host itself; without it nothing is reported and no wish of the server is known |
| `cloud.server_token_file` | Cloud service | empty | absolute path of the private file (mode `0600`) with the token of the app with the scope `cloud:report` |
| `cloud.server_interval` | Cloud service | `30s` | longest time between two reports, and so until a wish of the owner arrives |
| `cloud.work_host_url` | Cloud service | empty | address of the work repository for the host, which may write every branch (18.1); without it no order can be prepared |
| `cloud.work_session_url` | Cloud service | empty | its https address for the sessions |
| `cloud.work_rules_file` | Cloud service | empty | file with the working rules for every launch folder (18.3) |
| `cloud.work_ssh_key` | Cloud service | empty | file with the key of the host for an ssh address |
| `cloud.work_repository` | Cloud service | empty | `module:function` of another work repository, instead of the four above |
| `cloud.repository_command` | Cloud service | empty | absolute path of a program of the operator that finds and checks a repository which is not in `[repositories]` (20.3); without it only those can be ordered |
| `cloud.git_timeout` | Cloud service | `600s` | longest git call on the host (18) |
| `cloud.stop_check_interval` | Cloud service | `60s` | shortest time between two looks of a session at its stop branch (18.4) |
| `cloud.file_max_bytes` | Cloud service | `99614720` | largest file of an order or of a result (18.5) |
| `cloud.result_max_bytes` | Cloud service | `536870912` | all new files of one result together (18.5) |
| `cloud.result_max_commits` | Cloud service | `500` | commits of one result since its base (18.5) |
| `cloud.result_max_entries` | Cloud service | `1000000` | files and folders of one commit, which is what a checkout creates; also the entries of all different folders that are read (18.5) |
| `cloud.result_max_changes` | Cloud service | `200000` | changed files and folders of all commits of one result together (18.5) |
| `cloud.result_max_trees` | Cloud service | `100000` | different folders that are read for the count (18.5) |
| `cloud.result_max_tree_bytes` | Cloud service | `33554432` | size of those folders in git together (18.5) |
| `cloud.result_max_path_bytes` | Cloud service | `33554432` | length of all paths of one commit together, and of all changed paths of all commits of one result together (18.5) |
| `cloud.result_check_timeout` | Cloud service | `600s` | longest check of a fetched result, git and own work together; also of a base (18.5) |
| `runner.cloud_state_dir` | Runner | empty | state folder of the cloud service (`cloud.state_dir`); empty: no run has the tool and nothing of section 19 happens |
| `runner.cloud_results_repository` | Runner | empty | absolute path of the local bare repository of the results, which `result` names to the session (19.1) |
| `hermes_adapter.cloud_state_dir` | Hermes adapter | empty | state folder of the cloud service (`cloud.state_dir`), an absolute path; empty: no run has the tools and nothing of 19.6 happens |
| `runner.cloud_guard` | Runner | `log` | stage of the hook on local agents: `log`, `prefer` or `always` (19.4) |
| `runner.cloud_poll_interval` | Runner | `15s` | pause between two looks at the orders of a run, and at results of ended runs (19.2) |
| `runner.cloud_service_wait` | Runner | `15m` | how long an open order keeps a run open while the service does not answer (19.2) |
| `cloud.account_task_max_age` | Server | `15m` | how long an account task stays open (17.8) |
| `cloud.account_task_answer_max_age` | Server | `5m` | how long the code of a sign-in stays in memory (17.8) |
| `cloud.account_task_answers` | Server | `5` | most codes for one sign-in (17.8) |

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
| CA-T21 | Launch folder | one commit, no address, the deny rules and the three hooks; the same order gives the same commit; no file that a session returned |
| CA-T22 | Import of a good result | the commit lies in the local bare repository, not checked out; paths that steer agents and secrets known from the base are named |
| CA-T23 | Bad link, oversized file, secret in a file, a name or a commit text, submodule, deceiving name, foreign commit, wrong tree | a named refusal; the commit is not in the local bare repository |
| CA-T24 | Second claim, lost answer, unreachable work repository, rebuilt machine | one session works; every other one may use no tool; saved work comes back only by the name of its commit |
| CA-T25 | Stop branch | looked at once per interval; every tool refused, the work saved, liftable; "saved" is said only after it was |
| CA-T26 | Unfinished work and result | pushed without touching the session's files; the line of 18.5 only for a committed result, and read only from the output of its own command |
| CA-T27 | Clean-up | the branches of 18.6 and nothing of another order |
| CA-T28 | Token | sent to the work repository only; not to hooks of the code; its absence is said |
| CA-T29 | A tree that names the same folder many times per level, a long chain of folders, many commits | refused before git walks it, also when a mode, a name or an object is not as git writes it; a bounded number of git calls; long names, long paths and the length of all paths too; each folder read once; one deadline |
| CA-T30 | Secret in the order text, the rules, a file of the order, the base | the first three are not published; the base is named with place and kind |
| CA-T31 | The service dies once at every write, launch, sending, read and call of the work repository | one session with the order, every message once, the result, clean-up |
| CA-T32 | More orders than places | the places hold; the oldest order gets the next free one |
| CA-T33 | Several accounts | most free share of both windows, then fewest sessions |
| CA-T34 | Account at its limit, usage unknown, paid usage on, login expired | no start and no message; both go out afterwards |
| CA-T35 | Launch without a session ID | two attempts, then a notice |
| CA-T36 | Cancel in every phase | `cancelled`; no result is taken |
| CA-T37 | Clock of the host went back | nothing starts until it can be believed again |
| CA-T38 | One hanging read among 31 sessions | the 30 others end; never more steps than `cloud.workers` |
| CA-T39 | Order or follow-up with a run that the server does not confirm, or without a check | refused, nothing stored |
| CA-T40 | The same key twice, also after a restart | one order; another content is refused |
| CA-T41 | Orders per run and per day | refused at the limit, also after a restart; the caller and the log for the owner say why, the log once; no limit per day by default |
| CA-T42 | The program killed while the client hangs in a sending, then started again | one sending, one launch, the result; log and health file without texts, paths and login |
| CA-T43 | Second service on the same state folder | does not start; the first keeps its socket |
| CA-T44 | Socket | this user only, whole requests only |
| CA-T45 | One order whose account, clean-up or stored transcript fails, a healthy one behind it | the healthy one ends; the other is tried less and less often, or ends with a reason |
| CA-T46 | Stop while a message waits for a place, during the import, held at a limit, and an end without an idle session; a message in doubt | nothing of it is sent later; the doubt stays visible |
| CA-T47 | The service dies at every point of a stop | `stopped`; nothing but the stop was sent |
| CA-T48 | A step that never works, records that cannot be read, a session that ignores the stop | an end with a reason, the commit named, the place free |
| CA-T49 | Limit before a follow-up and in the middle of a turn; a limit that the usage does not show; one that never ends | the waiting is no time of the work; one "go on" after the reset; growing pauses; an end after `cloud.limit_wait_longest` |
| CA-T50 | An agent that never reports | shown with its start before the limit ends the order |
| CA-T51 | Client that cannot be started | growing pauses, then the owner is told; the message goes out afterwards |
| CA-T52 | Session that finished while the service was down, in the last interval before a limit, or before the transcript became unreadable; one that finished after the stop | the normal end with its result and no further message; the commit is named |
| CA-T53 | Preparing, launching and importing after an outage longer than the limit | a try each; the stored session is used; the end only when the try fails |
| CA-T54 | Transcript readable again just before the stop without a look; limit during an outage of the service; result of an earlier piece of work; death between storing and sending the wrap-up message | the normal end; the wait counts once; the earlier commit is not taken; the message is not sent as new work |
| CA-T55 | A whole order through the real work repository with local repositories: start, follow-up, result, clean-up | the code of the target, a checked commit per piece of work, every branch gone at the end |
| CA-T56 | A follow-up on a rebuilt machine, also after the clean-up | the message names the commit; the work goes on from it |
| CA-T57 | The service dies at every step of such an order | the same result, one claim, no message twice |
| CA-T58 | Secret in the working rules or in the base; refusals of a base and of a result | named with place and kind, never the value |
| CA-T59 | Tools of the provider's server offered or called: at work, before a follow-up, after the end of the turn, during another stop, and with a death at every point | `platform_tools` with the names of the tools; nothing but one stop is sent; the saved commit is named; a further message is refused |
| CA-T91 | Tools of the platform listed, found, called, or only named in a text | a signal with the name for the first three; none for the text |
| CA-T92 | Trust dialog that loses a key or is drawn again with "No" | the keys follow the drawing, with a bound; Enter is never repeated over silence, also when the client stalls; no other dialog gets one |
| CA-T93 | Watch that reaches its limit, in its own turn and before a follow-up; output that imitates an end; a very large report | both turns end; the work goes on; read in linear time |
| CA-T94 | Work of each kind that never reports; a late report | the turn ends after the limit of 7.3 and names the work, as does the next one; then it works again |
| CA-T95 | Entries of a local command, or an unknown `isMeta` text, after a stop | the turn ends, for the unknown ones after `cloud.report_timeout` |
| CA-T60 | Login renewed in a new folder, at work, asleep and after a restart; an answer that names another account; accounts that do not answer | the session goes on with the new folder; it never moves; reads go on, messages wait |
| CA-T96 | Stop with its time, repeated, of an ended session, with work after the end; answer about a message in doubt, repeated, changed, about another message | the wishes stand in every answer until the service reports the end, another state or message; `409` for the other message |
| CA-T97 | IDs of the services in version 1, 4, 5 and one equal to the ID of a thread; the zero one | every route, wish and page works; the thread is untouched; skipped and named |
| CA-T98 | Wishes of a fresh server and after a `PUT` without limits; 200 and 201 sessions in one report, the rest in a second | 15 per account and no total; all of the first and none of the second, then all; the wish for one the second does not name is in its answer |
| CA-T99 | `health.json` against the orders that then really start: limits and pauses of the configuration, of an account and of the owner's wishes, also a total | the free places are the ones that get taken; a named cause holds |
| CA-T100 | Account refused for its limit, in a turn and at a launch | told once per turn; the order goes to another account, or waits with growing pauses |
| CA-T101 | Report of orders and accounts (20.8) | the form of the server; no title, text, path, login or address; nothing twice |
| CA-T102 | Server down, wrong token, answer lost or not readable, restart of the service meanwhile | orders go on; growing pauses; afterwards everything once |
| CA-T103 | Branch, reading, log entry, state or whole report that the server refuses; hundreds of orders | only that part is left out; the wishes arrive |
| CA-T104 | Pause of all starts and of an account, also between two launches and after a restart; limits; a broken file of the wishes | no new session against a wish; old sessions go on; without the file no start until the server answers |
| CA-T105 | Stop and answer about a message; an old wish that meets new work or a new doubt | carried out once; never applied to what came after it |
| CA-T106 | Token file, addresses, redirect, answers of any status; the whole program against a server | the token goes only to the configured server; no secret in report or log |
| CA-T107 | More clients wanted than `cloud.client_processes` | launches, messages and readings of the usage first; the reads never have all slots; a client that fails gives its slot back |
| CA-T108 | 1 to 150 open sessions; 75 and 150 on 5 and 10 accounts with real threads; a session that is quiet for long | the reads of all cost the same; everybody gets a turn, messages and launches go out at once; the quiet one is read less often until something is sent |
| CA-T109 | Work of the background that falls silent behind an ended turn | the order stays open and names it; a late report ends it as usual; a message goes on without the work and the result says so; the limits of time hold |
| CA-T110 | Texts in the form of a token of Bothy: a right checksum, a wrong one, an example | only the first is a finding, also beside the others |
| CA-T111 | Wake-up that comes, is cancelled or never comes; result line while a command still runs, needed or not | the order ends after the wake-up or 10 minutes after its time; the session is told of the command once, and the order never ends while it runs |
| CA-T112 | Several orders from the same base, from another one, after a scan that failed | one scan per commit and one at a time; a secret of the other base is found; a failure is not kept |
| CA-T113 | An order that is ready while others are prepared | its launch gets a place at once |
| CA-T114 | One account without orders | the usage is read again after half of `cloud.usage_max_age`; a failed reading keeps the last one for its time |
| CA-T115 | Each message of the service while the account is held by a limit, paid usage, an unknown usage or an expired login; the session is done, still works, or a caller wrote as well | a done session ends its order within two looks, also after an outage past the time of the order and with a message that arrived unconfirmed; else the message goes out later; the one of the caller always does |
| CA-T116 | Folder of another version of the service before the launch; one that never gets the rules | prepared again and launched; `not_prepared` |
| CA-T117 | Retries without a client; first reading of a result; clean-up after the end; a second end after the clock went back | `changed_at` stays for the first three; the second end gets a later stamp |
| CA-T118 | Version, alerts, next account and pull request to a server that knows them, to an older one, and to one that is updated or set back meanwhile | sent once per change; the older server gets a report it takes, with everything else in it |
| CA-T119 | Task with link, code, wrong code, lost code, code for a former link, restart; a provider that fails or does no tasks | the code goes once from the server to the provider and into no file, log or report; the report itself always gets through |
| CA-T142 | Free places: each reason against a new session, for one account and for all; a provider or a health file that does not say it | the number that the choice of an account then gives; zero without a word of the service |
| CA-T143 | Result with a link to its session in a commit message, a changed file or the report | taken unchanged; the caller and the thread read which commits and files |
| CA-T144 | Several hooks at once with fewer free places; a count that is locked, broken or cannot be written; a clock that ran ahead | as many refusals as places until the health file is newer and 30 seconds are over; the call passes in doubt and never waits long |
| CA-T145 | Secret in each member of each operation, in a file and in its name; in the title, in a follow-up, in one to an ended order; in a folder, in a name left out of it, in a further repository; a start on another account and the own messages of the service | refused with member and kind; the value in no file, log or message; the next request of the run is taken; only checked texts go out |
| CA-T146 | Refusal of a secret through the tool of the runner's sessions, for an order and for a follow-up | the session reads code, member, kind and what to do, not the value; nothing is stored |
| CA-T147 | Hook: a prompt of 20,000 empty lines, with and without a `local:` line behind them | the same answer as for a short one, in well under a second |
| CA-T61 | Runner without the keys, or a service that does not answer at the start | command line, prompt, settings and environment exactly as before; no tool |
| CA-T62 | Run of a person who is no owner, billing mode `api` or `organization`, a tool class below `host`, the last three also as a team run; a team run of the holder, started by the owner's message or by a member's input | no tool, no hook; the team run of the holder has tool, hook and prompt, stays open for its order and gets one line |
| CA-T63 | Three orders at once, print and background mode | the run stays open; one line per order; the report only through `result`; steps with state and link |
| CA-T64 | Report that imitates the runner, the owner, the data marks and a code fence | stays inside the data block |
| CA-T65 | The runner dies or restarts while an order is open | the end reaches the session of a run that completes once; what a run took or read that broke off comes to the next run; the chat gets nothing |
| CA-T66 | The service goes away while an order is open, also right after `start_agent` | the run stays open for `runner.cloud_service_wait`; after that the next run gets the note when the service is back |
| CA-T67 | Run that ended before its order | no message in the thread; the next run gets the note (19.2) |
| CA-T166 | A session that goes away while its order is open: retired once and twice, killed, in both modes; two ends together; an end or a follow-up while the next process starts; a runner killed in the wait; an end that a tool told the session before; a stop, a silent service, a refused start | the run goes on once with the line in the same session; or it ends, and the next run gets the note, but none about an end that a tool told (19.2) |
| CA-T68 | Cancel by the session, stop by a person | the order is cancelled; a stop without the service is made up for later, also for an order the runner never saw |
| CA-T69 | The tools against the real socket and rules of the cloud service | same answers of the service and of the fake of the tests; the committed report, not the chat; a run of somebody else and an order of another thread are refused |
| CA-T70 | Hook: each stage, no place, nothing can start, no service, a hanging service, a call from a subagent, `local: <reason>`, `claude -p` and `claude --bg` in every usual form, a broken call | refused only as in 19.4; everything in doubt passes; the log holds no text of the call |
| CA-T71 | Check of a run: active, ended, unknown, an answer about another run, no answer | only the first is confirmed (20.3) |
| CA-T72 | Check over HTTP: `200`, `404`, every other status, a redirect, an answer that does not fit, no server, a token file others can read | taken; refused at once; asked three times, then no word; the token goes nowhere else |
| CA-T73 | Run of somebody who is no owner in a thread with a cloud session | a new session on the host, which is the one of the thread afterwards |
| CA-T74 | Run of the owner in such a thread; no answer or no operation on the server | the run ends with the cause; the cloud session stays the one of the thread |
| CA-T75 | A run without a cloud session, whatever the place; a follow-up of anybody in it | works on the host as before; no question for the follow-up |
| CA-T76 | Follow-up of somebody else and of the owner in a cloud run; no answer | not passed on and not acknowledged; passed on; not passed on |
| CA-T81 | Default, channel and thread switch in every combination | the order of 16.2 |
| CA-T82 | A switch changes while a session exists; the next run of its thread | the session and that run keep their place |
| CA-T83 | A run of a person who is not an owner, default `cloud`; the same in a thread with a cloud session; the owner of a run is removed | `local`, source `run`; the local session it starts is the one of the thread afterwards |
| CA-T84 | A runner that never asks for the place | its runs work as before |
| CA-T85 | Every owner route as another person, a manager of the space, an agent, a personal token of the owner and the reporting app; the switch of a channel or thread they cannot read; a suspended app | `403`, nothing changed; `404` like for an unknown one; `401` |
| CA-T86 | Report: empty, repeated, late, at the same time, with every value 17.5 skips and with spaces of Unicode in a branch, with an unknown state, of a wrong form; the active login moves; a paused account goes and comes back | wishes; no double; no step back, also of the login; only the bad value is left out and named, so an end with a bad branch still ends the session and its stop; `unknown` and named; `400`; one active login; still paused |
| CA-T87 | Migration of a filled database, also down and up again | every row unchanged, default `local` |
| CA-T88 | Retention of history, sessions and log | only rows before the cutoff go |
| CA-T89 | Check of a run: of the owner, ended, of another person, of a removed owner, unknown, in a deleted thread or channel; as anyone but the app | `200` for the first two; one and the same `404`; `403` |
| CA-T90 | A follow-up and an interaction of another person and of the owner in a cloud run | `local` and `cloud`; the follow-up not passed on becomes a local run |
| CA-T120 | A sign-in with two services, a wrong code, a second code, a code taken twice | only the service that sent the link gets the code, once; the code is in no table, no log, no audit entry and no other answer |
| CA-T121 | Account tasks replaced, past their time, refused, reported late or by the wrong service, expired before a new one starts; a used and a malformed link; the last code used up; a restart with a code in memory | one open task; the states and codes of 17.8; skipped and named; the owner can enter it again |
| CA-T122 | Every account task without a step-up, and as anyone but an owner; the code as an owner | `401 step_up_required`; `403`; `403`; nothing changed |
| CA-T123 | Next account, alerts, version, pull request and log of one session, also of a wrong form or absent | at most one next account; absent keeps, an empty list ends; the bad part is skipped and named |
| CA-T124 | An end dismissed, repeated, with an old `state_since`, of an open session; several at once with an open, a changed and an unknown one; then the same report again, the same state with a later change, and another state; dismissals and reports at the same time | `nobody` and the list of the owner without it; `409` with `session_open` and `state_changed`; only those that fit; the mark stays with the same report and goes with every later change; no request fails |
| CA-T125 | A state that waits for the owner, one that ended and `working`, each reported again with a later change, and late | `state_since` moves in the first two and stays in the third; the late one is skipped |
| CA-T126 | App: every state of the API, and one it does not know | the actor and sentence of section 10 in both languages; the neutral sentence |
| CA-T127 | App: an owner, a person who is no owner, a server without the routes | the area; no request and no entry; no entry and no error |
| CA-T128 | App: no reading, a reading from before the reset | "no reading", never 0 |
| CA-T129 | App: settings saved while somebody else changed them | the entries stay, the second save applies them |
| CA-T130 | App: hidden page, failing reads, page visible again | no read; growing pauses; a read at once |
| CA-T131 | App, menu bar: near a limit, used up, old, no reading, something needs the owner | the first of D-CA-25-4 decides icon and color; "?" and never 0 |
| CA-T132 | App, menu bar: turned off, no owner, no area Cloud, a phone | no item, no request, closing works as before |
| CA-T133 | App, menu bar: window closed, then the display turned off | the item goes on reading; the window comes back |
| CA-T134 | App: stop, answer about a message in the overview and on the page, too late, after a stop | the wish reaches the server; the new sentence, no question any more, "Stop" until the end; "went on already" |
| CA-T135 | App: a failed session with an older, a parallel and a newer one in its chat; more needs than one page; a stop that stands on an ended session | it counts, in the overview, the menu bar and the filter; all of them; the sentence of the end |
| CA-T136 | App: an ended session marked as done, alone and with others, one of them changed meanwhile | it needs nobody and keeps its sentence; the changed one stays, and the page says so |
| CA-T137 | App: the buttons of an account on macOS, Windows, iOS and Android | signing in and adding only on macOS, elsewhere the sentence; "Remove" not for an account that is active or is being activated, also when that begins during the question |
| CA-T138 | App: a sign-in with link, code, lost code, wrong code, end, refusals, leaving the page | a new account stands once; the host and the service before the link opens; the field empty after each; the code nowhere on the page; a sentence per code |
| CA-T139 | App: account tasks and the code against the fake server without a fresh step-up | the confirmation with its purpose, then the request |
| CA-T140 | App: every alert of 20.9 and an unknown one, a silent service, the next account, a pull request with http | each alert once in the overview and the menu bar; "silent"; the badge; no button |
| CA-T141 | App, menu bar: "Make active" and "Sign in again" in the panel, a press that is too old | the window with the accounts and the task, once; nothing |
| CA-T150 | Order with a further repository at a commit that was never pushed; commits, a binary file, open files and a merge there; a repeat; a rebuilt machine | laid out at its commit; one patch that `git am` takes; refused with a sentence; the same result; the patch is applied again (18.7) |
| CA-T151 | A folder with links, hidden files, logins, keys and a packed file; the same named directly; the home of a local agent, also behind a link; too many and too large files | left out and listed; `bad_file`; only texts; `file_limit` (20.3) |
| CA-T152 | A result with a further repository; the printed commands in real repositories | a branch of its own, the working copy untouched, the patch taken by `git am` (19.1, 18.7) |
| CA-T153 | The tools of Hermes against those of the runner; a profile without the key | one text for both; no tool, no class `host`, no section (19.6) |
| CA-T154 | A run of another person, an agent, an import, another billing mode, also as a team run, an ended run; a team run of the holder, started by the owner's message or by a member's input | no call reaches the service; the team run of the holder orders, and the rules of the turn name the team channel (19.6) |
| CA-T155 | An order that ends after its run is gone; the silent answer of a team run with an order that is open, unread, read, stopped or missing, or a silent service | no message in the thread, the next run gets the note; the text that replaces the silent answer names cloud work only while there is some (19.6) |
| CA-T156 | `wait`, follow-up, stop, a refused order, a person's stop of the run, no place for the record | answers at an end, also one just before it, a message or the limit; only the orders of that run are stopped; nothing is ordered without a record (19.6) |
| CA-T157 | `check` with a service that is ready, missing, silent, blocked or full | one line with the one reason (19.6) |
| CA-T158 | The pinned Hermes with the adapter and a fake service | lists the five tools; an order holds the run and its end starts one turn that answers; follow-up, stop, refusal; nothing for a subagent; a team run that a member started waits, reads and only then hands on; without the key as before (19.6) |
| CA-T159 | A script with CRLF in a further repository, the main one with `text` and `eol` attributes; a rebuilt machine | the same bytes after `git am --keep-cr` and after `restore` (18.7) |
| CA-T160 | Names of logins and keys with prefixes, suffixes and backup endings, with capitals inside a word, state and values of Terraform, settings of rclone and WireGuard; code and documents with the same words | left out and listed, `bad_file` when named; the others go (20.3) |
| CA-T161 | A run that read several results and answered, then a restart; read in a turn that was cut; told and not read; read by a subagent only; ended again after the answer; read before and answered after a change of the runner; a record of an earlier version | what was read and answered is owed to nobody; each of the others once to the next run; the new end is told; the form of the record is the same (19.2, 19.6) |
| CA-T162 | Ends that a run saw only in `list` or `status`, also with `wait`; the run answered or completed, failed or was cancelled; a data block that imitates an ended order | settled; still owed; the imitation tells nothing (19.2, 19.6) |
| CA-T163 | An end that no run was told of; a next run that completes, fails, may not use the tool or never takes the turn; a restart in between | one note with ID, title and outcome and without the report; not again; again; none, still owed; still owed; no message in the thread in any case (19.2, 19.6) |
| CA-T164 | A Hermes run that answered while its orders are open: one end, two at once, one after the other, one that a tool told, a stop, a silent service, a follow-up at the same time, a turn that fails | the run stays open; one turn per look with every end in it; none for one that was told; the stop cancels the orders; the hold ends after its limit; the follow-up and the end are answered once each; what failed is owed (19.6) |
| CA-T165 | A model request that fails for good (`429`, `400`) in the turn with the note, in the held run or at the start of the next run; then a later end, a follow-up or nothing | the error text of Hermes once in the thread; no second turn for the same end; a later end starts a turn whose note names both; an answer to the follow-up settles nothing; the next run gets the note, the one after it does not (19.6) |
| CA-T167 | A Hermes turn with the note that ends with `NO_REPLY` or `[SILENT]`: alone, after a short or a long text beside a tool call, after a person wrote into it and got an answer or none, read in this turn or as the next one; a later turn of the run that is refused; a turn that is slow to post its last text, with an order that ended before the run was held; an answer written while the server is away, and one the server refuses; streamed as draft or edit, and not streamed | nothing in the thread, or each text once; the warning of Hermes only for the person without an answer; no run is told of the end again, except after the refused answer (19.6) |
| CA-T168 | An order, or a further repository of one, for a repository that the configuration does not name; its other names, capitals, path and a link to it; a restart; a clone that moved; a name that is configured since; without `cloud.repository_command` | taken and ordered in one call under its one name; searched once; still known; searched again; the configuration wins, and the other clone is never mistaken for it; refused as before (20.3) |
| CA-T169 | A search that takes longer than a request waits, other requests meanwhile, the same call again; two calls at once | `repository_checking` and no order; answered; the order with the same key, one search; one search (20.3) |
| CA-T170 | The command refuses, also with a secret in its sentence or after the caller left; it fails, hangs, is missing or writes anything else; a name that is none | `unknown_repository` with the sentence and the known names, never the secret, told to the next call; `repository_check_failed`, one log line without a name, and the next call tries again; the command is not started (20.3) |
| CA-T171 | The answer of the tool to an order refused for its repository, in the runner and in Hermes | make the call again, or mend it or tell the person; never a word to do the work on this computer (19.1) |
| CA-T172 | A link that leads to another clone later; a clone in place of a removed worktree, also while its search runs or before its outcome was told; `..` behind a link; another clone in place of a taken one, bare too, also while an order waits; a store without marks | the repository that the path leads to now; searched again under every old name; `not_prepared`; searched again (20.3) |

## 14. Tickets

| Ticket | Content | State |
|---|---|---|
| CA-02 | this chapter and ADR 0080 | built |
| CA-03 | client layer | built |
| CA-04 | sending, reading, transcript copy, turn state | built |
| CA-05 | launch folder, work repository, import of results | built |
| CA-06 | service: orders, limits, loop, socket (20) | built, joined with CA-05 |
| CA-07 | live proof with recorded screens and transcripts | done: three live proofs with client 2.1.358 (2026-12-29 and 2026-12-30) |
| CA-08 | tool of the runner's sessions, check of a run through the server (20.3), result back into the run (19.1 to 19.3), place of a run and of its follow-ups (19.5) | built; the tool and the prompt tried in real local sessions, the runner around them against fakes; a turn of the runner in the cloud is not part of it |
| CA-10 | hook on local agents (19.4) | built; tried with a real client at the stages `log` and `prefer`, not at `always` |
| CA-11 | account tasks, alerts, version and pull request in the report of the service (20.5, 20.8) | built against fakes and the real server; no real sign-in |
| CA-17 | the switch cloud or local (16) | built |
| CA-18 | accounts, sessions, log, wishes and the report on the server (17) | built |
| CA-19 | area Cloud in the apps: overview, sessions, the switch (21.1 to 21.3, 21.5) | built |
| CA-20 | area Cloud in the apps: accounts, projects, monitoring, settings, log (21.3 to 21.7) | built |
| CA-21 | the tools of Hermes (19.6), further repositories and folders in an order (18.7, 20.3) | built against the pinned Hermes and a fake service; no real cloud session |
| CA-25 | the accounts in the menu bar and the notification area (21.9) | built; "Make active" is refused as long as another program on the host switches the login (20.9) |

The first live proof tried the client layer alone, the second and the third the whole service: in the
third 34 orders ran in 34 sessions, and two hard ends of the service lost and doubled nothing. **What
no live proof showed**, so that it rests on constructed data: an account at its limit and an order
that waits for the reset, a refusal for lack of room, a lost machine, the stop of a session that has
tools of the platform, a failure of the login during a launch, and a real sign-in through the
service.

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
| R-CA-21 | A session starts in a small launch folder and fetches the code itself. | Rules, permissions and hooks are then the operator's, and the upload stays small. |
| R-CA-22 | Results come back through a private work repository without automation, for every project. | A push of a session to the target would be public or run workflows before anybody looked. |
| R-CA-23 | A result counts only when the session's own transcript names its commit. | Every session can write below `work/`, but not into another one's transcript. |
| R-CA-24 | A returned commit is checked as objects in a throw-away repository and never checked out. | What a session returns must not run on the host or stay there when it is refused. |
| R-CA-25 | Changes to rules, hooks and workflows are named, not refused. | They can be the order itself; the owner decides. |
| R-CA-26 | A rebuilt machine starts at the base; the host names the commit to go back to. | Every session can write below `work/`, so the newest saved work can be a foreign one. |
| R-CA-27 | The paths of a result are counted without walking them before git walks them. | A few kilobytes can expand to any number of paths. |
| R-CA-31 | An order needs a run that the server confirms; without a check every order is refused. | The socket would else be a way around I1 and I2. |
| R-CA-32 | A session stays on its account for life; a message waits for that account. | The session exists only there. |
| R-CA-33 | A launch that the cloud refuses for lack of room waits and costs no attempt. | Nothing is wrong with the order. |
| R-CA-34 | No client runs between two steps, and all orders share a bounded number of workers. | Many sessions must not cost many processes, and a slow one must not hold up the others. |
| R-CA-35 | A paid turn needs a fresh reading that says that paid usage is off. | An unknown usage may cost money. |
| R-CA-36 | The day limit counts any 24 hours. | A counter that is set back at midnight allows twice as much around it. |
| R-CA-37 | Waiting for the reset of an account is no time of the work, up to a limit of its own. | The session waits and goes on after the reset; it does nothing meanwhile. |
| R-CA-38 | A failure belongs to one order, and every step that holds a place has an end. | One broken order must not hold up the others or keep a place for good. |
| R-CA-39 | After a stop nothing is sent but the stop, now or later. | A cancelled message would be a paid turn against the owner's word. |
| R-CA-40 | A limit of time is applied only after a look at the session or a try of the step. | Time passes while the service is down, and finished work must not be thrown away. |
| R-CA-41 | Every message to a session names the commit to go back to, in case its machine was rebuilt. | The host cannot see a rebuilt machine for certain, and a message of its own would be a further paid turn. |
| R-CA-42 | A follow-up to an order that was cleaned up pushes its base and files again before it is sent. | A rebuilt machine could not lay out the code else. |
| R-CA-43 | An order whose session has tools of the provider's server is stopped, and its session is not used again. | They can start sessions outside every limit; the deny rule that failed once is no protection for the next message. |
| R-CA-44 | The service works without the server and reports later; the last wishes of the owner hold meanwhile. | Work under way must not hang on a server that restarts, and an outage must not lift a pause. |
| R-CA-45 | There is no limit on all sessions together. Bounded are the sessions per account and the clients at the same time. | The owner's number of sessions follows from his accounts; what loads the host are the clients. |
| R-CA-46 | An order whose background work fell silent is not finished; it waits for a report, a message or its limit of time. | A workflow can report after many hours, and a clean-up would take away what it still needs. |
| R-CA-47 | A repository that the configuration does not name is taken when an order names it, after the check of the operator's command, without a question. | The order is the authorization. A refusal made agents work on the host or ask for a permission they had. |
| R-CA-61 | A session has the tool only while everything it needs is there; otherwise it does not see it. | A tool that always refuses costs attention and invites detours. |
| R-CA-62 | The end of an order is one line, or a line of a note that also names the title of the order; the report comes only by the call `result`. | A report that arrived as an input would stand where the owner's word stands. |
| R-CA-63 | The end of an order goes to the open run by itself, or else to the next run, decided by a record; it is never a message in the thread. | The result is for the agent. Nothing may be lost or told twice when the runner dies. |
| R-CA-65 | A cloud session is left only on the clear word that no owner triggered the run; in doubt the run ends. | A new session in its place would lose the owner's conversation, and going on could spend the owner's subscription for somebody else. |
| R-CA-64 | The hook lets every call in doubt through. | A session must never be left without agents because the cloud is away. |
| R-CA-11 | The switch is read when a session starts, and an existing session keeps its place. | A session cannot move, and work that runs must not change under the owner's hands. |
| R-CA-12 | A run that no active owner triggered is always local, also when its thread has a cloud session, and an input of somebody else is not passed into a cloud run. | I1: the accounts are personal. |
| R-CA-13 | The server holds what the owner sees; the truth about sessions and accounts stays with the services. | They must work on while the server restarts, and nobody can order them from outside. |
| R-CA-14 | The services report as an app with the one scope `cloud:report` and read the wishes in the answer. | One narrow credential that shows neither accounts nor usage, and no second request. |
| R-CA-15 | One account is one entry with one pause; cloud use and local login are two facts of it. | The cloud and the local machines use the same accounts, so two entries would show one usage twice. |
| R-CA-16 | A stop and the answer about a message are wishes like the pause; the answer names its message. | The services are not reachable from outside, and an answer must never meet a later message. |
| R-CA-17 | A sign-in is an account task: the service opens it and keeps the login, the server passes a link to the owner and a code to that service, once and from memory. | The owner signs in from the app, and neither a login nor its code can be read from the server's database, backup or logs. |

## 16. The switch cloud or local

### 16.1 Values

A channel, which includes a forum, and a thread each have one switch: `cloud`, `local` or
`inherit`. Without a setting it is `inherit`. A switch may carry a reason, for example why this
work stays on the host. The instance has a default (17.4), `local` until the owner changes it. A
DM channel and its threads have no switch (`404`); for their runs the default applies.

The switches are not part of the channel and thread objects, because every member reads those. Only
an active owner reads or sets them, and every change is audited (`cloud.place.set`). Who cannot read
the channel or thread gets `404` like for an unknown one, everybody else who is no owner `403`
(R-AZ-01).

| Operation | Route |
|---|---|
| `getChannelCloudPlace`, `setChannelCloudPlace` | `/channels/{channel_id}/cloud-place` |
| `getThreadCloudPlace`, `setThreadCloudPlace` | `/threads/{thread_id}/cloud-place` |
| `listCloudPlaces` | `/cloud/places`: every switch that is not `inherit`, and the default |
| `getRunCloudPlace` | `/runs/{run_id}/cloud-place`, for the agent of the run |

### 16.2 Inheritance

The first that applies: the switch of the thread, the switch of its channel, the default. The
answer names the own switch, the place that applies (`effective`) and the level that decided
(`source`).

### 16.3 The place of a run

The runner asks with `getRunCloudPlace` before it starts or resumes a session. The first that
applies:

1. No active owner of the instance triggered the run: `local`, `source` `run`. The server judges
   this at the time of the question, so the run of an owner who was removed since is local too.
2. The run continues a session: the place of that session, `source` `session`. A reference
   `session_...` is a cloud session, any other one a session on the host. So a changed switch never
   touches a session that exists; it applies from the next new session of the thread.
3. The inheritance of 16.2.

With `local` and `source` `run` the runner does not resume a `session_...` reference: it starts a
new local session, also when the thread has a cloud session, and reports the new reference with
`agent_session.report` ([09](09-agents.md) 9.1), because the reference in `run.start` does not change
a row that exists. The new one is then the session of the thread, and later runs of it, also the
owner's, continue there.

A deleted channel or thread has no switch (`404`) and is not in the list. Its row stays, because a
deletion can be undone.

The place is asked for and not pushed: the invocation, the heartbeat and every other message of the
runner protocol stay as they are. A runner that does not know the operation never asks and works on
the host. A runner that asks an older server gets `404` and works on the host too.

### 16.4 An input into a cloud session that runs

A follow-up or an answer to a card can come from somebody else than the person who triggered the
run (09 section 7), and for it the runner asks for no place by itself. Who refuses it: the runner,
with the answer of the server.

1. Before it passes a follow-up or an interaction into a session `session_...`, the runner asks
   `getRunCloudPlace` with `message_id` or `interaction_id`. Then the author of that input must be
   an active owner as well; otherwise the answer is `local`, `source` `run`. An input that does not
   belong to the run is `404`.
2. It passes the input on only for `place` `cloud`. For `local`, an error or no answer it does not.
3. A follow-up it did not pass on stays unacknowledged. At the end of the run it becomes a run of
   its author (09 section 7), whose place is `local` after 16.3. An interaction it did not pass on
   changes nothing in the session.

Control commands (09 section 10.1), for example a reset, are never passed into a cloud session: the
runner carries them out itself or refuses them.

The server delivers follow-ups and interactions as before: whether a run works in the cloud is known
to the runner first, and local runs keep their behavior.

## 17. What the owner sees and wishes

The cloud service and the seat service on the host report what they know, and the server keeps it
for the owner's screen. Only an active owner in a session reads or changes any of it
([07](07-permissions.md) 2.16). There is no event for it; an open screen asks again.

### 17.1 Accounts

The accounts of the cloud sessions are the same ones the login of the local machines moves between.
So one account is one entry with one usage and one pause, and two facts say what it serves:

| Member | Meaning |
|---|---|
| `cloud_enabled` | the account may take cloud sessions |
| `local_login` | `none`: the local machines cannot use it; `available`: they can; `active`: it is their login now |

At most one account is `active`. A report that names another one makes the former `available`. The
report says since when the login is so (`local_login_since`), so a late one cannot move it back.

`listCloudAccounts` shows per account what section 9 allows: label, these two facts, used percent and
reset of both windows with the time of the reading, and the login expiry. The ID is one that the
service chose, never one of the provider, and a label with an `@` is refused. An old reading stays
visible with its time. `next` marks the account the seat service would switch to; at most one has it.

`listCloudAccountUsage` is the history for a chart: per hour with a reading the highest used share
of each window, at most 31 days per request.

`setCloudAccountPause` is the owner's wish that an account takes no new cloud session. A report
never changes it, and it outlives the removal of the account: one that comes back with the same ID
is still paused, and the service gets the pause of a removed one too. Work that runs on the account goes on. The pause does not move the local login: an
account that is `active` stays the login of the local machines.

### 17.2 Sessions

`listCloudSessions` and `getCloudSession` show the state of section 10 with its run state and
actor, since when, the thread, the account, the branch, the session ID and the address of the pull or
merge request with the result, which the service reports as a plain https address without a query. `url` is made by the
server from the session ID, `https://claude.ai/code/<session ID>`, so a report cannot place another
address there. `open`, `actor` and `thread_id` filter the list. The server stores no title and no
text of a session.

The owner has two wishes about a session. Like the pause they are stored, audited and read by the
service with the answer of its next report; nothing reaches the service at once.

| Operation | Wish | It stays in the answer until |
|---|---|---|
| `stopCloudSession` | the session ends; section 8 says what that means | the service reports a state whose run state is `completed`, `failed` or `cancelled`, and that lies not before the wish |
| `answerCloudSession` | the message in doubt is sent again, or not | the service reports another state or another message |

The wish goes to the service with its time (`stop_requests`). **The service carries a stop out only when
`requested_at` is newer than the start of the present work of the session.** So neither an end that it
never reported nor work that a later message starts in the same session makes an old wish stop the
wrong work. A repeated stop renews the time; it changes nothing for a session that ended.

Until the end is reported the session shows its old state and `stop_requested_at`. An end takes the wish
away unless it lies before the wish: a service can report the old end first and then the new work the
owner means. So a session that ended can still have a wish, and an app shows no pending stop for it.

For `message_unclear` the service reports the random ID of the message (6.1) as `unclear_message_id`,
and the owner answers for exactly this message. The last answer counts. `409 conflict` with `reason`
`message_not_unclear` when the session does not wait for an answer about it: it went on already, or
the service reported no ID. The service does what 6.2 says for a repetition, or drops the message.

Some ends need the owner (10), for example a refused result. When nothing is left to do about one,
`dismissCloudSession` marks it: the session gets `dismissed_at`, its actor is `nobody`, and the filter
`actor` follows, so the list for the owner holds only what is left. The request names the
`state_since` that the owner saw. `409 conflict` has the `reason` `session_open` for a session that has
not ended and `state_changed` for one with another `state_since` by now. A repetition changes nothing,
and the service gets no wish. `dismissCloudSessions` does the same for all the sessions the owner saw,
because one run can leave many: it leaves out what it cannot dismiss and answers with the others.

**A later change is a new end or a new need.** The service reports only the last state, so a session that
worked again and was refused again keeps the name of its state. In a state that ended or that waits
for the owner every newer `changed_at` therefore moves `state_since` and takes the mark away; the same
`changed_at` again changes neither. So nothing the owner has not seen is dismissed, and a stop of
before `state_since` does not cover the need. `changed_at` moves for other changes too, such as the
branch, and then the owner is asked once more than needed: that is the better mistake. In the other
states `state_since` stays the time the state began.

### 17.3 Log

`listCloudLog` lists what Bothy started, changed or stopped: time, action, subject (`session`,
`account` or `service`) with its ID, and a code of the service such as `session_launched`, never
free text. `subject_id` shows only one session or account. What an owner changed is in the audit log.

### 17.4 Wishes

`getCloudSettings` and `putCloudSettings` (with `If-Match`): no new starts, the default place, and
four limits:

| Limit | Without a value |
|---|---|
| sessions at the same time on one account | 15, and the service always gets a number, so its own smaller default never applies |
| sessions at the same time on all accounts together | no total limit |
| orders per run, orders per day | the own value of the service |

### 17.5 Report

`submitCloudReport` takes accounts, removed accounts, sessions and log entries and answers with the
wishes, the IDs of the paused accounts, the sessions to stop, the answers about messages in doubt and
the parts it skipped.

1. **Credential.** The caller is an app whose one scope is `cloud:report`. It can read no account,
   no session and no log entry back; besides the wishes it learns only 17.6 and the code of 17.8.
2. **Every member is optional.** An empty report only reads the wishes. What is not named stays as
   it is; an account goes only through `removed_account_ids`, with its history, and its sessions
   and log entries stay.
3. **A bad value is skipped, not what stands around it.** One wrong value must not keep a pause or a
   stop from the service, nor the end of a session from the owner. So an invalid value is not stored
   and named in `skipped` with the pointer to its member, and everything else is stored in one
   transaction:

   | Part | Skipped as a whole | Otherwise |
   |---|---|---|
   | Session | `id` or `changed_at` invalid | a wrong branch, session or message ID, a wrong address of a pull request, an unknown thread and the zero UUID count as absent; an unknown state is stored as `unknown` (10) without a message ID |
   | Account | `id` invalid; `label` invalid and the account is new | a known account keeps its label; a wrong `local_login` or its time and a second `active` keep the stored login, `none` for a new account; a second `next` keeps the stored one; a wrong reading, window, reset or expiry counts as absent |
   | Removal of an account | the same report names the account | |
   | Log entry, alert, account task | any value invalid; a task that is over or of another service | |

   Invalid are the zero UUID as an ID; a label with an `@`, a control character or not of 1 to 64
   characters; a branch with a space, a control character, an `@` or one of `~^:?*[\`, with `/`, `.` or
   `-` as its first character, or longer than 255; a text with the known form of a key or token; a share
   outside 0 to 100; and a time before 2020 or, for resets and expiry, more than ten years ahead. A
   branch is not checked against the rest of the rules of git.

   Only a body of a wrong form is refused as a whole with `400`: no JSON, an unknown or missing member,
   a wrong type, an ID that is no UUID, a time that is none, a text above 1024 characters (a link: 8192), or a list
   above its length (5).

4. **Repeating is safe.** The service chooses the IDs of accounts, sessions and log entries: any
   UUID of any version but the zero one, the same one for the same thing every time. How it derives
   one from its own IDs is its matter. The server looks them up only among the entries of this
   chapter, so one never stands for a thread, a run or anything else of the server. A session entry
   older than the stored one (`changed_at`) and an older reading (`read_at`) are skipped, and so is a
   log entry with a known ID. A time ahead of the server's clock counts as the time of arrival.
   Reports at the same time are stored one after the other.
5. **Size.** One report takes 200 sessions, 200 log entries and 50 accounts, which holds the sessions
   of ten accounts at the default limit with room to spare. A longer list is refused as a whole with
   `400`, and nothing of it is stored. A service with more sends the rest in its next report at once:
   what a report does not name stays as it is, so two reports do the same as one. The wishes in the
   answer always cover all sessions and accounts, however many the report named.
6. **Order of updates.** The server is updated before the services: it refuses members it does not
   know (06 section 2). An older service that knows less than the server keeps working.

### 17.6 Check of a run

Before the cloud service accepts an order it asks `checkCloudRun` (`GET /cloud/runs/{run_id}`) with
the same credential: the token of the run's agent, which `checkRunLaunch` needs, stays with the
runner. The answer is one of two:

| Answer | Meaning |
|---|---|
| `200` with `run_id`, `active`, `thread_id`, `channel_id` | an active owner of the instance, judged now, triggered this run; `active` is true while it is `queued`, `running` or `waiting_input` |
| `404 not_found` | everything else, without a difference: no such run, triggered by nobody or by somebody else, by a person who is no owner any more, or in a deleted thread or channel |

The order is accepted only for `200` with `active` true. The answer holds no text, no name and no
person. It says nothing about who wrote a follow-up; that is 16.4.

### 17.7 Retention

History, sessions without a report, log entries, account tasks and services without a report are
deleted after `retention.cloud` ([20](20-privacy.md) 4.1).

### 17.8 Account tasks

The owner can ask for four things that only a service on the host can do. Each is an account task:

| Kind | Started with | What the service does |
|---|---|---|
| `activate` | `activateCloudAccount` | makes the account the login of the local machines |
| `remove` | `removeCloudAccount` | takes the account off its list, begins nothing new with its login and names it in `removed_account_ids`; its open sessions go on, and the login stays on the host. Refused for the active account (20.5) |
| `sign_in` | `signInCloudAccount` | signs the account in again |
| `add` | `addCloudAccount` with a label | signs a new account in and reports it like every other one |

`listCloudAccountTasks` shows the newest ones with their state:

| State | Meaning | Next |
|---|---|---|
| `waiting` | no service has done anything yet | `link`, `done`, `refused` |
| `link` | the owner signs in at the link and enters the code | `checking`, `link` with another link, `done`, `refused` |
| `checking` | the service took the code | `link` with another link after a wrong code, `done`, `refused` |
| `done`, `refused` | over; `refused` has a code | none |

1. **Start.** The task stands in the answer of every report until it is over. The service that
   reports about it first has it from then on, and no other one sees it or can report about it.
   Which service does which kind is a matter of their configuration; a service leaves alone what it
   does not know. A new task ends an open one with the code `replaced`, and leaves an expired one alone: there is one switch and one
   addition at a time, and one removal and one sign-in per account.
2. **End.** A task that is still open after `cloud.account_task_max_age` is `refused` with `expired`.
   The service gives up a task that is missing in the answer. When it reports `done` or `refused` a
   moment too late, that still counts, because it is what happened; a late link does not.
3. **Link.** The service reports the state `link` with an https address and the end of its validity,
   each link once: one whose code was taken changes nothing, so for a new try the service opens a new
   sign-in. The server refuses an address without a valid host and port and one that leads to the device
   that opens it (`localhost`, loopback). Otherwise it does not know the provider and cannot judge the
   address, so the app shows its host before the owner opens it, a host in punycode (`xn--`) as it is. Only owners see it, and it is deleted when the code is
   taken, with a hash left to know it again, or when the task is over.
4. **Code.** The owner enters the code with `answerCloudAccountTask`. The server keeps it in memory
   and nowhere else, for `cloud.account_task_answer_max_age` and no longer than the link is valid. The
   answer of a report says only that one waits (`answer_ready`), and `takeCloudAccountTaskAnswer` hands
   it out once, to the service that sent the link. It is in no table, no log, no audit entry and no
   answer to a person; both operations take no `Idempotency-Key`, so no copy arises there. A code
   belongs to its link: with another link it is void.
5. **Lost code.** After a restart the server has forgotten it, `answer_ready` is false, and the owner
   enters it again. With several nodes only the one that took it has it; there the service asks again
   with each contact until it meets that node.
6. **Bounds.** While a code waits a second one is `409` with `reason` `answer_given`, and without a
   valid link the reason is `no_link`. After `cloud.account_task_answers` codes a further link ends the
   task with `too_many_answers`. A service that asks with no code there gets `409` with `no_answer`.
7. **Rights.** The start of every kind and the code need a step-up ([07](07-permissions.md) 2.16). The
   audit entry names the task, its kind and its account, never label, link or code.

The login itself stays with the service: no token, no cookie and no password passes through the
server, and a service must never report one.

### 17.9 Services

`listCloudServices` shows per app that reports: its version, how often it reports, its last report and
its alerts, so the app can tell a silent service. An alert is a stable code with a time and, if it is
about one, an account; the text belongs to the app. A report replaces all alerts of its service; one
without the member `alerts` keeps them. There is no free text here: an error message can hold a path,
an address or a secret.

## 18. Work repository

The interface for the service is the module `workrepo` of `plugins/cloud-service`: prepare, publish,
find in a transcript what a session handed over or saved, import it, list unverified work, set or
lift a stop, clean up. Every step can be repeated.

What a caller gives is checked for known forms of secrets when the service takes the request (20.3).
As a second line an order is published only when its text, the working rules, its files and their
names hold none; for the rules, which are a file of the host, this is the only check. The base
commit is scanned too: what it holds is named with place and kind, never with the value, and does not
stop the order. **The history before the base goes to the work
repository as well and is not scanned.**

### 18.1 Branches and rights

The work repository is private, has its automation switched off, and holds nothing that is not on its
way. Projects that must not see each other get a work repository, a cloud environment and a token
each, because every session can read all of its work repository.

| Branch | Written by | Holds |
|---|---|---|
| `base/<order>` | host | the commit the work starts from, with its history |
| `input/<order>` | host | the files of the order |
| `other/<order>/<name>` | host | the ordered commit of a further repository, with its history (18.7) |
| `stop/<order>` | host | nothing; that it exists is the stop |
| `work/<order>/claim` | session | the claim (18.4) |
| `work/<order>/wip/<commit>` | session | unfinished work |
| `work/<order>/result/<commit>` | session | a result |

Rules of the hosting service, which the kit relies on and does not set: the key of the host may
create, change and delete everything; any other login may only create new branches below `work/`. It
is refused for overwriting and deleting there and for everything outside, tags included. The operator
checked these rules once on a real repository (2026-12-29). The token of the sessions can read and write the contents of
this one repository and nothing else.

### 18.2 Cloud environment

The owner pastes two blocks once per environment, from `plugins/cloud-service/environment/`:

- `setup.sh`, the setup script. It fails when git is older than 2.31, which cannot take the token
  from the environment, or Python older than 3.11. It also writes a deny rule for the provider's
  server into the managed settings of the machine, as an extra on which nothing relies.
- `variables.env`, the environment variables: the token, in place of the placeholder.

The tool of 18.4 turns the token into an `Authorization` header (`http.<address>.extraHeader`) for
the address of the work repository. It is in no file, no argument and no call that does not need the
network. The session itself can read it, like everything in its environment.

The provider's server `claude-code-remote` starts, changes and messages sessions. **The deny rule in
the settings of the launch folder (18.3) is the one that counts**; the guard hook of 18.4 is the
second barrier. Seen in real sessions of one account whose organization has managed settings of its
own (2026-12-29, client 2.1.358):

| State | Result |
|---|---|
| Rule in the managed settings of the machine only, four sessions | no effect: 37 tools of the server offered, one that only reads answered |
| Rule in the launch folder, one session | none of its tools offered |

Not measured: whether the rule survives a repository that is added to the session; what a session
gains by editing its own settings; a second client that the session starts; the guard hook against a
real tool of this server; an account without managed settings of an organization.

### 18.3 Launch folder

A repository with one commit, no history and no address, so that an upload holds nothing else. Its
files are generated: `CLAUDE.md` with the rules of an order and the working rules of the operator,
`.claude/settings.json` with the deny rules and three hooks, and in `.bothy/` the order, its
description and the tool of 18.4. The deny rules name the server of the provider (18.2) and
`CronCreate`, whose repeated jobs nobody can follow to an end (7.3). The launch commit is not pushed: the client uploads the folder.

The folder is written anew for every order, from the package, the order and the working rules alone.
Work of a session is restored below `repo/` and imported as objects, so a returned `.claude/`,
`.bothy/` or `CLAUDE.md` never becomes a part of it, not even when the next order starts from that
result; it is named for the owner (18.5).

The rules tell the session what was measured on its machine: how Docker is started, that what it
started may have ended after a pause while its files are kept, what builds, molecule and packages
need behind the network list, and how to go on after a refusal of the network. A change to workflow
files cannot be pushed with its token. Such a change comes back as a patch in `bothy-workflows.patch`, which the
import names for the owner.

They also say that the order stays open while a command runs in the background or a wake-up is
pending, so the session stops or cancels what the result does not need, and that `CronCreate` is not
allowed.

The report of an order is handed over as a commit, so the rules ask for that one also when the order
says to make no commits. The settings switch off the link to the session that the client adds to
commit messages (`attribution.sessionUrl`), and the rules forbid it too. Neither is proven with a real
session, so the import looks for such links as well (18.5).

The service starts no session from a folder without the deny rules, the guard before every tool or
the tool itself, as after an update between preparation and launch: the order is then prepared again.
If the new folder lacks them too, it ends `not_prepared` with `unguarded_folder`.

### 18.4 On the machine

| Hook | What it does |
|---|---|
| Session start | claims the order, checks out the base in `repo/`, lays the files of the order in `input/` |
| Before every tool | refuses the tool while the order is not claimed, is held by another session or is stopped, and always for the provider's server; looks at the stop branch at most every `cloud.stop_check_interval`; a failure of the hook refuses too |
| End of a turn | pushes unfinished work and names its commit, since the machine stops soon and its files can be lost |

The session calls the tool with `finish` (18.5), with `save`, which does the same as the end of a
turn, and with `restore <commit>`. The first two print a line that the host finds in the transcript.

1. **Claim.** The session creates `work/<order>/claim` with a commit that holds a random value. Only
   one session can. Any other one finds the branch taken and may use no tool. The commit also names
   the cloud session, so the same session on a rebuilt machine goes on.
2. **Rebuilt machine.** It starts at the base and restores nothing by itself: every session can write
   below `work/`, so saved work there can be a foreign one. The service looks up the last commit that
   **this session's own transcript** names and sends the session a message to run
   `restore <commit>` (20.6). Without such a name the session only lists the saved commits as not
   verified, and the order ends without a result. After a restore that was cut off the tool saves
   and finishes nothing until a restore, of the same or of another commit, has ended.
3. **Stop.** An unreadable stop branch changes nothing. On a stop the work is pushed first; the
   session is told that it is saved only after that succeeded, and a failed push is tried again at
   the next look. A lifted stop lets the session work again.
4. The session is root on its machine and can change these files. The hooks hold a session that
   follows its rules, not one that was taken over; the token, the rights of 18.1 and the import hold
   that one.
5. On any other machine the hooks do nothing, because the client has the same folder open on the host.

### 18.5 Result

`python3 .bothy/order.py finish` pushes the last commit and prints one line:

`[bothy-result order=<order> commit=<commit> tree=<tree>]`

The service imports only a commit that it found in such a line of **that session's own transcript**,
and only in the output of a tool call that was this command and nothing else: a session can also read
a file that holds such a line. Unfinished work is named by `[bothy-saved ...]` with the same fields,
in the output of `save` or in the summary of the hooks at the end of a turn.
The import fetches the commit by its ID into a throw-away repository and refuses it with a name:

| Reason | When |
|---|---|
| `bad_id` | not a full commit ID |
| `foreign_commit` | on no branch of this order, or not built on its base |
| `empty` | the base itself |
| `malformed` | git's own check of the objects fails, for example a folder `.git`, or a folder is not written as git writes it |
| `wrong_tree` | the line names another tree |
| `too_many_commits` | more than `cloud.result_max_commits` |
| `too_many_paths` | over one of the five limits for paths and folders of section 12, or folders more than 100 deep |
| `bad_name` | a name over 255 bytes or a path over 1024 bytes in any commit, the base included; a changed file name that is not UTF-8 or holds a backslash, a control or an invisible character |
| `submodule` | a submodule is added or changed |
| `bad_link` | a link that is absolute, leaves the tree, has `..` behind a name, holds a sign nobody can see, or leads into `.git` or a name that some file system takes for it |
| `too_large` | a file over `cloud.file_max_bytes` or all new files over `cloud.result_max_bytes`, where a file counts at every path it has |
| `too_slow` | the check needs more than `cloud.result_check_timeout` |
| `secret` | a known form of a secret in a file, a file name or a commit text, unless the same file already held it in the base |

All commits since the base are checked, not only the last one, since a branch carries all of them. A
secret that a changed file already held in the base at the same path is not refused but named, with
place and kind. A file that is only deleted may have any name.

A tree that names the same folder several times on every level is small and expands to any number of
paths. So the paths are counted first, from each different folder once and without git walking them.
The limit covers the accepted commit itself, so a later checkout of it is bounded too. The length of
the paths is counted in the same way. With the default limits the list that a later git call writes
stays below **90 MB**, whatever a session returns: at most 100 bytes beside the path for each changed
file, and 56 for each file of a base.

Git must not read a folder in another way than the count. So a folder that the base does not hold is
taken only with the modes `40000`, `100644`, `100755`, `120000` and `160000` written exactly so, each
for an object of its type, and with names that are not empty, hold no slash, stand once and in the
order of git. A base can hold modes of old versions of git: they are read by the bits of their type,
as git does, and its names must be as in every other folder. A commit whose objects git itself cannot
put together is not handed out by the fetch, which leaves the import undecided.

Every loop over names, objects, commits and transcript entries of a session is linear. The deadline
is looked at between two files, so the scan of one file of `cloud.file_max_bytes`, about 15 seconds
at worst on the host it was measured on, can go beyond it. More than 10000 secrets in changed files
are refused without looking for a known one.

A commit that passes is kept in the local bare repository and never checked out there. Changed paths
that steer agents, hooks or automation are named for the owner. A branch that changes a workflow goes
to a repository with automation only after the owner's explicit word.

Work that a session saved without finishing passes the same checks and is material for the owner, not
a result. Unless the session's own transcript names it, any session could have written it.

### 18.6 Clean-up

When an order ends, its `base/`, `input/` and `other/` branches and its launch folder are deleted.
Its `work/` and `stop/` branches, the imported results and the record of the order go when they are
no longer needed, which is `cloud.order_retention` after the end (20.1). A machine that is rebuilt
after the first step can go on only once the branches were pushed again, which a follow-up does
(20.6). Whether the hosting service still hands out a deleted commit by its ID is not known.

### 18.7 Further repositories

An order has one main repository and at most three further ones (`others`, 20.2), each at its own
commit. They are fetched, scanned and pushed like the base, and the session finds each one in
`others/<name>/` beside `repo/`. A finding of the scan has that folder in front of its path.

A session may commit there as well. `finish` puts all commits of a further repository since its base
into one file `bothy-others/<name>.patch` of the main repository, in the form that `git am` reads,
and commits it with the result. So there is still **one** commit to check and to take over, and the
patch files are among the paths named for the owner (18.5). The attributes of the main repository
do not touch these files: they keep the line ends of the further one, and `git am` needs
`--keep-cr`, as `result` prints it. `finish` refuses open files, a history
that does not follow the base, and a merge, which such a file cannot hold.

What this does not do:

- Only `repo/` is saved at the end of a turn. Commits in a further repository are lost with the
  machine until the session has finished once. After that, `restore` applies the patch again.
- The search for secrets reads a patch as text. It cannot see into the packed form of a binary file.
- Nothing is applied on the host. The caller does that on a branch of his choice.

## 19. The tool of the runner's sessions

### 19.1 The tool

A run of the Claude Code runner gets the MCP server `bothy_cloud` (stdio, a module of the runner)
when all of this is true at its start: `runner.cloud_state_dir` is set, the run belongs to the
runner's own agent under tool class `host`, its billing mode is `personal` (then only the holder
of the subscription may trigger it, I1 and I2), a person triggered it with a message of their own
or it is a run of a team channel, and the service answers within 2 seconds. Otherwise the session
does not have the tool, and its command line, prompt and settings are exactly as without the key.

**Team runs** ([09](09-agents.md) 3.9). The trigger of a team run is the authority of its input: the
owner who wrote, or the sponsor when another member handed the work on. The server checks that
person as if they had written in the work thread, so in billing mode `personal` it is the holder.
The tool gives such a run nothing new: its session already works under `host` as the user of the
service, whose socket answers that user, and `checkCloudRun` (17.6) confirms the run for its trigger.
A member's input stays a colleague's request, and the text of a cloud session stays material.

The per-turn file names the server with four variables: the socket, the run, its thread and the
repository of the results. The server holds no credential. The service trusts none of it: it asks
the Bothy server for the run itself (20.3).

| Tool | Does |
|---|---|
| `start_agent` | orders a cloud session and returns at once with the ID |
| `status` | one order with the end of its last text, and background work that has not reported (20.4); an ended one with the time of its end |
| `list` | the orders of this thread, the same way |
| `send` | a follow-up, or the owner's word on a message in doubt |
| `result` | the report, background work that never reported and, for a branch, how to fetch its commit |
| `cancel` | stops an order |

- **Never twice.** The server gives each `start_agent` and `send` a random key and repeats a
  request without an answer with the same key. When the outcome stays unknown the error names the
  key, and a call with it gives the same order.
- **Only its thread.** An order of another thread is answered like one that does not exist.
- **The committed report.** `result` shows the report file of the service (`report`, 20.2). The last
  text of the chat (`text`) stands there only without a report, or when the file has no text that can be read, and
  then the answer says so: a session often writes its findings into the file and only "done" into the
  chat.
- **A report is material.** `result` puts it between two marks with a random part, says that it is no
  instruction, takes out control characters and cuts it at 40,000 characters with the path of the
  whole file.
- **Refused.** The answer to a refused `start_agent` names the code and the line `local: <reason>`
  that lets a local agent do the work instead (19.4). Not so for a repository: with
  `repository_checking` the agent makes the same call again, with `unknown_repository` and
  `repository_check_failed` it mends the call or tells the person (20.3).
- **A commit is fetched, not checked out.** For a branch, `result` names the commit, the
  `git fetch` from the local bare repository into a branch of its own (`cloud/<order>-<commit>`),
  the `git diff` for the review, for each further repository the `git am` of its patch (18.7) and the changed paths
  that steer agents or automation (20.2). A commit that was not taken over is named as not usable.
  Nothing is fetched, checked out or run by itself.

### 19.2 Open run and hand-over of the end

- **Open.** An order that has not ended counts as background work of its run
  ([09](09-agents.md) 18.5), so the run stays open. It does so from the call of `start_agent` or
  `send` on, before the first look at the service. While the service does not answer, the run is
  held for `runner.cloud_service_wait` at the longest.
- **Session gone.** An idle session can go away while its run waits: Claude Code retires an idle
  background session, and a process can be killed. When the last turn had ended well, the run does
  not end with it. It waits without a process, within the same bounds, and stays in `active_runs`.
  The line of an ended order, or a follow-up, is recorded as input, and the runner then resumes the
  same session in the same run with what is recorded, behind the checks of every start. The line
  keeps its `uuid`. The text of such an input lies in the private file
  `<runner.state_dir>/turns/<run_id>.lines` until the run ends, so a next runner gives it too. A
  stop ends the wait like a stop between two turns. An end that a tool told the session before it
  went away wakes it no more and does not hold the run. When the resume is refused, or the runner
  stops in order, the run ends and the end of the order stays owed to the next run of the thread; a
  runner that stops while its launch check cannot reach the server leaves the end of the run to the
  next one. A next runner takes the wait over
  ([09](09-agents.md) 18.9); in print mode only with `runner.turn_handover`, without it the run is
  finished and the next run gets the note ([ruling](../decisions.d/FIX-RUNNER-CLOUD-RESUME.md)).
- **One line.** When an order ends, the session gets one input line: the ID, the state and that the
  report is read with `result`. It holds no title and no text of the order or of its session. A line
  without an echo is written again once after `runner.followup_grace` while the session is idle, with
  the same `uuid`.
- **Record.** Per thread a file `<runner.state_dir>/cloud/<thread_id>.json` holds which runs have
  orders, the `uuid` of each line before it is written, the run an end was told to and whether the
  session of that run took it. A next runner goes on with the same IDs.
- **Settled.** An end is told to a run by its line, by the note below, or by any answer of the tool that
  shows the order as ended: `list`, `status` and `result`. An end that such an answer or the note
  told is settled for good when a turn of that run ended normally afterwards and the server took its
  answer; what becomes of the run later changes nothing. A turn of Hermes that the note started also
  settles it by silence (19.6). An end that only its line told, or that a
  subagent alone read, is settled when that very run completed. Everything else, such as an end told
  in a turn that was cut before any answer, is still owed. An order that ends again after a new message
  is a new end. `fetched` of the service settles nothing, because it does not say who read. What an
  answer told is seen in the stream of the session: a call that came back without an error.
- **Note to the next run.** Results are for the agent and never for the chat: no message about an ended
  order is posted in the thread, also no short one (owner decision of 2026-12-31,
  [FIX-CLOUD-RESULT-SPAM.md](../decisions.d/FIX-CLOUD-RESULT-SPAM.md)).
  What is owed when no run of the thread is active stays in the record. The next run of the thread
  that has the tool gets one note in front of its first input: per order the ID, the title and the
  outcome, and that the report is read with `result`. The note is marked as text of the runner and not
  of a person, and holds no text of a report. A first input that is made anew, because the runner
  died before a session had it, gets the note anew; when the service is silent then, the end is told
  by its line. When that run fails or is cancelled before it
  answered, the next one gets the note again. A record of an earlier version keeps its form: an end whose
  message was posted counts as settled, one whose message was prepared and not sent is owed.
- **Stop.** A stop by a person, and a channel that became read-only, cancel the open orders of the
  thread. The wish is stored for the runs, not for single orders, so that a service that was silent
  at the stop later also gets it for an order the runner never saw. A stop or restart of the runner
  cancels nothing.
- **In a team channel.** The open run holds up no other member: each one works in a thread of its
  own, and an input for this agent reaches the open run as a follow-up. Every turn that ends posts
  its reply, which the server mirrors and hands on when it mentions a member (09 3.9.4). So the
  prompt says that a reply while an order is open mentions nobody, and that the result and the
  hand-over follow after the last order. Where the runner replaces a silent first reply to a request,
  it says while an order is open that work runs in the cloud, and not that the run ended.

### 19.3 Steps

Each order is a step `cloud_agent` of kind `subagent` in the run view, with its title, its state,
the sentence of the service and the link to the cloud session in `detail`. The step ends with the
order. An order that works again after a follow-up gets a new step.

### 19.4 The hook on local agents

A run with the tool also carries a `PreToolUse` hook on `Agent`, `Task`, `Workflow` and `Bash`,
there only for command lines that start `claude -p` or `claude --bg`.

| `runner.cloud_guard` | A local agent is refused |
|---|---|
| `log` | never; the call is only noted |
| `prefer` | while the service answers, a new order of this run can start and an account has a free place |
| `always` | while the service answers |

The free places of each account and whether an order can start come from `health.json` (20.7); the
runner has no number and no rule of its own. The service says how many new sessions the choice of an
account would give now, so an account over its start bound, paused, with paid usage, without a
usable login or without a readable usage has none. A service that does not say it counts as one
without a free place: local work goes on.

Several agents can start at the same moment, also in different runs. So a refusal in `prefer` takes a
free place until the health file is newer than it, and for at least 30 seconds, since the session
still has to place its order. The hooks share these times in
`guard-claims.json` beside `health.json`. A call that cannot get or read that file within half a
second passes with the outcome `not_counted`. When
no order can start, the call passes in `prefer` with the outcome `cannot_start` and the code of the
service as `cause`. A here document is input and no command, unless a shell reads it.

The refusal names `start_agent`. A line `local: <reason>` in the description, the prompt or a
comment of the command lets the call pass, and the reason is noted. These always pass: a call from
inside a subagent, a call while the service does not answer or its health file is older than a
minute, and every call when the hook itself fails. A run without the tool has no hook; a team run
with the tool has it like every other. The log `<runner.state_dir>/cloud/guard.jsonl` holds time, run, tool, outcome, free places,
that cause and that reason, nothing else of the call.

The hook is a guide for the session and no protection: a session under `host` can start a program
in ways no pattern finds. It stands in the settings file the runner passes with `--settings`, on
this host only. It never reaches a cloud session; what a cloud session may start is decided by the
settings of its launch folder (CA-05). Settings an organisation manages can switch off every hook that
is not its own; the runner does not notice that.

### 19.5 The place of a run and of a follow-up

With `runner.cloud_state_dir` the runner asks for the place before each run (16.3). It has no turn
in the cloud yet, so:

| Session of the thread | Answer | What the runner does |
|---|---|---|
| none, or one on this host | any, or none | works on this host as before; log `cloud_place_works_here` when the switch says `cloud` |
| `session_...` | `local`, `source` `run` | starts a new session here and reports it with `agent_session.report`; it is the one of the thread afterwards |
| `session_...` | `cloud` | ends the run with the cause `cloud_session_not_served` |
| `session_...` | anything else, or none | ends the run with the cause `cloud_place_unknown` |

Before a follow-up goes into a session `session_...` the runner asks with its `message_id` (16.4)
and passes it on only for `cloud`. Otherwise it stays unacknowledged (log `followup_not_for_cloud`).
The check stands in the one way every follow-up takes, but no run of this runner has such a
session before it can work in the cloud. The runner builds no cards, so it passes no interaction on.
A follow-up into a session on this host asks for nothing.

### 19.6 The tools of Hermes

With `hermes_adapter.cloud_state_dir` the Hermes adapter offers the same operations as Hermes tools
of the toolset `bothy_cloud`. Texts, schemas, the search for an unknown outcome and the data block
around a foreign text are one code with 19.1 (`bothy_sdk.cloud`), and so is the hand-over of a
result (`bothy_sdk.cloud_desk`).

| Hermes tool | Operation of 20.2 |
|---|---|
| `bothy_cloud_start` | `start_agent` |
| `bothy_cloud_send` | `send` |
| `bothy_cloud_status` | `status`; without an order `list`; with `wait` it answers when an open order of the thread has ended, or at once when one that this run gave or wrote to has ended without being told |
| `bothy_cloud_result` | `result` |
| `bothy_cloud_stop` | `cancel` |

**Only for a profile that the owner alone uses.** The orders run on the owner's subscription, and a
Hermes profile has one memory and one set of rights for everybody who writes to it. The setting is
one key of one profile; without it Hermes offers none of the tools and the adapter does nothing of
this section.

- **Whose call.** Run, thread and person come from the open run of the session that calls, never
  from an argument. A call is refused with one sentence unless all of this holds: Hermes' session
  is the thread's own on this platform (so no subagent, no cron job and no session of another
  platform), the run is open, its billing mode is `personal`, and its holder started it with a
  message of their own or it is a run of a team channel, also one that a member's input started on
  the owner's authority (19.1, "Team runs"). A run of a skill command has no such message and is
  refused. The service then asks the server once more (20.3).
- **Which repositories.** Those of the service (20.3), as for the runner. The adapter has no list of
  its own. The refusal of an unknown name lists those that are known.
- **Never in the way.** One request takes at most 30 seconds, one `wait` five minutes. A wait also
  ends when the run is stopped or a person writes. A service that is missing or older is answered
  with a sentence.
- **The end of an order.** An open order of the thread counts as background work of its open run (09
  17.12), so the run stays open, with a step per order (19.3). When an order ends, the adapter starts a
  turn of Hermes in this run, also when the last turn answered long ago. The text of this turn is the
  note of 19.2; it names every end that is ready. A turn or a follow-up that runs comes first, and an
  end that the run was already told by an answer of a tool starts no turn. The run ends when no
  order is open and nothing is owed to it. While the service does not answer, an open order
  holds the run for 15 minutes at the longest, the default of `runner.cloud_service_wait`.
- **Settled** as in 19.2, also by a turn that Hermes started itself while background work held the run.
  When the model request of a turn fails for good (a usage limit, a refused request), Hermes sends
  its error text as the answer of this turn, and the person sees that text once. The run does not
  fail for it, but the text settles nothing: what the run was told and had not answered is owed
  again. It starts no further turn of this run by itself. The note about a later end names it too, or
  else the next run gets it. A turn that the gateway itself reports as failed makes the run fail, as
  a turn for a follow-up does. A run waits at its end until the server took its answer (09 17.3); an
  answer that the server never took settles nothing.
- **Silence.** The model may answer the note with a silence marker (`NO_REPLY`, `[SILENT]`). Then
  nothing appears in the chat, also not the warning that Hermes sends in place of the marker, and the
  end is settled. Only a person who wrote into this turn and got no answer sees that warning, in this
  turn or in the next one, when Hermes reads the message only there (09 17.5). Every
  other text of the turn is posted by the rules of all turns (09 17.3)
  ([D-FIX-CLOUD-RESULT-SPAM-13](../decisions.d/FIX-CLOUD-RESULT-SPAM.md)).
- **Note to the next run.** What is owed when the run is gone, after a failure or a restart of the
  gateway, is in the note at the start of the next run of the thread that may call the tools. The
  chat gets no message. The end starts no new run: see "Open" in
  [FIX-CLOUD-RESULT-SPAM.md](../decisions.d/FIX-CLOUD-RESULT-SPAM.md).
- **In a team channel.** As in 19.2: the rules of each turn say that a reply while an order is open
  mentions nobody, and that the result and the hand-over follow after the last order. Where
  the adapter replaces a silent first answer to a request, it says that work runs in the cloud when
  the service names an order of the run that is open or whose end the run was not told. While the
  service is silent it says as before that the run ended without an answer.
- **Stop.** When a person stops a run, the open orders that this run gave are stopped too. Orders of
  earlier runs go on.
- **Check.** `check` of the adapter has one line, `cloud agents: ready` or `cloud agents: not ready:`
  with the first thing that is missing.

The section `## Cloud agents` joins the rules of each turn (09 17.6). It says how to use the tools,
not that they must be used; the owner says that in the profile. There is no hook as in 19.4: a local
subagent of Hermes is never refused.

## 20. The service

### 20.1 Orders on disk

An order is a folder of its own in the state folder: `order.json`, the files it was given, the
conversation (6, 7), the last text of the session and the report. `order.json` is replaced as a
whole **before** each step, so a new process finds the step that was under way. A folder without it
is an order that was never taken and is removed at the next start. A broken `order.json` stops the
start, because an order or a place would be lost without a word.

Each step can be repeated: preparing, pushing, importing and cleaning up give the same outcome
again, sending follows 6.2, and a launch that was cut off is repeated only after its client is
certainly gone. `cloud.order_retention` after its end an order is deleted with everything in it, and
its results in the work repository with it. From the first step of the deletion on it takes no
message.

One service holds the lock of the state folder; a second one does not start. Inside the service only
one step of an order runs at a time. So each conversation has one writer.

### 20.2 Socket

`<cloud.state_dir>/service.sock` belongs to the user alone, and the service asks the system for the
user of the other end and answers nobody else. One connection carries one JSON object on one line
and gets one back: `{"ok": true, ...}` or `{"ok": false, "error": {"code": ..., "message": ...}}`.

| `op` | Members | Answer |
|---|---|---|
| `start_agent` | `run`, `key`, `title`, `text`, `repository` (a name, or the absolute path of its clone, 20.3), `base` (branch or commit), `want` (`report` or `branch`), optional `files` (absolute paths of files and folders) and `others` (at most three further repositories, each `repository` and `base`, 18.7) | the order at once; its `sentence` says that it is accepted, because nobody has looked for a place yet, or that starts are paused |
| `status` | `order` | the order, the end of its last text, `explanation` (which rule refused an order or a result, and where, what the work repository last said when preparing or importing ran out of time, or which tools of the provider's server the session had), `unreported` (background work of which nobody knows what became of it: `kind`, `since`, `age`, `sentence`; else null) and `secrets` (`origin`: `base` or `result`, `path`, `kind`; 20.6) and `others` (the further repositories with their commits) |
| `list` | optional `run` | `orders`, newest first: every open one and the last 200 that ended |
| `send` | `order`, `run`, `key`, `text`; or `order`, `run`, `message`, `answer` (`repeat` or `drop`) for the message that `message_unclear` names in `detail` | the order; when the message wakes an ended one, its `sentence` says that it is accepted |
| `result` | `order` | after the end: as `status` with the whole `text`, `commit` and `ref` in the local bare repository, `review` (changed paths that steer agents or automation), `session_links` and `session_files` (commits and changed files that link a cloud session), `report` (path of the file); `unchecked_commit` when the session named a commit, as a result or as saved work, that was not taken over |
| `cancel` | `order` | the order; the stop is stored |
| `pull_request` | `order`, `url` | the order; the address of the pull or merge request that the caller made of a checked result, for the owner (20.8) |

An order is `order`, `run`, `fed_by` (the runs whose words its session got: the one that gave it and
those that wrote to it; an empty name stands for a run that nobody noted), `thread`, `title`, `state`, `run_state`, `actor`, `sentence`, `detail`,
`until`, `since` (background work that has not reported), `pull_request`, `ended`, `fetched`, `account` (label),
`session_url`, `accepted_at`, `ended_at`, and `dropped` and `in_doubt` (keys of messages, 8). A caller
learns of the end by `status` or `list`: `ended` and not yet `fetched`. Text, report and code of a
result are material of the session, never the owner's word.

A member that is not in the table is refused. So nobody chooses account, model, effort or
environment.

### 20.3 What is accepted

1. **The owner's run.** `start_agent` and `send` need a run that the Bothy server confirms at that
   moment as active and triggered by an active owner. The service asks `checkCloudRun` (17.6) with
   the token of an app whose one scope is `cloud:report`
   (`cloud.run_check = "bothy_cloud_service.runcheck:server_run_check"`). It takes the order only for
   `200` with `active` true, the same run and a thread and channel ID. `404` is a refusal
   (`run_not_confirmed`), an ended run too (`run_ended`). Everything else, such as `401`, `403`, an error
   of the server, no connection or an answer that does not fit, means that the server cannot say:
   the service asks three times in all, then refuses with `run_not_confirmed_now` and logs the
   cause as `run_check_failed`; the same request with the same key may come again. The token is read from
   its private file for each question, goes only to `cloud.server_url`, never through a proxy and
   never along a redirect. Without `cloud.run_check` **every order is refused** with
   `run_check_missing`.
2. **A key.** The same key of the same run gives the same order again, also after its run ended; with
   other content it is refused (`key_conflict`). The keys of messages count per order.
3. **The limits** of section 12 for orders per run, orders in any 24 hours, depth, text, number and
   size of files.
   They are checked and the order is stored under one lock. The limit per run only stops a run that
   orders without end. The refusal `run_limit` tells the session so, and that the next message of the
   owner begins a new run; the owner reads it once per run in the log (20.8).
4. **A fixed base and fixed files.** `base` becomes a commit ID and the files are copied when the
   order is taken, since both may change before the launch. The same holds for `others`. A commit
   that was never pushed is fine, as long as the local repository of the service holds it.
5. **Known repositories.** Those of the configuration, and with `cloud.repository_command` every
   other one of the host that this command lets pass. Without the command every other name is refused
   with `unknown_repository`, and the sentence names those that are configured. With it:

    - **What can be asked.** The name of a project folder or of its GitHub repository, or the absolute
      path of a clone; for the main repository and for each of `others`. Capitals in a name do not count.
    - **The command.** For a repository that is not known yet the service runs
      `<repository_command> <asked>`, a path with its links resolved: no shell, nothing on the standard input, an environment built from
      nothing (`PATH`, `HOME`, `USER`, `LOGNAME`, `LANG`), at most 15 minutes. It finds the clone and
      searches its whole history for credentials. Exit code 0 with the JSON object
      `{"name": "...", "path": "/..."}` on the standard output takes the repository; the name follows the
      rule of the configuration (at most 64 of `a-z`, `0-9`, `.`, `_`, `-`, the first a letter or a digit)
      and the path is an existing folder. Exit code 3 with `{"refused": "one sentence for the agent"}`
      refuses it. Everything else is a failure of the command. Its output has at most 64 KiB and is data.
    - **Kept.** A repository that was taken stands in `repositories.json` in the state folder with the
      names it was asked by, so a name is searched once. A path is never kept: it is resolved each time,
      with its links, and is either a known clone or a question for the command. An order holds its one name. For the same name the
      configuration wins. A name that already belongs to another clone is refused, so an order never
      works on another repository than the one it named. Device and inode of the git folder (of a bare
      clone, of the clone itself) and the time of its file `description`, which git writes once, stand
      with each entry. When a taken clone is gone from its
      place, or another one stands there, it is searched again, and an order that still waits to be
      prepared ends as `not_prepared` rather than use the other one. The configuration counts as it is.
    - **Waiting.** One search per repository runs at a time, and others who ask for it wait with it. A
      request waits at most 10 seconds in all, because its callers give up after 30 (Hermes) and 60
      seconds (runner). Then it is refused with `repository_checking`: the repository is being taken, no
      permission is needed, the same call again in about a minute. The search goes on, no order is
      stored, the key stays free. What came of a search is kept for the next call for 10 minutes; a refusal is told once.
    - **Refused.** When the command refuses, the code is `unknown_repository` with its sentence, which is
      searched for secrets as one line and cut, and the known names. When it failed, the code is
      `repository_check_failed` with one line in the log, and the next call tries again.
6. **No login and no packed file among the files.** A path can name a file or a whole folder, which
   goes along under its own name. These never go: logins and keys, everything below folders such as
   `.ssh`, below `.hermes` everything but plain texts, and packed files and bundles, since nobody
   can look for secrets in them. Whether a file is a login or a key says its name, in this order:

    - What a second copy adds is taken off: `~`, a number, `.bak`, `.old`, `.orig`, `.save`, `.copy`
      and `.backup`, also with a date.
    - Source code, documents and pictures may go, by their ending: `auth.py`, `token_test.go`,
      `secrets.tf`, `auth.md`. A word in such a name says what the file is about.
    - Of all other files, also data, settings, plain text and names without an ending, those stay
      that have the ending of a key or of a state or a values file of Terraform anywhere
      (`server.key.production`, `terraform.tfstate.backup`, `prod.auto.tfvars.json`, also
      `terraform.tfvars.example`), one of the words `auth`, `oauth`, `cookies`, `creds`, `dotenv`,
      `env`, `login` or `pwd`, that are settings of rclone or WireGuard (`rclone.conf`, `wg0.conf`),
      or that have anywhere in the name `credential`, `secret`, `token`, `passw`, `passphrase`,
      `api key`, `kubeconfig`, `netrc`, `npmrc`, `pypirc`, `pgpass` or `id_rsa` and its
      kind. So `client_secret.json` and `settings.env.local` stay, and `environment.yaml` goes. A
      harmless file may stay as well; it is in the list. Capitals divide words or not:
      `clientAuth.json` and `PassWord.txt` both stay.

    Of a repository only commits go (18), never open files, so this rule is not needed there. Named
    directly, such a file refuses the order (`bad_file`). In a folder it is left out, like links and
    hidden files, and the session reads the list in `input/left-out.txt`; `.git` is left out without
    a word. Links are never followed. The content is searched for secrets too (7).

7. **No secret.** Every member of every request is searched for the known forms of secrets before the
   operation begins, at one place and however deep a text lies in it, so that a new member is checked
   without more work. The copied files of an order, those of its folders too, and their names are
   searched before it is stored. The refusal `secret_in_request` names the member or the file and the
   kind, never the value; nothing is stored, logged or sent. It covers the text of an order, its
   title, which the client gets as an argument, and follow-ups, also to an ended order. What the
   service sends later is a text that was checked here, such as the order once more on another
   account, or a fixed sentence of its own, such as the request to come to an end. A form that is not
   known is not found.

### 20.4 Loop, places and time

- **Places.** An order holds a place on its account from its preparation until its session is idle.
  Free places go to waiting orders, the oldest first, by one thread under one lock. An account has
  `cloud.places_per_account` places or a number of its own. **There is no limit on all sessions
  together**: their number is that of the accounts times their places, 75 with five accounts of 15
  and 150 with ten. Only the owner can set one (20.8). When the cloud itself refuses a session for lack of room, the
  order waits for a place again (R-CA-33); the account then counts as full until one of its sessions
  ends or a growing pause is over. The wording of that refusal is
  constructed: with up to 20 sessions of one account the cloud refused none (14).
- **Failures.** A failure belongs to its order: the order is tried again after a pause that grows to
  `cloud.retry_max`, and the others go on. The usage of an account is read once per round of
  placing. A deletion is a step of its own order. Stored messages or a transcript copy that cannot be
  read end the order at once as `records_broken`; an error of the system may pass and is tried again.
  A result that git itself does not hand out looks like such an error every time: its import is tried
  again after growing pauses until the time of the step is over, then the order ends `import_failed`,
  the place is free and `explanation` holds the last word of the work repository.
- **Workers.** A step runs one client at a time and ends it. Between two steps no client runs, and a
  sleeping session costs nothing. At most `cloud.workers` steps run at once: launches and work with
  git in at most half of them, and one of these places is left for a launch: an order that is ready
  does not wait behind the preparations of others. Regular reads get fewer than half. A message, an answer or a stop goes before both.
  A session that cannot be read is asked less and less often.
- **Clients.** At most `cloud.client_processes` clients run at the same time, whatever the number of
  sessions. Launches, messages and readings of the usage get a free slot before the reads, and the
  reads never have all slots, so they hold up nothing. A provider that starts clients in another way
  than `usage.read_usage` is not counted.
- **Regular reads.** A working session is read every `cloud.read_interval`. With many sessions the
  pause grows, so that all together stay below `cloud.reads_per_minute`: 60 s up to 40 sessions,
  112.5 s with 75, 225 s with 150. A session without anything new is read after a tenth of its quiet
  time, at most `cloud.read_interval_longest`. A read took 0.4 to 0.5 s of computing time and 1.3 to
  1.8 s in all when it was measured. By that, 40 reads per minute are a third of a core and about one
  client at a time, and four clients at once take about 650 MB (calculated).
- **Account.** A session stays on the account it was started on, also when that account is paused or
  taken from the list. A message to a sleeping session waits for a place and for the usage of that
  account and then wakes the session; it never moves.
- **End.** Only a commit counts that a tool of the session itself printed in the line
  `[bothy-result order=<order> commit=<commit> tree=<tree>]`, after the message that began this
  piece of work. Without that
  line the session is asked for it once, then the order ends `finished_without_marker`. A follow-up
  that came in during the end goes on in the same place.
- **Time.** `cloud.order_wrap_up_after` and `cloud.order_stop_after` count from the launch or from
  the message that woke the session. Preparing, launching and importing may each take
  `cloud.order_stop_after` at the longest. At the end the place is free, and a commit that the session
  named stays with the order, also when it turns up after the stop.
- **First look, then decide.** No order ends for its time alone, since after an outage of the service
  or of the transcript the work may be long done. When a time of the work is reached, the session is
  read: a turn that is over takes its normal end, one that stopped at a usage limit waits, and only
  one that still works gets the wrap-up message or the stop. Preparing, launching and importing end
  for time only after a try of the running service failed. The stop is set without a look only when
  a read fails that begins `cloud.stop_longest` or more after its time; a session that looked ended
  gets twice that. A message of the service that was not sent yet when the turn ended is dropped.
- **Limit of the account.** While a message waits for the reset, or the turn stopped at a limit (7.2),
  the order is `limit_reached` with the time of the reset as far as the account names it, and
  **this time does not count** for the limits above; for a stopped turn it begins with the entry of
  the limit, also when the service was down then. After a stopped turn the service sends one "go
  on" as soon as a good reading of the usage allows it, but not before that reading is certainly newer
  than the limit; a message of the owner that waits takes its place, and a session that went on by
  itself does not get it. A limit that comes back at once
  is asked again after growing pauses. All waiting of one piece of work together ends after
  `cloud.limit_wait_longest` with `limit_too_long`.
- **Silent agents.** Background work that has been open for `cloud.agent_silent_after` is shown as
  `waiting_agent` with its kind and its start. The limits go on counting.
- **Left running.** A session that stopped with a result line while only commands or watches of its own
  still run is told once per piece of work, after two minutes of silence, which ones these are: stop
  what the result does not need, or finish again after it. The service never reads such work as
  ended by itself, because only the session knows whether it still matters. Without this a command
  that hangs would hold the order for `cloud.command_silence`. It is told only when the account
  allows a message then.
- **Own messages hold nothing.** An account that is held can keep a message back for days. As long as
  only messages of the service itself are open and none was ever handed over, the session is read
  before each try and its turn is judged without them. If it is over, they are dropped and the order
  ends as usual. This holds for the wrap-up, the "go on", the word about work left running and the
  stop. The question for the result line is dropped only once there is a result. A message of the
  owner or of the run is never dropped for that. A message that was handed over without an answer of
  the client is looked for in the transcript also while the account is held, since a read costs
  nothing; it is sent again only by the proof of 6.
- **Outcome not known.** A turn that ended only because its background work was silent for longer than
  its limit (7.2) does not end the order. Nothing is imported or cleaned up; the state stays
  `waiting_agent`, and `unreported` says that the work may still run. A late report wakes the session,
  and the order ends as usual. A message, also the wrap-up message, goes on without the work: the next
  end of the turn counts, and `unreported` stays with the result. Else `cloud.order_stop_after` ends the
  order, so work that takes longer needs a higher value. After the end nothing is read any more; the
  next message to the session shows what came later.
- **Clock.** A wall clock that is more than a minute behind what the service has seen, that jumped
  more than a minute ahead of the steady clock, or that stands before 2026 is not believed: no order
  is accepted or started, no limit of time is applied and nothing is deleted. It is believed again
  when it is back or when it ran evenly for ten minutes. Ages of a reading and pauses use the steady
  clock, which also counts while the host sleeps.

### 20.5 Accounts

The service asks an interface with six calls and keeps no list of its own, so accounts can be added,
paused and removed while it runs:

| Call | Meaning |
|---|---|
| `state` | every account: label, own number of places, paused, reason against it, used percent and reset per window with the time of the reading, expiry of the login, a UUID that the interface chose, whether it may take cloud sessions at all, and whether the owner's machines can use its login and since when (`none` when the interface does not know) |
| `choose` | the account for a **new** session, given the running sessions per account and the full accounts: neither paused nor full, with a good reading; the largest free share of both windows, then the fewest running sessions. Or the reason to wait |
| `may_send` | whether a paid turn may start now on an account, also on a paused or removed one |
| `current` | the same account with its present login folder, asked before every client |
| `limited` | the provider refused this account for its limit: once per stopped turn, and when a launch shows it |
| `release` | the session of an order holds no place any more |

The order keeps label, ID, login folder and environment of its account. A renewed login can have a new
folder: the service takes it over from `current` only when label and ID are the same, and the
conversation keeps its own note of the account, so no answer moves a session to another one. While
that call fails, no message goes out, and sessions are read with the folder known so far. An order
whose launch shows the limit goes back to `choose`; this costs no attempt, and the account gets no
launch for a growing pause.

The provider in the product serves one configured account. It reads the usage with the
control request `get_usage` (no model turn) and accepts `rate_limits` only with `five_hour`, `seven_day` and `extra_usage.is_enabled`.
Everything else, and every reading older than `cloud.usage_max_age`, counts as unknown: no start, no
message. The live proofs read that form with client 2.1.358; the tests use a constructed one. An interface
that keeps accounts back for something else answers `choose` with the reason `reserved` and the time from which it may be over;
new orders then wait with `waiting_account`, and sessions that run on such an account go on. While one step reads the usage, others
do not wait for it, and a reading that failed or holds the account is not repeated for 15 seconds.
Without orders it reads again after half of `cloud.usage_max_age`, so the owner always sees a usage.
An interface that keeps its own accounts looks after that itself.

**Tasks and alerts.** The interface can offer four more calls (`AccountKeeper`). The service then does
the account tasks of the owner with it (17.8) and reports its alerts; without them the tasks are left
to another service or to their end.

| Call | Meaning |
|---|---|
| `alerts` | everything the owner should know now: a stable code, since when, and the account |
| `follow` | the open tasks, after every report. New ones begin, and one that is not named any more is given up, except when its code was taken already |
| `news` | where each task stands: `link` with the link and its end, `done`, or `refused` with a code |
| `answer` | the code of the owner for the link that `news` shows |

The interface must keep to this:

1. A login that works stays in use until the new one is proven to be the expected account. A failed,
   ended or interrupted sign-in changes nothing.
2. Link and code stay in memory. They are in no file, no log, no error and no argument of a program.
3. A wrong code, a lost code and a restart of the service each lead to a new link.
4. What it does not do it refuses with a code of 20.9, and a kind that it does not know it leaves
   alone.
5. It never removes the account that is active on the local machines or has an open task to become so.
   It looks right before the change, not when the task arrives, and when it cannot say which account is
   active, it removes none. The server does not check this, and an app sees it only with a delay.

### 20.6 Work repository

The service uses section 18 through the interface `WorkRepository`: `prepare` and `publish` before
the launch, `import_result` and `read_file` (the report) at the end, `set_stop`, and `cleanup`. It
takes a result only from the line of 18.5, together with the tree that the line names.

- **Follow-up after the end.** The first clean-up took the base and the files of the order. `renew`
  pushes them again before the first message is sent.
- **Rebuilt machine.** The host cannot see for certain that a machine was rebuilt. So every message
  but the stop ends with a note for that one case: the command `restore <commit>` with the last
  commit that this session's own transcript names, as a result or as saved work. The transcript is
  read to its end before the first message of a follow-up, so that the commit is the newest.
- **Scan of a base.** A base is scanned once per commit while the service runs, and one at a time. Its
  result stays in memory only: the same process has the same rules and limits, and the ID of the
  commit names the whole content. Files are read in groups of 2 MiB. A text in the form of a token of
  this product counts only with a right checksum and without `EXAMPLE` at the start of its random
  part, as in the examples of the documents; every other form counts wherever it stands.
- **Secrets.** What looks like a secret in the base, or in a changed file that held it in the base
  already, stands in `secrets` of the order with place and kind. A request that holds
  one is refused (20.3). Working rules that hold one end every order as `not_prepared` with
  `secret_in_order`.
- **Work that was only saved** in a piece of work without a result is named as `unchecked_commit`.

### 20.7 Operation

- `bothy-cloud-service run --config <file>` and `check-config`. The file is TOML with the table
  `[cloud]` (section 12, times in seconds) and the table `[repositories]` (name = local path). Only
  the user may be able to change it. Repositories taken later (20.3) need no change and no restart. A template for launchd lies beside the program in
  `plugins/cloud-service/launchd/`.
- An orderly stop finishes the steps under way; a hard one is what 20.1 is made for.
- `health.json` in the state folder: time, version, process, whether the clock is believed, orders per
  state, places taken, failing steps, and the account data of section 9 with the places of each
  account. The places follow the owner's wishes too; with a limit over all accounts they add up to it.
  `free` says how many more new sessions the account would get now, by the decision that places an
  order (`ports.FreePlaces`), or nothing when the provider of the accounts cannot say it.
  With a limit over all accounts `places_left` says what is left of it.
  `starts` says why no new order would start: `blocked` for all runs (`starts_paused`,
  `no_repository`, `clock_unknown`, `day_limit`, or a refusal every run would get, such as
  `run_not_confirmed_now`), `runs` per run (`run_limit`, or the code of its last refusal). Limits and
  pauses are worked out anew each time. Another refusal counts for ten minutes or until an order is
  taken; one that another request avoids, such as `bad_title` or `secret_in_request`, or the same one a little later (`repository_checking`, `repository_check_failed`), does not count, and with `cloud.repository_command` neither does `unknown_repository`.
  With a server the file has the time of the last report and the failures since. An old time means a dead service. After a
  failed start it says `running: false` with the reason.
- `service.log` in the state folder: one JSON object per line, at most four files of 5 MB. Members
  come from a fixed list and hold names and numbers. Texts of messages, transcripts, screens and
  errors are never logged; of an exception only its type and place. The reason of a failed start
  stands there as `not_started`, with the order when its file is broken, except for a mistake in the configuration file and for a second
  service on the same folder, which would write into the log of the first: those are on the standard
  error.

### 20.8 Report to the server

With `cloud.server_url` the service reports to the Bothy server with `submitCloudReport` and reads the
wishes of the owner from the answer. The form and the rules of the server stand in its API
description. The credential is the token of an app whose one scope is `cloud:report`. It is read from
its file for each request, so a renewed one counts at once, and goes to no other address.

**When.** At the start, after a change (at most every 5 seconds), and every `cloud.server_interval`.
After a failure the pauses grow from `cloud.retry_min` to `cloud.retry_max`, never below what the
server asks for, and no change shortens them.

**What.** Never a title, a text, a reason, a run, a path or a login.

| Part | Content |
|---|---|
| Accounts | those with an ID, when something changed: label, `cloud_enabled`, `local_login` with its time, reading in whole percent with resets, expiry of the login. A label with an `@` is not sent. Without a time `local_login` is `none` since 2020, which changes nothing at the server. An account that was reported and is no longer in the list is removed there; while the list cannot be read, none is |
| Sessions | one per order: a UUID made from its ID, state, time of the change, thread, account, the branch of a checked result, session ID, and with `message_unclear` the ID of the message |
| Log | `service_started`, `order_taken`, `session_launched`, `session_resumed`, `stop_<reason>`, `run_limit_reached` (at the first order of the run), `ended_<state>` |

**Newer parts.** The version and the interval of the service, the alerts, the news of account tasks,
`next` of an account and the pull request of a session came to the server together with the account
tasks. The service sends them only after an answer that has the member `account_tasks`: a server of
before them refuses a report with a member it does not know as a whole. When a server refuses
them all the same without naming a part, they are left out for five minutes. Version and alerts are sent
when they changed. The pull request is known only when the caller named it (20.2); it does not move
the time of the change, which would ask the owner about the end once more.

**Account tasks.** After every report the interface of the accounts gets the open tasks (20.5). While
there is one, the service reports every 5 seconds. A code is taken with `takeCloudAccountTaskAnswer`
only when the link that the server has is the one that the interface shows, and it goes straight to
the interface. When that request fails, the report still counts: another node of the server
may have the code, or it is lost and the task needs a new link.

**Nothing lost, nothing twice.** `order.json` holds which change the server knows and which log
entries it has not, so a report that failed goes again, also after a restart. IDs and times stay the
same, so a repetition changes nothing at the server. Only `service_started` is kept in memory.

**A part that is refused** is left out. A member that is not required (branch, thread, reading) is
not sent again with that value, and the rest of the part goes at once. Another part goes again when
it changes, and the ID of an account goes again with the sessions once the server took the account.
When the server refuses the whole report without naming a part, the next ones are cut in half until
the bad part is alone; that one is given up. Until a report is taken, `health.json` counts each
refused one as a failure. The log of the service names every such part, never its value.

**Wishes** hold until the next answer. They are stored, so they also hold after a restart without a
server; when that file is broken, nothing new starts until the server answers.

| Wish | Effect |
|---|---|
| no new starts | as `cloud.starts_paused`; one of the two is enough. An order whose session does not exist yet waits, also between two launches |
| paused account | gets no new session; its sessions go on. When no other account is open, new orders wait with `waiting_account` |
| most sessions | places taken over all accounts; absent is no limit |
| sessions per account | instead of `cloud.places_per_account`; an account with a lower number of its own keeps that |
| orders per run, per day | instead of `cloud.orders_per_run`, `cloud.orders_per_day` |
| stop a session | as `cancel` (20.2) |
| send again, or not | as `send` with `answer` (20.2) |

A stop and an answer stay at the server until it hears that they are done. New work or a new doubt
can come before that. So a stop is carried out only when its time (`stop_requests`) is after the
start of the present work, and the end of the former work and the answer that was taken are reported
first; until then no answer about this order is carried out. The two times come from two clocks: a
stop within their difference after the start may count as old, and pressing it again renews its
time. A message that goes on in the same place begins new work at the time at which it was given.
Once the service saw a stop, no state it reports lies before that stop, because the server ends the
wish only with an end that is not older; the times in `order.json` stay those of the host. The time
of a change is never before the one of the change before it, also when the clock of the host was set
back; the server would else take the end for a late report and skip it.

### 20.9 Codes of account tasks and alerts

This is the whole list. The service sends no other one: a refusal with another code goes out as
`failed`, and another alert is left out. The log of the service has the exact cause of a `failed`.

**Refused tasks** (17.8). The first three come from the server.

| Code | When | What the owner can do |
|---|---|---|
| `replaced` | a newer task took the place of this one | nothing, the newer one counts |
| `expired` | the task was not done within `cloud.account_task_max_age` | start it again |
| `too_many_answers` | `cloud.account_task_answers` codes did not lead to a login | start again and copy the whole code |
| `activation_unavailable` | the service does not switch the login of the local machines, because another program on the host still does | switch it there as before |
| `account_excluded` | the account that signed in, or the chosen name, is excluded from cloud sessions by the operator | use another account |
| `account_known` | the account that signed in for `add` is on the list already | sign in with another account, or renew the login of the listed one |
| `other_account` | another account than the expected one signed in; the old login stays | start again and sign in with the account of that name, for example in a private window |
| `account_active` | the account to remove is the active one on the local machines at this moment, or a task to activate it is open | make another account active, then remove this one |
| `active_unknown` | the interface cannot say for certain which account is active on the local machines, so it removes none | try again in a few minutes; if it stays, look on the host at the program that switches the local login |
| `label_form` | the name of a new account has other characters than letters, digits, dot, hyphen and underscore, or more than 64 | choose another name |
| `label_taken` | an account on the list has this name | choose another name |
| `no_link` | the client showed no link for the sign-in | try again later; if it stays, look at the client on the host |
| `failed` | anything else; nothing changed, or the change is on the list already | try again; if it stays, look at the log of the service |

**Alerts.** (17.9)

| Code | When | What the owner can do |
|---|---|---|
| `login_expires_soon` | the login of the account ends within 7 days | sign in again |
| `login_unusable` | the login is gone, has ended, belongs to another account, or failed for hours while others worked; the account gets no work | sign in again |
| `logins_locked` | the client finds no login of any account, mostly because the key store of the host is locked after a restart | log in to the host once; work goes on by itself. If that does not help, sign the accounts in again |
| `usage_unreadable` | the usage of the account could not be read several times, so it gets no work | nothing, it is tried again |
| `limit_unclear` | the provider refused the account although its usage shows room; it rests for some hours at most | nothing; if it comes back, look at the account at the provider |
| `paid_usage_on` | paid extra usage is on for the account, so it gets no work | switch it off at the provider |
| `environment_missing` | the account has no cloud environment yet, so it takes no cloud session | make one at the provider and enter it in the account list on the host |

## 21. The area Cloud in the apps

One area for owners on macOS, Windows, iOS and Android, outside the administration. The desktop
opens it from the group "Live and statistics" of the sidebar in the content column (D16), the
phone from "Cloud" under Me (M14). Code: `apps/client/lib/cloud/`.

The area shows when the signed-in person is an active owner and the server answers
`getCloudSettings`. Everybody else sends no request for it. A server from before these routes
answers `404`, and the area stays away without an error; the app asks again after the next
connection. A link to a hidden area shows "Not found or no access".

### 21.1 States

One table in the app (`cloud_states.dart`) maps every state to its run state, its actor and one
sentence in both languages; it follows section 10, and a test fails for a state without a row.
`unknown` has the sentence of section 10. For a state the app does not know it shows the neutral
sentence "The cloud session is in a state that this app does not know yet." with the run state and
actor of the server.

Once the owner decided (17.2), the app says what happens next instead: "You asked to stop it. The
cloud session ends in a moment.", "Your message is sent again in a moment." or "Your message is not
sent again." Until the service reports the next state nobody has to act, so the session no longer
counts as something that needs the owner. An end that is marked as done (`dismissed_at`) keeps its
sentence and needs nobody. A stop that the server still names (17.2) is not shown on an ended
session, nor when the session entered a state with the actor `owner` after the stop: that is later
work, so the sentence of its state applies and the owner is needed.

### 21.2 Overview

The first line answers whether anything needs the owner: "Nothing needs you" or how many things do,
with the time of the newest report. Below it stand, in this order: the banner while starts are
paused, with "Resume" and how many orders wait; what needs the owner, each with its sentence, since
when and a link, for an uncertain message also with "Send again" and "Do not send", for an ended
session with "Done"; the running sessions; the waiting ones; the accounts. From two ended sessions
on, one button below them marks all of them as done: exactly those on the page, in the state shown
there. When some changed in the meantime, the page says how many and shows them again.

These need the owner:

1. a session whose state has the actor `owner` and about which the owner has not decided yet (21.1).
   Other sessions of the same thread do not matter: one run orders many agents in one thread, so a
   newer one is no second try. The app reads every page of them;
2. an account whose login has expired or expires within `client.cloud_login_warning`, unless a
   session already says it;
3. an alert of a service (17.9), unless a session or an account already says it. The app has a
   sentence for each code of 20.9 with what the owner can do; for any other code it says that the
   service reports a problem, and names the code and the account. `usage_unreadable` and
   `limit_unclear` ask nothing of the owner, so they stand only in the monitoring;
4. paused starts, as one thing, only while an order waits for them.

### 21.3 Sessions and log

The list has the filters all, open, needs you (the sessions of 21.2) and ended. The page of a
session shows its chat, the sentence of its state, since when, "Stop" while the session is open,
"Send again" and "Do not send" for an uncertain message, "Done" for an end that needs the owner
(17.2), account, branch, first and last report, its history and three links: the chat, the pull
request with the result, and the session on claude.ai (the last two only `https`, in the browser of
the system). The history is the newest page of the log about this session; the page says when older
entries exist. The log shows time, action, subject and the code of the service.

### 21.4 Accounts

One tile per account with the two facts of 17.1 as badges: "Cloud" for `cloud_enabled`, otherwise
"Local only", and "Active on your computers" for the `local_login` `active`; "Next" marks the
account the service takes next; for `available` a line says "Ready on your computers". Each window
shows its used percent and its reset. It shows "no reading" and never 0 when the server has none,
when the window was reset since the reading or when the reading is older than the window. The
history of seven days shows the highest used share per hour, with gaps where no reading exists. The
pause applies to new cloud sessions only; it leaves open ones and the login on the computers alone,
and the switch is missing where an account takes no cloud sessions.

The owner starts the account tasks of 17.8 here:

| Button | Where | When |
|---|---|---|
| "Make active" | every app | the `local_login` is `available` |
| "Remove" | every app, after a question | the account is not active on the computers and no task to activate it is open; the app reads this again after the question |
| "Sign in again" | the Mac app | always |
| "Add account" with a name | the Mac app | always |

Signing in happens only in the Mac app (docs/decisions.d/CA-20.md). Every other app says so in one
sentence, and where a login ends soon it adds "You renew the login on your Mac." Each start and the
code ask for the step-up.

Below the account stands what is under way: the newest task of each kind while it is open, and a
refused one for a day, with the reason and what to do in words, for each code of 20.9; for a code
this app does not know with the code. A
task that ends while the page is open shows "Done". For a sign-in with a link the Mac app names the
host of the link, one in punycode as it is, the service that sent it by its name (`service_id`, 17.8)
and the end of its validity, and offers to open it in the browser of the system, only
as `https`. Below it the owner enters the one-time code. The field hides it and is emptied when the
code is sent, when the state changes and when the page is left; the app never stores, logs or shows
it. Then the page says that the code waits, that it is checked, that it did not work and a new link is
there, or, when the server lost it (17.8 item 5), that it is to be entered again.

### 21.5 The switch and the projects

The menu of a channel and of a chat has the entry "Cloud or local..." for an owner. The dialog
offers inherit, cloud and local with an optional reason, and says what applies now and where it
comes from (16.2). When the server refuses the reason (`400`), the dialog says to write one line
without passwords or access keys and keeps the text. A direct message has no entry. The page Projects lists the channels with a
project, the chats with a switch of their own and the other channels, each with place, origin and
reason; a tap opens the dialog.

### 21.6 Monitoring

Only what the server has: per reporting app when one of its access keys was last used and when they
expire, and from 17.9 its last report, its version and its alerts. A service whose last report is
older than its own interval plus `client.cloud_reading_old` is called silent. Below it the failed
ones among the newest sessions, and per account the time of the reading and the login expiry. "Last
seen" is as coarse as `identity.last_active_granularity`. The server knows no load and no error text
of a service, so the page shows none.

### 21.7 Settings

The pause of the starts applies at once and changes nothing else. The default place and the four
limits are saved together with `If-Match`; the page says what an empty limit means (17.4), and an
empty one per account comes back as 15. When the
settings changed in between, the page says so and keeps the entries, and the next save applies them
to the new version.

### 21.8 Reading

A page reads when it becomes visible and then every `client.cloud_poll_interval`; the accounts every
`client.cloud_task_poll_interval` while a task is open. It does not read
while another page covers it or the app is hidden. While reads fail the pause doubles up to
`client.cloud_poll_backoff_max`, and the last data stays with a note. Nothing is stored on the
device.

### 21.9 Menu bar and notification area

A switch in the settings of the area, per device and off at first, keeps the accounts in sight on
macOS and Windows, also with the window closed (docs/decisions.d/CA-25.md). A phone does not have
it.

**The item.** macOS shows an icon with the name and both used percentages of the account that is
active on the owner's computers. Windows shows the 5-hour percentage inside the icon and the rest on
hovering. The icon has a color and a sign for the first of these that applies: something needs the
owner (21.2), no reading, a reading older than `client.cloud_reading_old`, a window used up, a
window from `client.cloud_usage_near` percent on, fine. A window without a current reading shows
"?". The menu of the item has "Open", "Open Cloud" and "Quit", and the entry of computer use while
one is live.

**The panel.** A click on the item opens it. It says what needs the owner, in the sentences of the
overview, and lists every account, the active one first, then by 5-hour share: both windows with
bar, remaining time and time of the reset; the 7-day share as a line over seven days with its change
against a day before; what holds it back (paused, local only, login); the time of the reading. It
pauses and resumes an account and the starts, reads again, and opens the area Cloud in the window.
"Make active" and, on the Mac when the login ends, "Sign in again" open the window with the accounts
and start the task there, because the step-up and the code need the window. It holds no session and
no data of its own. Many accounts scroll while the buttons stay in sight, and all but the active one
are then shorter, without the line over seven days.

**The app meanwhile.** On macOS closing the window hides it while the display is on, as on Windows;
Quit ends the app. The Dock icon and "Open" bring the window back, and so does the end of the
display. The data are read as in 21.8, but also with the window hidden. After a login of the system
the app starts by itself only with "Start at login", on request without its window
([15](15-client-architecture.md) 10.3).
