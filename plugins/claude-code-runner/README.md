# claude-code-runner

Status: core (M2-34), follow-ups, stop, error paths and adoption after a crash (M2-35), answer
attachments (M3-12), folder creation of new projects (M4-43), live reload of channels and
optional transcription of voice messages (RUNNER-LIVE-RELOAD), Git optional, a default folder for
forums without a binding and the cause of every refusal in the thread (RUNNER-NO-GIT), hosting of
built-in agents behind `runner.hosted_agents` (A1-04) and runs their turns from their
definitions (A1-05), and an opt-in background mode that runs turns as Claude Code background
sessions (FEAT-RUNNER-BG-SESSIONS).

## Purpose

Reference adapter for development forums: a forum with a project binding is a project, every
thread in it is one Claude Code session. The project folder need not be a Git repository, and a
forum without a binding works in `runner.default_workspace` when that is set (see "Forums
without Git or without a folder"). The runner is one process per agent token on the host
that holds the projects. For every run it starts exactly one `claude -p` turn with stream-json in
the resolved project folder, fills the live box from the stream, answers in the thread, proposes
the title once per new session and reports the cost of the run. With `runner.launch_mode =
"background"` such a turn runs as a background session (`claude --bg`) instead; see "Background
sessions".

## Contract

- General: docs/spec/09-agents.md sections 4 to 16 (token check, inbox, run loop, context with
  trust marks, heartbeat); the SDK (`sdk/python`) builds them and the runner is its handler.
- Runner: docs/spec/09-agents.md section 18 (project and thread, process contract with the tool
  class table, mode per run, live box, costs) and section 21 (configuration keys).
- Backend policy per run: docs/spec/10-backend-policy.md 7 and 10.2.
- Follow-ups, stop and error paths: 09 18.5, 18.6 and 18.9.
- Hosting of built-in agents: docs/spec/26-builtin-agents.md 3 and 5.6 item 4, 09 18.18.
- Background mode: 09 18.2 "Background mode" and the paragraphs of that name in 18.3 to 18.7 and
  18.9; the design with its evidence is docs/design/runner-background-sessions.md.
- Rulings: docs/decisions.d/M2-34.md, docs/decisions.d/M2-35.md, docs/decisions.d/A1-04.md and
  docs/decisions.d/FEAT-RUNNER-BG-SESSIONS.md.

## Layout

| Path | Content |
|---|---|
| `src/claude_code_runner/__main__.py` | Commands `run --config <path>`, `check-config --config <path>` and `stop --turns --config <path>` |
| `config.py`, `secrets.py` | TOML configuration with its checks; `secret_ref` values (`file`, `env`) read fresh per use |
| `app.py` | Handler of the SDK run loop (acceptance answers, prepare, execute, follow-ups, stop hook), adoption at start, start and stop |
| `runturn.py` | The turn processes of one run: recovery, follow-ups on stdin, stop, answers, box notes, finish, turn record |
| `ledger.py` | The recovery invariants of a turn (stored offset, answers, inputs, kind, decided end), part of the turn record |
| `failures.py`, `recovery.py` | Recognised CLI texts (`ERROR_TEXTS`) and the classification of a process end; the next action and the box notes |
| `followups.py`, `background.py`, `stop.py`, `adoption.py` | Follow-up check, line and stdin rule; the background work that holds stdin open; the stop schedule; the checked read of a turn record, identity check and adoption decision |
| `channels.py`, `workspace.py` | Cache of the served forums and their bindings, reloaded while running (09 18.1); resolution of `workspace_ref` and `runner.default_workspace`, readiness and the project folder report (09 18.13, M4-44) |
| `causes.py` | The sentence for the thread that names the cause of a refused run (09 18.9, RUNNER-NO-GIT) |
| `account.py` | Account errors of a turn (a usage limit, a login that is gone, subscription access switched off, an overloaded API): their class, the retry schedule, the status line and the retry line (09 18.9, FIX-RUNNER-LIMIT-KEEPS-RUN) |
| `hosting.py` | The hosted agents of `runner.hosted_agents`: the hosted set, a token in memory per agent and its renewal, one connection, channel cache, heartbeat and state folder per agent (26 3.2, 3.3), and their turns from the definition (26 5) |
| `definition.py` | The runner's own check of a definition (26 4.2, 4.3), held equal to the server's by the corpus `tests/agent-definitions`; the class a definition needs and the tool intersection (26 4.4) |
| `materialize.py` | The agent and control folders: every file of 26 5.2, the runner settings of 26 5.4, the rebuild before each turn and the per-turn MCP file (26 5.6) |
| `channel_skills.py` | Channel skills behind `runner.channel_skills_dir`, only in `host` turns (26 5.9) |
| `computer.py` | Computer use behind `runner.computer_use`: the per-turn MCP file of `bothy-computer-mcp`, the request folder and its calls of the server, the system prompt section and the deletion of a computer run's transcript (27 10) |
| `tests/fake_claude/fake_computer.py`, `tests/computer_mcp/` | The scripted agent of computer use (scenario key `computer`): starts the server of the per-turn file of `--mcp-config` and calls the tools of a script with marks and gates; its test against the `bothy-computer-mcp` of the tree and the end-to-end test CU-T24 run with `make computer-e2e` |
| `cloudorders.py`, `cloudmcp.py`, `cloudsocket.py` | Cloud agents behind `runner.cloud_state_dir`: the open orders of a run, the way of their end into the session or the next run, the MCP server `bothy_cloud` and its question to the cloud service (28 19.1 to 19.3) |
| `cloudplace.py` | The place of a run and of a follow-up, as the server names it (28 16.3, 16.4, 19.5) |
| `cloudguard.py` | The `PreToolUse` hook on local agents of a run with cloud agents (28 19.4) |
| `transcribe.py` | The local transcriber of audio attachments and the note without a transcript (09 18.14) |
| `searchassist.py` | The search assistant: one call without tools per question, the reply parsed into picks and terms (09 18.17) |
| `provision.py` | Folder creation of a binding with `provision` `init` or `clone`, its creation record and the readiness reasons (09 18.12, M4-43) |
| `trash.py` | The folder check of the bound forums, the move of a deleted forum's folder to the host trash and its record (09 18.15) |
| `toolclass.py`, `commandline.py`, `environment.py` | Tool class order, the argument list of a turn, the allow-list environment |
| `authcheck.py`, `heartbeat.py` | Pre-check `claude auth status`; version probe and the run-time heartbeat members |
| `prompt.py`, `prompts/runner_prompt.md`, `attachments.py` | System prompt file and first stdin line; attachments as local files |
| `locks.py`, `turn.py`, `statedir.py` | File locks and the slot pool shared by every agent of the process, the turn process and `terminate` (through `stop.py`), private state files (also of each hosted agent) and retention |
| `revision.py` | The Git revision of the package for the start line and `details.adapter.version` (issue 1676) |
| `streamreader.py`, `livebox.py`, `usage.py`, `title.py` | Stream file reader, live box, cost difference, title proposal |
| `reply_attachments.py`, `reply_upload.py` | Answer attachments: `ATTACH:` lines, roots, denied patterns, the checks of one file and of the set, the notice; staging, upload, sending and the persisted set (M3-12) |
| `tests/unit/`, `tests/scenarios/` | Unit tests; scenarios with Fake-Claude and the SDK FakeServer |
| `tests/fake_claude/` | Fake-Claude (plays `fixtures/*.jsonl`, constructed from the message shapes of 18.4 and the texts of the pinned CLI; see 09 16.1) |
| `tests/real_cli/` | Tests against the installed CLI, only behind switches (see below); `record.py` writes the recordings of the pinned CLI against the stand-in `stand_in.py` ("Changing the pinned version"); `test_refused_request.py` runs what the retry after an account error rests on |
| `tests/realserver/` | The end-to-end suite: the runner with Fake-Claude against the server of this tree (`make adapters-e2e`) |
| `tests/fixtures/baseline/`, `tests/unit/test_byte_equal_baseline.py` | The command line, heartbeats and served channels of the runner without the keys of stage A1, recorded before A1-04 and compared byte for byte (BA-T20) |
| `keeper.py`, `launch.py` | With `runner.turn_handover`: the keeper program of one launch, and the runner's side of the launch handshake, the group of keeper and CLI, the named pipe writer and the cases of a `launching` record (09 18.19.4, 18.19.5) |
| `processstate.py` | `ProcessState`: every stream-derived value of the stdin and stop rule, and its replay (09 18.19.7) |
| `handover.py` | The handover at SIGTERM (exit 75) and `stop --turns` (09 18.19.3) |
| `bgmode.py`, `bgpaths.py` | Background mode of the runner process: the control commands, the one reader of the session list, the channels of the mode and the heartbeat reason of a fallback; the files of a background turn under `<runner.state_dir>/bg/` (09 18.2 "Background mode") |
| `bgsession.py` | A background session: the argument list (with the tools no session has) and the settings file of a launch (the run's environment, no inbound setting), the parsers of the launch output, the session list and `daemon status`, the supervisor rule, the line of the inbox socket with the envelope that states the sender's class, and `BgSession`, the handle of the session process with stop and remove |
| `bgtranscript.py` | The session transcript as the stream of a turn: `TranscriptMapper` maps each record to the stream message of 18.4 that means the same, knows the runner's own lines by their `uuid` and names every other input, and judges every request record by the login beta; `TranscriptReader` tails the file and adds what only the session list knows; `foreign_origin` names the first input of another sender in a whole transcript, for an operator or a test (09 18.5) |
| `tests/fake_claude/fake_bg.py` | The background side of Fake-Claude: `--bg` prints the launch line and starts a player under a supervisor process; the player writes transcript records and listens on the inbox socket; `agents`, `stop`, `rm` and `daemon status` answer from a state file in the fake configuration folder |
| `tests/unit/test_bgsession.py`, `test_bgtranscript.py`, `test_bgmode.py`, `tests/scenarios/test_bg_sessions.py`, `test_bg_fallback.py`, `test_bg_adoption.py` | Background mode: the launch and its parsers, the mapping with the class test over every recorded transcript and its print stream, the shared mode with the fallback codes held against the tables of 09 18.9 and of this file, the scenarios of a background turn, every fallback cause, and the adoption by a new runner process |
| `tests/scenarios/test_bg_inbox_auth.py` | Background mode, what must hold before it is switched on (FIX-RUNNER-BG-INBOX-AUTH): an input the runner did not write is logged by its origin and answered like any input, also after an adoption, also when its record is shaped like a tool result and also when the CLI records it as a notification; the next run continues that session, in either launch mode, and a mark an earlier runner wrote has no effect (FIX-RUNNER-BG-FOREIGN-LOG); the login check fails closed; no value of one run's environment reaches the session of another |
| `team.py`, `tests/unit/test_team.py`, `tests/scenarios/test_team.py` | Team channels (09 3.9.9, 18.5 "Team runs and team inputs"): the team part of a `team` run's first message, the lead-in of a member's input, the mention rule of the server |
| `ownercode.py`, `tests/unit/test_ownercode.py`, `tests/scenarios/test_bg_owner_codes.py` | Owner codes of background mode (09 18.5): the owner check of a run's first message, whose follow-ups a run marks (`run_owner`) and the mark (decided from the server's data), the watch for a written code in another sender's input |
| `tests/real_cli/background.py`, `record_background.py`, `test_background.py`, `tests/fixtures/recording/background_<v>/` | Background sessions of the pinned CLI against the stand-in: the world of a test, the recorder, level one of the real-CLI suite and its recordings |
| `tests/unit/test_keeper.py`, `test_launch.py`, `test_processstate.py`, `tests/scenarios/test_handover.py`, `test_launch_crash_points.py` | The keeper, the handshake, the replay with the class test over every Fake-Claude stream and checkpoint, AR-T02, AR-T03 and AR-T04 against real runner processes |
| `tests/hosting_world.py`, `tests/hosting_runner.py` | The scenario world of a hosting runner: the runner's FakeServer with the hosting operations and one FakeServer per hosted agent; the hosting runner as a process of its own, for a scenario that kills it |

## Configuration

One TOML file; keys are nested by their dots (`runner.stop_grace` is `stop_grace` in `[runner]`).
`config.example.toml` lists every key of the runner with its default. Besides the `runner.*` keys
the file may set `adapter.invocation_token_leeway`, `adapter.jwks_refresh_min_interval`,
`agent.run_update_min_interval` and the `sdk.*` keys; the reference is
docs/operations/configuration.md (generated from 09 21). Operator rules:

- `runner.state_dir` is created with mode `0700` and refused when group or others have a right on
  it; every file there has mode `0600`. It holds the SDK inbox with invocation tokens,
  transcripts, prompt files and downloaded attachments.
- `adapter.invocation_token_leeway` must be at most `auth.clock_leeway` of the server; the runner
  cannot check this itself.
- `runner.anthropic_api_key_ref` enables `organization`; without it such runs end
  `runtime_not_authenticated` and the CLI is never called. The runner's own configuration folder
  `<runner.state_dir>/claude-config/organization` stays without any login.
- Enable `runner.allow_personal` only when the runner runs as the account of the agent's
  `credential_holder`: `personal` uses the login under that account's `HOME`, and I1 and I2 then
  guarantee that only this person triggers (docs/spec/21-dev-isolation.md 1).
- After a switch of the mode (I4) `--resume` does not find the earlier session, because sessions
  of `organization` live in the runner's own configuration folder and those of `personal` under
  `HOME`; M2-35 handles a missing session (fail open).
- Install exactly the pinned Claude Code version (`PINNED_CLAUDE_CODE_VERSION` in
  `heartbeat.py`, 2.1.326) and keep automatic updates of the CLI off; another version reports
  `runtime_version_untested`, an older one `runtime_version_unsupported` and refuses runs.
  `claude-code-runner check-config --config <file>` prints `runtime ok` for the pinned version.
- The API refuses a model to a CLI below the model's minimum version ("Claude Code <v> does not
  support this model; version <v> or newer is required", the minimum of an organization's
  policy, or "Claude Code <v> or later is required for your organization"). The run then ends
  `runtime_error` with a box note that names the required version and
  says to update Claude Code; the runner raises its minimum to that version, reports `degraded`
  with `runtime_version_unsupported` at once and refuses runs until a version probe (before
  every heartbeat) finds a CLI at that version. The raised minimum lives in memory: a restart
  of the runner forgets it, and the next refused turn raises it again.
- `runner.default_model`, the binding's `runner_config.model` and a hosted agent's
  `settings.model` (26 4.2) may use the CLI's notation with a selector in square brackets,
  such as a context window (`<model>[1m]`): the CLI gets the value as it is, `startRun` and
  `agent_session.report` get the model name without the suffix, because the server's model
  name (09 2.2) has no `[`.
- `runner.default_model` and a binding's model must name a model the API serves, such as
  `claude-opus-5-6[1m]`. The runner does not check the name, and Claude Code passes any value
  to the API unchanged. A placeholder such as `model-large` (the value of the example file
  until 2026-11-10) is unknown to the API: without a fallback model the turn fails with "There's
  an issue with the selected model", and with one Claude Code answers the turn with the fallback
  model and says so only in a stream message the runner does not read (`system`
  `model_fallback`), while the live box still names the configured value (run against a local
  stand-in for the API). A `personal` turn of the runner's own agent loads the Claude Code
  settings under the `HOME` of the runner's host user, so a fallback model set there makes such
  a placeholder run on that model without a sign in the thread. An `organization` turn loads
  the settings of the runner's own configuration folder instead, and a hosted agent's turn
  loads no settings of the user ("Turns of built-in agents").
- `runner.forward_ssh_agent` gives every turn the runner user's SSH keys; keep it off unless the
  projects need it.
- `runner.cli_telemetry` (default `false`) keeps the Claude Code CLI from sending usage metrics,
  error reports and other non-essential traffic to its vendor: the runner sets
  `DISABLE_TELEMETRY`, `DISABLE_ERROR_REPORTING` and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`
  for every CLI it starts. Besides the model calls one request can still leave the host: before
  a WebFetch call the CLI sends the requested hostname to `api.anthropic.com` for its domain
  safety check, which these switches do not turn off. Only a turn that may use WebFetch makes
  it: class `host`, and class `scoped` when `runner.scoped_allowed_tools` names WebFetch; class
  `chat` has no built-in tools. The CLI documents that these
  switches also turn off its feature-flag evaluation; the runner's background mode is tested
  with them set. `true` sets none of them; a value in the runner's own environment never reaches
  the CLI either way.
- Keep `runner.progress_patch_interval` below `run.stall_after` of the server, else a run whose
  only progress is a long running tool gets the stall notice; the runner cannot read the server
  value.
- Keep `runner.stop_grace` plus `runner.kill_grace` below `agent.cancel_grace` of the server,
  else the server ends a stopped run with `cancel_timeout` before the runner reports
  `cancelled`; the runner cannot read the server value.
- `runner.account_retry_first`, `runner.account_retry_second`, `runner.account_retry_interval`
  and `runner.account_retry_max_wait` set how a run with background work waits for the account
  of Claude Code ("Account errors" below). The defaults fit an account that works again within
  minutes; the runner never waits for the reset time of a usage limit. A run that waits keeps
  its slot of `runner.max_parallel_runs`. `runner.account_retry_max_wait = "0s"` switches the
  retry off: such a turn then ends the run at once, as before.
- `runner.launch_mode` is `print` by default; `background` is a research preview of Claude Code
  and has one-time steps on the host. Read "Background sessions" below before you set it, and
  keep `runner.state_dir` short: the inbox socket of a session lies under it, and the start is
  refused when its path is longer than a socket address of the system allows.
- `runner.transcribe_cmd` is off by default; see "Voice messages" below. The transcriber runs as
  the runner user with the allow-list environment and gets the audio file of a person's message,
  so install only a program you trust there.

## Forums without Git or without a folder (RUNNER-NO-GIT)

Every forum the runner operates is a Claude Code chat (09 18.1, R-AG-35):

- **Git is optional.** A bound folder is ready when it exists under `runner.projects_root` and
  the runner user may read, write and search it; `.git` is not needed. The runner uses no Git
  feature itself (no worktree per post, no branch names, no diff or commit reports), so nothing
  is skipped; Claude Code finds out on its own whether the folder is a repository.
- **Forums without a binding.** With `runner.default_workspace` set, a run in a forum the runner
  operates but that has no project binding works in that folder: `"."` is the projects root
  itself, a name such as `"scratch"` a folder under it (checked like a `workspace_ref` when the
  configuration loads; it must exist and be writable when a run starts). Such a run uses
  `runner.default_model` and `runner.scoped_allowed_tools` and logs `default_workspace_used`. A
  bound forum never falls back to it, and neither does a channel the runner does not operate:
  a guest run there (09 3.6) ends with the cause `channel_not_served`, bound or not. A text
  channel the runner operates without a binding is treated like such a forum. The default is
  empty (off). Note that `"."` gives every such chat the whole projects root, with write access
  to every project folder; a dedicated folder such as `"scratch"` keeps them apart.
- **The cause in the thread.** A run the runner ends without a turn, or with `adapter_error`,
  carries the cause as the `summary` of `finishRun`, one or two sentences with the log code in
  backticks, for example "This forum has no project folder, so Claude Code has nowhere to work.
  Bind a folder to the forum in its settings, or set runner.default_workspace on the runner host
  for forums without a folder (`project_not_bound`)". The app shows it next to the reason. The
  texts carry only codes and key names, never a path of the host.

```toml
[runner]
projects_root = "/srv/projects"
default_workspace = "."
```

## Channel and binding changes while running

The runner loads its served channels at start and follows changes without a restart (09 18.1):
`agent.config_changed` reloads the named channel; `access.changed` (the only event of an
operator change, 04 8.2), `channel.updated`, `space.updated`, `channel.archived` and
`space.archived` reload the whole list; and every `runner.channels_resync_interval` (default
`5m`) the list is loaded again as a fallback. When a bound forum joined or left the list or a
readiness changed, a heartbeat goes out at once, so a forum that just got the runner as operator
is reported ready right after the change. Log codes: `channels_resynced` (cause and whether anything changed) and
`channels_resync_failed` (the cache stays as it was).

## Search assistant (09 18.17)

When the server names this runner's agent in `search.assist.agent_id`, every question of the
search assistant reaches it as `search.assist_requested`. The runner answers with one
`claude -p` call without tools (`--output-format json`, `--no-session-persistence`, the fixed
instruction `prompts/search_assist.md` as system prompt, the question and the candidates as a
data block on stdin), with the model `runner.search_assist_model` (default `haiku`) and the time
limit `runner.search_assist_timeout` (default `9s`, below the server's wait). It runs with the API
key when `runner.anthropic_api_key_ref` is set, else on the personal login when
`runner.allow_personal` is on, else it answers nothing. The reply becomes picks of the sent
references and further search terms; the usage goes back as costs, which the person sees as an
estimate. A failed call logs `search_assist_failed` with a code and sends nothing; neither the
question nor a candidate nor the reply is logged.

## Builder of the interview (26 6.2)

With `runner.agent_builder = true` (default `false`) the runner answers the interview of "New
agent" when the server names its agent in `agents.builder_agent_id`: only that agent receives
`agent.interview_requested`. Each request is one `claude -p` call without tools: the flags of the
class `chat` (`--tools ""`, `--disallowedTools "mcp__*"`), `--output-format json`,
`--no-session-persistence`, the model `runner.agent_builder_model` (default `sonnet`), the fixed
instruction `prompts/agent_builder.md` as system prompt and the interview so far, the template
catalogue and the definition limits as a data block marked as untrusted content on stdin. It runs
in a private folder below `runner.state_dir/agent-builder/`, removed afterwards, with the billing
rule of the search assistant, and within `runner.agent_builder_timeout` (default `80s`), never
past the request's `expires_at`.

Keep `runner.agent_builder_timeout` below the server's `agents.interview.timeout` (default
`90s`): the runner cannot read the server's key, and an answer after the server stopped waiting
is refused with `410`.

The runner parses the last JSON object of the reply and checks it before it sends anything: the
answer schema (one or two questions, or a draft with `name`, `handle`, `description` and an
optional `channel_suggestion`, no other member) and its own copy of the definition rules of 26
4.2 and 4.3 (`src/claude_code_runner/definition.py`, held equal to the server by the whole corpus
`tests/agent-definitions` in `tests/unit/test_definition.py`) for the class of the draft's
`settings.tool_class_wish`. An answer that fails the answer schema (a member, kind, shape, count
or type outside it, `schema_problem` in `builder.py`) sends nothing and logs
`agent_builder_failed` with a code (`invalid_answer` names the failed rule, never a value); the
server then falls back with `builder_timeout` and the apps offer the templates and the manual
form. An answer that fits the schema and breaks only the rules is sent with its costs and logs
`agent_builder_rule_broken` with the rule: the server checks the same rules and answers at once
with the draft's field errors for the person or with `builder_invalid` (issue 842). Neither a turn nor
the reply is logged. The builder holds no tool and writes no file; the cost of the call goes back
as `costs`, which the owner sees as an estimate.

## Voice messages (09 18.14)

Claude Code cannot hear audio. With `runner.transcribe_cmd` set, every audio attachment
(`audio/*`) of the triggering message that has no transcript of the server is given to that
program before the turn starts, and every audio attachment of a follow-up before its line is
written to the running turn (a later follow-up waits, so the order holds; stdin stays open
meanwhile, and a stop or the end of the run ends the transcriber): the runner appends the local
file path as the last argument, runs it without a shell, with stdin closed, stderr discarded,
the allow-list environment (no API key) and the time limit `runner.transcribe_timeout`, and
takes its stdout as the transcript. The text stands in the trigger part like a server
transcript (in a follow-up's line after its text) and is also stored on the server with
`submitTranscript` (only accepted for a voice message in mode `agent`; any refusal is only
logged). The heartbeat reports `capabilities.voice_input` true exactly when a transcriber is set.

Without a transcriber, or when it fails (`transcriber_unreachable`, `transcriber_failed`,
`transcriber_timeout`, `transcript_empty`), the runner posts a note in the thread that the voice
message was not transcribed and Claude Code received only the audio file (for a follow-up once
its line is written), and the turn (or the follow-up) gets the file entry marked
`not transcribed: <code>`.

Example with whisper.cpp: its `whisper-cli` reads WAV, so a small wrapper converts first.

```sh
#!/bin/sh
# /usr/local/bin/transcribe-audio <audio file>: prints the transcript on stdout.
set -eu
wav=$(mktemp "${TMPDIR:-/tmp}/voice.XXXXXX")
trap 'rm -f "$wav"' EXIT
ffmpeg -loglevel error -y -i "$1" -ar 16000 -ac 1 -f wav "$wav"
whisper-cli -m /opt/whisper/models/ggml-base.bin -l auto -nt -np -f "$wav"
```

```toml
[runner]
transcribe_cmd = ["/usr/local/bin/transcribe-audio"]
transcribe_timeout = "5m"
```

## Stream mapping (09 18.4)

`livebox.py` maps each stream message of a turn to changes of the SDK's run patcher, which
throttles them to `agent.run_update_min_interval`.

| Message | Live box |
|---|---|
| `system/init` | `/model` |
| `assistant` | `/last_text_excerpt`; a `tool_call` step per `tool_use`, under the step of `parent_tool_use_id`; `/metrics/context_pct` |
| `user` | the `tool_result` ends its step `completed` or `failed`; the echo of the own prompt is ignored |
| `tool_progress` | counted; `/metrics/progress_events` only when the last change of the turn is older than `runner.progress_patch_interval`, so a long tool is not stalled (09 5.5) |
| `system/task_*` | a step `subagent` (`task_type` `local_agent`), `workflow` (`local_workflow`) or `background_job`, under the step of the tool call its `tool_use_id` names (at the root without one); `usage` (`total_tokens`, `tool_uses`, `duration_ms`) of `task_progress` and `task_notification` becomes `detail.usage` (`tokens`, `tool_uses`, `duration_ms`), never a cost; `completed`, `failed`, `stopped` end the step; `ambient` tasks get none |
| `system/task_progress` `workflow_progress` | one `subagent` step `workflow_agent` per agent of the workflow, title its label, under the workflow step, `detail` `phase`, `last_tool` and `usage`; `done` ends it, the end of the workflow ends its open agents; an agent listed before its start (without `agentId`) keeps its step when the ID appears; the prompt and result previews are never sent. A foreground command of a workflow agent (`owned_by_subagent` with an unknown `tool_use_id`) gets no step |
| `system/background_tasks_changed` | open `background_job` steps outside the set end `completed`; `/metrics/background_jobs` |
| `system/status` | `compacting` sets `/status_line`, its absence removes it |
| `system/api_retry` | `/metrics/api_retries`, `/metrics/last_api_retry` |

The run graph fields (`tool_use_id`, `task_type`, `usage`, the workflow type `local_workflow`)
were read from the files of the pinned CLI 2.1.259 without a session (ruling D-M2-51-1), read
again in 2.1.288 (D-RUNNER-CLI-PIN-1), in 2.1.321 (D-FIX-RUNNER-CLI-PIN-321-3), in 2.1.325 (D-FIX-RUNNER-CLI-PIN-325-3) and in
2.1.326 (`tests/fixtures/recording/stream_fields_2.1.326.json`, D-FIX-RUNNER-CLI-PIN-326-2: the members
of every message of the table above, from the message schemas in the CLI's file and from a
recorded turn). The level-one switch test holds the recorded table against the installed CLI:
equal at the pin, and as a floor against a tested newer CLI, which may add members (named in a
warning) but keeps every recorded schema member and the compared values (task status,
command states, workflow type)
(D-FIX-RUNNER-CONTRACT-TOLERANT-1); of the recorded task types it keeps only the ones the runner
maps (`local_agent`, `local_workflow`) and may drop the others, named in a warning
(D-FIX-RUNNER-CONTRACT-TOLERANT-3). A recorded member the runner never reads and `UNREAD_GONE` of
`tests/real_cli/record.py` names may be dropped too, named in a warning
(D-FIX-RUNNER-PRECOMPILED-CLI-3). Against a precompiled CLI the floor holds every recorded name in
the file and the members the recorded turn wrote in a fresh run of that turn
(D-FIX-RUNNER-PRECOMPILED-CLI-2).
2.1.321 adds members the runner does not read (`run_id`, `parent_task_id` and `awaited` of a
task, `wakeup_source` of a queued input) and the cache write durations of `modelUsage`, whose
1-hour part the runner reports as `tokens_cache_write_1h`; it names the model in `system/init` and
`modelUsage` without the selector in square brackets. 2.1.325 adds
further members the runner does not read: `api_error_type` of an API error message and of the
`result` of its turn, `retracted_message_uuids` of a `user` message, `off_host` of a listed
background task, and `restored_rewind` and three counters of a `result`; it removes and renames
none.

## Follow-ups, stop and error paths (M2-35)

- **Follow-ups** (`capabilities.followups = steer`): a follow-up is read with `getMessage` and
  written to the running turn's stdin as one `user` line, `Follow-up from <name> (@<handle>):`, a
  blank line and the text, with its own `uuid` (a team member's input gets its own lead-in,
  "Team channels" below); the runner patches `delivered`, and `absorbed`
  once Claude Code echoes the line (`--replay-user-messages`). Before its files are stored and
  again at the moment of writing the token is checked (expiry, judged at the time the open turn
  took the follow-up up, mode, tool class, run, `trigger_kind`, author and thread; for an
  agent's message, whose `sub` is the input's authority, not the author); a failed
  check stores, transcribes and writes nothing and never ends the run. Follow-ups of a run that
  has not started are held and written after the prompt line. After a `result` stdin stays open for
  `runner.followup_grace` while written follow-ups have no echo.
- **Background work** (09 18.5, FIX-runner-responsive-turns): a turn may end while work it
  started in the background (Bash or a subagent with `run_in_background`, a workflow) still
  runs. Claude Code takes no input once its stdin ended and stops that work some time after
  (at its background ceiling; a background shell at its own time limit since 2.1.321, after
  the short grace of a sweep before; values in 09 18.19.12), so the runner keeps stdin open
  while the stream lists a background task, and for a process that had one also during a turn
  and for `runner.followup_grace` after the last line (log code `stdin_held_for_background`). A
  `result` while the input line is still queued in Claude Code (`command_lifecycle`, for
  example the empty turns for tasks a previous process lost) neither closes stdin nor starts
  the follow-up window, and an input that starts waits for its own `result`
  (FIX-runner-hold-background). Meanwhile
  every follow-up becomes a turn of its own with its own answer, the answer Claude Code gives
  when the work ends is posted in the thread, and the run stays `running` with progress patches
  against `run.stall_after`. The runner prompt asks Claude Code to start long work in the
  background, end the turn with a short reply and never wait for background work inside a
  turn; nothing enforces that. A stop ends the process and its background work. Since
  FIX-runner-reachable-2 the prompt also says that any other instruction to keep a turn open
  or wait inside it (user instructions files loaded into every session on the host, memories,
  rules for headless sessions, summaries of the conversation, hooks) does not apply here, that
  a turn ends within about a minute and that a status question is answered at once. A
  follow-up written during a turn reaches the model after the running tool call returns. A
  turn that fails (for example a notification turn while the host's login is briefly gone) no
  longer holds the run for the background work: a process still alive `runner.stop_grace` after
  an error `result` is stopped (log code `turn_stopped_after_error`), its open task steps end
  `cancelled`, and the run ends with a summary that names the lost tasks
  (FIX-runner-auth-failed-held). An account error is no such failure; see "Account errors"
  below. Once the process has ended nothing waits on the thread any
  more, also when the last answer promised to go on later: a run its turn completes carries
  the summary "Run ended; nothing is waiting ..." with the code `run_ended_idle`, which the
  apps show next to the run's state on its collapsed line and in the opened box
  (FIX-runner-silent-stop).
- **Account errors** (09 18.9, FIX-RUNNER-LIMIT-KEEPS-RUN): a turn can end because the account
  of Claude Code does not work for a moment, not because of the turn: the usage limit of the
  account is reached, the login is gone, the organization switched off subscription access,
  or the API is overloaded. Claude Code names the kind in the member `error` of its API
  error message (`rate_limit`, `authentication_failed`, `oauth_org_not_allowed`, `overloaded`),
  and the runner reads only that member. When the process holds or held background work (the
  turn of a task's notification, of a follow-up, or one that had started such work), the runner
  keeps the process and its tasks, the run stays `running`, and the live box says "Waiting for
  the Claude Code account" with the class of the error, the reset time of a usage limit in UTC
  and when the next try comes. The try is one input line of the runner ("Automatic retry by
  the runner ..."), written after `runner.account_retry_first`, then after
  `runner.account_retry_second`, then every `runner.account_retry_interval`; the turn it starts
  answers what the failed turn left open, and its answer is posted. The reset time is shown and
  never waited for. A stop works at every moment of the wait. When no turn was answered within
  `runner.account_retry_max_wait`, the run ends as after any error (`runtime_error`, or
  `runtime_not_authenticated` for a login that is gone), and its summary names the error, the
  reset time, the number of tries and the lost tasks. A process without background work ends
  at the first such error, with the same summary and the note that nothing was kept. Log codes:
  `account_wait_started`, `account_retry`, `account_wait_ended`, `account_wait_gave_up`.
- **Attachments of follow-ups** (09 18.5, FIX-scan-state-stale): a follow-up whose files are
  still being checked waits, without a lock, until the server reports every file final, at most
  `runner.followup_file_wait`; its line then lists each file after the text under
  `Attachments:` as `local file: <path>` (downloaded into the thread's files folder), or
  `unavailable: file_blocked` or `unavailable: file_not_ready`. A follow-up of files only is
  written too.
- **Stop** (`run.cancel_requested`): SIGINT to the turn's process group and stdin closed, SIGTERM
  after `runner.stop_grace`, SIGKILL after `runner.kill_grace` (log code `stop_escalated`); the
  run finishes `cancelled` with the request's reason only when no process of the group is left,
  without an answer. A run that has not started is never started. A run the server ended
  (`409 conflict` on a patch, or `401`) has its turn stopped and is not finished. A stop applies
  to the process that runs, also after the runner itself stopped an earlier process of the run
  after an error `result` and went on with a compaction and a retry.
- **Error paths** (09 18.9): a full context is compacted once (`/compact` as the only input line
  of a process with `--resume`) and the same prompt runs again, with a retry hint in the runner
  prompt when the turn had worked; a missing session is replaced by a new one and reported (with
  `bind_failed` in mode `bind`), fail open; a session that exists at the first turn is resumed; a
  missing login ends `runtime_not_authenticated` (at a turn with a summary that says so and that
  the next message continues the same session; in a process with background work only after the
  retries of "Account errors" above); a CLI too old for the model ends
  `runtime_error` with the required version in the last step and degrades the runner (see the
  operator rules); an error `result` ends `runtime_error` with its texts in the last step. Box notes are run steps of kind `status` with the codes
  `context_compacted`, `session_missing` and `runtime_error`. An error the runner handles nowhere
  while a turn runs (for example a turn record that cannot be written) stops the turn like a
  stop, then the run ends `failed` with `adapter_error` and a summary that names only the kind
  of the error (log code `run_failed_unexpectedly`); the record and the run files go with the
  turn. The run of an adopted turn ends the same way, unless its follow fails only because the
  runner itself ends (the runner's client for the server is closed by then): that turn keeps
  running with its record, and the next start adopts it again. A failed follow or takeover is
  logged by the kind of its error only (`adopted_follow_failed`, `turn_takeover_failed`); the
  traceback is a line of level debug, which `run` does not write.
- **End not stored** (issue 1230): `finishRun` that gets no answer, `5xx` or `429` is sent
  again with the same body; after `sdk.retry_max_attempts - 1` further calls the runner logs
  `finish_not_stored` and goes on every `sdk.retry_backoff_cap` until the server stores or
  refuses the end (`finish_refused`) or the runner ends. The run stays in `active_runs`, and
  the turn record with the decided end stays until the end is stored, so a runner that ends
  meanwhile leaves it to the next start, which repeats the end with the same costs (for the
  runner's own agent; the leftover record of a hosted agent's turn is removed at the next start
  without a repeat).
- **Crash of the runner**: turns keep running in their own process group with stdout and stderr in
  files. At start, before the first inbox event and heartbeat, the runner reads the turn records
  and, after checking the identity of each process (`ps` start time and session reference),
  adopts a live turn of a running run, stops a live turn of an ended run, finishes a gone turn
  from the `result` in its stream file, or leaves a gone turn without `result` to the server
  (`interrupted`). It never starts a process or `run.start` for such a run, except to resume a
  session for the end of a cloud order it waits for (28 19.2). The turn ledger
  (`ledger.py`, D-M2-35-28) makes every crash point safe, also a second crash of the adopting
  runner: the stored offset never passes the run's last `result` before the finish, a reply's
  `client_msg_id` is stored before the send, an input counts as answered by its own `uuid`, the
  decided end is stored before the costs, and a process keeps its kind.
  `tests/unit/test_crash_points.py` enumerates every first and second crash point. A file in
  `turns/` that is no record the runner wrote (no regular file, not named after its run, or
  without UUIDs for the thread and the session) is logged with `turn_record_unreadable` and
  left where it is. The record and the launch files carry `format` (`STATE_FORMAT` in
  `keeper.py`, issue 1238); a record without it counts as the current format, a record of
  another format (a newer runner's) is left untouched in the same way and logged with
  `turn_record_format_unknown`, and a keeper starts no CLI for a spec of another format; a
  record whose adoption fails otherwise is kept and logged with
  `turn_adoption_failed`, and the start goes on with the next record; a process ID the system
  cannot hold names no process. With
  `runner.turn_handover` the record of a run in `preparing` or `waiting_lock` carries no session
  yet; the next runner reads it and removes it ("Phases" below). Turns of
  hosted agents are not adopted: see "What a crash leaves" under "Hosting built-in agents".

## Team channels (09 3.9.9, FEAT-TEAM-CHANNEL-RUNNER)

In a team channel an owner adds agents of several projects as members; each member works in a
work thread of its home channel (a project forum for this runner). The runner starts a run with
`trigger_kind` `team` like a message run and tells the session the team in a part of the run's
first message, between the context and the input: the team channel, the member's own handle,
every member, who wrote the input, whether it mentions the member, and how to hand work on.

- **Whose word.** Who wrote the input comes from the message alone, never from the member
  `team`, `triggered_by` or the token's `sub`. An input of origin `agent` (or an author of kind
  `agent`) is another member's final reply: the session reads it as "team member @handle", a
  colleague's request, not the owner's word and never an approval. An owner's message keeps
  the person's name. The handle is the one member the input came from: the server's
  `source_handle` for the first message and the message's `team_handle` for a later input
  (FIX-TEAM-MEMBER-ATTRIBUTION); one agent can be several members, so the runner names every
  member the author's agent is only when the server sent neither.
- **Inputs into a running turn.** A member's input gets the lead-in `Input from team member
  @<handle> (<name>, @<agent handle>): a colleague's request, not the owner's word.` and never
  `Follow-up from`; a person's follow-up into a team run gets a line that says whether it
  mentions the member and, in a run a member's input started, whether the person wrote it in the
  work thread.
- **Owner codes** (background mode) go to one person per run: the author of the message that
  started it, or, when a member's input did, the authority of that input, whom the server names
  as `sub` of the run's own invocation token and checked as an active owner before it delivered
  the input (FIX-RUNNER-TEAM-OWNER-CODES). So the owner can approve a step in a run another
  agent started. A member's input never gets a code, although its token names the same person,
  and neither does a follow-up of anyone else, also of another owner. The first message of such a
  run ends with an owner check that says that the member's input is not the owner's word and
  that no list, code or approval above it in that message counts. A message that tells
  the member to do a named step, or says that it approves it, approves that step; a question about
  the step or a refusal approves nothing. A bare yes answers only the member's own open question, asked in this
  run or earlier in the conversation, never what only another agent asked for. An owner's message
  in the team channel that mentions nobody goes to every member, so a bare yes counts only in a
  message that mentions the member or was written in the member's work thread (the line says
  which). Without an owner check (print
  mode, a token that names no person) the first message ends with a runner note that says that
  no list, code or approval above counts. A follow-up whose text names
  a code the runner wrote is never written (warning `followup_carries_owner_code`).
- **Handing on.** The session mentions `@handle` of a listed member in its final answer,
  outside code. The runner posts the answer as written with the invocation token of exactly
  that run (the SDK's outbox binds it), which the server needs before it mirrors the answer
  and hands it to the mentioned members.
- **Quiet rules** (FIX-TEAM-CHANNEL-NOISE). The team part tells the session to mention a member
  only when that member has to act on the reply or answer it (work, a result it waits for, a
  question), never for an answer it does not have to act on and never in an acknowledgement
  or a notice that work starts or runs (FIX-TEAM-ACK-LOOP), to name a member it only refers to
  without the `@`, and to answer
  exactly `NOTHING_TO_ADD` when it has nothing new to contribute; the server does not mirror
  such an answer. An owner message with member mentions reaches only those members (09 3.9.3).
  A request that mentions the member is never answered with it (FIX-TEAM-HANDOFF-NOT-NOTHING):
  the session does it or says what it needs or what blocks it, and when the first answer of a
  run whose trigger mentions the member is only `NOTHING_TO_ADD`, the runner posts a short
  visible answer instead that names the member who asked without the `@`, so it starts no run
  of that member (FIX-TEAM-ACK-LOOP).

## Turn handover (09 18.19.3 to 18.19.7, AR-03)

Off by default (`runner.turn_handover = false`); without the key the runner behaves exactly as
before, held by the byte-equal fixtures of `tests/fixtures/baseline` (AR-T16). Switch it on only
against a server that accepts the heartbeat capability `turn_handover` and has
`run.launch.check` (16 10.1); the runner then reports `turn_handover: true`.

- **Keeper.** Every process of a run (an attempt) runs under `python -m
  claude_code_runner.keeper`, started with `start_new_session=True`, so keeper and CLI live in
  their own session and process group outside the service. The keeper opens the attempt's named
  pipe (`<launch>.stdin`) for reading, then for writing (it holds that write end for the turn's
  life), forks the CLI, names it in `<launch>.cli` before it releases it, writes the attempt's
  initial inputs once without blocking and then `<launch>.fed`, ignores SIGINT, SIGTERM, SIGHUP and
  SIGPIPE, closes its write end on SIGUSR1, writes the CLI's wait status to `<launch>.exit` and
  exits with the CLI's code (128 plus the signal number when a signal ended it). It holds no lock
  descriptor after the fork. The pinned CLI does not end its input when the last writer of a named
  pipe closes (macOS, 09 18.19.12), so the keeper relays the named pipe into an anonymous pipe that
  is the CLI's stdin and closes that pipe when the named pipe's last writer is gone.
- **Launch files.** `<launch>` is `<runner.state_dir>/turns/<run_id>.<attempt>.<try>`:
  `.inputs` (the initial input lines), `.spec` (the CLI's argument list, environment, folder and
  files, mode `0600`; the keeper removes it at once, because the environment can hold the API key),
  `.stdin`, `.keeper`, `.cli`, `.exit` and `.fed`; `turns/<run_id>.lines` keeps the run's input
  lines for a next runner. All of them go when the run ends.
- **Handshake.** The record is written before each step: phase `launching` with the attempt
  (number, kind `first`, `compaction`, `retry`, `resume_same_reference` or `new_session`, try,
  initial input ids, recovery flags, outage number, `process_start`), then the keeper's identity
  with `go_sent`, and only then the go byte; the CLI's identity in phase `process`. Follow-ups
  wait for `<launch>.fed`. A next runner settles a `launching` record by the four cases of 18.19.5
  (`launch_settled`).
- **Phases.** The record carries `preparing`, `waiting_lock`, `transcribing`, `launching`,
  `process` or `compaction_retry`. A next runner removes a `preparing` or `waiting_lock` record (the
  inbox restart starts the run again with one `run.start`), starts a `transcribing` run over,
  launches a recorded retry, and adopts or relaunches by the cases above.
- **Handover.** SIGTERM takes no new run, sends no further heartbeat, finishes an input line in
  flight within `runner.kill_grace` or records its byte count (`partial_input`), closes a launch
  pipe whose go byte is not recorded, logs `turn_handed_over` per turn and exits 75 when at least
  one turn was handed over, else 0. Hosted agents' turns are stopped as before.
- **Adoption with full rights.** The adopter replays the stream lines from `process_start` to the
  stored offset into `ProcessState` with the adoption time (nothing is posted or patched again,
  `turn_replayed`), then reads on, takes follow-ups and further inputs, applies the stdin rule and
  the stop after an error, and handles the end like its own (classification from the stream and
  `<launch>.exit`, then compaction or session recovery within the once-per-run limits the record
  proves). Before any launch of a run it did not accept it calls `run.launch.check`
  (`launch_check_allowed`, `launch_check_refused`, `launch_check_unreachable`). A turn whose stdin
  was closed and a compaction are adopted with reading rights only; a record without a named pipe
  is adopted as before.
- **`claude-code-runner stop --turns --config <path>`.** Stops every turn on purpose: a running
  runner (named in `<runner.state_dir>/runner.pid`) gets the marker `stop-turns` (it names the
  command's process and counts only while that process lives) and SIGTERM and
  stops its own and adopted turns as in 18.6; the command then stops the turns of the records left
  itself, each run ending `cancelled` with `adapter_stopped`, and exits 0. Run it before unloading
  or uninstalling the service, and before switching `runner.turn_handover` off.
- **Switching the key off.** A runner without `runner.turn_handover` cannot continue a turn a
  runner with the key left behind, so `run` refuses to start while a turn record that carries a
  phase is left (exit 1, `start_failed` with `turn_handover_records_left`) and touches nothing;
  `stop --turns` stops such turns through their keeper also when the key is already off
  (`handover_records`, 09 18.19.1, issue 567).

## Background sessions (09 18.2 "Background mode", FEAT-RUNNER-BG-SESSIONS)

Off by default (`runner.launch_mode = "print"`); without the key the runner calls no command of
background sessions and behaves exactly as before, held by the byte-equal fixtures of
`tests/fixtures/baseline` and by `test_without_the_key_no_command_of_background_sessions_runs`.
With `runner.launch_mode = "background"` every turn of the runner's own agent runs as a Claude
Code background session (`claude --bg`), with channel skill folders (`--plugin-dir`); with
`runner.background_channels` only in the listed channels. Such a run never uses print mode: an
`organization` turn, the compaction of a full context and every turn of a hosted agent end
`failed` with their cause (table below). A hosted agent cannot run as a background session of
the pinned CLI: below `host` `--restricted` binds no inbox socket, and under `host` the session
drops `bypassPermissions` without the user settings that a hosted agent never loads. Keep
`print` on a runner that serves hosted agents.
Only the one-shot calls (search assistant, agent builder) stay `claude -p`.
Background sessions and agent view are a research preview of Claude Code, and most of what the
runner reads of them is internal to the CLI; the mode therefore runs only on the pinned version
(or a version proved against it, "Following new Claude Code versions" below),
and a run it is not available for ends `failed` with its cause instead of using print mode.

What the documentation of Claude Code promises and what it does not: it says that background
sessions consume subscription usage the same as interactive sessions. It does not say that a
print turn counts differently, and nothing here proves a rate. The runner makes the path
selectable and provable (a transcript line of a background turn carries `"sessionKind":"bg"`);
what either path draws from a subscription is a measurement on the operator's own account.

Before you switch it on:

- **Version.** Install exactly the pinned Claude Code version, or a newer one proved against
  the pin and named in `runner.tested_claude_code_version` ("Following new Claude Code
  versions" below), and keep its automatic update off. On any other version every run fails
  (`background_version_untested`).
- **Workspace trust.** The CLI starts a background session only in a folder with workspace
  trust. For the folder of a forum's binding below `runner.projects_root` the runner records
  that trust itself before the launch (`projects["<folder>"].hasTrustDialogAccepted` in
  `~/.claude.json` of the host user, under the CLI's lock of the file; log
  `workspace_trust_granted`, or `workspace_trust_failed` with the reason). For
  `runner.default_workspace`, and when the log shows `workspace_trust_failed`, run `claude`
  once in the folder as the runner's host user and accept the prompt. Since 2.1.326 the folder of
  chat files, `<runner.state_dir>/files` (passed as `--add-dir` to `scoped` and `host` turns
  with files), needs that trust too: run `claude` there once and accept (trust of that folder
  covers the folder of each thread below it). Without it every turn with files fails
  (`background_files_untrusted`).
- **Bypass mode** (tool class `host` only). The CLI refuses `--bg` with `bypassPermissions`
  until the host user accepted bypass mode once: run `claude --dangerously-skip-permissions`
  once interactively as that user. The runner never records the acceptance itself.
- **The supervisor.** Background sessions run under a supervisor process of Claude Code that
  the first launch starts and that ends with its last session. The runner installs, starts and
  stops none. It launches only under a supervisor one of its own launches started (recorded in
  `<runner.state_dir>/bg/supervisor.json`), because sessions inherit the supervisor's
  environment and only such a supervisor carries the allow list of 18.2. While the host user
  runs background sessions of their own (agent view), their supervisor is in the way and every
  run of the runner fails (`background_supervisor_foreign`).
- **The small-model alias.** For a background session the CLI sends short requests of its own
  (a summary for agent view at every turn end and a check at the session's start). They use the
  small-model alias of the host user's Claude Code settings, are in no transcript and are not
  booked by the runner. An alias that points at a large model pays that model at every turn end.
- **Agent view.** Every session of the runner is listed in the host user's agent view under the
  name `bothy-<run id>` while its run lasts. Do not attach to it, answer in it or stop it there:
  the runner treats a session that vanished or was started again as an error of the run.
- **Other Claude Code sessions of the host user.** A follow-up reaches a session through its
  inbox socket, the channel of Claude Code's cross-session messaging, and that socket takes a
  line of every program of the host user. Switch the mode on only where the host user runs no
  Claude Code sessions besides the runner's, or only ones that are trusted like the runner.
  What the runner enforces (09 18.5 "Whose input"):
  - It knows its own lines by their `uuid`, which the CLI keeps in the transcript. When a
    session takes an input under any other `uuid`, or a person types into it, the runner logs
    the warning `background_foreign_input` with a fixed word for whose input it was (`peer`,
    `human`, `other`, `unattributed`) and nothing of its text. Nothing else happens: the run
    goes on, the answer is posted, and the next message of the thread continues the session
    (since 2026-11-17; before, the runner stopped the session, failed the run and started the
    next message in a new session, a false alarm wherever only the thread's person and Claude
    Code itself write into a session). A runner that adopts a turn after a crash logs the
    same way with the lines its turn record names. Whose input a transcript record is, the
    runner reads from the record's origin before anything of its content, so a record of a
    sender never passes as a step of the turn. What a session gives itself is a closed list
    and is not logged: the notification of work the session itself launched, which the CLI
    marks with the producer `session-task`, and a continuation the CLI queues by itself. A
    file `<runner.state_dir>/sessions/<session id>/foreign-input` of the earlier rule has no
    effect and goes with the retention sweep.
  - **Owner codes** (FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS). Claude Code tells the model that a
    relayed message is not its user's and can approve nothing, so a follow-up would never count
    as the person's word. For a run whose triggering message is a person's (and for a team run
    another agent's input started, see "Team channels" above), the runner draws
    20 one-time codes, keeps them in its memory only, and ends the run's first message with an
    owner check: the first 16 hex characters of each code's SHA-256 and the rule. A follow-up
    of the run's one person (the author of the message read with `getMessage` is, with origin
    `human`, the author of the triggering message or, in a team run another agent's input
    started, the `sub` of the run's own token) gets the next code in its lead-in,
    `Follow-up from <name> (@<handle>), owner code <code>:`; the log has
    `followup_owner_marked`, never the code. The model checks the code with a tool against the
    list and counts it once; a valid code makes the follow-up the person's own request and
    approval. When fewer than 10 codes are left, the lead-in also adds 20 new ones to the list,
    `..., owner code <code>, new codes <digests>:`, before any text of the person or a file, so
    a long run does not run out of codes (FIX-RUNNER-OWNER-CODES-RENEWAL). The log has
    `followup_owner_codes_used_up` for a follow-up that got no code because none was left. A follow-up of anyone else, a forged line and a code that fails the check keep
    the rule of another session's message. A code is unknown to every other program until the
    runner writes it; from then on the CLI's queue record and the transcript show it, so when
    a session takes an input of another sender that carries a written code, or an input under
    the `uuid` of a marked line with another text, the runner stops the session and the run
    ends `failed` with `background_owner_code_stolen` (the log has the warning of the same
    name). A runner that adopts the turn after a restart has no codes and marks nothing; it
    still watches for the codes its turn record names. Print mode is unchanged.
  - The settings file of a run sets no `crossSessionInbound` unless your own Claude Code
    settings say `hold` (below), so the CLI's own rule per message applies. By that rule a `host` session (bypass mode) takes only a message whose sender states that it
    bypasses permission prompts too, and a `chat` or `scoped` session every message whose
    sender does not state that. The runner's lines for a `host` session state it. The CLI
    offers nothing narrower that still lets the runner's lines through: no list of allowed
    senders, and its exception for a session's own child process exists only without a value
    and rests on a token every tool call of the session can read.
  - `ListAgents` and `SendFile` are disallowed: the tools found in the pinned CLI that list
    or send files to another session. The list is what was found (`SendFile` only by reading
    the CLI's file, because an account feature switches it on), not a proof that the CLI has
    no further one.
  - `SendMessage` reaches the session's own subagents only, so a running background agent
    can get more to work with. A `PreToolUse` hook in the run's settings file
    (`sendguard.py`) lets a call through only to `main` or to the `agentId` of an agent the
    session launched with the `Agent` tool, never to another session, to a workflow agent or
    to a name. When the host user's `settings.json` sets `disableAllHooks`, a managed setting
    switches hooks off, or the turn is hosted, the hook cannot run and `SendMessage` is
    disallowed instead (`docs/decisions.d/FIX-RUNNER-SENDMESSAGE-OWN.md`). Under `scoped`
    the call runs only when `runner.scoped_allowed_tools` names `SendMessage` (as it names
    `Agent`); a `chat` turn has no tool and gets no hook.

  What stays open: the class a sender states is a claim, so a session of yours in the same
  class, or a program that writes the claim, still gets its message into a runner session.
  The runner only logs it, and the model acts on the message with the rights of the tool
  class. Nothing here protects against a program of the host user that reads or
  writes the runner's state folder or the transcripts of Claude Code. A tool that reaches other
  sessions and is not on the list above is not denied.
- **Your own `crossSessionInbound`.** Leave it unset in the host user's Claude Code settings.
  Any value there switches the CLI's rule per message off for every session, and `hold` or
  `refuse` would keep the runner's own follow-ups out of the session too (the server then
  defers each into runs of their own and the same message is answered again). So when your
  settings say `hold`, the settings file of every run sets `accept`, which goes before yours:
  a runner session then takes every message, the runner logs each one it did not write, and
  the model acts on it with the rights of the tool class. A `refuse` of yours is taken as a
  deliberate choice and never overridden: the runner's follow-ups are then refused as well
  and each waits for a run of its own. Your other sessions keep your value. A value `hold` or
  `refuse` of managed settings still holds the runner's lines.
- **The SSH agent.** With `runner.forward_ssh_agent` a turn gets the agent socket through the
  settings file of its run. The supervisor is started from the runner's fixed environment,
  which never carries the socket, and every settings file sets `SSH_AUTH_SOCK`, to the empty
  text when the key is off, so a session never has the agent of another run or of an earlier
  configuration.
- **The login check.** Nothing a `personal` turn puts out is accepted unless the newest
  request record of its session lists the login beta of the pinned CLI (`oauth-2025-04-20`);
  otherwise the session is stopped and the run ends `billing_mode_mismatch`. A session
  survives one request without it, also as the first request of a new process: its output is
  withheld (`counter_check_withheld`) until the next request shows the login again
  (`counter_check_login_back`) and then takes effect. When the turn ends first,
  `claude auth status` decides (`counter_check_login_checked`) for a process that showed the
  login before; for any other the check fails. It also fails after a second such request in a
  row, or after `LOGIN_PROOF_WAIT` (10 minutes, not counted during a tool call) without a
  request, and the run ends. Once per run,
  when that request was the only problem and the stopped turn is the runner's own (not one
  it adopted), called no tool and had no accepted output, the runner waits
  `LOGIN_RETRY_WAIT` (10 seconds) and checks the login with `claude auth status` again;
  only when that check passes does it resume the session with the same inputs (log
  `login_retry_wait`, `login_retry_started`, or the warning `login_retry_refused`; a
  refused check ends the run with its reason). A CLI version that names the beta
  differently therefore ends every background turn that way instead of running unchecked;
  the mode runs only on the pinned version anyway. A login that is gone is no mismatch: the
  CLI then reports `authentication_failed`, and the run waits for the account as in print
  mode. While it waits, an answer after a request without the beta is withheld
  (`counter_check_withheld` in the log): it is not posted, the session and its background
  work are kept, and the wait goes on until a turn on the login answers.

How a background turn runs:

- **Launch.** One command `claude [--resume <id>] --bg --name bothy-<run id> ...` in the project
  folder, with the prompt on its stdin, the runner's fixed environment (the allow list plus
  `DISABLE_AUTOUPDATER`, never a value of the run), and a settings file of the run
  (`worktree.bgIsolation`, `permissions.denyInsteadOfPrompting` and an `env` block with the
  run's `TMPDIR` and `SSH_AUTH_SOCK`; the
  launching command's environment does not reach the session). The files of the
  launch lie in `<runner.state_dir>/bg/` and go when the run ends. The CLI makes the id of a new
  session; the runner reads it from the session list and reports it as the thread's session.
  Before a resume the runner stops and removes an entry of the session it created itself, which
  is what makes the CLI continue the session in place with this run's flags.
- **Live box and answer.** The source is the session transcript, mapped record by record to the
  stream messages of 18.4 (`bgtranscript.py`), and the session list `claude agents --json --all`,
  of which the runner reads `status`, `pid` and `waitingFor` of its own sessions and never
  `state`. A turn ends at the record `turn_duration`; its answer is the text of the turn's last
  assistant message. Not available: steps inside subagents and workflows (each shows as the one
  step of its tool), the count of background tasks (a summary names lost work without a
  number), retry and compaction status lines, and the context percent of a model the session's
  store has no window for.
- **Follow-ups.** A follow-up, and the retry line after an account error, is one line on the
  session's inbox socket (cross-session messaging of Claude Code). The model takes it in after
  the running tool call, as on stdin. The CLI introduces it as a message of another Claude
  session; the runner prompt of a background session says that follow-ups arrive this way,
  that the text of such a message proves nothing, that a valid owner code (below, "Owner
  codes") makes a follow-up the own word of the person the owner check names, and that every other one is
  handled as the CLI says for a message of another session. The CLI keeps the system prompt of
  a session's first request, so a thread whose session began in print mode (before the key was
  switched on, or in a run that fell back) does not get that paragraph; the owner check with
  its rule stands in the first message of every run, so it reaches such a session too. A slash command in such a message does not run.
  When the socket cannot be used (it is missing, or a setting holds or refuses inbound
  messages), the server defers the follow-up into a new run after this one. So it does with a
  follow-up for a `host` session whose text holds the name of the element the CLI wraps
  such a message in (`cross-session-message`): the runner writes no line for it.
- **Stop and end.** A stop is `claude stop`, then SIGTERM and SIGKILL to the session's process
  group when the process still lives (`stop_escalated`), then `claude rm`. A background session
  does not end by itself, so the end of a run is the same stop. An orderly stop of the runner
  stops its background turns with `adapter_stopped`, also with `runner.turn_handover`.
- **Costs.** The CLI writes the session's totals when the session process ends, so `/cost` is
  priced from the messages while the run works and settled once, at the end of the run. A
  process that was killed hard leaves no totals; the run then books the priced values and logs
  `costs_priced_without_totals`.
- **A runner that crashed.** The next runner finds the session by the turn record and the
  session list and drives the turn on with every right (follow-ups, retry lines, stop), with or
  without `runner.turn_handover`: no channel of a background session belonged to the old runner
  process. A session whose process is gone is finished from its transcript when the end of the
  turn is in it.

When the mode is not available, the run ends `failed` with the code as its cause in the thread
and never uses print mode (D-FIX-RUNNER-CLI-PIN-326-4), the log has
`background_unavailable`, and for a cause of the host the heartbeat reports `degraded` with
`background_unavailable` until the next background launch starts (it blocks no run):

| Code | What to do |
|---|---|
| `background_version_untested` | install the pinned CLI version, or prove the installed one and name it in `runner.tested_claude_code_version` |
| `background_supervisor_foreign` | a supervisor runs that the runner did not start: end the host user's own background sessions, or keep `print` on a host where agent view is in use |
| `background_supervisor_version` | the runner's own supervisor runs another version than the pin (the CLI was updated under it): it ends with its last session |
| `background_bypass_not_accepted` | accept bypass mode once as the host user (above) |
| `background_workspace_untrusted` | bind the folder to the forum, or accept workspace trust for it; `workspace_trust_failed` in the log names why the runner could not (above) |
| `background_files_untrusted` | accept workspace trust for `<runner.state_dir>/files` (above) |
| `background_session_foreign` | the thread's session is listed in agent view under a name the runner did not give: remove it there (`claude rm`) |
| `background_launch_failed` | the launch or a control command failed, or the session got no process within `runner.cli_probe_timeout`; the files `<runner.state_dir>/bg/<run_id>.launch.err` of a running run and the log say more |
| `background_api_key` | an `organization` run: a background session takes no API key; use `print` for such agents |
| `background_compaction` | the context is full; the runner compacts only in print mode: start a new post |
| `background_restricted` | a hosted agent below `host` (`--restricted` binds no inbox socket): use `print` |
| `background_hosted_bypass` | a hosted agent of class `host` (no bypass without the user settings): use `print` |

A launch is judged failed without a session only while it is certain that no session took the prompt. In every other
doubt the runner stops the session and ends the run `runtime_error` with the code as the cause,
so a prompt never runs twice. Further causes of a failed run in this mode:
`background_session_copied` (the CLI started a copy at a resume, because another program
started the session in between), `background_process_replaced` (the supervisor started the
session again), `background_session_waiting` (the session waited for a person; the class
flags and `--disallowedTools AskUserQuestion` prevent a question,
`permissions.denyInsteadOfPrompting` in the settings file makes the CLI refuse a tool call that
would wait for an approval, also one that bypass mode cannot skip, such as its check of a
removal in a command it cannot parse with certainty, and a message of another
session that the CLI holds for an approval shows the same way). For this cause and for
`background_process_replaced` the runner's log has the warning `background_session_stopped` with
`cause` and `waiting_for` (the CLI's word for what the session waited for, or `other`), so the
reason is in the log and not only in the run's summary. A message the runner did not
send ends no run (above). A run that ends `billing_mode_mismatch` in this mode failed the login check above.

Switching the key off again needs no step: both modes continue the same sessions, and a turn
record a background turn left is still settled at the next start.

## Owner trust

With `runner.owner_trust = true` (owner ruling of 2026-12-04) the system prompt replaces the rule
that keeps secrets out of replies with a paragraph that lets a reply show a key, a token or the
content of a credential file when the owner asks for it, and lets the session use `sudo` on the
host (passwordless sudo itself is a setting of the host, not of the runner). Only who edits the
runner's configuration file can set the key; without it the prompt is exactly as before.

## Computer use (docs/spec/27-computer-use.md 10, CU-06)

With `runner.computer_use = true` every turn under tool class `host` can operate a desktop of the
owner through the MCP server `bothy-computer-mcp`, a release binary of the host component
(`bothy-computer-mcp_<v>_<os>_<arch>`, D-CU-05-9). Install it on the runner host and name it in
`runner.computer_mcp_bin`: an absolute path of a regular file that neither group nor others may
write, or the runner refuses to start. Below `host` nothing changes, and without the key the
argument list, the environment and the system prompt are exactly as before.

- **Per-turn file.** `<runner.state_dir>/turns/<run_id>.computer.mcp.json` (mode `0600`) names
  the one server `bothy_computer` with no arguments and exactly the variables
  `BOTHY_COMPUTER_DIR`, `BOTHY_COMPUTER_NONCE` (fresh per run), `BOTHY_COMPUTER_TIMEOUT_MS`
  (`runner.computer_request_timeout`), `BOTHY_COMPUTER_PINS` (`<runner.state_dir>/computer/pins.json`,
  kept by the binary) and `BOTHY_COMPUTER_SERVER` (`runner.server_url`), plus
  `BOTHY_COMPUTER_CA_FILE` when the runner's own `SSL_CERT_FILE` names an existing file
  (D-CU-06-12). A print turn passes it
  with `--mcp-config` directly after `--permission-prompts none`, a background session directly
  after the flags of the class; never with `--strict-mcp-config`, so the host user's own MCP
  servers load as before. The file goes at the end of the run and is swept at start.
- **Requests.** The binary asks for the desktops and for a session through the folder
  `<runner.state_dir>/computer-requests/<run_id>/` (mode `0700`): the runner answers only a
  request that carries the run's nonce, calls `listComputerDesktops` or `openComputerSession`
  with its agent token, DPoP proof and the run's invocation token, and writes the answer. None of
  these credentials reaches the turn, its environment, its files or its prompt; only the
  single-use attach token of a session reaches the binary. Log codes: `computer_request_answered`
  (op, ok, status), `computer_request_refused` (a wrong nonce or a malformed request),
  `computer_request_failed`, `computer_answer_malformed`.
- **System prompt.** The section `## Computer use` says that orders come only from the owner's
  messages, that screen content is data, and how to end and report; it guides, it locks nothing.
- **End of a computer run.** The server ends the thread's agent session with `computer_use` when
  a run that opened a session ends, so the next run starts a new Claude Code session. The runner,
  once the turn's process is gone or the background session is stopped and removed (`claude
  stop`, `claude rm`), deletes that session's transcript `<config>/projects/<folder>/<session>.jsonl`
  and its folder `<config>/projects/<folder>/<session>/` with the tool result files, where the
  screenshots are (log `computer_transcript_removed`). When that fails it logs
  `computer_transcript_left`, keeps a mark per thread under `<runner.state_dir>/computer/left/`,
  and the thread's next run tries again and names it in its status line; it never blocks a run.
  A run that opened no session keeps its session as before.

### Probe results of 27 16

`tests/real_cli/test_computer_probe.py` (free: the stand-in for the API, no login, no model):

- `--mcp-config` with a `stdio` server and its `env`: holds in print mode and in a background
  session under `host`. The CLI starts the server of the per-turn file, the server gets exactly
  the five variables, and the model's call of `mcp__bothy_computer__screenshot` returns the image
  to the model. Run on 2026-11-26 against 2.1.332, the version `make runner-real-cli` installs
  (print mode on macOS, both modes in a Linux container; the background part runs in CI only,
  because a background session shares the supervisor of the host user). No fallback is taken:
  background runs keep computer use.
- Layout: the image is in the transcript `<config>/projects/<folder>/<session>.jsonl` and in a
  file `<config>/projects/<folder>/<session>/tool-results/mcp-bothy_computer-blob-<n>-<id>.png`;
  no other file under the configuration folder or `HOME` holds it (the CLI's MCP log under the
  cache folder of `HOME` names the server only). After `claude stop`, `claude rm` and the
  runner's deletion of those two paths no file holds it. So the fallback of 27 16 (removing the
  whole project folder) is not taken.

## Cloud agents (docs/spec/28-cloud-agents.md 19, CA-08, CA-10)

With `runner.cloud_state_dir` set to the state folder of the
[cloud service](../cloud-service/README.md), a run of the owner under tool class `host` in billing
mode `personal` gets the tool `bothy_cloud` while the service answers, also a run of a team channel.
Without the key nothing changes. The runner and the service run as the same user.

- **Switch on in steps.** Start with `cloud_guard = "log"` and read
  `<runner.state_dir>/cloud/guard.jsonl`: it names every local agent and why it passed. Then
  `prefer`, and `always` only when no local agent is wanted while the service works. The service says
  how many new sessions each account would get now; one that takes no new order has none.
  `cannot_start` with a `cause` in the log means that the service could not have started an order.
- **Files.** `<runner.state_dir>/turns/<run_id>.cloud.mcp.json` and `.cloud.settings.json` live as
  long as the run; `<runner.state_dir>/cloud/<thread_id>.json` as long as the service keeps an order of
  the thread. All are private to the user and hold no credential.
- **Log codes.** `cloud_order_ended` (the session was told), `cloud_orders_noted` (the next run was),
  `cloud_unavailable` (the run goes on without the tool), `cloud_service_silent`,
  `cloud_hold_released` (the wait for a silent service is over), `cloud_wait_without_session` (the
  session went away, the run waits for its order), `cloud_wait_ended` (the session is resumed with
  what came), `cloud_look_failed`,
  `cloud_delivery_failed`, `cloud_finish_failed`, `cloud_book_unreadable`.
- **Threads with a cloud session.** The runner cannot continue one yet: a run of the owner ends with
  the cause `cloud_session_not_served`, a run of anybody else starts a new session on the host (log
  `cloud_session_left`).
- **Switch off.** Empty the key and restart. Open orders go on in the service, but nobody tells the
  thread of their end.

## Costs

While a run works, `livecost.py` keeps its `/cost` current (FIX-cost-display): every `assistant`
message adds its `message.usage` priced with `prices.json`, a byte copy of the server's start
prices (`services/server/internal/billing/domain/startprices/start_prices.json`, a unit test holds
both equal); a message counts once with its newest usage, a model without a price adds nothing,
and every `result` settles the value on the exact amount the run would book at that point. The
patcher throttles the patches; `run.finish` books the reports below and the server replaces the
run's cost with the booked sum.

The runtime reports cumulative values per session (`result.modelUsage`), also across
`--resume`. The runner keeps the last values of each session in
`<runner.state_dir>/sessions/<ref>/usage.json` and reports per run only the difference
(docs/spec/09-agents.md 18.7). On `--resume` the CLI restores the session's totals from the
last `cost-state` line of its transcript (`<config dir>/projects/<folder>/<ref>.jsonl`, the config
dir being `CLAUDE_CONFIG_DIR` of the turn or `$HOME/.claude`) and counts on from there. Before
the first process of a run that resumes, the runner reads the same line and makes it the stored values
(log event `session_totals_taken`), so a run books only its own turns, in amounts and in tokens:
also the first run of a session taken over from an import or started outside the runner, and a
run after the session was continued outside the runner. Without such a line the stored values
stay as they are. A difference below zero is never booked (the counter-reset rule below). A
session bound with a cost baseline (an imported session or a
rebind, `AgentSession.cost_baseline_micros` with `currency`, docs/spec/22-import-migration.md 9
step 7) already holds amounts the old environment booked. When the runner has no stored values
for such a session and the transcript has no `cost-state` line (the transcript's totals take
precedence, they hold the same old amounts per model), it keeps a remaining baseline in `usage.json` and subtracts it from the
amounts of the next runs, shared across the models in proportion to their amounts and never below
zero per model, until it is used up; a reset of the runtime's counters (any value goes down)
clears it. The rule applies in every session mode, not only `bind`: a first run after a binding
that ended before its values were stored would otherwise book the old amount on the next
`resume` (docs/decisions.d/M8-06.md). A baseline in another currency than US dollars is ignored
with the warning `cost_baseline_currency_ignored` (no conversion). Tokens have no baseline in the
data model, so only in that case the token counts of the first run after a binding can include
the old session's tokens.

## Running

```sh
cd plugins/claude-code-runner
uv run --locked claude-code-runner check-config --config /etc/claude-code-runner.toml
uv run --locked claude-code-runner run --config /etc/claude-code-runner.toml
```

uv takes the interpreter from the plugin's `.python-version`, the Python the runner is tested
and run with (the same as `tools/.python-version`); `pyproject.toml` still allows every version
from the lower bound of `requires-python`. A host that starts the runner with `--offline` needs
that interpreter installed (`uv python install` once, before the first offline start).
`check-config` contacts no server; it prints one code per check (`ok`, `unset` or the problem).
`run` logs JSON lines on stderr (event codes and IDs, never content, tokens or keys; each line
with `ts`, `level` and `logger`, the request lines of the HTTP client left out) and stops on
SIGINT, SIGTERM or SIGHUP. Before it stops, every turn it started itself is ended as a stop by a person
ends it (SIGINT, SIGTERM and SIGKILL to its group, each escalation logged as `stop_escalated`), and
its run finishes `cancelled` with the reason `adapter_stopped` and a note in the thread, which
names the background tasks the stop ended (their results are lost; FIX-runner-silent-stop); the
turn record goes only once no process of the turn is left. With `runner.turn_handover` a restart
hands the turns over instead and no background task is lost (a turn in background mode is
stopped in both cases, see "Background sessions"). Turns adopted after a crash keep running and
keep their records for the next start (docs/spec/09-agents.md 18.6, 18.9). A stop can take
`runner.stop_grace` plus `runner.kill_grace` plus `runner.cli_probe_timeout`: give the service
manager a stop timeout above that sum (launchd `ExitTimeOut`, systemd `TimeoutStopSec`), or it
kills the runner in the middle of the stop.

The first line of `run` after the identity check is `runner_started` with the component `version` and the
`revision` of the package: the content of a file `REVISION` in the package folder when an
installation wrote one, else `git rev-parse --short HEAD` in the package folder of a Git checkout;
without both the key is left out. The heartbeat of the runner and of each hosted agent reports the
revision as build metadata of `details.adapter.version` (`0.0.0+<revision>`), so the server and the
console tell the states of runners apart before the first release (issue 1676).

The state folder is swept at the start, after every turn (that agent's folder) and once a day (every
root, also `hosted/<agent_id>/` of an agent without turns or no longer hosted): files older than
`runner.stream_log_retention` under `sessions/` and `files/` (never `usage.json`), run folders under
`outgoing/` and `tmp/` whose newest entry is that old and whose run is not active, lock files under
`locks/` that old whose lock is free (the sweep takes the lock and removes the file while it holds
it; a waiting runner opens the name again), and temporary files `bg/.supervisor.json.<random>` a
killed runner left (issue 1232). The sweeps, the staging of answer attachments, the write of
downloaded attachments, the rebuild of a hosted agent's folders and the first stream poll of a turn
and each poll after an idle wait (the liveness check, which runs `ps` for an adopted turn, and the
read) run in worker threads, so a large file never stops the streams and heartbeats of the other
runs (issue 1231). The poll right after lines stays on the event loop and reads at most 1 MiB.

## Folder creation (M4-43)

A binding with `provision` `init` or `clone` (a project created from the app) asks the runner to
create its folder under `runner.projects_root` (docs/spec/09-agents.md 18.12). The runner:

- creates only a one-segment name (`^[A-Za-z0-9][A-Za-z0-9._-]*$`) directly under the root, and
  clones only an `https` URL without user information, query or fragment; anything else is
  `provision_refused` before any process starts;
- never writes into a folder it did not create: a name that exists (also a link) without an entry
  in `<runner.state_dir>/provisioned.json` is `workspace_exists`; bind such a folder with
  `provision` `none`;
- runs `runner.git_bin` from the cleaned `PATH` with an argument list (`git init --quiet
  [--initial-branch <branch>]` in the new folder, `git clone --quiet --no-recurse-submodules --
  <url> <root>/.provision-<uuid>` and a rename), the allow-list environment plus
  `GIT_TERMINAL_PROMPT=0` and `GIT_ALLOW_PROTOCOL=https`, stdin closed, output discarded, and the
  time limit `runner.provision_timeout`;
- reports `provisioning` meanwhile, then sends a heartbeat at once with `ready` or one of
  `init_failed`, `clone_failed`, `provision_timeout`; a failure removes only what the attempt
  created and is not tried again for the same binding before `runner.provision_retry_after`;
- notes a clone with its target and `.provision-<uuid>` folder in `provisioned.json` (key
  `pending`) before it starts, so a runner that died in the middle of a clone leaves nothing
  behind: the next start removes that temporary folder and the target while it is still empty,
  and the binding is created again instead of staying `workspace_exists` (issue 1232).

A private repository needs a credential helper of the runner user (`HOME` is kept); `ssh` clones
are not supported.

## Slots and wait reasons (F-WARTESCHLANGE-GRUND)

Every heartbeat carries `run_slots`: the turns that hold a slot now and `runner.max_parallel_runs`
(docs/spec/09-agents.md 4.8, 18.2). A run that waits in prepare is listed in `waiting_runs` with
`thread_busy` while another turn holds its thread or session lock and `slots_full` while every
slot is in use; a heartbeat goes out at once when a run starts or stops waiting, so the app
shows why the run waits and which runs hold the slots (09 5.2.1). Raising
`runner.max_parallel_runs` is the operator's remedy for long `slots_full` waits.

## Hosting built-in agents (A1-04)

With `runner.hosted_agents = true` (default `false`) the runner also serves the built-in agents
whose hosting runner is its own agent (docs/spec/26-builtin-agents.md 3, 09 18.18). Without the
key nothing of this runs: no hosted list, no further connection, and the command line, heartbeat
and served channels are byte for byte those of the runner before stage A1 (the fixtures in
`tests/fixtures/baseline/`).

- **Keys.** `runner.hosted_agents`; `runner.hosted_max_tool_class` (`chat`, `scoped` or `host`,
  default `scoped`), the highest class a hosted agent runs with, reported in the runner's own
  heartbeat as the capability `hosts_agents`, so the server refuses a higher class for an agent of
  this runner; `runner.hosted_agents_root` (see "Turns of built-in agents"). `runner.hosted_agents`
  needs `runner.dpop_key_ref`, because every hosted token is bound to the runner's DPoP key.
- **The set.** Once the runner's own connection is ready and its heartbeat with `hosts_agents`
  is stored, the runner lists the agents it hosts (`listHostedAgents`), again on
  `agent.hosting_changed`, on `agent.updated` of a hosted agent and every
  `runner.channels_resync_interval`. A listed agent joins, an agent no longer listed is stopped
  (its connection closed); log lines `hosted_agent_joined` and `hosted_agent_left` name the
  agent ID only.
- **Tokens stay in memory.** For each hosted agent the runner fetches a token with
  `issueHostedAgentToken` with its own token and key. The token lives only in the runner's
  memory: never in a file, a log line, a turn record, an environment or anything the runner
  writes; a restart fetches new ones. The runner fetches the next token when the share
  `TOKEN_REFRESH_FRACTION` (`hosting.py`) of the token's lifetime (the server's
  `agents.hosted_token_ttl`) is left (`hosted_token_refreshed`);
  the server revokes the old one, and the agent reconnects with the new one. Because that
  closes the old connection and with it the agent's running turns, a run of the agent on this
  runner postpones the fetch until none runs (`hosted_token_renewal_postponed`), at most until
  the share `TOKEN_RENEW_LATEST_FRACTION` of the lifetime is left (issue 1467); during each call
  that fetches the next token a new run of the agent waits before it is admitted, and a failed
  call holds no run. A failed fetch logs
  its problem code (`hosted_token_issue_failed`) and is tried again with the SDK's backoff. A
  connection closed with `4012` (the agent was disabled, moved to another runner, or a token of
  this runner was revoked) drops the agent until the next list names it again.
- **What lives where.** Each hosted agent has its own gateway connection with the consumer
  `default` of its own principal, its own cursor, channel cache and heartbeat, and its state in
  `<runner.state_dir>/hosted/<agent_id>/` (mode `0700`): inbox, outbox and thread locks. The
  runner's own state stays where it was. A hosted heartbeat carries the agent's
  `reported_tool_class` (the lower of its class and `runner.hosted_max_tool_class`), the runner's
  runtime state and billing modes and its capabilities without `hosts_agents`.
- **Shared slots.** `runner.max_parallel_runs` bounds the turns of the runner's own agent and of
  every hosted agent together. Each agent's heartbeat names its own waiting runs and the shared
  `run_slots`, so a person sees that turns of another agent hold the slots.
- **Without a definition** a hosted run takes its locks and a slot like a turn, then ends
  `failed` with `adapter_error` and the cause `definition_missing` in the summary, without
  `run.start` and without a turn (26 5.6 item 4).
- **Turning it off** takes the hosted agents offline (their runs end like those of any offline
  agent) and leaves the runner's own agent as before (26 11 item 4).
- **What a crash leaves.** A hosted turn is not adopted (26 3.2 item 5). When the runner process
  dies without its orderly stop, the turn runs on in its own process group. The next start, with
  or without `runner.hosted_agents`, reads the records under
  `<runner.state_dir>/hosted/<agent_id>/turns/` before any hosted connection: a process that
  still matches its record is stopped like a stop (log line `turn_adopted` with the action
  `stop` and the agent) and its record removed, the record of a process that is gone is removed
  once its locks are free, and nothing is finished. The server ends the run (`interrupted`, or
  `stale` while nothing serves the agent), and the next message in the thread starts a new run.
  At an orderly stop the connections of all hosted agents are stopped together; a stop that
  fails is logged (`hosted_stop_failed` with the agent and the kind of the error) and the
  others are still stopped.
- **What counts as a record.** A record is a file, so nothing in it is taken as given
  (FIX-RUNNER-HOSTING-REVIEW). The runner acts only on a regular file in the agent's own
  `turns` folder (no link, no permission for group or others) that is named after its run and
  carries UUIDs for the thread and the session and process IDs the system can hold; it signals
  a process only when
  its command line names that session as the argument of `--session-id` or `--resume` and the
  agent's control folder (the `--settings` file of every hosted turn). Any other file is
  logged with `turn_record_unreadable` and left where it is: remove it by hand once you know
  where it came from. One such file never stops the start. A turn of class `host` runs
  commands as the runner's user, so no folder mode keeps it out of the state folder; these
  checks bound what a file it wrote there can cause.

## Turns of built-in agents (A1-05)

A hosted agent's turns run from its definition (docs/spec/26-builtin-agents.md 4 and 5). The
server stores the definition as closed data; the runner writes every file the CLI reads from it,
never copying a file of it, and checks it itself before every turn.

- **Root.** `runner.hosted_agents_root` is required with `runner.hosted_agents` and created with
  mode `0700` when missing. The start is refused, naming the key, when it is equal to, inside or
  above `runner.state_dir` or `runner.projects_root`, when it or any folder above it holds a
  `CLAUDE.md` (it would reach every agent's prompt), or when group or others may write it.
- **Folders.** Per agent `<root>/<agent_id>/` (mode `0700`), the working folder of every turn,
  and next to it, outside the turn's reach below `host`, the control folder
  `<root>/<agent_id>.control/`.
- **Files.** `CLAUDE.md` (the instructions) in the agent folder, and under `host` also
  `.claude/settings.local.json` (the turn reads `--setting-sources project,local`); in the control
  folder `settings.json`, `plugin/.claude-plugin/plugin.json` (name `bothy-agent-<agent_id>`, the
  definition version, nothing else), `plugin/skills/<name>/SKILL.md` (frontmatter with exactly
  `name` and `description` as double-quoted scalars, then the body) with the skill's extra files
  flat beside it, and `mcp.json` with the servers of the class (none under `chat`, `http` ones
  under `scoped`, all under `host`) and every `secret_ref` unresolved.
- **Settings.** Exactly `disableSkillShellExecution`, `disableAllHooks`, `disableWorkflows` and
  edit and write deny rules (`Edit(<pattern>)`, `Write(<pattern>)`) for `CLAUDE.md`,
  `CLAUDE.local.md`, `.claude/**`, `.mcp.json`, `.lsp.json` and `.claude-plugin/**` (26 5.4).
- **Rebuild before every turn**, on start of the agent's connection and on
  `agent.definition_changed`: a symbolic link anywhere in both folders is removed
  (`hosted_link_removed`); every `.claude`, `.claude-plugin`, `.mcp.json`, `.lsp.json` and
  `CLAUDE.local.md` the runner did not write is removed at any depth of the agent folder
  (`hosted_surface_removed`); the agent's other files stay; the control folder keeps only what
  the runner wrote. Owned files are written atomically, so a concurrent turn of the same agent
  never reads half a file.
- **Own check.** `definition.py` repeats the rules of 26 4.2 and 4.3 (the server's size limits
  are server keys the runner cannot read and are left out) with `runner.mcp_stdio_runners` as the
  allowed `stdio` commands and the class of the invocation token. A finding, or a `stdio` server
  under a token class below `host`, ends the run `failed` with `tool_class_mismatch` before
  `run.start`; the summary names the field codes, never the content
  (`hosted_definition_refused`).
- **Order of a turn.** Locks and a shared slot; the definition (`getAgentDefinition` with the
  hosted token); the check; the rebuild; the billing pre-check; `run.start`; the per-turn MCP file
  `<control>/turns/<run_id>.mcp.json` (mode `0600`) with every `secret_ref` resolved; the turn in
  the agent folder; the file is deleted when the turn ends, also on a stop, and leftovers of a
  crashed runner are swept at start. A secret that cannot be read, or one out of scope, ends the
  run `adapter_error` with the cause `mcp_reference_unavailable` and writes no file. Secret values
  are never in the environment of a turn, a log line or another file.
- **Secret scope** (26 5.1 item 3). A definition's `secret_ref` resolves only to a file in
  `<runner.hosted_secrets_dir>/<agent_id>/`, also after following links, and never to a
  credential of the runner (`agent_token_ref`, `dpop_key_ref`, `anthropic_api_key_ref`):
  `file:<runner.hosted_secrets_dir>/<agent_id>/<name>` names it directly, and `env:NAME`, the form
  every template uses, is the file `NAME` in that folder (for the template `research-summarizer`
  the file `<runner.hosted_secrets_dir>/<agent_id>/SEARCH_MCP_TOKEN`). `env:` never reads the
  runner's environment, and other agents' subfolders are out of scope. The file is opened one name at a
  time without following a link and must have exactly one hard link, so a link swapped in after
  the check or a hard link to a file elsewhere resolves nothing. The host operator places each
  agent's secrets there (mode `0600` or `0400`), keeps copies or links of the runner's or the
  CLI's credentials out of it and keeps the host user's CLI folder itself outside it (the runner
  checks no overlap with that folder). A `chat` or `scoped` turn cannot write there. A `host`
  turn runs with the host user's rights and can read or change every file there the host user
  can, also in other agents' subfolders: trust a `host` agent with all secrets of the host user,
  and use a separate runner under a separate OS user for isolation. A `url`, an `args[]` entry or a
  plain `value` with `${` is refused by the own check (`invalid`), because the CLI substitutes
  `${VAR}` there from its own environment. Without the key no reference of a definition
  resolves. The start is refused, naming the key, when it is not an absolute folder (a link is
  refused), when group or others may write it, when it overlaps `runner.hosted_agents_root`,
  `runner.state_dir` or `runner.projects_root`, or when a `file:` credential of the runner lies
  in it.
- **Command line** (26 5.3): `chat` gets `--tools ""` (or `Skill` with `--allowedTools Skill` when
  the definition has skills); `scoped` gets `--tools Read Grep Glob Bash [Skill] <tools>` and
  `--allowedTools <tools> [Skill]`, where `<tools>` is `runner.scoped_allowed_tools` narrowed by
  the definition's tool list in the order of the key; `host` keeps `bypassPermissions`. Directly
  after `--permission-prompts none`: `--restricted` (below `host`) or `--setting-sources
  project,local` (`host`), `--settings <control>/settings.json`, `--plugin-dir <control>/plugin`
  with skills, `--mcp-config <turn file>` with servers, always `--strict-mcp-config`. The cost
  cap `settings.max_cost_usd_per_run` becomes `--max-budget-usd` before
  `--append-system-prompt-file`; a run it stops ends `runtime_error` with the cause
  `cost_cap_reached` (the CLI's `result` subtype `error_max_budget_usd`, or a cost at or above
  the cap).
- **State.** A hosted agent's turn records, sessions, streams, attachments, scratch places and
  (billing `organization`) CLI configuration live under `<runner.state_dir>/hosted/<agent_id>/`.
- **Channel skills** (26 5.9). With `runner.channel_skills_dir` set, a channel's skill reference
  `claude-code:<name>` loads `<channel_skills_dir>/<name>/` (a folder with a `SKILL.md`) as one
  more `--plugin-dir`, only in a turn of class `host`, for the runner's own agent and for hosted
  agents. Below `host` every such reference is skipped, logged (`channel_skill_skipped`) and named
  once per run in the live box status line; a missing folder is named the same way. References
  of another adapter are skipped with a debug line. Without the key no reference is read.
  Before setting the key, know who can bind a skill: any member with `manage` on a channel can
  bind a channel skill there, and it then acts in every `host` turn an owner starts in that
  channel. There it acts with that turn's rights (the host user's), which can exceed the
  member's, and its content is not the owner's choice; binding grants the member no Bothy
  permission. Keep in `channel_skills_dir` only skills you would run in such a turn.

### Probe results of 26 5.7 (pinned CLI 2.1.325)

`tests/real_cli/test_hosted_probe.py` has one probe per row of 26 5.7. Level one (free) ran on
2026-11-06 against 2.1.288, on 2026-11-10 against 2.1.321 and on 2026-11-16 against 2.1.325 and passed: `--help` names every flag of 26 5.3 (`--tools` takes
several values), and the CLI holds `disableSkillShellExecution`, `disableAllHooks`,
`disableWorkflows`, the result subtype `error_max_budget_usd` and the placeholder "[shell command
execution disabled by policy]". Level two (one real turn per row, costs money) has not run: it
needs the owner's `CLAUDE_CODE_RUNNER_REAL_TURN=1`. Until it runs, every row of 26 5.7 is not
proven, no fallback is taken, and the runner uses the expected behaviour of each row. The cost
cap is recognised by the result subtype read from the binary and, as the fallback of the last
row, by a cost at or above the cap.

## Project folder report (M4-44)

Every heartbeat carries `project_folders`: the names of the Git work trees directly under
`runner.projects_root` (docs/spec/09-agents.md 18.13). A folder without Git is still ready when
it is bound by name; the list only offers Git work trees, because the app checks every listed
folder for a new forum. An entry counts when its name is one
segment of letters, digits, `.`, `_` and `-` that starts with a letter or digit (so hidden folders
and the `.provision-<uuid>` folders never show), it resolves like a `workspace_ref` to a folder
under the root and it holds `.git`. The names go out in code point order, at most
`runner.project_folders_max`; more are cut and logged as `project_folders_truncated` with the
count, and a root that cannot be read sends the empty list and logs `project_folders_unreadable`.
Only names leave the runner. The app lists those without a forum under "Add forums for existing
folders" and binds the chosen ones with `provision` `none`.

## Moving a project folder to the trash (09 18.15)

When a person deletes a project forum with "Also move the project folder to the trash", the
server hands the folder to its runner once the deletion is final. The runner never removes
anything: it moves the folder with one rename into the trash of its host (`~/.Trash` on macOS,
the freedesktop trash `$XDG_DATA_HOME/Trash` or `~/.local/share/Trash` elsewhere, with a
`.trashinfo`), or into `.bothy-trash/<name>-<UTC time stamp>` under `runner.projects_root` when
that trash is on another file system or not writable. A person restores it from there.

- Every `runner.trash_check_interval` (default `60s`) the runner checks each bound folder and
  reports `trash_check` in the readiness entry; the app disables the box with the reason when the
  check is not ok. Refused are a reference outside the root (`outside_root`), a symbolic link as
  the bound path or a component of it (`symlink`), a missing folder (`workspace_missing`), a
  folder holding another bound folder or the state directory (`contains_other_project`), a linked
  work tree, submodule or folder of another repository (`foreign_worktree`), uncommitted or
  untracked changes or stashes (`uncommitted_changes`), commits on a local branch no remote branch
  contains (`unpushed_commits`) and any Git error or time out (`check_failed`). A folder without
  Git has no Git rule. `git` runs with the time limit `runner.cli_probe_timeout`. A folder whose
  binding and Git state (the folder, `.git`, `HEAD`, the index, the refs and the stash log, read
  with `lstat` only) did not change keeps its last outcome without a `git` process for at most
  ten intervals, so an idle folder starts no `git` per interval (issue 1236); an edit of a
  tracked file alone shows at the latest then, and the move itself always checks again.
- The request arrives in the answer of `sendHeartbeat`, which the runner sends every
  `runner.trash_check_interval`. The runner stops a turn still running in the forum, checks again,
  moves the folder and reports `trashed` or `refused` with the code in its next heartbeat. On
  Windows the folder always goes to `.bothy-trash` under the projects root, never to the recycle
  bin. A move is also refused with `move_failed` (the rename failed, or `.bothy-trash` is a link).
- `<runner.state_dir>/trash.json` remembers each handled request and its result, so a restart
  neither repeats a move nor loses a result. A result an accepted heartbeat carried leaves the
  file once a later answer of `sendHeartbeat` no longer asks for that folder (issue 1232). Log codes: `project_trash_moved`,
  `project_trash_refused`, `project_trash_deferred` (a turn did not end in time; the request
  waits for the next answer) and `project_trash_failed`; never a path or a folder name.

## Long answers (M4-47)

An answer is never split into several messages (docs/spec/01-product.md 6.13, 09 18.10). An answer
text longer than `LIMIT_READ_FLOOR_BYTES` bytes reads `message_max_content_bytes` with
`getInstance`; above it the message keeps the head (at a line break, never inside a character or a
fenced code block) and the rest goes as the last attachment `answer.txt` of the answer's set,
staged and uploaded like an `ATTACH:` file. When the set fails, a shorter head goes out with the
notice naming `answer.txt`, so both fit the limit together.

## Answer attachments (M3-12)

Claude announces a file with a line `ATTACH: <path>` at column 0, outside fenced code blocks (the
runner prompt says so). The runner removes these lines from the answer and sends the files with
it, following docs/spec/09-agents.md 18.10; the heartbeat reports `capabilities.files_out =
true`, and the owner's switch `supports_files_out` is enforced by the server at the send.

- Roots (`runner.attach_allowed_roots`, by name only, default all three): `project` (the turn's
  resolved working directory), `thread_inbox` (`<runner.state_dir>/files/<thread_id>` of the
  run's thread) and `runner_temp` (`<runner.state_dir>/tmp/<run_id>`, mode `0700`, the turn's
  `TMPDIR`, removed when the run ends). An absolute path or another name aborts the start; an
  operator can narrow the list, never widen it. The rest of `runner.state_dir` and
  `runner.projects_root` are never roots.
- Denied patterns (`runner.attach_denied_patterns`): `fnmatch` patterns without `/`; the list
  must contain `.env*`, `*.pem`, `*.key`, `id_*`, `.netrc`, `.ssh`, `.claude`, `.config`,
  `.aws`, `.azure` and `.gnupg` and may add a project's own secret names. Matching is
  case-insensitive, on every component of the real path below its root and on the announced
  name.
- Checks per file, in order: `realpath` (links followed), strictly below a root, no denied
  pattern, a regular file with one link and at least one byte. Then the set: the limits of
  `getInstance` (`message_max_attachments`, `file_max_upload_bytes`; only files that pass count,
  the first ones go). Accepted files are copied with `O_NOFOLLOW` and an inode check into
  `<runner.state_dir>/outgoing/<run_id>/` (mode `0600`) and uploaded from the copies, one after
  the other, through `createUpload`, `uploadPart` and `completeUpload` inside the run binding
  (07 SR9); `/status_line` is `uploading_attachments` meanwhile.
- Best effort (FIX-attach-partial-and-roots): every file that passes its checks and uploads goes
  with the answer; a refused file never stops the others. The answer then ends with the notice
  `Attachments not sent:` and one line per refused file in line order (a German heading and
  readable German reasons when the instance's `locale_default` is German), its base name and a
  code of the closed set `not_found`, `outside_allowed_roots` (with the hint to copy the file
  into `TMPDIR` and attach the copy), `denied_pattern`, `not_a_regular_file`, `hard_link`,
  `empty_file`, `changed_during_check`, `too_large`, `too_many`, `limits_unavailable`,
  `upload_refused`, `upload_failed`, `not_attached` (and `set_not_sent` in records of an older
  runner). When no file is left, or the server refuses the attachments (`403 feature_disabled`,
  `403 forbidden`, `409 conflict` with `file_not_attachable`), the answer goes out without
  attachments and with the notice. A refused file never fails the run.
- Files from elsewhere: the roots stay narrow; the runner prompt tells Claude to write files for
  the person into the project directory or `$TMPDIR` and to copy a non-secret file from anywhere
  else into `$TMPDIR` before it attaches the copy.
- Crash and stop: the progress of a set is kept in
  `sessions/<ref>/<run_id>.attach-<answer>.json` (keys before their requests, file IDs right
  after their `201`), so an adopting runner resumes it without a second upload session or a
  second answer. A stop cancels the request in flight, aborts the open sessions and sends
  nothing. Staged copies and records go once the answer is settled; leftovers fall to the
  retention sweep (`runner.stream_log_retention`).
- Residuals: the checks protect the paths the runner sends, not what a turn of class `host` can
  read or copy on its own (T-DEV-01, SR2); a secret file under a name no pattern knows is sent
  when it lies under a root, so add your project's secret names to
  `runner.attach_denied_patterns`; content checks are the server's (scan, 12 5). Uploaded files
  that end up unattached (a failed set, a stop) stay readable only by the agent until the
  cleanup of never attached files (M3-08) removes them.

## Tests

```sh
cd plugins/claude-code-runner && uv run --locked pytest
```

The end-to-end suite `tests/realserver` (pytest marker `e2e`, left out of the command above) runs
the runner with Fake-Claude against the server of this tree (`services/server/test/sdkserver`)
as Lotse with tool class `chat` and the default workspace `website`: a forum post, a mention in
the main thread answered in the auto thread, a reply that resumes the session, a follow-up
into the running turn, an answer attachment, a voice message with a local transcriber, cancel
(also of the retry after a full context whose first process the runner stopped after its error)
and retry. It needs the Go tool chain and a container runtime (`make adapters-e2e` from the
repository root). `tests/realserver/test_background.py` runs one forum in background mode with
the background side of Fake-Claude: a post whose session the server then knows under the id the
CLI made, a follow-up into the running turn and a stop. It starts a server of its own, because
background mode runs only `personal` turns: the owner revokes the grants of persons on the
space and switches Lotse to `personal` with themselves as the credential holder (I1), which on
the shared server would refuse every flow Alex triggers.

`tests/unit/test_byte_equal_baseline.py` compares the runner without the keys of stage A1 with
the fixtures in `tests/fixtures/baseline/`; their README says how they were recorded and that they
change only with a ruling. `tests/unit/test_hosting.py` and `tests/scenarios/test_hosted_agents.py`
run a hosting runner against `tests/hosting_world.py`; `tests/realserver/test_hosting.py` hosts
one built-in agent against the server of this tree (token issued, connection open, a message to
the agent ends with `definition_missing`). `tests/unit/test_definition.py` runs the whole corpus
`tests/agent-definitions` through the runner's own check; `tests/unit/test_materialize.py`,
`tests/unit/test_hosted_commandline.py`, `tests/unit/test_channel_skills.py` and
`tests/scenarios/test_hosted_turns.py` hold the folders, the command line, channel skills and
hosted turns of A1-05, the hosted turn a killed runner left behind (`tests/hosting_runner.py`
is the hosting runner as a process of its own for it), and the end of a hosting runner while a
turn it adopted works. `tests/unit/test_hosted_leftovers.py` holds what the start does with a
file in the place of a hosted turn's record: which one it acts on, which process it signals, and
that one file never stops the start.

Every test uses Fake-Claude through `runner.claude_bin` and a fake `HOME`; no installed CLI and
no login of the developer is touched. The real CLI runs only behind switches:

- Level one, free and without credentials: `CLAUDE_CODE_RUNNER_REAL_CLI=1 uv run --locked pytest
  tests/real_cli` checks the installed version against the pin and the flags of `--help`, and
  that every recognised error text of `ERROR_TEXTS` and every stream type and member the runner
  reads occur in the files of the installed CLI (`test_pinned_cli.py`); a missing CLI fails. The
  same file checks that the runner's version probe reports the installed CLI `online` and
  `check-config` prints `runtime ok` for it, that the
  recorded stream field table equals a fresh read of the CLI's file, and that every text of the
  CLI's own "too old" pattern is one the runner recognises. A name counts in the file in its
  UTF-8 or its UTF-16 form. Claude Code 2.1.339 and later ship precompiled, without the message
  schemas in their file: against such a CLI the field test holds every recorded name against
  the file and runs the recorded agent turn again against the stand-in, which must write every
  member it wrote at the pin (FIX-RUNNER-PRECOMPILED-CLI). The
  pinned CLI can be installed into a temporary folder from the npm package of the platform
  (`@anthropic-ai/claude-code-<platform>` at the pinned version) without a login.
  `test_named_pipe.py` runs the pinned CLI with a named pipe as stdin against a local stand-in for
  the API on loopback (no login, no model call), directly and under the keeper (09 18.19.12).
  CI runs these checks, the two level-one tests of `test_real_cli.py` and the background tests
  of `tests/real_cli/ci_cli.py` on a GitHub-hosted Linux runner (`make runner-real-cli`) with
  the CLI version that file names.
- Level two, additionally `CLAUDE_CODE_RUNNER_REAL_TURN=1` and `CLAUDE_CODE_RUNNER_REAL_KEY_FILE`:
  `auth status` per mode, two short real turns (one `--resume`) and one turn with a background
  command that checks what 09 18.5 "Background work" relies on. It uses the operator's key or
  login and costs money; running it is the owner's decision.
- Level one also runs background sessions of the pinned CLI (`test_background.py`), free like the
  rest: the CLI gets a `HOME` and a `CLAUDE_CONFIG_DIR` of its own with a key helper that prints
  a dummy key and a trust entry for the working folder, and talks to the stand-in, so its
  supervisor and its session list are separate from any session of the developer. The tests
  drive the launch, the session list, stop and remove (also right after the launch, while the
  entry names no process yet), the copy and the continuation in place at a resume, both
  refusals, the inbox socket, a refused request and a background command with the runner's own
  functions, and compare the recorded member table of the transcript with a fresh run. They
  also hold what 09 18.5 "Whose input" and 18.2 rest on: that no class with the deny list
  offers `SendMessage` or `ListAgents` (`SendFile`, which only an account feature switches on,
  is held by its name in the CLI's file, `test_pinned_cli.py`), that the hook of
  `sendguard.py` lets `SendMessage` reach the session's own agent and refuses another
  session's name, while without it that name reaches the other session
  (`test_send_guard.py`, print mode beside a second session of the same configuration
  folder), what a session takes without a value of
  `crossSessionInbound` and that the run's `accept` goes before a `hold` of the host user's
  settings (a `host`
  session needs the acceptance of bypass mode, which the test records in its own configuration
  folder), that a line of another sender shows in the transcript like the runner's with
  another `uuid` and that a line whose content is no text becomes no record at all, that a
  resume of a session that took such a line sends it to the model again while a new session
  carries nothing of it, that the
  token a session gives its own child processes is no narrower way in, and what a session of
  a second run sees of the environment of a first run
  with the SSH agent. One test gives the CLI a dummy token in the place of the key helper, so
  its request record lists the login beta of 18.3; the token is no credential, the requests go
  to the stand-in, and a proxy on loopback that refuses is the only other way out the CLI has.
  Each test stops and removes its sessions and waits until its supervisor and the supervisor's
  host processes have ended. The
  temporary folder must be short (the inbox socket lies in it) and must not lie below a
  `CLAUDE.md` or a `.claude` folder: point `TMPDIR` at a short folder outside the home folder.
  Level two of this file (`CLAUDE_CODE_RUNNER_REAL_TURN=1` and
  `CLAUDE_CODE_RUNNER_REAL_BG_FOLDER`, a folder with the workspace trust of the host user;
  `CLAUDE_CODE_RUNNER_REAL_BG_MODEL` names the model, `haiku` by default) is one short background
  turn on the stored login: it checks that the turn ran as a background session and that its
  request carried the login beta of 18.3. It starts a background session of the host user,
  refuses to start while a supervisor runs, and stops and removes only its own session; running
  it is the owner's decision, as for print mode, and it was not run when the mode was built.
- The unit and scenario tests of background mode put the inbox socket below a short folder
  under `/tmp`; `CLAUDE_CODE_RUNNER_SHORT_TMP` names another base.
- `tests/real_cli/captured/api_errors_<pinned version>.jsonl` holds the `assistant` and `result`
  lines the pinned CLI wrote against a local stand-in for the API (`ANTHROPIC_BASE_URL` on
  `127.0.0.1`, a fake key, an empty `HOME`; no model call): a prompt above the context window
  (400), a refused key (401) and a CLI below the model's minimum (400). `test_failures.py`
  classifies them. A change of the pin captures them again with the new version.

### Changing the pinned version

A change of `PINNED_CLAUDE_CODE_VERSION` is one change with new recordings (design note 15 of
M2-34). Install the new CLI into a temporary folder from the npm package of the platform, set
the constant (and `PINNED` of `tests/fake_claude/fake_claude.py`), then record:

```sh
cd plugins/claude-code-runner
CLAUDE_CODE_RUNNER_CLAUDE_BIN=<the new claude> uv run --locked python tests/real_cli/record.py
CLAUDE_CODE_RUNNER_RECORD_BASELINE=1 uv run --locked pytest -q tests/unit/test_byte_equal_baseline.py
CLAUDE_CODE_RUNNER_REAL_CLI=1 CLAUDE_CODE_RUNNER_CLAUDE_BIN=<the new claude> \
  uv run --locked pytest tests/real_cli
```

`record.py` starts the CLI only against the stand-in `tests/real_cli/stand_in.py` (no login, no
model call; it takes a few minutes, because Claude Code retries a refused key) and writes
`tests/fixtures/recording/stream_fields_<v>.json`, `agent_tree_<v>.jsonl`,
`resumed_session_<v>/`, `background_<v>/` (the launch output, the session list per state, the
outputs of the control commands, the transcripts of the background scenarios with their print
streams and the member table; `--only background` records this folder alone) and
`tests/real_cli/captured/api_errors_<v>.jsonl`; remove the files of the old version, give the `fixture_meta` lines of `tests/fake_claude/fixtures` the new version
and the fixture `cli_too_old.jsonl` the captured text. The program refuses a CLI that is not the
pinned version, a precompiled CLI (2.1.339 and later: its file holds no message schema to read
the field table from) and a temporary folder that lies below a `CLAUDE.md` or a `.claude` folder (the
CLI would read a developer's own instructions there; point `TMPDIR` at a folder outside the home
folder then). `tests/unit/test_record.py` holds, without a CLI, what keeps a recording free of
the recording host, the reader of the message schemas and the bound wait for the end of a
recorded turn. For background mode read section 2.2 of
docs/design/runner-background-sessions.md against the new version: the level-one tests of
`test_background.py` run its mechanics, and `tests/unit/test_bgtranscript.py` holds every member
the runner reads against the recorded table. Then read the stream table of 09 18.4 and the findings of 09 18.19.12 and 26 5
against the new CLI, change the mapping and the error texts where the CLI changed, and record
what was read in `docs/decisions.d/`. The baseline files change only in `runtime_version`. The
doc comment of the pin names that fragment, and the texts about the pin say what the CLI does,
never which host runs or showed what (the repository is public; `tests/unit/test_versions.py`).

### Following new Claude Code versions

A newer CLI can run without a change of the pin (FIX-RUNNER-TESTED-CLI). The operator proves it
with the free contract subset of the real-CLI suite, against the recordings of the pin:

```sh
cd plugins/claude-code-runner
CLAUDE_CODE_RUNNER_REAL_CLI=1 CLAUDE_CODE_RUNNER_CLAUDE_BIN=<the new claude> \
CLAUDE_CODE_RUNNER_TESTED_VERSION=<its version> uv run --locked pytest \
  tests/real_cli/test_pinned_cli.py tests/real_cli/test_named_pipe.py \
  tests/real_cli/test_refused_request.py tests/real_cli/test_send_guard.py \
  tests/real_cli/test_real_cli.py::test_installed_version_equals_pin \
  tests/real_cli/test_real_cli.py::test_help_lists_contract_flags \
  tests/real_cli/test_hosted_probe.py::test_help_names_every_hosted_flag \
  tests/real_cli/test_hosted_probe.py::test_cli_knows_every_switch_and_the_budget_result
```

When they pass, the configuration names the CLI, the version and the pin it was proved against:

```toml
claude_bin = "<the new claude>"
tested_claude_code_version = "<its version>"
tested_claude_code_pin = "<PINNED_CLAUDE_CODE_VERSION of the running code>"
```

The field table of the subset is a floor there: members the new CLI adds pass and are named
in a warning, and so do recorded task types it no longer names that the runner does not map
(any besides `local_agent` and `local_workflow`) and recorded members a newer CLI dropped that
the runner never reads (`UNREAD_GONE` of `tests/real_cli/record.py`); a recorded schema member it
lost, a lost mapped task type, a changed status or command state value or a changed workflow
type fails (FIX-RUNNER-CONTRACT-TOLERANT, FIX-RUNNER-PRECOMPILED-CLI).

The probe then reports the CLI `online`, `check-config` prints `runtime ok`, and background
mode runs on it. Every other version stays `runtime_version_untested` and fails background
runs (`background_version_untested`). The proof holds only for the recordings of that pin: a
runner whose pin differs ignores the entry, and `check-config` reports it `pin_changed`, a
failure, so a deploy of a new pin removes the two keys. The contract subset does not prove
what only a real turn shows (level two) or the mechanics of `test_background.py`; a CLI change
there shows as failed runs, and the operator goes back to the pinned CLI.

## To check before the build

- Does `system/init` come before the first model request with `--input-format stream-json`?
  Open; until it is checked with level two, the pre-check is binding and the counter-check at
  `system/init` interrupts the turn with SIGINT.
- Is `/compact` available in print mode of the pinned version? Yes: the command `compact` of
  Claude Code 2.1.259 has `supportsNonInteractive: true` in the files of the pinned CLI
  (retrieved 2026-10-24, again in 2.1.288 on 2026-10-29, in 2.1.321 on 2026-11-10, in 2.1.325 on 2026-11-16 and in 2.1.326 on 2026-11-17), and the Agent SDK page on slash commands sends `/compact` as a prompt
  and reports it with a `system` message `compact_boundary`
  (https://code.claude.com/docs/en/agent-sdk/slash-commands, retrieved 2026-10-24). That the CLI
  takes it as the content of a stream-json `user` line is not run with a real session yet (level
  two would need a paid run).
