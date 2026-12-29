# 28 Cloud agents

Status: normative, built (CA-03, CA-04, CA-06, CA-08, CA-10, CA-17, CA-18), planned (CA-05).
Normative for work that Bothy runs in a cloud session of the owner's own Claude account instead of
on the host. Built are the client layer (5), sending (6), the transcript copy and the turn state
(7), the service around them (20), the server side, which is the switch cloud or local (16) and what
the owner sees and wishes (17), and the tool of the runner's sessions with its hook (19). Everything
else here binds the tickets of section 14. Decision:
[ADR 0080](../adr/0080-cloud-sessions-through-a-local-cloud-service.md). Rulings:
[CA-02](../decisions.d/CA-02.md), [CA-03](../decisions.d/CA-03.md),
[CA-04](../decisions.d/CA-04.md), [CA-06](../decisions.d/CA-06.md),
[CA-08](../decisions.d/CA-08.md), [CA-10](../decisions.d/CA-10.md),
[CA-17](../decisions.d/CA-17.md), [CA-18](../decisions.d/CA-18.md). Terms:
[00-glossary.md](00-glossary.md). Runs and the runner: [09-agents.md](09-agents.md). Backend policy:
[10-backend-policy.md](10-backend-policy.md).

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
or measured with earlier versions. None is recorded live with 2.1.358 yet; that is the live proof
CA-07. The tests of CA-03 and CA-04 therefore run against constructed screens and transcripts and
say so.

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
was over before that. The client never sees the word. An exit code proves nothing: a client that handed
a message over can end with any code, also with 124 or 127.

### 5.3 Launch

The client creates a session only in a terminal, so it runs in a pseudo terminal:

`--setting-sources user --forward-home-settings false --settings <environment ID> --model <model>
--effort <effort> --name <title> --permission-mode <mode> --cloud <first message>`

1. A value that is empty, starts with a dash or holds a NUL byte is refused before the start.
2. The one dialog that is answered is the trust in the launch folder. The service moves to "Yes, I
   trust this folder" and confirms only once the client shows that choice as selected.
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
   alone proves nothing: a busy session shows a message only when it comes to it, which took
   minutes in a measurement, and a sleeping one has to start its machine first.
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
digest without one, and counts as known only once it is on disk: after a failed write the copy is
as before, and the next read brings the entry again. The copy only grows; a last line that
a crash cut off is dropped and read again, any other damage is an error. All files belong to the user alone.

### 7.2 End of a turn

| Entry | Members that matter |
|---|---|
| Prompt | `type: user`, text in `message.content` |
| Prompt during a turn | `type: attachment`, `attachment.type: queued_command`, `commandMode: prompt` |
| Report of background work | as above with `commandMode: task-notification`; ends the work only with a `<status>` |
| Stop summary | `type: system`, `subtype: stop_hook_summary`, `preventedContinuation` |
| Compaction | `type: system`, `subtype: compact_boundary` |

The turn of the last message is over when all of this holds:

1. every message is `taken`, and the last one is in the copy, or a compaction after it is;
2. the last entry is a stop summary with `preventedContinuation` false;
3. the session answered after the message, and no stop hook spoke after the last answer;
4. no background work is open (7.3);
5. two complete reads, at least `cloud.turn_settle` apart, show the same last entry. A stop hook can
   make the session go on some seconds after a stop summary.

A turn that stopped **at a usage limit** is its own case: the last entry of the session is an
`assistant` entry with `isApiErrorMessage: true` and `error: rate_limit`. The form comes from the
program text of the client and is not recorded yet (CA-07). What happens then: 20.4.

A last entry of any other kind, for example a refused model, reads as "working". The limits of the
order end such a run (20.4).

### 7.3 Background work

A result has its facts in the member `toolUseResult`; many entries lack it, then the text of the
result counts. A task has several IDs, and any of them, or the ID of its call, names it.

| Form | Entry | Kind |
|---|---|---|
| Starts | result of `Agent` or `Task` with `status: async_launched` and `agentId` | agent |
| Starts | result of `Workflow` with `status: async_launched` and `taskId` | workflow |
| Starts | result of `Bash` with `backgroundTaskId`, also when a slow command was moved there | command |
| Starts | result of `Monitor` with `taskId` | watch |
| Starts | a call of these tools without a result yet, `Bash` only with `run_in_background`; the same with a result that is "not in this copy" | as above |
| Wakes | result of `SendMessage` with `resumedAgentId`, also with a new ID in `revivedAgentId` | agent |
| Wakes | report without a status that a person resumed the task | agent |
| Ends | report with a `<status>`, whatever it says; one report can name several tasks | all |
| Ends | successful result of `TaskStop` or `KillShell` | all |
| Ends | result of `TaskOutput` with a finished `task.status` | all |

Refused calls, reports of progress, `TaskOutput` of a running task and the entries of subagents
start and end nothing.

Agents and workflows count across turns, since a follow-up can come while they work. A command or
watch, or a call without a result, that an **earlier** turn left open does not count, because the
machine sleeps between turns. Work that never reports keeps the run open until the limits of the
order end it. So that the owner can see why a run goes on, the turn state names the oldest open
work: its kind, its start and its age.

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
| `account_blocked` | `queued` | `owner` | The account cannot be used. Sign in again, or switch paid usage off. |
| `clock_unknown` | `queued` | `owner` | The clock of the host is wrong. Set it right to continue. |
| `starts_paused` | `queued` | `owner` | Starts are paused. Switch them on to continue. |
| `not_prepared` | `failed` | `owner` | The order could not be prepared. Look at the reason, then order again. |
| `launching` | `running` | `nobody` | The cloud session is being started. |
| `launch_failed` | `failed` | `owner` | The cloud session did not start. Look on claude.ai whether one exists, then order again. |
| `unknown_dialog` | `failed` | `owner` | The Claude client asks something that Bothy does not answer. Look at the question in the folder of the order. |
| `starting` | `running` | `nobody` | The cloud session has the order and prepares its machine. |
| `working` | `running` | `nobody` | The cloud session works. |
| `sending` | `running` | `nobody` | Your message is on its way. |
| `message_unclear` | `running` | `owner` | It is not certain that your message arrived. Say whether to send it again. |
| `unreadable` | `running` | `nobody` | The cloud session cannot be read at the moment. Bothy tries again and sends nothing until then. |
| `settling` | `running` | `nobody` | The cloud session seems to be finished. Bothy checks once more. |
| `importing` | `running` | `nobody` | The result is being fetched and checked. |
| `waiting_agent` | `running` | `nobody` | Something that the session started in the background has not reported for a long time. |
| `client_missing` | `running` | `owner` | The Claude client cannot be started on the host. Look at the reason; your message is kept and goes out afterwards. |
| `limit_reached` | `running` | `nobody` | The account is at its limit. Work goes on after the reset. |
| `login_expired` | `running` | `owner` | The login of the account has expired. Sign in again. |
| `paid_usage_on` | `running` | `owner` | Paid usage is on for the account. Switch it off to continue. |
| `machine_lost` | `running` | `nobody` | The machine is gone. Bothy goes on in a new session. |
| `finished` | `completed` | `nobody` | The cloud session is finished. |
| `finished_without_marker` | `completed` | `nobody` | The cloud session stopped without a final report. This is what it left. |
| `import_failed` | `failed` | `owner` | The result could not be fetched in time. The commit is named and not checked. |
| `limit_too_long` | `failed` | `owner` | The account stayed at its limit for too long. Send a new message to go on. |
| `records_broken` | `failed` | `owner` | What the host stored of this session cannot be read. Look at the session on claude.ai. |
| `result_refused` | `failed` | `owner` | The result did not pass the checks. Look at the reason. |
| `stopping` | `cancelled` | `nobody` | Stopped. The cloud session may still work for a moment. |
| `stopped` | `cancelled` | `nobody` | Stopped. |
| `out_of_time` | `failed` | `owner` | The order took too long and was stopped. Decide whether to go on. |

`machine_lost` is not recognised yet: no transcript of a lost machine was seen (CA-07). With
`unknown_dialog` the drawn screen lies in the folder of the order and not in the log, because it may
name the account.

`detail` names the reason: with `client_missing` the word of the operating system, with
`waiting_agent` the kind of the work (7.3), and with an end by a limit of time `preparing_time`,
`launching_time`, `importing_time`, `not_seen_idle` (nothing new came after the stop) or
`stop_ignored` (the session went on working after it).

## 11. Risks

| Risk | Answer |
|---|---|
| A page or file steers the session | it holds no login of the owner and no access to the host; what it can read in its environment can leak |
| Text of a transcript steers Bothy | entries decide only where a message stands and whether a turn is over; no text is run or trusted as the owner's word |
| Transcript copies hold the content of the work | files of the user alone, on the host; periods in [20](20-privacy.md) 4.7 |
| The client changes | its version is pinned per release of the cloud service and checked by a live smoke test (CA-07); an unknown form ends a step instead of being guessed |
| Two processes write one conversation | one service per user holds the lock (CA-06); the layer of CA-04 relies on it |

## 12. Configuration values of this chapter

Column "Place": Cloud service = configuration of the cloud service on the host; Runner =
`config.toml` of the Claude Code runner. The server has one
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
| `cloud.message_max_bytes` | Cloud service | `48000` | longest message with its marker |
| `cloud.transcript_max_bytes` | Cloud service | `67108864` | longest answer of one read |
| `cloud.transcript_page_entries` | Cloud service | `1000` | entries asked for per page (5.5) |
| `cloud.places_per_account` | Cloud service | `5` | sessions at once on one account that names no number of its own (20.4); raised by measurement |
| `cloud.orders_per_run` | Cloud service | `40` | all orders of one run |
| `cloud.orders_per_day` | Cloud service | `120` | all orders of any 24 hours |
| `cloud.order_max_depth` | Cloud service | `1` | 1: an ordered session cannot order |
| `cloud.order_wrap_up_after` | Cloud service | `7200s` | then the session is told to commit and finish |
| `cloud.order_stop_after` | Cloud service | `14400s` | then the order is stopped with a notice; also the longest time for preparing, launching and importing |
| `cloud.order_text_max_bytes` | Cloud service | `32768` | longest text of an order and of a follow-up |
| `cloud.report_max_bytes` | Cloud service | `1048576` | largest report |
| `cloud.file_max_bytes` | Cloud service | `99614720` | largest file of an order |
| `cloud.order_max_files` | Cloud service | `20` | most files of an order |
| `cloud.launch_attempts` | Cloud service | `2` | launches of one order; a refusal for lack of room does not count |
| `cloud.start_headroom` | Cloud service | `10` | percent that must be free in both windows for a new session |
| `cloud.usage_max_age` | Cloud service | `600s` | oldest reading of the usage that allows a paid turn |
| `cloud.usage_timeout` | Cloud service | `60s` | longest reading of the usage |
| `cloud.read_interval` | Cloud service | `60s` | pause between two reads of a working session |
| `cloud.retry_min` | Cloud service | `15s` | first pause after a failure; it doubles each time |
| `cloud.retry_max` | Cloud service | `900s` | longest pause after a failure |
| `cloud.send_start_attempts` | Cloud service | `5` | sendings without a client before the owner is told (6.2) |
| `cloud.agent_silent_after` | Cloud service | `1800s` | then the state names background work that has not reported |
| `cloud.limit_wait_longest` | Cloud service | `691200s` | all waiting for resets of one piece of work; longer than the weekly window |
| `cloud.stop_quiet` | Cloud service | `1800s` | a stopped session without a new entry for so long gives its place back |
| `cloud.stop_longest` | Cloud service | `3600s` | then a stopped order ends whatever its session does |
| `cloud.order_retention` | Cloud service | `2592000s` | then an ended order is deleted with its messages and its transcript copy |
| `cloud.workers` | Cloud service | `8` | steps, and so clients, at the same time; not the number of sessions |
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
| `cloud.server_url` | Cloud service | empty | address of the Bothy server for that check: `https`, or `http` on the host itself |
| `cloud.server_token_file` | Cloud service | empty | absolute path of the private file (mode `0600`) with the token of the app with the scope `cloud:report` |
| `cloud.work_repository` | Cloud service | empty | `module:function` of the work repository; without it no order can be prepared |
| `runner.cloud_state_dir` | Runner | empty | state folder of the cloud service (`cloud.state_dir`); empty: no run has the tool and nothing of section 19 happens |
| `runner.cloud_results_repository` | Runner | empty | absolute path of the local bare repository of the results, which `result` names to the session (19.1) |
| `runner.cloud_guard` | Runner | `log` | stage of the hook on local agents: `log`, `prefer` or `always` (19.4) |
| `runner.cloud_poll_interval` | Runner | `15s` | pause between two looks at the orders of a run, and at results of ended runs (19.2) |
| `runner.cloud_service_wait` | Runner | `15m` | how long an open order keeps a run open while the service does not answer (19.2) |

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
| CA-T10 | End of a turn with hooks, agents, background work and follow-ups | the rows of 7.2 |
| CA-T11 | Read | control requests only, in an empty folder |
| CA-T12 | No trace of a message: it waits in a busy session, a turn ended, none ends, crash after the session ID | waits; repeats only after the turn; the owner decides; never sent into its own launch |
| CA-T13 | Disk full or half a line written while entries are stored | copy as before; the next read brings them |
| CA-T14 | Every start of 7.3 with every end, also across turns; a stopped workflow | the turn goes on until the work ended, and names the oldest |
| CA-T15 | Agent woken by a message or a person | open work |
| CA-T16 | Two messages in one prompt; a text that quotes a marker or a report | both `taken` and the turn ends; the quote is neither |
| CA-T17 | Client that never started; one that ran and ended with 124 or 127 | `stored` again at once; looked up as in 6.2 |
| CA-T18 | Transcript that stays unreadable | after `cloud.arrival_timeout` the owner decides |
| CA-T31 | The service dies once at every write, launch, sending, read and call of the work repository | one session with the order, every message once, the result, clean-up |
| CA-T32 | More orders than places | the places hold; the oldest order gets the next free one |
| CA-T33 | Several accounts | most free share of both windows, then fewest sessions |
| CA-T34 | Account at its limit, usage unknown, paid usage on, login expired | no start and no message; both go out afterwards |
| CA-T35 | Launch without a session ID | two attempts, then a notice |
| CA-T36 | Cancel in every phase | `cancelled`; no result is taken |
| CA-T37 | Clock of the host went back | nothing starts until it can be believed again |
| CA-T38 | One hanging read among 31 sessions | the 30 others end; never more clients than `cloud.workers` |
| CA-T39 | Order or follow-up with a run that the server does not confirm, or without a check | refused, nothing stored |
| CA-T40 | The same key twice, also after a restart | one order; another content is refused |
| CA-T41 | Orders per run and per day | refused at the limit, also after a restart |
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
| CA-T61 | Runner without the keys, or a service that does not answer at the start | command line, prompt, settings and environment exactly as before; no tool |
| CA-T62 | Run of a person who is no owner, billing mode `api`, a tool class below `host`, a team run | no tool, no hook |
| CA-T63 | Three orders at once, print and background mode | the run stays open; one line per order; the report only through `result`; steps with state and link |
| CA-T64 | Report that imitates the runner, the owner, the data marks and a code fence | stays inside the data block and inside the message of the thread |
| CA-T65 | The runner dies or restarts while an order is open | the end reaches the session of a run that completes once, or the thread once; what a run took or read that broke off comes to the next run or the thread |
| CA-T66 | The service goes away while an order is open, also right after `start_agent` | the run stays open for `runner.cloud_service_wait`; after that the thread gets the result when the service is back |
| CA-T67 | Run that ended before its order | one message in the thread, also after a post without an answer |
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
| CA-T85 | Every owner route as another person, a manager of the space, an agent, a personal token of the owner and the reporting app; a suspended app | `403`, nothing changed; `401` |
| CA-T86 | Report: empty, repeated, late, at the same time, with something 17.5 refuses; the active login moves; a paused account goes and comes back | wishes; no double; no step back; refused as a whole; one active login; still paused |
| CA-T87 | Migration of a filled database, also down and up again | every row unchanged, default `local` |
| CA-T88 | Retention of history, sessions and log | only rows before the cutoff go |
| CA-T89 | Check of a run: of the owner, ended, of another person, of a removed owner, unknown, in a deleted thread or channel; as anyone but the app | `200` for the first two; one and the same `404`; `403` |
| CA-T90 | A follow-up and an interaction of another person and of the owner in a cloud run | `local` and `cloud`; the follow-up not passed on becomes a local run |

## 14. Tickets

| Ticket | Content | State |
|---|---|---|
| CA-02 | this chapter and ADR 0080 | built |
| CA-03 | client layer | built |
| CA-04 | sending, reading, transcript copy, turn state | built |
| CA-05 | launch folder, work repository, import of results | open |
| CA-06 | service: orders, limits, loop, socket (20) | built against a fake work repository |
| CA-07 | live proof with recorded screens and transcripts | open |
| CA-08 | tool of the runner's sessions, check of a run through the server (20.3), result back into the run (19.1 to 19.3), place of a run and of its follow-ups (19.5) | built against fakes; a turn of the runner in the cloud is not part of it |
| CA-10 | hook on local agents (19.4) | built, not tried with a real client |
| CA-17 | the switch cloud or local (16) | built |
| CA-18 | accounts, sessions, log, wishes and the report on the server (17) | built |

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
| R-CA-61 | A session has the tool only while everything it needs is there; otherwise it does not see it. | A tool that always refuses costs attention and invites detours. |
| R-CA-62 | The end of an order is one line without any foreign text; the report comes only by the call `result`. | A report that arrived as an input would stand where the owner's word stands. |
| R-CA-63 | The end of an order goes to the session or to the thread, decided by a record that is written first. | Nothing may be lost or told twice when the runner dies. |
| R-CA-65 | A cloud session is left only on the clear word that no owner triggered the run; in doubt the run ends. | A new session in its place would lose the owner's conversation, and going on could spend the owner's subscription for somebody else. |
| R-CA-64 | The hook lets every call in doubt through. | A session must never be left without agents because the cloud is away. |
| R-CA-11 | The switch is read when a session starts, and an existing session keeps its place. | A session cannot move, and work that runs must not change under the owner's hands. |
| R-CA-12 | A run that no active owner triggered is always local, also when its thread has a cloud session, and an input of somebody else is not passed into a cloud run. | I1: the accounts are personal. |
| R-CA-13 | The server holds what the owner sees; the truth about sessions and accounts stays with the services. | They must work on while the server restarts, and nobody can order them from outside. |
| R-CA-14 | The services report as an app with the one scope `cloud:report` and read the wishes in the answer. | One narrow credential that shows neither accounts nor usage, and no second request. |
| R-CA-15 | One account is one entry with one pause; cloud use and local login are two facts of it. | The cloud and the local machines use the same accounts, so two entries would show one usage twice. |

## 16. The switch cloud or local

### 16.1 Values

A channel, which includes a forum, and a thread each have one switch: `cloud`, `local` or
`inherit`. Without a setting it is `inherit`. A switch may carry a reason, for example why this
work stays on the host. The instance has a default (17.4), `local` until the owner changes it. A
DM channel and its threads have no switch (`404`); for their runs the default applies.

The switches are not part of the channel and thread objects, because every member reads those. Only
an active owner reads or sets them, and every change is audited (`cloud.place.set`).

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

At most one account is `active`. A report that names another one makes the former `available`.

`listCloudAccounts` shows per account what section 9 allows: label, these two facts, used percent and
reset of both windows with the time of the reading, and the login expiry. The ID is one that the
service chose, never one of the provider, and a label with an `@` is refused. An old reading stays
visible with its time.

`listCloudAccountUsage` is the history for a chart: per hour with a reading the highest used share
of each window, at most 31 days per request.

`setCloudAccountPause` is the owner's wish that an account takes no new cloud session. A report
never changes it, and it outlives the removal of the account: one that comes back with the same ID
is still paused. Work that runs on the account goes on. The pause does not move the local login: an
account that is `active` stays the login of the local machines.

### 17.2 Sessions

`listCloudSessions` and `getCloudSession` show the state of section 10 with its run state and
actor, since when, the thread, the account, the branch and the session ID. `url` is made by the
server from the session ID, `https://claude.ai/code/<session ID>`, so a report cannot place another
address there. `open`, `actor` and `thread_id` filter the list. The server stores no title and no
text of a session.

### 17.3 Log

`listCloudLog` lists what Bothy started, changed or stopped: time, action, subject (`session`,
`account` or `service`) with its ID, and a code of the service such as `session_launched`, never
free text. What an owner changed is in the audit log.

### 17.4 Wishes

`getCloudSettings` and `putCloudSettings` (with `If-Match`): no new starts, the default place, and
four limits: sessions at the same time, sessions per account, orders per run and orders per day. An
absent limit means the own value of the service.

### 17.5 Report

`submitCloudReport` takes accounts, removed accounts, sessions and log entries and answers with the
wishes and the IDs of the paused accounts.

1. **Credential.** The caller is an app whose one scope is `cloud:report`. It can read no account,
   no session and no log entry back; besides the wishes it learns only 17.6.
2. **Every member is optional.** An empty report only reads the wishes. What is not named stays as
   it is; an account goes only through `removed_account_ids`, with its history, and its sessions
   and log entries stay.
3. **All or nothing.** The whole report is refused with `400` for an unknown state, thread or
   member; two accounts that are `active`; an account that is reported and removed at once; a
   branch with other characters than letters, digits, `.`, `_`, `/` and `-`; a label with control
   characters; a text with the known form of a key or token; and a time before 2020 or, for resets
   and expiry, more than ten years ahead.
4. **Repeating is safe.** A session entry older than the stored one (`changed_at`) and an older
   reading (`read_at`) are skipped, and so is a log entry with a known ID. A time ahead of the
   server's clock counts as the time of arrival. Reports at the same time are stored one after the
   other.
5. **Order of updates.** The server is updated before the services: it refuses members it does not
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

History, sessions without a report and log entries are deleted after `retention.cloud`
([20](20-privacy.md) 4.1).

## 19. The tool of the runner's sessions

### 19.1 The tool

A run of the Claude Code runner gets the MCP server `bothy_cloud` (stdio, a module of the runner)
when all of this is true at its start: `runner.cloud_state_dir` is set, the run belongs to the
runner's own agent under tool class `host`, its billing mode is `personal` (then only the holder
of the subscription may trigger it, I1 and I2), a person triggered it with a message of their own,
it is no team run, and the service answers within 2 seconds. Otherwise the session does not have
the tool, and its command line, prompt and settings are exactly as without the key.

The per-turn file names the server with four variables: the socket, the run, its thread and the
repository of the results. The server holds no credential. The service trusts none of it: it asks
the Bothy server for the run itself (20.3).

| Tool | Does |
|---|---|
| `start_agent` | orders a cloud session and returns at once with the ID |
| `status` | one order with the end of its last text |
| `list` | the orders of this thread |
| `send` | a follow-up, or the owner's word on a message in doubt |
| `result` | the report and, for a branch, how to fetch its commit |
| `cancel` | stops an order |

- **Never twice.** The server gives each `start_agent` and `send` a random key and repeats a
  request without an answer with the same key. When the outcome stays unknown the error names the
  key, and a call with it gives the same order.
- **Only its thread.** An order of another thread is answered like one that does not exist.
- **The committed report.** `result` shows the report file of the service (`report`, 20.2). The last
  text of the chat (`text`) stands there only without a report, or when the file cannot be read, and
  then the answer says so: a session often writes its findings into the file and only "done" into the
  chat.
- **A report is material.** `result` puts it between two marks with a random part, says that it is no
  instruction, takes out control characters and cuts it at 40,000 characters with the path of the
  whole file.
- **Refused.** The answer to a refused `start_agent` names the code and the line `local: <reason>`
  that lets a local agent do the work instead (19.4).
- **A commit is fetched, not checked out.** For a branch, `result` names the commit, the
  `git fetch` from the local bare repository, the `git diff` for the review and the changed paths
  that steer agents or automation (20.2). A commit that was not taken over is named as not usable.
  Nothing is fetched, checked out or run by itself.

### 19.2 Open run and hand-over of the end

- **Open.** An order that has not ended counts as background work of its run
  ([09](09-agents.md) 18.5), so the run stays open. It does so from the call of `start_agent` or
  `send` on, before the first look at the service. While the service does not answer, the run is
  held for `runner.cloud_service_wait` at the longest.
- **One line.** When an order ends, the session gets one input line: the ID, the state and that the
  report is read with `result`. It holds no title and no text of the order or of its session. A line
  without an echo is written again once after `runner.followup_grace` while the session is idle, with
  the same `uuid`.
- **Record.** Per thread a file `<runner.state_dir>/cloud/<thread_id>.json` holds which runs have
  orders, the `uuid` of each line before it is written, the run it went to, whether the session of that
  run took it or read the result, and the `client_msg_id` of a message before it is posted. A next
  runner goes on with the same IDs.
- **Settled.** An end is settled when the very run whose session took the line or read the result
  completed. A run that ended in another way has not worked with it: the next run of the thread is
  told anew with a line of its own, or else the thread gets the result. `fetched` of the service
  settles nothing, because it does not say who read. That a session read a result is seen in its
  stream: a call of `result` that came back without an error.
- **Thread.** When no run of the thread is active, the runner posts the result once: the title, the
  sentence of the service, the link, the commit and the committed report as quoted material of at most
  6,000 characters, with the path of the file when it is cut. A new run of the thread takes over what
  is still open.
- **Stop.** A stop by a person, and a channel that became read-only, cancel the open orders of the
  thread. The wish is stored for the runs, not for single orders, so that a service that was silent
  at the stop later also gets it for an order the runner never saw. A stop or restart of the runner
  cancels nothing.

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

The places of each account and whether an order can start come from `health.json` (20.7); the runner
has no number of its own. A service that names no places counts as one without a free place. When
no order can start, the call passes in `prefer` with the outcome `cannot_start` and the code of the
service as `cause`. A here document is input and no command, unless a shell reads it.

The refusal names `start_agent`. A line `local: <reason>` in the description, the prompt or a
comment of the command lets the call pass, and the reason is noted. These always pass: a call from
inside a subagent, a call while the service does not answer or its health file is older than a
minute, and every call when the hook itself fails. A run without the tool, so also every team run,
has no hook. The log `<runner.state_dir>/cloud/guard.jsonl` holds time, run, tool, outcome, free places,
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

## 20. The service

This was section 17 until the server side came in; comments in `plugins/cloud-service` still call it
so.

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
| `start_agent` | `run`, `key`, `title`, `text`, `repository` (name from the configuration), `base` (branch or commit), `want` (`report` or `branch`), optional `files` (absolute paths) | the order at once |
| `status` | `order` | the order and the end of its last text |
| `list` | optional `run` | `orders`, newest first, at most 200 |
| `send` | `order`, `run`, `key`, `text`; or `order`, `run`, `message`, `answer` (`repeat` or `drop`) for the message that `message_unclear` names in `detail` | the order |
| `result` | `order` | after the end: `text`, `commit` and `ref` in the local bare repository, `review` (changed paths that steer agents or automation), `report` (path of the file); `unchecked_commit` when the session named a commit that was not taken over |
| `cancel` | `order` | the order; the stop is stored |

An order is `order`, `run`, `thread`, `title`, `state`, `run_state`, `actor`, `sentence`, `detail`,
`until`, `since` (background work that has not reported), `ended`, `fetched`, `account` (label),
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
   They are checked and the order is stored under one lock.
4. **A fixed base and fixed files.** `base` becomes a commit ID and the files are copied when the
   order is taken, since both may change before the launch.

### 20.4 Loop, places and time

- **Places.** An order holds a place on its account from its preparation until its session is idle.
  Free places go to waiting orders, the oldest first, by one thread under one lock. An account may
  have its own number of places. When the cloud itself refuses a session for lack of room, the
  order waits for a place again (R-CA-33); the account then counts as full until one of its sessions
  ends or a growing pause is over. The wording of that refusal is not recorded yet (CA-07).
- **Failures.** A failure belongs to its order: the order is tried again after a pause that grows to
  `cloud.retry_max`, and the others go on. The usage of an account is read once per round of
  placing. A deletion is a step of its own order. Stored messages or a transcript copy that cannot be
  read end the order at once as `records_broken`; an error of the system may pass and is tried again.
- **Workers.** A step runs one client at a time and ends it. Between two steps no client runs, and a
  sleeping session costs nothing. At most `cloud.workers` steps run at once, launches in at most half
  of them. A session that cannot be read is asked less and less often.
- **Account.** A session stays on the account it was started on, also when that account is paused or
  taken from the list. A message to a sleeping session waits for a place and for the usage of that
  account and then wakes the session; it never moves.
- **End.** Only a commit counts that a tool of the session itself printed in the line
  `[bothy-result order=<order> commit=<commit> tree=<tree>]`, in this piece of work. Without that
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
  for time only after a try of the running service failed. When the session cannot be read for
  `cloud.stop_longest` after its time, the stop is set without a look.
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
- **Clock.** A wall clock that is more than a minute behind what the service has seen, that jumped
  more than a minute ahead of the steady clock, or that stands before 2026 is not believed: no order
  is accepted or started, no limit of time is applied and nothing is deleted. It is believed again
  when it is back or when it ran evenly for ten minutes. Ages of a reading and pauses use the steady
  clock, which also counts while the host sleeps.

### 20.5 Accounts

The service asks an interface with four calls and keeps no list of its own, so accounts can be added,
paused and removed while it runs:

| Call | Meaning |
|---|---|
| `state` | every account: label, own number of places, paused, reason against it, used percent and reset per window, expiry of the login |
| `choose` | the account for a **new** session, given the running sessions per account and the full accounts: neither paused nor full, with a good reading; the largest free share of both windows, then the fewest running sessions. Or the reason to wait |
| `may_send` | whether a paid turn may start now on an account, also on a paused or removed one |
| `release` | the session of an order holds no place any more |

The order keeps label, login folder and environment of its account. The provider in the product
serves one configured account. It reads the usage with the control request `get_usage` (no model
turn) and accepts `rate_limits` only with `five_hour`, `seven_day` and `extra_usage.is_enabled`.
Everything else, and every reading older than `cloud.usage_max_age`, counts as unknown: no start, no
message. The form of that answer is not recorded yet (CA-07). An interface that keeps accounts back
for something else answers `choose` with the reason `reserved` and the time from which it may be over;
new orders then wait with `waiting_account`, and sessions that run on such an account go on. While one step reads the usage, others
do not wait for it, and a reading that failed or holds the account is not repeated for 15 seconds.

### 20.6 Work repository

The service uses the work repository of CA-05 through the interface `WorkRepository`: `prepare` and
`publish` before the launch, `import_result` and `read_file` (the report) at the end, `set_stop`, and
`cleanup`.

### 20.7 Operation

- `bothy-cloud-service run --config <file>` and `check-config`. The file is TOML with the table
  `[cloud]` (section 12, times in seconds) and the table `[repositories]` (name = local path). Only
  the user may be able to change it. A template for launchd lies beside the program in
  `plugins/cloud-service/launchd/`.
- An orderly stop finishes the steps under way; a hard one is what 20.1 is made for.
- `health.json` in the state folder: time, version, process, whether the clock is believed, orders per
  state, places taken, failing steps, and the account data of section 9 with the places of each
  account. `starts` says why no new order would start: `blocked` for all runs (`starts_paused`,
  `no_repository`, or a refusal every run would get, such as `run_not_confirmed_now`), `runs` per run
  (`run_limit`, or the code of its last refusal). A refusal counts for ten minutes or until an order
  is taken; one that another request avoids, such as `bad_title`, does not count. An old time means
  a dead service. After a failed start it says `running: false` with the reason.
- `service.log` in the state folder: one JSON object per line, at most four files of 5 MB. Members
  come from a fixed list and hold names and numbers. Texts of messages, transcripts, screens and
  errors are never logged; of an exception only its type and place. The reason of a failed start
  stands there as `not_started`, with the order when its file is broken, except for a mistake in the configuration file and for a second
  service on the same folder, which would write into the log of the first: those are on the standard
  error.
