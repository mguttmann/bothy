### Changed

- The computer MCP file loads the tools of `bothy_computer` with the turn (`alwaysLoad`), not
  behind the CLI's tool search, and names the timing file
  `sessions/<session>/<run_id>.computer-timing.jsonl` for the server's lines per tool call.
- A run that a person triggered lists the owner's desktops once at its start and writes them into
  the section `## Computer use`, so the model can open a session in its first round; the section
  no longer asks for `done` at the end (docs/spec/27-computer-use.md 10.1, 10.3).
