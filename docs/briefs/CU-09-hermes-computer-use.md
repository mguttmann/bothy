# CU-09: Computer use in Hermes runs (express draft)

Owner order of 2026-12-02: the screen control of [chapter 27](../spec/27-computer-use.md) also in
chat runs with Hermes as the operator, as the minimum that works and keeps the security rules of
chapter 27. This draft holds the decisions; it is no brief of the index (no launcher starts it).

## Way

- **The adapter registers the tools itself** (`ctx.register_tool`, toolset `bothy_computer`), one
  Hermes tool `bothy_computer_<name>` per tool of 27 7. Hermes' own MCP servers start once per
  gateway and know no run, so they cannot carry the run's nonce and request folder.
- **One `bothy-computer-mcp` (C1) per run**, started by the adapter at the first computer tool call
  of the run as a `stdio` child with exactly the variables of 27 10.1 (no per-turn MCP file: no CLI
  reads one). The adapter is its MCP client (JSON-RPC lines, `initialize`, `tools/call`) and ends
  it with the run.
- **Request folder reused, not copied:** `ComputerRequest`, `parse_request`, `project_result`, the
  answers, `server_call` and `RequestFolder` move from the runner's `computer.py` into
  `bothy_sdk.computer`; the runner re-exports them. The adapter serves the folder of the run on its
  event loop with the run's SDK client and `RunHandle.bound()`: agent token, DPoP key and
  invocation token stay in the adapter; C1 and the model see only the attach token's effect.
- **Tool schemas:** C1 is their only home. The adapter keeps `computer_tools.json`, the answer of
  C1's `tools/list`; a Go test of `internal/computermcp` holds the file equal to `toolDefs()`.
- **Prompt block (27 10.3):** the adapter adds the section to the turn's user side (the place of
  the channel instructions) when computer use is on, with the Hermes tool names.

## Which run a call belongs to

The tool handler runs in Hermes' agent thread with the gateway's session context. It takes the
platform and the thread from that context (as `pre_tool_call` does, R-AG-44), the open run of the
thread from the handler, and requires the call's `session_id` to be the thread's Hermes session.
Anything else (another platform, cron, a subagent's session, a thread without an open run, a run
that is ending) answers `not_owner_run` and starts nothing.

## Owner only

The server decides: `computer.open` and `computer.desktops.list` carry the run's invocation token,
and SR13 (07 2.15) admits only an active run of an active owner started by the owner's own message.
The adapter adds no rule of its own beyond the run binding above; it never opens for a run other
than the one of the calling session, because each run has its own C1, folder and nonce.

## Images to the model

Checked in the pinned Hermes: a tool handler may return `{"_multimodal": true, "content": [...]}`
(`tools/registry.py` `_normalize_handler_result`); the Anthropic adapter turns its `image_url` parts
into image blocks of the tool result (`agent/anthropic_message_convert.py`). No blocker. The adapter
maps C1's text block to a text part and its image block to an `image_url` data URL. Hermes sends the image only to a
model it knows as a vision model (`agent/vision_message_prep.py`); `claude-opus-5-5` of the
production profile is one (models.dev: input `image`).

## Images after the run (counterpart of 27 10.5)

- The server already ends the thread's agent session with `computer_use` (10.5 item 1, kind
  neutral), so the next run gets `session.mode = new` and the adapter resets the Hermes session.
- Hermes stores tool results as text only: `agent/session_persistence.py` writes
  `_durable_content`, which turns a multimodal envelope into its text summary. No image on disk in
  the normal path; nothing to delete.

## What express leaves out (each with its reason)

| Left out | Reason |
|---|---|
| Deleting images from Hermes' memory at the run's end | Hermes keeps the session's history in the gateway process until the next run resets it; no disk copy in the normal path |
| Images in Hermes' fallback paths (gateway transcript when the agent did not persist, the spool of a broken database) | Hermes internals; rare; listed as a minor |
| Hiding the tools on other platforms of the profile | Hermes enables plugin toolsets per profile; on another platform every call refuses |
| Subagents and turns of other sessions operating the desktop | refused by the session check; only the thread's own session acts |
| `computer_transcript_left` mark and live box note | nothing to delete on disk |
| Compose end-to-end test with Hermes | needs a Hermes in Compose; the adapter tests use a fake C1 and the SDK's fake server |
| A real run with Hermes | needs the adapter installed into the gateway and a gateway restart: only on the owner's word |

## Estimate

About one working day: SDK move and adapter bridge with tests (half), schemas, prompt, docs and
review (half), plus one CI round.
