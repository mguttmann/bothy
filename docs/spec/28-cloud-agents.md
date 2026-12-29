# 28 Cloud agents

Status: normative, built (CA-03, CA-04, CA-17 to CA-20, CA-25), planned (CA-05, CA-06). Normative for work that Bothy
runs in a cloud session of the owner's own Claude account instead of on the host. Built is the
layer below the service: the client layer (5), sending (6), the transcript copy and the turn state
(7), the server side: the switch cloud or local (16) and what the owner sees and wishes (17), and
the area Cloud of the apps (18).
Everything else here binds the tickets of section 14. Decision:
[ADR 0080](../adr/0080-cloud-sessions-through-a-local-cloud-service.md). Rulings:
[CA-02](../decisions.d/CA-02.md), [CA-03](../decisions.d/CA-03.md),
[CA-04](../decisions.d/CA-04.md), [CA-17](../decisions.d/CA-17.md),
[CA-18](../decisions.d/CA-18.md), [CA-19](../decisions.d/CA-19.md),
[CA-20](../decisions.d/CA-20.md), [CA-25](../decisions.d/CA-25.md). Terms: [00-glossary.md](00-glossary.md). Runs and the runner:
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
login folder `~/.claude` is refused, also through a link: another program may renew that login, and
a renewal makes the other copy worthless.

### 5.2 Upper bounds

No wait on a client is without a limit. Each client runs in its own process group. At its limit the
group is killed and awaited for `cloud.kill_grace`; a process that is still there is left behind
and named to the caller. The client also carries the limit itself as an alarm of the operating
system, so it ends when the cloud service died in the meantime.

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
5. A launch without an ID **may still have created a session**, except when the client could not be
   started at all. It is repeated only on purpose, with the same marker.

The first message is an argument of the client and can be seen in the process list of the host by
its user and by an administrator. It names the order and carries no secret.

### 5.4 Sending

`-p --cloud <session ID> --output-format json`, with the message on the standard input. The message
counts as taken only on exit code 0 with `{"ok": true, "session_id": <the same ID>}`. Every other
outcome proves nothing: the service may have the message although the client failed.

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
option or as a command of the client, and because a marker quoted further down does not count.

### 6.2 Never twice, never lost

| State on disk | Meaning |
|---|---|
| `stored` | not handed to a client, or proven not to have arrived |
| `sending` | handed to a client; whether it arrived is unknown |
| `taken` | the service took it |

`sending` is on disk before the client starts. Messages go out one after the other. A message that
is found in `sending`, after an error, a timeout or a crash, goes through these steps:

1. **Wait** until `cloud.send_timeout` plus `cloud.kill_grace` have passed since the hand-over.
   Before that the old client may still deliver it.
2. **Read** the transcript. While it cannot be read to its end, nothing is sent.
3. The marker is there: the message is `taken`.
4. The marker is missing and the transcript was compacted since the hand-over (with one minute for
   different clocks, or at an unknown time): the message may have arrived and been dropped. **The
   owner decides**; nothing is sent.
5. The marker is missing otherwise: the message is sent again, with the same marker.

A marker counts only in a prompt or in a prompt queued during a turn. Text of the session, tool
results, hook texts, summaries and entries of subagents are quotes.

## 7. Transcript and turn

### 7.1 Copy

After a compaction the provider returns only the entries it kept. So each page is appended to the
copy as soon as it is read, also when a later page fails. An entry is known by its `uuid`, or by a
digest without one. The copy only grows; a last line that a crash cut off is dropped and read again,
any other damage is an error. All files belong to the user alone.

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
4. no agent is without a report and no background work of the turn is open;
5. two complete reads, at least `cloud.turn_settle` apart, show the same last entry. A stop hook can
   make the session go on some seconds after a stop summary.

Work left open by an **earlier** turn does not count, because the machine sleeps between turns.
A last entry of any other kind, for example a limit or a refused model, reads as "working". The
limits of the order end such a run (CA-06).

## 8. Stop

This is an exception to [09](09-agents.md) 18.6, where a run is `cancelled` only when no process of
it is left. On a stop request the cloud service stores the stop, sends one message "stop now", takes
no more output for the run and finishes it `cancelled`. **The cloud session may still work for a
moment**, and the owner reads exactly that. Its place stays occupied until its turn is over (7.2).

## 9. Account data

Of an account the owner, and only the owner, may see: a label the owner chose, the used share of
each usage window in percent, the time of its reset, and the day the login expires. Never shown,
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
| `unknown_dialog` | `failed` | `owner` | The Claude client asks something that Bothy does not answer. Look at the question in the folder of the order. |
| `starting` | `running` | `nobody` | The cloud session has the order and prepares its machine. |
| `working` | `running` | `nobody` | The cloud session works. |
| `sending` | `running` | `nobody` | Your message is on its way. |
| `message_unclear` | `running` | `owner` | It is not certain that your message arrived. Say whether to send it again. |
| `unreadable` | `running` | `nobody` | The cloud session cannot be read at the moment. Bothy tries again and sends nothing until then. |
| `settling` | `running` | `nobody` | The cloud session seems to be finished. Bothy checks once more. |
| `importing` | `running` | `nobody` | The result is being fetched and checked. |
| `waiting_agent` | `running` | `nobody` | Something that the session started in the background has not reported for a long time. |
| `client_missing` | `running` | `owner` | The Claude client cannot be started on the host. Set it right there; your message is kept and goes out afterwards. |
| `limit_reached` | `running` | `nobody` | The account is at its limit. Work goes on after the reset. |
| `login_expired` | `running` | `owner` | The login of the account has expired. Sign in again. |
| `paid_usage_on` | `running` | `owner` | Paid usage is on for the account. Switch it off to continue. |
| `machine_lost` | `running` | `nobody` | The machine is gone. Bothy goes on in a new session. |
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

The server has one more state, `unknown`, `running` and `nobody`: it stands for a state that a newer
service reports and this server does not know (17.5). Its sentence: The cloud service reports a state
that this version of Bothy does not know. It is not in the table, because no service reports it.

## 11. Risks

| Risk | Answer |
|---|---|
| A page or file steers the session | it holds no login of the owner and no access to the host; what it can read in its environment can leak |
| Text of a transcript steers Bothy | entries decide only where a message stands and whether a turn is over; no text is run or trusted as the owner's word |
| Transcript copies hold the content of the work | files of the user alone, on the host; periods in [20](20-privacy.md) 4.7 |
| The client changes | its version is pinned per release of the cloud service and checked by a live smoke test (CA-07); an unknown form ends a step instead of being guessed |
| Two processes write one conversation | one service per user holds the lock (CA-06); the layer of CA-04 relies on it |

## 12. Configuration values of this chapter

Column "Place": Cloud service = configuration of the cloud service on the host, Server = schema of
the server. The server has one more value for this chapter, `retention.cloud` ([20](20-privacy.md) 13).

| Name | Place | Default | Meaning |
|---|---|---|---|
| `cloud.launch_timeout` | Cloud service | `180s` | longest launch (5.3) |
| `cloud.send_timeout` | Cloud service | `120s` | longest sending of one message (5.4) |
| `cloud.read_timeout` | Cloud service | `180s` | longest read of one transcript, all pages (5.5) |
| `cloud.kill_grace` | Cloud service | `10s` | wait for a killed client (5.2) |
| `cloud.turn_settle` | Cloud service | `10s` | shortest time between the two reads that end a turn (7.2) |
| `cloud.message_max_bytes` | Cloud service | `48000` | longest message with its marker |
| `cloud.transcript_max_bytes` | Cloud service | `67108864` | longest answer of one read |
| `cloud.transcript_page_entries` | Cloud service | `1000` | entries asked for per page (5.5) |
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
| CA-T05 | "ja" twice, the second one refused | two markers; only the second is sent again |
| CA-T06 | Crash between sending and answer, message arrived or not | waits, reads, then `taken` without a second sending, or sent once more |
| CA-T07 | Transcript unreadable in any way during a repeat | nothing is sent |
| CA-T08 | Compaction between sending and look-up | the owner decides |
| CA-T09 | Compaction after a message was read | entries stay in the copy; the turn still ends |
| CA-T10 | End of a turn with hooks, agents, background work and follow-ups | the rows of 7.2 |
| CA-T11 | Read | control requests only, in an empty folder |
| CA-T12 | Default, channel and thread switch in every combination | the order of 16.2 |
| CA-T13 | A switch changes while a session exists; the next run of its thread | the session and that run keep their place |
| CA-T14 | A run of a person who is not an owner, default `cloud`; the same in a thread with a cloud session; the owner of a run is removed | `local`, source `run`; the local session it starts is the one of the thread afterwards |
| CA-T15 | A runner that never asks for the place | its runs work as before |
| CA-T16 | Every owner route as another person, a manager of the space, an agent, a personal token of the owner and the reporting app; a suspended app | `403`, nothing changed; `401` |
| CA-T17 | Report: empty, repeated, late, at the same time, with every value 17.5 skips and with spaces of Unicode in a branch, with an unknown state, of a wrong form; the active login moves; a paused account goes and comes back | wishes; no double; no step back, also of the login; only the bad value is left out and named, so an end with a bad branch still ends the session and its stop; `unknown` and named; `400`; one active login; still paused |
| CA-T18 | Migration of a filled database, also down and up again | every row unchanged, default `local` |
| CA-T19 | Retention of history, sessions and log | only rows before the cutoff go |
| CA-T20 | Check of a run: of the owner, ended, of another person, of a removed owner, unknown, in a deleted thread or channel; as anyone but the app | `200` for the first two; one and the same `404`; `403` |
| CA-T21 | A follow-up and an interaction of another person and of the owner in a cloud run | `local` and `cloud`; the follow-up not passed on becomes a local run |
| CA-T22 | Stop with its time, repeated, of an ended session, with work after the end; answer about a message in doubt, repeated, changed, about another message | the wishes stand in every answer until the service reports the end, another state or message; `409` for the other message |
| CA-T23 | IDs of the services in version 1, 4, 5 and one equal to the ID of a thread; the zero one | every route, wish and page works; the thread is untouched; skipped and named |
| CA-T24 | Wishes of a fresh server and after a `PUT` without limits; 200 and 201 sessions in one report, the rest in a second | 15 per account and no total; all of the first and none of the second, then all; the wish for one the second does not name is in its answer |
| CA-T25 | A sign-in with two services, a wrong code, a second code, a code taken twice | only the service that sent the link gets the code, once; the code is in no table, no log, no audit entry and no other answer |
| CA-T26 | Account tasks replaced, past their time, refused, reported late or by the wrong service, expired before a new one starts; a used and a malformed link; the last code used up; a restart with a code in memory | one open task; the states and codes of 17.8; skipped and named; the owner can enter it again |
| CA-T27 | Every account task without a step-up, and as anyone but an owner; the code as an owner | `401 step_up_required`; `403`; `403`; nothing changed |
| CA-T28 | Next account, alerts, version, pull request and log of one session, also of a wrong form or absent | at most one next account; absent keeps, an empty list ends; the bad part is skipped and named |
| CA-T29 | An end dismissed, repeated, with an old `state_since`, of an open session; several at once with an open, a changed and an unknown one; then the same report again, the same state with a later change, and another state; dismissals and reports at the same time | `nobody` and the list of the owner without it; `409` with `session_open` and `state_changed`; only those that fit; the mark stays with the same report and goes with every later change; no request fails |
| CA-T30 | A state that waits for the owner, one that ended and `working`, each reported again with a later change, and late | `state_since` moves in the first two and stays in the third; the late one is skipped |
| CA-T31 | App: every state of the API, and one it does not know | the actor and sentence of section 10 in both languages; the neutral sentence |
| CA-T32 | App: an owner, a person who is no owner, a server without the routes | the area; no request and no entry; no entry and no error |
| CA-T33 | App: no reading, a reading from before the reset | "no reading", never 0 |
| CA-T34 | App: settings saved while somebody else changed them | the entries stay, the second save applies them |
| CA-T35 | App: hidden page, failing reads, page visible again | no read; growing pauses; a read at once |
| CA-T36 | App, menu bar: near a limit, used up, old, no reading, something needs the owner | the first of D-CA-25-4 decides icon and color; "?" and never 0 |
| CA-T37 | App, menu bar: turned off, no owner, no area Cloud, a phone | no item, no request, closing works as before |
| CA-T38 | App, menu bar: window closed, then the display turned off | the item goes on reading; the window comes back |
| CA-T39 | App: stop, answer about a message in the overview and on the page, too late, after a stop | the wish reaches the server; the new sentence, no question any more, "Stop" until the end; "went on already" |
| CA-T40 | App: a failed session with an older, a parallel and a newer one in its chat; more needs than one page; a stop that stands on an ended session | it counts, in the overview, the menu bar and the filter; all of them; the sentence of the end |
| CA-T41 | App: an ended session marked as done, alone and with others, one of them changed meanwhile | it needs nobody and keeps its sentence; the changed one stays, and the page says so |
| CA-T42 | App: the buttons of an account on macOS, Windows, iOS and Android | signing in and adding only on macOS, elsewhere the sentence; "Remove" not for an account that is active or is being activated, also when that begins during the question |
| CA-T43 | App: a sign-in with link, code, lost code, wrong code, end, refusals, leaving the page | a new account stands once; the host and the service before the link opens; the field empty after each; the code nowhere on the page; a sentence per code |
| CA-T44 | App: account tasks and the code against the fake server without a fresh step-up | the confirmation with its purpose, then the request |
| CA-T45 | App: every alert of 20.9 and an unknown one, a silent service, the next account, a pull request with http | each alert once in the overview and the menu bar; "silent"; the badge; no button |
| CA-T46 | App, menu bar: "Make active" and "Sign in again" in the panel, a press that is too old | the window with the accounts and the task, once; nothing |

## 14. Tickets

| Ticket | Content | State |
|---|---|---|
| CA-02 | this chapter and ADR 0080 | built |
| CA-03 | client layer | built |
| CA-04 | sending, reading, transcript copy, turn state | built |
| CA-05 | launch folder, work repository, import of results | open |
| CA-06 | service: orders, limits, loop, socket | open |
| CA-07 | live proof with recorded screens and transcripts | open |
| CA-17 | the switch cloud or local (16) | built |
| CA-18 | accounts, sessions, log, wishes and the report on the server (17) | built |
| CA-19 | area Cloud in the apps: overview, sessions, the switch (18.1 to 18.3, 18.5) | built |
| CA-20 | area Cloud in the apps: accounts, projects, monitoring, settings, log (18.3 to 18.7) | built |
| CA-25 | the accounts in the menu bar and the notification area (18.9) | built; switching, next account, sign-in and alerts of the account service wait for the server |

Before CA-07 no real work goes to the cloud.

## 15. Decisions of this chapter

| No. | Decision | Reason |
|---|---|---|
| R-CA-01 | The cloud service is a program of its own. | It must outlive a restart of the runner and serve more than one kind of agent. |
| R-CA-02 | Unknown dialogs are never answered. | An answer nobody chose may cost money or give data away. |
| R-CA-03 | Every wait on the client has a limit, and the client carries it itself. | A client can hang, and the service can die. |
| R-CA-04 | A marker per message, and look-up before a repeat. | A comparison of texts cannot tell two equal messages apart. |
| R-CA-05 | After a compaction the owner decides about a missing message. | A guess would send twice or lose it. |
| R-CA-06 | Entries are stored as they are read. | After a compaction the provider returns only a part. |
| R-CA-07 | A turn is over only after two equal reads. | A stop hook can let the turn go on. |
| R-CA-08 | A stopped run ends although the session may still work. | Nothing on the host can end it, and a run that never ends is worse. |
| R-CA-09 | Of an account only label, percent, reset and expiry are shown, to the owner. | That is enough to choose and renew it. |
| R-CA-10 | Every state has an actor and a sentence. | The owner must see at once whether anything is expected of them. |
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
| `remove` | `removeCloudAccount` | forgets the account with its login and names it in `removed_account_ids` |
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

## 18. The area Cloud in the apps

One area for owners on macOS, Windows, iOS and Android, outside the administration. The desktop
opens it from the group "Live and statistics" of the sidebar in the content column (D16), the
phone from "Cloud" under Me (M14). Code: `apps/client/lib/cloud/`.

The area shows when the signed-in person is an active owner and the server answers
`getCloudSettings`. Everybody else sends no request for it. A server from before these routes
answers `404`, and the area stays away without an error; the app asks again after the next
connection. A link to a hidden area shows "Not found or no access".

### 18.1 States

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

### 18.2 Overview

The first line answers whether anything needs the owner: "Nothing needs you" or how many things do,
with the time of the newest report. Below it stand, in this order: the banner while starts are
paused, with "Resume" and how many orders wait; what needs the owner, each with its sentence, since
when and a link, for an uncertain message also with "Send again" and "Do not send", for an ended
session with "Done"; the running sessions; the waiting ones; the accounts. From two ended sessions
on, one button below them marks all of them as done: exactly those on the page, in the state shown
there. When some changed in the meantime, the page says how many and shows them again.

These need the owner:

1. a session whose state has the actor `owner` and about which the owner has not decided yet (18.1).
   Other sessions of the same thread do not matter: one run orders many agents in one thread, so a
   newer one is no second try. The app reads every page of them;
2. an account whose login has expired or expires within `client.cloud_login_warning`, unless a
   session already says it;
3. an alert of a service (17.9), unless a session or an account already says it. The app has a
   sentence for each code of 20.9 with what the owner can do; for any other code it says that the
   service reports a problem, and names the code and the account. `usage_unreadable` and
   `limit_unclear` ask nothing of the owner, so they stand only in the monitoring;
4. paused starts, as one thing, only while an order waits for them.

### 18.3 Sessions and log

The list has the filters all, open, needs you (the sessions of 18.2) and ended. The page of a
session shows its chat, the sentence of its state, since when, "Stop" while the session is open,
"Send again" and "Do not send" for an uncertain message, "Done" for an end that needs the owner
(17.2), account, branch, first and last report, its history and three links: the chat, the pull
request with the result, and the session on claude.ai (the last two only `https`, in the browser of
the system). The history is the newest page of the log about this session; the page says when older
entries exist. The log shows time, action, subject and the code of the service.

### 18.4 Accounts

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

### 18.5 The switch and the projects

The menu of a channel and of a chat has the entry "Cloud or local..." for an owner. The dialog
offers inherit, cloud and local with an optional reason, and says what applies now and where it
comes from (16.2). When the server refuses the reason (`400`), the dialog says to write one line
without passwords or access keys and keeps the text. A direct message has no entry. The page Projects lists the channels with a
project, the chats with a switch of their own and the other channels, each with place, origin and
reason; a tap opens the dialog.

### 18.6 Monitoring

Only what the server has: per reporting app when one of its access keys was last used and when they
expire, and from 17.9 its last report, its version and its alerts. A service whose last report is
older than its own interval plus `client.cloud_reading_old` is called silent. Below it the failed
ones among the newest sessions, and per account the time of the reading and the login expiry. "Last
seen" is as coarse as `identity.last_active_granularity`. The server knows no load and no error text
of a service, so the page shows none.

### 18.7 Settings

The pause of the starts applies at once and changes nothing else. The default place and the four
limits are saved together with `If-Match`; the page says what an empty limit means (17.4), and an
empty one per account comes back as 15. When the
settings changed in between, the page says so and keeps the entries, and the next save applies them
to the new version.

### 18.8 Reading

A page reads when it becomes visible and then every `client.cloud_poll_interval`; the accounts every
`client.cloud_task_poll_interval` while a task is open. It does not read
while another page covers it or the app is hidden. While reads fail the pause doubles up to
`client.cloud_poll_backoff_max`, and the last data stays with a note. Nothing is stored on the
device.

### 18.9 Menu bar and notification area

A switch in the settings of the area, per device and off at first, keeps the accounts in sight on
macOS and Windows, also with the window closed (docs/decisions.d/CA-25.md). A phone does not have
it.

**The item.** macOS shows an icon with the name and both used percentages of the account that is
active on the owner's computers. Windows shows the 5-hour percentage inside the icon and the rest on
hovering. The icon has a color and a sign for the first of these that applies: something needs the
owner (18.2), no reading, a reading older than `client.cloud_reading_old`, a window used up, a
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
display. The data are read as in 18.8, but also with the window hidden. After a login of the system
the app starts by itself only with "Start at login", on request without its window
([15](15-client-architecture.md) 10.3).
