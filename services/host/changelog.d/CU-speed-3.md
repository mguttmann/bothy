### Changed

- Computer use: the adaptive `wait` and settle also compare their first look with the last image
  sent before the action, so a screen that changed before that look ends the wait 300 ms later
  instead of after 1.5 s of idle time (docs/spec/27-computer-use.md 6.4).
- `bothy-computer-mcp` ends a live session with `close` when it ends (the turn ended), so the
  session closes with `done` instead of `connection_lost`, and the tool `done` is no longer
  needed at the end of a turn.
- `bothy-computer-mcp` appends its log line per tool call (tool, code, duration, no arguments)
  to the file named by the optional variable `BOTHY_COMPUTER_TIMING_LOG`.
