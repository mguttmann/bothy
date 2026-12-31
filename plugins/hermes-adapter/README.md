# hermes-adapter

Status: built (M2-33) on the recording of M2-32; files, images, voice and video from Hermes and
voice input to Hermes since HERMES-MEDIA; images and files to Hermes since
FIX-hermes-inbound-images; Hermes commands and the reports of Hermes cron jobs
since HERMES-CRON-COMMANDS (09 17.3, 17.9).

## Purpose

Reference adapter for Hermes Agent (https://github.com/NousResearch/hermes-agent), an open-source
agent framework. The adapter is a Hermes platform plugin (`kind: platform`) that connects one
Hermes profile to the server as one agent principal: invocations come through the gateway of the
Python SDK (`sdk/python`), answers, live box, cards and session reports go through the public API.

Hermes is one adapter among several. The server does not depend on Hermes, and Hermes is not a
dependency of this component: it runs only in the Fake-Hermes tests and in the operator's
installation.

## Contract

- General: docs/spec/09-agents.md sections 4 to 16.
- Hermes-specific: docs/spec/09-agents.md section 17 (package, mapping of the
  `BasePlatformAdapter` methods, session per thread, `busy_input_mode`, flow of an invocation,
  access layers, reported mode, tool class).
- Cloud agents: docs/spec/28-cloud-agents.md section 19.6, docs/decisions.d/CA-21.md.
- Backend policy: docs/spec/10-backend-policy.md section 10.1.
- Rulings: docs/decisions.d/M2-33.md (`D-M2-33-*`), docs/decisions.d/HERMES-COMPAT.md,
  docs/decisions.d/FEAT-hermes-mirror-sessions.md and
  docs/decisions.d/HERMES-CRON-COMMANDS.md.

## Layout

| Path | Content |
|---|---|
| `src/bothy_hermes_adapter/entry.py` | the plugin entry (`make_register`); imports neither Hermes nor the SDK, so loading the plugin is fast and never races the gateway's own imports |
| `src/bothy_hermes_adapter/platform.py` | the platform plugin (`ServerPlatform`); one of the two modules that use Hermes, imported when Hermes builds the adapter |
| `src/bothy_hermes_adapter/hermes_config.py` | Hermes' own YAML reader and writer, the credential resolution, the enabled toolsets; the other module that uses Hermes |
| `src/bothy_hermes_adapter/hermes_internals.py` | every Hermes symbol the two use, with the older names of moved symbols, the missing ones and the tested Hermes releases; the two take Hermes only from here (D-HERMES-FAST-UPDATE-2) |
| `ops/` | the Hermes update commands: `hermes-compat` (check against a Hermes checkout), `install-profile`, `rollback-profile`, `check-profile` ([runbook](../../docs/operations/hermes-update.md)) |
| `src/bothy_hermes_adapter/runtime.py` | the protocol between the logic and Hermes (`Runtime`) |
| `src/bothy_hermes_adapter/handler.py` | the runtime side of the SDK loop: start, turn, end, follow-ups, interactions |
| `src/bothy_hermes_adapter/actual_mode.py`, `tool_class.py` | the actual billing mode (17.8) and the tool class (17.11) |
| `src/bothy_hermes_adapter/media.py` | files of the answer (check, upload session, message kind), the audio attachments to transcribe and the other attachments for Hermes' media cache with the note for one not passed on (17.3, 17.6) |
| `src/bothy_hermes_adapter/context_format.py` | format rules, the rule for `bothy_message`, channel instructions and the run context for the user side of a turn (17.6) |
| `src/bothy_hermes_adapter/team.py` | team runs: the member `team` of the invocation, who wrote an input (owner or member), the team lines of the user side and the member label (17.14) |
| `src/bothy_hermes_adapter/hermes_commands.py` | the command table of the pinned version, the control and skill commands the adapter declares (17.3) |
| `src/bothy_hermes_adapter/mirror.py` | the mirror of sessions of other platforms into a forum (17.13), imported at the first such hook |
| `src/bothy_hermes_adapter/reports.py` | reports without a run: targets, a new forum post or the main thread, cron deliveries into the collect channel, the standalone sender (17.9) |
| `src/bothy_hermes_adapter/jobs.py`, `stages.py` | external jobs and stage files a tool call registers (17.12 points 8 and 9); standard library only |
| `src/bothy_hermes_adapter/computer.py`, `cloud.py` | the tools for a desktop (27 10.6) and for agents in the cloud (28 19.6), with their schemas in `computer_tools.json` and `cloud_tools.json` |
| `src/bothy_hermes_adapter/live_box.py`, `cards.py`, `store.py`, `heartbeat.py` | live box, cards, resolved callbacks and thread sessions, heartbeat |
| `src/bothy_hermes_adapter/config.py`, `defaults.py` | the configuration from `PlatformConfig.extra` and its defaults |
| `src/bothy_hermes_adapter/installer.py`, `__main__.py` | the installer |
| `typings/` | type stubs of exactly the Hermes symbols the two Hermes modules use |
| `tests/unit/` | tests without Hermes: a fake runtime on the SDK's FakeServer, and the harness tests of M2-32 |
| `tests/fake_hermes/` | the pinned Hermes in a subprocess with the adapter, the fake model and the FakeServer |
| `tests/hermes_harness/`, `tests/recording/`, `tests/fixtures/recording/` | the recording of M2-32 |
| `tests/realserver/` | the end-to-end suite: the adapter's own code with the fake runtime against the server of this tree (`make adapters-e2e`) |

## Installation into a Hermes profile

The adapter runs on Python 3.11 and newer, in the Python of the profile's gateway; it is tested
against the pinned upstream release of Hermes Agent (`tests/hermes_pin.toml`, a release tag since
2026-12-08; the workflow `hermes-pin.yml` proposes the newest release once a day, D-HERMES-V1-1
and D-HERMES-PIN-2), on Python 3.14, the only Python its lock installs. Older versions are not
tested on every change: the adapter ran once against `v0.22.5` (D-HERMES-MAIN-7, 2026-11-07) and
once against main commit `a8b0bc15053c`, the pin before `f7e2898aaefc` (D-HAM-4); no later change
was run against them.

Neither this component nor the SDK is packaged before the release chain (M7). Hermes replaces
the Python environment of a profile on many of its commands (a new environment, the old one is
collected), so nothing of the adapter goes into that environment: no `.pth` file, no `attrs`.
Run the installer with the Python of the profile's gateway and put what it needs on
`PYTHONPATH` for that one command: the two source trees of a checkout and a directory with
`attrs` made outside every Hermes environment (the SDK's other runtime dependencies are part of
the Hermes environment at versions the SDK accepts):

```sh
python -m pip install --target /tmp/bothy-attrs 'attrs>=26.1.0'   # any Python, any directory
export PYTHONPATH=<checkout>/sdk/python/src:<checkout>/plugins/hermes-adapter/src:/tmp/bothy-attrs
```

Then, with that Python:

```sh
python -m bothy_hermes_adapter install \
  --profile-home <hermes home of the profile> \
  --server-url https://example.com/api/v1 \
  --instance-id <instance ID> \
  --token-file <file with the agent's API token, mode 0600> \
  --busy-input-mode steer          # or queue; interrupt is refused
```

`--dpop-key-file <file>` (with `--create-dpop-key` to create one) binds the token to a DPoP key.
`--report-channel <channel ID>` (optionally with `--report-thread <thread ID>`) makes that channel
the platform's home channel, the target of `deliver=<platform key>` cron jobs (which the adapter
collects, see "Reports without a run") and of `hermes send --to <platform key>`.
`install` places the plugin in `<home>/plugins/<platform key>` as a self-contained directory,
the place Hermes itself discovers directory plugins: `packages.json` names the directory of each
package the plugin needs (the source trees by their path, so the checkout must stay where it
is), and `attrs` is copied into `vendor/` (as is a package that lay inside Hermes' environment),
so the attrs directory may go after the install. At every start the plugin entry serves exactly
those packages, the adapter's own before the environment and `attrs` only when the environment
lacks it; a missing package stops the plugin with an error in the gateway log that names the
package and says to run `install` again. A `.pth` file of an earlier install may stay; it no
longer matters. Run `install` again after updating the checkout's `attrs` pin or moving the
checkout. `install` also writes the platform section,
`display.busy_input_mode`, `tool_progress: off`, the own access policy and the home channel (the
report channel, or a placeholder that refuses every report), and refuses to change an existing
platform key: every thread would lose its Hermes session. It switches the platform on
(`gateway.platforms.<platform key>.enabled: true`) only in a section without that key, a first
install: a profile parked with `enabled: false` stays off through every later `install`, and the
summary says `platform enabled: no (kept off; install --enable switches it on)`. Pass
`--enable` to switch a parked profile on. `install` builds the plugin directory complete in a
staging directory next to it (`<home>/plugins/.install-<platform key>-*`, which Hermes'
discovery skips), switches it in with a rename and writes `config.yaml` last. An error while the
staging directory is built changes nothing; an error of the configuration write or of its
read-back puts the old plugin directory back, while `config.yaml` keeps what Hermes' writer left
(after a failed read-back the new configuration). The command then prints `failed: ...` (or
`refused: ...`) and exits with `2`. `plugin.yaml` carries the adapter's version. Restart the
gateway of the profile afterwards: a running gateway keeps the modules it loaded, but may import a
module it had not loaded yet (the session mirror, at its first hook) from the new directory.
`install` refuses an `http` server URL off the loopback host, as the SDK's client does.

`install` also sets `TERMINAL_MAX_FOREGROUND_TIMEOUT=120` in the profile's `.env`, unless a value is
there. Hermes reads a person's follow-up only between two tool calls, so a command that asks for more
than that many seconds runs in the background and its completion comes back as a turn of the same
run; in a delegated subagent such a command ends with the subagent, unless it waits for it. Hermes
reads the variable at its start. A command without a timeout and a wait for a
background process still block up to `TERMINAL_TIMEOUT` (Hermes' default: 180 seconds), and
`execute_code` up to `code_execution.timeout` (300 seconds).

## Checking an install

`python -m bothy_hermes_adapter check --profile-home <home>`, with the same Python and
`PYTHONPATH` as `install`, is the doctor of the install: besides the billing state it prints
`adapter: loadable`, or `adapter: not loadable: <reasons>`. The reasons: the
plugin is not listed in `plugins.enabled`, a file of the plugin entry or a package it names is
missing, or a dependency Hermes ships (`cryptography`, `httpx`, `jwt`, `websockets`) is gone from
its environment. Then it makes the reads the platform's `connect` makes, without a network call,
and prints one line `problem: <reason>` per deviation: the platform section does not validate (an
unknown or invalid `hermes_adapter.*` key), the server URL is `http` off the loopback host, the
token file is missing, empty or open to group or others, the DPoP key does not load, a dependency
Hermes ships lies outside the SDK's version range, or Hermes' `thread_sessions_per_user` is on
(the adapter needs one Hermes session per thread, 09 17.4). Run it as the user of the gateway,
whose rights decide the file checks. With `hermes_adapter.cloud_state_dir` there is one more line,
`cloud agents: ready` or `cloud agents: not ready: <reason>`; it does not change the exit status. With any reason it exits with `1`. The output names no path
or other value.

## Commands

At every connect the adapter declares its commands and the SDK reconciles them with the server
(09 10.2). `/stop`, `/new`, `/resume`, `/title` and `/status` are the server's built-in commands
and are never registered; the adapter carries out the stop and the session changes they cause
through its own paths (09 8, 9). The
control commands `/context` and `/version` run in the thread's Hermes session from the adapter's
control sender; Hermes' reply becomes a message of the agent in the thread, without a run, also
during a run. Every other Hermes command is refused (the reasons are in
`hermes_commands.COMMAND_CLASSES`). Each skill Hermes offers for the platform is a model command
with an optional `input`: the server opens a run, and the turn is Hermes' own skill invocation. A
skill installed later is declared after the next gateway start.

An owner may type `/discard`, `/reset`, `/new` or `/stop` as a whole message, for example when
Hermes paused the thread's conversation after a restart (a Hermes before `v1.0.8`; a newer one posts
one notice that the interrupted request was stopped and goes on with the next message): on an agent
of tool class `host` (only owners can trigger it) the adapter sends that command from its control sender instead of a turn,
and Hermes' reply is the run's answer (09 17.3). Any other sender's text stays a plain message.
When Hermes takes a message without a turn and without a reply (a paused conversation), the run
answers with a notice instead of ending silently.

## Reports without a run

Cron jobs and `hermes send` deliver to the platform (09 14, 17.9): `<platform key>` (the home
channel), `<platform key>:<channel ID>` or `<platform key>:<channel ID>:<thread ID>`. A forum gets
a new post per report (a cron job's delivery: see below), titled by the report's first line; a text channel gets the report in its
main thread; a thread target gets it in that thread. The server checks every report with the
agent's own rights (`write` on the channel); a refusal reaches Hermes as a failure with the problem
code. In the gateway process the report goes out with the adapter's client, in a process without
the gateway with a client of its own from the platform section (`User-Agent`
`hermes-adapter-standalone`). Reports with attachments are refused (a report carries text only;
files go with a turn's answer).

Cron jobs are collected (FIX-cron-reports-collect): a delivery that carries Hermes' `job_id` or
starts with its `Cronjob Response:` header goes to the collect channel instead of the target, so
the forums people work in stay free of them. The collect channel is the one of
`hermes_adapter.cron_channel`, or else the channel named `Cronjobs` the agent may write in the
same space. In a forum each job keeps one post titled with its name, and every run is a new
message there. Without a collect channel all runs share one post `Cronjobs` in the target forum.
The adapter cannot create the channel (an agent holds at most `write`): create a forum `Cronjobs`
once, give the agent `write` on it, and the next run goes there.

```yaml
gateway:
  platforms:
    bothy:
      extra:
        hermes_adapter.cron_channel: "<ID of the collect channel>"   # or "off": a post per run
```

## Channel skills and prompts

The profile binds skills and an extra prompt to Bothy channels with the keys Hermes uses for a
Discord channel, in the platform section's `extra` (`gateway.platforms.<platform key>.extra`, or
a root-level `<platform key>:` block, which Hermes promotes into `extra`):

```yaml
gateway:
  platforms:
    bothy:
      extra:
        channel_skill_bindings:
          - id: "<channel or thread ID>"
            skills: ["<skill name>", "<skill name>"]
        channel_prompts:
          "<channel or thread ID>": "<extra instructions for this channel>"
```

Keys are Bothy channel or thread IDs (UUIDs). A thread uses its own entry, else its channel's, so
every post of a bound forum inherits the forum's binding (Hermes' `resolve_channel_skills` and
`resolve_channel_prompt`, the Discord semantics). The bound skills are loaded at the start of the
thread's Hermes session, each with Hermes' skill payload and auto-load note before the person's
text, and stay in the session; a skill Hermes cannot find is skipped with a warning. The channel
prompt joins the channel instructions on the user side of the turn, after the operator's and
before the context the server delivers (09 17.6), never in its place. Hermes
copies `platforms.<key>.channel_skill_bindings` outside `extra` only for Discord and Slack, so
write the bindings into `extra` for this platform. The adapter reads them at the gateway start;
restart the gateway after a change.

### Size of the turn's context

The format rules, the rule for `bothy_message`, the channel instructions, the note and the run
context the server delivers reach Hermes as one hook context, and Hermes takes at most `hooks.output_spill.max_chars`
characters of it (Hermes' default, 100000 since `v1.1.0` and 10000 before, unless the profile's `config.yaml` sets it) before it spills the rest
to a file. The adapter keeps the context within that limit: it keeps the rules and the channel
instructions whole and leaves out the oldest messages first (channel messages before thread
messages), then the inlined attachment texts, and a line in the context names what was left out.
A later run of the thread does not deliver what was left out. So a large
`history_backfill_limit` on the server does not mean the agent sees that many messages: in the
first run of a long thread it may see only the newest ones. Raise
`hooks.output_spill.max_chars` in the profile to give the agent more context. When even the bare
trigger does not fit, the gateway log shows the warning `user side above the hook limit without
older messages and file texts` and Hermes spills (09 17.6, D-FHUSC-3, D-FHUSC-7).

### Local ports of Hermes `v1.1.2`

Every gateway process of Hermes opens two TCP ports on `127.0.0.1` with random numbers: its runtime
API (since `v0.22`) and, since `v1.1.2`, the RoomLink listener, through which a bot joins a group
chat on another machine. The adapter uses neither, and no setting of Hermes turns them off. Another
user of the same host can connect to them. Without a ticket the runtime API serves that user the
paths Hermes lists in `hermes_cli/dashboard_auth/public_paths.py`: the status page (`/api/status`:
profile names, paths, process ID, platform states), the model with its provider, the list of the
dashboard plugins and themes, and the defaults and the schema of the configuration, no secret.
Sessions and the profile's own configuration need a ticket of the control socket, which only the
gateway's own user can open. RoomLink answers `401` without a room grant, which Hermes signs for one
profile when someone invites its bot. A configured `api_server` platform takes the place of the
RoomLink listener; it serves more, so do not add it for this reason (D-HERMES-V1-10).

### Scheduled jobs and Hermes `v1.1.0`

Since `v1.1.0` Hermes asks before it saves a job the agent creates. A job that can act (a script, a
toolset that writes, a delivery elsewhere) asks inside the turn, and the card works. A job that
only messages the person is saved at once when Hermes recognises the request in the message;
otherwise Hermes asks after the turn. The adapter shows no such card after the turn, so that job is not
saved, also when the person asked for it. Hermes recognises only some wordings.

To save such jobs without a question, add `cron_create` to `command_allowlist` in the profile's
`config.yaml` (Hermes' "Always allow new jobs"). Two things still differ from an older Hermes: such
a job runs with read-only toolsets unless the agent names others, and changing or resuming a job
asks inside the turn. Set
`cron.proactive: false` as well when the agent should not suggest jobs on its own.

## Thread actions

The agent sets a thread's title, marks it done (the state of the app's Done button) and reopens
it, without a run and with the agent's own rights (the operator of a channel may do all three in
its channel):

```
python -m bothy_hermes_adapter thread title <thread ID> --title "<text>" --profile-home <home>
python -m bothy_hermes_adapter thread close <thread ID> --profile-home <home>
python -m bothy_hermes_adapter thread reopen <thread ID> --profile-home <home>
```

Run it with the Python of the profile and the `PYTHONPATH` of `install` (above), or, from a
skill or a shell of the profile, through the plugin's starter as `python
<home>/plugins/<platform key>/run.py thread ...` (section "External jobs");
`--platform-key` names another platform section than `bothy`. It prints one JSON line with
the keys `ok`, `thread_id`, `state`, `title` and `title_source` on success, for example
`{"ok": true, "thread_id": "<ID>", "state": "closed", "title": "Done", "title_source": "auto"}`,
and `ok` and `error` otherwise, plus `code` and `status` when the server refused the action,
for example `{"ok": false, "error": "...", "code": "forbidden", "status": 403}`; it exits with
`1` on any failure.
A process of the profile calls `bothy_hermes_adapter.threads.thread_action(extra, action,
thread_id, title)` with the platform section's `extra` instead. A title a person set is never
replaced (`title_manual`). Closing never blocks writing: a new message of a person or of the
agent reopens a done thread on the server, and a person's message there reaches Hermes like any
message, so a bound skill decides whether the answer needs work (`thread reopen`) or not.

## Background work

Hermes runs every top-level `delegate_task` in the background, and `terminal` can start a process
that outlives the turn (09 17.12, R-AG-44). The run of the turn that started such work stays
running, with its stop button, until the work is done: each delegation is a `subagent` step, each
process a `background_job` step, read from Hermes' registries. The turn Hermes starts by itself
with a result runs inside that run (if it fails, the run ends `failed` with Hermes' error text),
and a follow-up written meanwhile goes into the turn that works, or becomes a turn of its own in
the run when none does. Stop interrupts the delegations and ends the processes. A turn of a thread without an
open run can call no tool (the hook `pre_tool_call` refuses it); its text is posted as a report.
Design: [docs/design/hermes-background-work.md](../../docs/design/hermes-background-work.md).

### External jobs

A process that a tool call starts outside Hermes' registries (for example a supervisor script that
detaches itself into a new session) is invisible to Hermes. It registers itself as an external
job of the thread, and the run then holds it like a background process: a `background_job` step
named `external_job` with the job's title, counted in `/metrics/background_jobs`, until the
process ends or the record is removed (09 17.12 point 8). Stop and an early end of the run send
`SIGTERM` (and `SIGKILL` after the kill grace time `KILL_GRACE_S`) to the job's process group,
only after the PID's start time matched again.

```sh
# In a shell of Hermes' terminal tool: HERMES_HOME and HERMES_SESSION_THREAD_ID are set.
BOTHY="$HERMES_HOME/plugins/bothy/run.py"   # the plugin's starter; bothy is the platform key
python "$BOTHY" job register --profile-home "$HERMES_HOME" \
  --thread "$HERMES_SESSION_THREAD_ID" --pid "$SUPERVISOR_PID" --title "Rebuild the index" \
  --log /path/to/run.log            # prints {"ok": true, "job_id": "..."}
python "$BOTHY" job deregister --profile-home "$HERMES_HOME" --job-id "$JOB_ID"
python "$BOTHY" job list --profile-home "$HERMES_HOME"
python "$BOTHY" job stop --profile-home "$HERMES_HOME" --job-id "$JOB_ID"
```

Run it with the Python of the profile. Hermes' environment holds nothing of the adapter, so
`python -m bothy_hermes_adapter` alone does not find the module there; the starter `run.py`, which
`install` writes into the plugin directory, loads the packages `packages.json` names and then runs
the module. The module
`bothy_hermes_adapter.jobs` needs only the standard library, so a script can also call
`JobRegistry(jobs_dir(home, "bothy")).register(thread, pid, title)` directly. Register the
process that leads the job's process group (the one started with `start_new_session`), register
right after the start, inside the tool call, and remove the record when the job ends. Records are
files of mode `0600` in `<profile home>/<platform key>/jobs` (mode `0700`); the log path stays on
the host. A live job that no open run covers (its run ended at a gateway restart, or it was
registered outside a run) is posted once in its thread as a message of the agent with the stop
command above; a later run does not take it over. Linux and macOS only.

### Stage files

A long command that writes its progress as stage events, one JSON line per stage start, further
pass and end (the line format of the coding chain's `stages.jsonl`), shows them in the run of the
thread: each stage is a step `workflow` named `chain_stage`, and the status line shows the last
event as `<ticket>: <text>` (09 17.12 point 9, the mapping table there). The tool call registers
the file right before it starts the command; reading starts at the file's size then, so lines of
an earlier call never show again.

```sh
# In a shell of Hermes' terminal tool, before the chain starts (the starter as above):
python "$BOTHY" stages register --profile-home "$HERMES_HOME" \
  --thread "$HERMES_SESSION_THREAD_ID" --file "$CHAIN_HOME/tickets/$KEY/stages.jsonl" \
  --ticket "$KEY"                    # prints {"ok": true, "source_id": "...", "offset": ...}
python "$BOTHY" stages list --profile-home "$HERMES_HOME"
python "$BOTHY" stages deregister --profile-home "$HERMES_HOME" --source-id "$ID"
```

The adapter reads the file every `hermes_adapter.background_poll_interval` while a run of the
thread is open and keeps a cursor per file, so a later run of the thread goes on where the last
one stopped (also after a restart of the gateway, from the last cursor saved on disk: a cursor
that could not be saved holds only within the run). Only the checked words of a line reach the
run; a line off the format is skipped and logged with a reason code. The steps a file left open
end `cancelled` with the run, and the file's `run` `ended` line removes the registration. A stage
file does not keep the run open: the command does, as the tool call's process or as background
work.

## Team channels

A team channel lets the owner's agents work together (09 3.9, 17.14). The adapter serves a
`team` run like a message run in the member's work thread and adds the team to every turn: its
own handle, the members, who wrote the input and whether it mentions this member. Only a message
an owner wrote is the owner's word; a member's input and every follow-up of another agent reach
Hermes behind the line `[von Mitglied @x: ...]`, as a colleague's request that approves nothing.
`@x` is the one member the input came from: the server's `source_handle` for the trigger and the
message's `team_handle` for a follow-up (FIX-TEAM-MEMBER-ATTRIBUTION); the author's agent, which
can be several members, stands in only when the server sends neither. An owner's message that reaches a running run is steered as before. To hand work on, the agent
mentions a handle (`@dev`) in its final answer; the server reads the mention. Every request of
the run, the answer included, carries the run's own token, which the server needs to hand an
answer on. A `team` run without its team facts, and any trigger kind the adapter does not know,
ends `failed` with `adapter_error` before the start. The team lines also carry the quiet rules
(a mention only when the member has to act on the reply or answer it, never for an answer it
does not have to act on and never in an acknowledgement, FIX-TEAM-ACK-LOOP; `NOTHING_TO_ADD` when the agent has nothing new to contribute,
which the server does not mirror; FIX-TEAM-CHANNEL-NOISE), never towards a request that mentions
the agent: a first answer that is only `NOTHING_TO_ADD` to an input that mentions the agent goes
out as a short visible answer that names the member who asked without the `@`, so it starts no
run of that member (FIX-TEAM-HANDOFF-NOT-NOTHING, FIX-TEAM-ACK-LOOP). Hermes' status lines (a memory
plugin's recall line, lifecycle and fallback notices) reach the adapter through
`send_or_update_status` and are shown as the run's draft, never as a message, in every channel.

## Mirror of sessions outside Bothy

Sessions of the same Hermes profile that do not start in Bothy (a session another program drives
over `hermes acp`, a `hermes` CLI session, a cron job) can show up in Bothy, each as a post of its
own in one forum (09 17.13, R-AG-57). Off by default; turn it on with both keys in the platform
section, then restart the gateway and the processes of the profile:

```yaml
gateway:
  platforms:
    bothy:
      extra:
        hermes_adapter.mirror_channel: "<ID of a forum where the agent is operator>"
        hermes_adapter.mirror_platforms: ["acp", "cli"]   # or "acp, cli"; cron too if wanted
```

The first turn of a session opens a post titled `<platform>: <first line of the prompt>`; the
prompt is posted by the agent, marked `**Request** (<platform> session)`, then the agent's reply
with one line of the tools the turn called (names and counts only). Later turns of the same
Hermes session go into the same post, also after a restart or a resume; the map lives in
`<profile home>/<platform key>/mirror.sqlite3`. A mirrored turn has no run. A post is read-only:
a person who writes there gets a notice once, and nothing reaches the session. The mirror never
holds the session: the hooks only queue, a worker thread posts; an unreachable server drops the
events with a log line, a channel that is no forum or a refused post turns the mirror off for
that process. Texts are cut to `hermes_adapter.max_message_bytes`; attachments are not mirrored.
Put the forum in a space whose readers may see what these sessions carry. Mirroring `cron`
next to a cron job that delivers to `bothy` posts its output twice.
Tested against the fake server only (`tests/unit/test_mirror.py`,
`tests/fake_hermes/test_session_mirror.py`); the suite against a real server
(`tests/realserver`) has no mirrored session yet.
Design: [docs/design/hermes-session-mirror.md](../../docs/design/hermes-session-mirror.md).

## Configuration keys

In `gateway.platforms.<platform key>.extra`, written by the installer (09 21):
`hermes_adapter.platform_key` (`bothy`), `hermes_adapter.consumer` (`default`),
`hermes_adapter.server_url`, `hermes_adapter.instance_id`, `hermes_adapter.token_file`,
`hermes_adapter.dpop_key_file`, `hermes_adapter.max_message_bytes` (change it together with the
server's `message.max_content_bytes`; a longer answer goes out as one message with its rest as
one attachment `answer.txt`, and Hermes never splits an answer, M4-47), `hermes_adapter.attachment_text_max_bytes`,
`hermes_adapter.inbound_file_max_bytes` (`104857600`, the largest attachment loaded into memory),
`hermes_adapter.background_poll_interval` (`2s`), `hermes_adapter.background_settle` (`15s`),
`hermes_adapter.background_progress_interval` (`2m`, below the server's `run.stall_after`),
`hermes_adapter.followup_file_wait` (`2m`, the wait for the check of a follow-up's files),
`hermes_adapter.ready_timeout` (`5m`, the wait for Hermes' startup restore before the adapter
connects), `hermes_adapter.turn_check_interval` (`30s`, how often a wait for the end of a turn
looks whether Hermes still processes the session; idle twice in a row fails the turn),
`hermes_adapter.mode_check_timeout` (`30s`, the longest determination of the mode, after which
it counts as unknown), `hermes_adapter.mirror_channel` and `hermes_adapter.mirror_platforms` (the session mirror, off
by default, set by hand), the computer keys (off by default, set by hand, see "Computer use"), `hermes_adapter.cloud_state_dir` (off by default,
set by hand, see "Cloud agents"), and the SDK keys
`adapter.invocation_token_leeway`, `adapter.jwks_refresh_min_interval`, `sdk.http_timeout`,
`sdk.retry_max_attempts`, `sdk.retry_backoff_base`, `sdk.retry_backoff_cap`. The adapter never
reads the process environment.

## Computer use

With `hermes_adapter.computer_use: true` and `hermes_adapter.computer_mcp_bin` (the absolute path of
`bothy-computer-mcp`) the agent operates a desktop of the owner in a run the owner started with an
own message (docs/spec/27-computer-use.md 10.6). The plugin registers the Hermes tools
`bothy_computer_<name>` (toolset `bothy_computer`, schemas from `computer_tools.json`, the
`tools/list` answer of `bothy-computer-mcp`); Hermes offers them only with the key on. The first
call of a run starts `bothy-computer-mcp` with the run's request folder
`<state>/computer-requests/<run_id>/`; the adapter answers its requests with the run's token and
binding and ends it with the run. Further keys: `hermes_adapter.computer_request_timeout` (`30s`),
`hermes_adapter.computer_call_timeout` (`5m`) and `hermes_adapter.computer_ca_file` (a CA file the
MCP server trusts beside the system roots). Set the keys by hand in the platform section and
restart the gateway. Not covered: removing screenshots from the memory of the thread's Hermes
session before its next run, and the tools show (and refuse) on the profile's other platforms.

## Cloud agents

With `hermes_adapter.cloud_state_dir` (the absolute path of the state folder of the cloud service,
its `cloud.state_dir`) the agent can order work in cloud sessions of the owner, instead of local
subagents: `bothy_cloud_start`, `_send`, `_status`, `_result` and `_stop`
(docs/spec/28-cloud-agents.md 19.6). An order names a repository of the service's configuration at a
branch or commit, up to three further repositories, and files or folders to send along. Without the
key nothing changes for a profile. With it the adapter reports the tool class `host`, also for a
profile that reported `chat` before: only an owner can start its runs then.

**Set it only in a profile that the owner alone uses.** The orders run on the owner's subscription.
The profile must be in billing mode `personal`, and only a run that its holder started with a message
of their own, or a run of a team channel (also one that another member's input started), can call the
tools. A cron job, a subagent and a skill command cannot. An open order keeps
the run open, and its end starts a turn of the agent in this run. The chat gets no message about an
ended order: what ended while no run was open is told to the agent at the start of the next run.

Steps for a test profile:

1. Stop the gateway of the profile and install this version of the adapter (`ops/install-profile`).
   Settings made by hand stay.
2. In `gateway.platforms.<platform key>.extra` set `hermes_adapter.cloud_state_dir`. The gateway must
   run as the user of the service, since the socket is open to that user alone.
3. Run `check` (see "Checking an install"). It must print `cloud agents: ready`; otherwise it names
   what is missing.
4. Start the gateway.
5. In a chat, ask for a small report on a repository of the service. The agent names the order; the
   run stays open until the order has ended, and then the agent answers with what the report says.

To take it back, remove the key and restart the gateway. Do it also before a rollback to a version
without these tools: that one refuses a key it does not know, and the profile would not connect.
Orders that are open go on in the service; the agent is then not told of their end.

The adapter adds a section on how to use the tools to each turn. That development work has to go
there is the owner's rule; a text for the profile (Hermes' `SOUL.md`, or a channel prompt):

```text
Development work (code, audits, reviews, tests, builds) runs in the cloud: order it with
bothy_cloud_start instead of delegate_task, one order per piece of work, and do not compute it on
this computer. Give the goal, the whole context, the repository with its branch or commit, and the
paths of the material to read. Check every report and diff yourself. Push, pull requests, CI and
checks against real systems stay with you. If a tool answers that the cloud is not available, say so
and ask before you do the work here.
```

When the gateway restarts while an order is open, its run is gone and the end starts no new one: write
to the agent to go on.

## Billing mode

`python -m bothy_hermes_adapter switch-mode organization|personal --profile-home <home>
[--credential-holder <principal ID>]` changes the profile environment (10 10.1): `organization`
needs `ANTHROPIC_API_KEY`, empties the OAuth variables and Hermes' allow list and refuses a login
file of another tool in the profile's home; `personal` empties the API key and writes Hermes'
allow list with exactly the credential holder and the adapter's control sender (without it Hermes
refuses the adapter's `/stop`; a profile switched before 2026-11-23 needs `switch-mode personal`
again). `check` shows the state. Every command prints the
mode Hermes would now resolve and never a value; none restarts a process. To resolve the mode
Hermes may read the macOS keychain and, in mode `personal`, renew an expired Claude Code login
and write it back to the login file and the keychain; this holds for `check` too (10 10.1). Restart the gateway of
the profile yourself, and note that a gateway serving several profiles restarts all of them.

The adapter determines the actual mode from the kind of credential Hermes resolves before every
intake and every start, off the gateway's event loop and within
`hermes_adapter.mode_check_timeout`; the heartbeat reports the last determination and starts the
next one. An undeterminable mode (also one past the timeout) fails every run with
`billing_mode_mismatch` and the heartbeat reports `degraded`.

## Files and voice

Files Hermes names in its answer (`MEDIA:` tags, local images, voice replies, videos) reach the
thread as attachments: each one passes Hermes' own media delivery policy again (keep
`HERMES_MEDIA_DELIVERY_STRICT` and `HERMES_MEDIA_ALLOW_DIRS` as for Hermes' other platforms),
must be a regular file within the server's `file_max_upload_bytes`, goes through an upload
session of the thread's channel and then as one message of the run with the file attached; the
server scans it. Audio from `send_voice` is attached to a text message too: the server accepts a
voice message only once its scan has made the file final, which happens after the upload. The
agent needs the right `upload`, and the owner switch `supports_files_out` must stay on; a refused
file sends nothing and Hermes posts its own failure notice. An image by web address is sent as
the address.

Voice messages (and other audio attachments) of the triggering message without a transcript of
the server are transcribed with the profile's own speech to text (`stt` in Hermes'
configuration, the same provider its other platforms use); the transcript is the person's text
and is stored on the server as the agent's transcript. Without a transcript Hermes' own note
reaches the turn. The adapter reports `voice_input` only while speech to text is on and finds a
provider, so in the server's mode `agent` a voice message reaches it only then (09 13). An
external speech to text provider receives the audio; choose it as for Hermes' other platforms.

Every other attachment of the triggering message (images, PDFs, text files, videos, anything)
is loaded after the run started and placed in the profile's media cache with Hermes' own
caching function, and the turn gets it the way Hermes' Discord platform passes attachments:
images reach Hermes' vision (`agent.image_input_mode` of the profile decides between native image
parts and its pre-analysis), other files Hermes' own note with the cached path. A text file
(`text/*`, JSON, YAML, CSV, a log, a diff, or a text suffix when the type tells nothing, such as
the `paste.txt` the apps make of a long paste) of at most `hermes_adapter.max_message_bytes` also
stands in the turn's text as a data block of the user's data, so the agent needs no file tool to
read it; a longer one gets a note that its content was too large. A message of
attachments only reaches Hermes as `(The user sent a message with no text content)` with the
files, never as an empty message. An attachment that cannot be passed on reaches the turn as a
note with its name, type and reason: the virus scan has not finished, the scan blocked it, it is
larger than Hermes' `gateway.max_inbound_media_bytes` or the adapter's own
`hermes_adapter.inbound_file_max_bytes` (`104857600`; it also keeps a voice message that large from
being loaded and transcribed), Hermes refused the bytes, or the server
did not hand it out. Attachments of earlier messages stay lines of the context. A follow-up
with files sent while a run is open reaches the running turn at once: the adapter waits for the
server's check of its files (at most `hermes_adapter.followup_file_wait`, `2m`), loads them into
the media cache the same way, and steers the person's text with the path of each file and a
hint how to open it (Hermes steers text only); while the run holds background work it is a turn
of its own with the files as media. A voice message, and a file still not ready after the wait,
is left to the server's follow-on run, which takes the whole message as its triggering message
and transcribes its audio as above; a text sent with it is steered at once with a note. Every
follow-up the adapter does not steer gets a log line with the reason. Behind a person's follow-up
the adapter puts a note for the model: answer in one to three sentences before the next tool call.
The first text the model then writes is a message of the thread while the run goes on; the adapter posts
it itself, also when Hermes would not send it. It mentions nobody (an `@` is removed), and later text in front of tool calls is progress in the live box again.
When the model calls tools and the server has no such message, the hook `pre_tool_call` refuses them and
asks for the answer; after a limited number of refused replies the tools run again and the log has a warning. An answer that
takes work comes as soon as it is ready: every profile has the Hermes tool `bothy_message`, with which
the model sends a message of the run at once (not for progress, no mentions, no files, the same text once in a Hermes turn and again for a new question).
Each turn that can use the tool tells the model when to use it, so the profile needs no rule of its own; one in its `SOUL.md` does no harm and can go.
The note is never in the message people see. Sent as the answer to an
open question, a message with files answers it with their paths; one with a voice message only
releases the card and is left to the follow-on run.

## Inbox, state and restart

The state directory `<home>/<platform key>` (mode `0700`) holds the SDK's inbox and outbox and the
adapter's file of resolved callbacks, the Hermes session of each thread and answer digests; none
holds a content or a key value. A resolved callback is kept for `RESOLVED_RETENTION_SECONDS` and a
thread's session for `SESSION_RETENTION_SECONDS` after its last turn (`store.py`); a thread idle
for longer counts as one without a session. In memory the adapter keeps a run's context only
until its first turn took it, and a bounded number of recent threads. After a
restart, runs that were accepted but not started start again (an expired token is renewed);
runs whose turn was running are not resumed (the server ends them `interrupted`). The adapter
connects only after Hermes finished its startup restore, at most `hermes_adapter.ready_timeout`
(then it fails like below and Hermes retries). Until the server's event source is ready Hermes
shows the platform `retrying` with its notice "connected but not yet confirmed active" (its log
line reads `connected (degraded)`); it shows it connected once the source is ready. At connect the adapter checks the Hermes internals it uses beyond
the stubbed functions; a missing one is named in a warning in the gateway log, and the heartbeat
reports `degraded` with `runtime_version_untested`.

Run the gateway under a supervisor (a service manager that restarts it) and look for the
adapter's connection in the gateway log after each start: under load Hermes' own start can stop
or come up without the platform, and the server sees no reason for an agent that stays offline.
When the adapter's connection to the server fails after a successful start (for example the
discovery or the first key fetch), the adapter reports a retryable fatal error
(`bothy_adapter_loop_failed`) and Hermes reconnects the platform in the background.

## What the tests prove and what they do not

- `tests/unit`: the logic against the SDK's FakeServer with a fake runtime: intake, start
  answers, restart, live box, answer, costs, title, follow-ups, cards, stop, sessions, heartbeat,
  the `Invocation-Token` header, logs without content, configuration, the installer's plan, the
  command table, control and skill commands, reports and the standalone sender; team runs with
  owner and member inputs, labelled member follow-ups and the run's own token on every request
  beside a concurrent run (`test_team.py`).
- `tests/fake_hermes`: the pinned Hermes in a subprocess (throwaway home, fake model on
  `127.0.0.1`, the FakeServer, under the macOS sandbox, an empty managed scope): plugin discovery,
  a full turn, a team run with labelled member input and follow-ups, AG-08 and AZ-P6 (no turn
  without a matching token), AG-11 and the unknown mode,
  the reported mode equals the credential the model endpoint receives, AG-13 (steer, queue,
  stop), AG-15 (concurrent clicks resolve once), a card answered by a click before a delegation
  (the run holds the work and ends with its costs), a typed answer to a card (absorbed), a voice
  message sent during a turn (not steered, left `queued`), AG-20 (trust marks reach the model as
  data blocks), BR-13 (no key value in any request, frame, log, output or state file), the installer,
  the stub contract, the toolset table, the command table and the unchanged pin; files of the
  answer (`MEDIA:` tags for a document, an MP3 voice, a video and an image) arrive as attachments
  with the uploaded bytes, the profile's `.env` stays out, and a voice message reaches Hermes'
  speech to text (a command provider of the profile) and its transcript the model and the server,
  or Hermes' note when speech to text is off; an image of the trigger, with and without text,
  reaches the model as an image part, a PDF reaches it as Hermes' document note with the cached
  file, and an image whose scan is pending reaches it as the adapter's note; a control command idle and during a turn, a skill
  command, and reports through `hermes send`, a cron job in a process without the gateway and one
  the gateway's own scheduler fires; the profile's channel skill bindings and channel prompts of a bound forum (and none in another
  channel), and the ticket flow of a forum post: title, done, an answer in the done post that
  reaches Hermes, reopen and a refused title a person set. They need the network for the pinned downloads and fail without it; they never skip.
- `tests/realserver` (pytest marker `e2e`, left out of `uv run pytest`; `make adapters-e2e`): the
  adapter's handler and SDK loop with the fake runtime against the server of this tree
  (`services/server/test/sdkserver`, `bothy_sdk.testing.sdkserver`): a mention in the main
  thread answered in the auto thread without a quote, a reply in a thread that quotes its
  trigger, a forum post, reports into a text channel, a fixed thread and a forum (a new post),
  files and an MP3 voice out, a voice message in with its transcript submitted, a control and a
  skill command, a card answered by a click (and the run's token counts in its document after
  it), a typed answer to a card that is absorbed and starts no second run, a follow-up steered
  into the running turn (and quoted by the answer), a voice message sent during a run that the
  follow-on run takes and transcribes, an edited answer and the thread title, cancel, retry of a
  failed run, and a copy from Hermes' delivery ledger that is not posted again. A request the server refuses or does not serve fails a test there, which the
  FakeServer cannot show. They need the Go tool chain and a container runtime and never skip.
- `tests/unit/test_media.py`: upload in parts, voice kind, size and file type refusals, an
  aborted upload, a refused attachment, the capabilities, transcripts and their submission,
  attachments of every kind passed to Hermes after the start, and the note for a pending or
  blocked scan, a refused download, a file over Hermes' limit and one Hermes refuses to cache.
- The Hermes update commands: `tests/unit/test_hermes_internals.py` (fallbacks, warnings, the
  missing symbols, the public flag, and that no module imports Hermes at run time),
  `tests/unit/test_hermes_compat.py` (a fake checkout without internals, usage errors),
  `tests/unit/test_hermes_suite.py` (the suite step's verdict from the test results),
  `tests/fake_hermes/test_hermes_compat.py` (`passt` against the pin, its checkout read-only) and
  `tests/unit/test_profile_ops.py` (switch, doctor, rollback and log check on throwaway profiles).
  Not proven: the switch on a real profile and a turn through a restarted production gateway
  (no command sends a message, D-HERMES-FAST-UPDATE-7).
- Cloud agents: `tests/unit/test_cloud.py` and, with the pinned Hermes and a fake service,
  `tests/fake_hermes/test_cloud.py`. `hermes-compat` runs that file unchanged against a new Hermes
  release. Not proven: an order through a real cloud service, and how well a real model writes one.
- The recording of M2-32 has no scenario for files and voice: Hermes' calls are proven by the
  Fake-Hermes tests against the same pin (D-HERMES-MEDIA-5).
- Not proven: the newest Hermes release (`pytest --hermes-version=latest`, or
  `--hermes-canary=<checkout> --hermes-python=<interpreter>` for a local checkout's HEAD, is a
  manual switch with an unpinned download, never part of `make check`; it takes the highest version tag and ranks
  every version tag above the date tags Hermes used before `v0.22`), the adapter against the real
  server, a send of a turn into another channel or thread (Hermes `v0.22` has no agent tool for
  it; the routing is the same as a report's), Hermes releases older than the pin (the adapter
  declares surfaces of `v0.22` that older releases ignore, but no test runs them), other
  credential resolutions than the tested ones, the effect of the markers on a real model.

## The pin and its update

Before a production Hermes moves to a new release, `ops/hermes-compat` checks the adapter
against that release's checkout (the symbols, then this suite with `--hermes-canary`), and `install-profile`, `rollback-profile` and
`check-profile` switch and check one profile; the flow and the commands are in
[docs/operations/hermes-update.md](../../docs/operations/hermes-update.md). A moved Hermes symbol
gets its older name as a fallback in `src/bothy_hermes_adapter/hermes_internals.py`.

The pinned version is in `tests/hermes_pin.toml`. After a new pin: record again
(`make -C plugins/hermes-adapter record`), review the diff in `tests/fixtures/recording/`,
update 09 17.10, then run the tests: the stub contract, the toolset table and the module list
fail when the new version changed a surface the adapter uses.

## Recording (M2-32)

Before the adapter was built, M2-32 measured how the pinned Hermes version calls the surfaces of
section 17 (09 17.10): no call of `format_tool_event`; tool steps through `set_status_text`,
cumulative drafts through `send_draft`; `steer` only through the global key and `/steer`; no
public surface for the credential type; `/stop` via `handle_message` returns `CANCELLED`; `/new`
with confirmation, `/resume` in the thread, foreign sessions only with `--all` for an admin
sender, the session ID from the hook `pre_llm_call`; `enforces_own_access_policy` with
`dm_policy = "allowlist"` works. Recorded again against `v0.22.5` and against `a8b0bc15053c` (09
17.10): the own access policy needs `authorization_is_upstream` next to it, `/resume --all` did
not move a session that is live in another thread of the same gateway in `v0.22.5` and moves it
again in `a8b0bc15053c`; the adapter fails open for such a bind on both (17.4), and the global
`queue` steers there. Recorded against `f7e2898aaefc`: the global `queue` starts a new turn after
the current one again (the adapter passes no follow-up into a turn at `queue`), and a message
of a person Hermes refuses at admission without the adapter's own policy declaration
(`access_policy_default`) ends without `on_processing_complete`. The recording is
part of the normal test run and needs the network for the pinned downloads.

The harness guarantees: the checkout of the pinned commit lies read-only in a throwaway
directory outside the repository; the installation is made from a `git archive` export into a
throwaway environment; checkout and installed files are unchanged after the run. Every Hermes
process gets an environment from an allow-list, its own homes, an empty keyring, refusing
programs for the keychain and services, and a proxy that rejects everything; on macOS the process
tree also runs in `sandbox-exec`. The harness opens only ports on `127.0.0.1` with port 0 and ends
only its own process group. A listener of Hermes fails the run, except the two Hermes names as its
own over its control socket.
