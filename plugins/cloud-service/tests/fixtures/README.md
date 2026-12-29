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

`recorded/` holds recordings of client 2.1.358 from the live proof CA-07 (2026-12-29), used by
`test_recorded.py`. Every ID, path, address and title is invented, thinking is removed, attachments
without a meaning for the turn keep only their type, and only the members that say something about a
turn are kept.

| File | Shows |
|---|---|
| `screens.json` | trust dialog, "Yes" selected, the client setting it back to "No" after early keys, created session |
| `busy-followups.jsonl` | a follow-up to an idle session, then two to a busy one: its command goes on in the background |
| `agents.jsonl` | two agents, a command, a stopped command, a follow-up while they work, reports after the turn |
| `hooks.jsonl` | a refused tool, a stop hook that holds the turn up once |
| `denied.jsonl` | a session whose own settings deny the server of the platform: its tools are missing |
| `tools.json` | the list of tools of a session that has those of the platform, and of one whose own settings deny them; names only |
| `push.jsonl` | the answers of GitHub and of the proxy to allowed and refused pushes |
