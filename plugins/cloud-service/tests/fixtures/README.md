# Fixtures of the cloud service

The files directly in this folder are constructed, not recorded: the screens were written by hand
after the description in
[28-cloud-agents.md](../../../../docs/spec/28-cloud-agents.md) section 5. None of them is a recording
of client 2.1.358 or of any other version; recordings are in `recorded/`. Session IDs,
paths and titles are invented.

| File | Shows |
|---|---|
| `trust.txt` | the folder trust dialog as plain lines |
| `trust-cursor.txt` | the same dialog drawn with cursor moves instead of spaces |
| `chosen.txt` | the redraw after the arrow key: "Yes" is selected |
| `upload.txt` | a dialog the service does not know how to answer: the upload question |
| `created.txt` | the three lines after a successful launch, with a title that names a wrong session |

## Recorded

`recorded/` holds recordings of client 2.1.358 from the live proofs CA-07 (2026-12-29), used by
`test_recorded.py`. Every ID, path, address and title is invented, thinking is removed, attachments
without a meaning for the turn keep only their type, and only the members that say something about a
turn are kept.

| File | Shows |
|---|---|
| `screens.json` | trust dialog, "Yes" selected, the client setting it back to "No" after early keys, created session |
| `busy-followups.jsonl` | a follow-up to an idle session, then two to a busy one: its command goes on in the background |
| `agents.jsonl` | two agents, a command, a stopped command, a follow-up while they work, reports after the turn |
| `hooks.jsonl` | a refused tool, a stop hook that holds the turn up once |
| `wakeup.jsonl` | a wake-up that the session set itself: two stops before it, its entry, the turn after it, a follow-up |
| `moved-command.jsonl` | a follow-up that moves a running command to the background; the session finishes while it still runs |
| `wakeup-cancelled.jsonl` | a wake-up that the session set and cancelled itself before it finished |
| `wakeup-stopped.jsonl` | a stop while a wake-up is pending: the session cancels it and rests |
| `taskstop.jsonl` | the answers of `TaskStop` for an unknown, an ended, a running and a stopped command |
| `left-command.jsonl` | a result while a command runs, the message of the service, the command stopped |
| `cron-denied.jsonl` | a session that looks for `CronCreate`, which its settings deny: the tool is missing |
| `denied.jsonl` | a session whose own settings deny the server of the platform: its tools are missing |
| `tools.json` | the list of tools of a session that has those of the platform, and of one whose own settings deny them; names only |
| `push.jsonl` | the answers of GitHub and of the proxy to allowed and refused pushes |
