# 28 Cloud agents

Status: normative, built (CA-03, CA-04, CA-05), planned (CA-06). Normative for work that Bothy
runs in a cloud session of the owner's own Claude account instead of on the host. Built is the
layer below the service: the client layer (5), sending (6), the transcript copy and the turn state
(7), and the work repository (16). Everything else here binds the tickets of section 14. Decision:
[ADR 0080](../adr/0080-cloud-sessions-through-a-local-cloud-service.md). Rulings:
[CA-02](../decisions.d/CA-02.md), [CA-03](../decisions.d/CA-03.md),
[CA-04](../decisions.d/CA-04.md), [CA-05](../decisions.d/CA-05.md). Terms: [00-glossary.md](00-glossary.md). Runs and the runner:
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
| Work repository | a private repository between host and cloud sessions; only transit, never the home of code (16) |
| Launch folder | the small repository a session starts from instead of the target repository (16.3) |

## 3. Building blocks

| No | Building block | Task | Ticket |
|---|---|---|---|
| A1 | Client layer | starts the client, always with a clean environment and an upper bound (5) | CA-03 |
| A2 | Conversation | messages, transcript copy and turn state of one session (6, 7) | CA-04 |
| A3 | Launch folder and work repository | what goes into the cloud and how results come back (16) | CA-05 |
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
system, so it ends when the cloud service died in the meantime. The output of a program that is read
to its end has a limit too, and reaching it ends the program in the same way. After an orderly end
the rest of the group is killed as well, so no child outlives the program that started it.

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
| `cloud.turn_settle` | Cloud service | `10s` | shortest time between the two reads that end a turn (7.2) |
| `cloud.message_max_bytes` | Cloud service | `48000` | longest message with its marker |
| `cloud.transcript_max_bytes` | Cloud service | `67108864` | longest answer of one read |
| `cloud.transcript_page_entries` | Cloud service | `1000` | entries asked for per page (5.5) |
| `cloud.git_timeout` | Cloud service | `600s` | longest git call on the host (16) |
| `cloud.stop_check_interval` | Cloud service | `60s` | shortest time between two looks of a session at its stop branch (16.4) |
| `cloud.file_max_bytes` | Cloud service | `99614720` | largest file of an order or of a result (16.5) |
| `cloud.result_max_bytes` | Cloud service | `536870912` | all new files of one result together (16.5) |
| `cloud.result_max_commits` | Cloud service | `500` | commits of one result since its base (16.5) |
| `cloud.result_max_entries` | Cloud service | `1000000` | files and folders of one commit, which is what a checkout creates; also the entries of all different folders that are read (16.5) |
| `cloud.result_max_changes` | Cloud service | `200000` | changed files and folders of all commits of one result together (16.5) |
| `cloud.result_max_trees` | Cloud service | `100000` | different folders that are read for the count (16.5) |
| `cloud.result_max_tree_bytes` | Cloud service | `33554432` | size of those folders in git together (16.5) |
| `cloud.result_max_path_bytes` | Cloud service | `33554432` | length of all paths of one commit together, and of all changed paths of all commits of one result together (16.5) |
| `cloud.result_check_timeout` | Cloud service | `600s` | longest check of a fetched result, git and own work together; also of a base (16.5) |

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
| CA-T21 | Launch folder | one commit, no address, the deny rules and the three hooks; the same order gives the same commit; no file that a session returned |
| CA-T22 | Import of a good result | the commit lies in the local bare repository, not checked out; paths that steer agents and secrets known from the base are named |
| CA-T23 | Bad link, oversized file, secret in a file, a name or a commit text, submodule, deceiving name, foreign commit, wrong tree | a named refusal; the commit is not in the local bare repository |
| CA-T24 | Second claim, lost answer, unreachable work repository, rebuilt machine | one session works; every other one may use no tool; saved work comes back only by the name of its commit |
| CA-T25 | Stop branch | looked at once per interval; every tool refused, the work saved, liftable; "saved" is said only after it was |
| CA-T26 | Unfinished work and result | pushed without touching the session's files; the line of 16.5 only for a committed result, and read only from the output of its own command |
| CA-T27 | Clean-up | the branches of 16.6 and nothing of another order |
| CA-T28 | Token | sent to the work repository only; not to hooks of the code; its absence is said |
| CA-T29 | A tree that names the same folder many times per level, a long chain of folders, many commits | refused before git walks it, also when a mode, a name or an object is not as git writes it; a bounded number of git calls; long names, long paths and the length of all paths too; each folder read once; one deadline |
| CA-T30 | Secret in the order text, the rules, a file of the order, the base | the first three are not published; the base is named with place and kind |

## 14. Tickets

| Ticket | Content | State |
|---|---|---|
| CA-02 | this chapter and ADR 0080 | built |
| CA-03 | client layer | built |
| CA-04 | sending, reading, transcript copy, turn state | built |
| CA-05 | launch folder, work repository, import of results | built |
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
| R-CA-05 | After a compaction the owner decides about a missing message. | A guess would send twice or lose it. |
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

## 16. Work repository

The interface for the service is the module `workrepo` of `plugins/cloud-service`: prepare, publish,
find in a transcript what a session handed over or saved, import it, list unverified work, set or
lift a stop, clean up. Every step can be repeated.

An order is published only when its text, the working rules, its files and their names hold no known
form of a secret. The base commit is scanned too: what it holds is named with place and kind, never
with the value, and does not stop the order. **The history before the base goes to the work
repository as well and is not scanned.**

### 16.1 Branches and rights

The work repository is private, has its automation switched off, and holds nothing that is not on its
way. Projects that must not see each other get a work repository, a cloud environment and a token
each, because every session can read all of its work repository.

| Branch | Written by | Holds |
|---|---|---|
| `base/<order>` | host | the commit the work starts from, with its history |
| `input/<order>` | host | the files of the order |
| `stop/<order>` | host | nothing; that it exists is the stop |
| `work/<order>/claim` | session | the claim (16.4) |
| `work/<order>/wip/<commit>` | session | unfinished work |
| `work/<order>/result/<commit>` | session | a result |

Rules of the hosting service, which the kit relies on and does not set: the key of the host may
create, change and delete everything; any other login may only create new branches below `work/`. It
is refused for overwriting and deleting there and for everything outside, tags included. The operator
checked these rules once on a real repository (2026-12-29). The token of the sessions can read and write the contents of
this one repository and nothing else.

### 16.2 Cloud environment

The owner pastes two blocks once per environment, from `plugins/cloud-service/environment/`:

- `setup.sh`, the setup script. It fails when git is older than 2.31, which cannot take the token
  from the environment, or Python older than 3.11. It also writes a deny rule for the provider's
  server into the managed settings of the machine, as an extra on which nothing relies.
- `variables.env`, the environment variables: the token, in place of the placeholder.

The tool of 16.4 turns the token into an `Authorization` header (`http.<address>.extraHeader`) for
the address of the work repository. It is in no file, no argument and no call that does not need the
network. The session itself can read it, like everything in its environment.

The provider's server `claude-code-remote` starts, changes and messages sessions. **The deny rule in
the settings of the launch folder (16.3) is the one that counts**; the guard hook of 16.4 is the
second barrier. Seen in real sessions of one account whose organization has managed settings of its
own (2026-12-29, client 2.1.358):

| State | Result |
|---|---|
| Rule in the managed settings of the machine only, four sessions | no effect: 37 tools of the server offered, one that only reads answered |
| Rule in the launch folder, one session | none of its tools offered |

Not measured: whether the rule survives a repository that is added to the session; what a session
gains by editing its own settings; a second client that the session starts; the guard hook against a
real tool of this server; an account without managed settings of an organization.

### 16.3 Launch folder

A repository with one commit, no history and no address, so that an upload holds nothing else. Its
files are generated: `CLAUDE.md` with the rules of an order and the working rules of the operator,
`.claude/settings.json` with the deny rules and three hooks, and in `.bothy/` the order, its
description and the tool of 16.4. The launch commit is not pushed: the client uploads the folder.

The folder is written anew for every order, from the package, the order and the working rules alone.
Work of a session is restored below `repo/` and imported as objects, so a returned `.claude/`,
`.bothy/` or `CLAUDE.md` never becomes a part of it, not even when the next order starts from that
result; it is named for the owner (16.5).

The rules tell the session two facts of its machine: Docker is installed but not started, and a
change to workflow files cannot be pushed with its token. Such a change comes back as a patch in
`bothy-workflows.patch`, which the import names for the owner.

### 16.4 On the machine

| Hook | What it does |
|---|---|
| Session start | claims the order, checks out the base in `repo/`, lays the files of the order in `input/` |
| Before every tool | refuses the tool while the order is not claimed, is held by another session or is stopped, and always for the provider's server; looks at the stop branch at most every `cloud.stop_check_interval`; a failure of the hook refuses too |
| End of a turn | pushes unfinished work and names its commit, since the machine stops soon and its files can be lost |

The session calls the tool with `finish` (16.5), with `save`, which does the same as the end of a
turn, and with `restore <commit>`. The first two print a line that the host finds in the transcript.

1. **Claim.** The session creates `work/<order>/claim` with a commit that holds a random value. Only
   one session can. Any other one finds the branch taken and may use no tool. The commit also names
   the cloud session, so the same session on a rebuilt machine goes on.
2. **Rebuilt machine.** It starts at the base and restores nothing by itself: every session can write
   below `work/`, so saved work there can be a foreign one. The service looks up the last commit that
   **this session's own transcript** names and sends the session a message to run
   `restore <commit>`. Without such a name it asks the owner; the session only lists the saved
   commits as not verified. After a restore that was cut off the tool saves and finishes nothing until
   a restore, of the same or of another commit, has ended.
3. **Stop.** An unreadable stop branch changes nothing. On a stop the work is pushed first; the
   session is told that it is saved only after that succeeded, and a failed push is tried again at
   the next look. A lifted stop lets the session work again.
4. The session is root on its machine and can change these files. The hooks hold a session that
   follows its rules, not one that was taken over; the token, the rights of 16.1 and the import hold
   that one.
5. On any other machine the hooks do nothing, because the client has the same folder open on the host.

### 16.5 Result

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

### 16.6 Clean-up

When an order ends, its `base/` and `input/` branches and its launch folder are deleted. Its `work/`
and `stop/` branches, the imported results and the record of the order go when they are no longer
needed; the service sets that time (CA-06). A machine that is rebuilt after the first step cannot go
on. Whether the hosting service still hands out a deleted commit by its ID is not known.
