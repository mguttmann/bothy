### Changed

- The computer MCP file loads the tools of `bothy_computer` with the turn (`alwaysLoad`), not
  behind the CLI's tool search (print mode; a background session still defers them), and names the timing file
  `sessions/<session>/<run_id>.computer-timing.jsonl` for the server's lines per tool call.
- A run that a person triggered lists the owner's desktops once at its start and writes them into
  the section `## Computer use`, so the model can open a session in its first round; the section
  no longer asks for `done` at the end (docs/spec/27-computer-use.md 10.1, 10.3).
- The section `## Computer use` asks for `until_change` on the last `wait` of a step that loads a
  new page or window, and to start an app under its name in the language of the desktop's system
  after reading the top hit of Spotlight or the Start menu.
