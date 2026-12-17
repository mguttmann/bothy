### Changed

- Computer use: the adaptive `wait` and settle also compare their first look with the last image
  sent before the action, so a screen that changed before that look ends the wait 300 ms later
  instead of after 1.5 s of idle time (docs/spec/27-computer-use.md 6.4).
- Computer use: `wait` takes `until_change` for a step that loads a new page or window: it first
  waits for the screen to change (at most `duration_ms`), then until it is quiet, so a browser
  that keeps the old page while the new one loads no longer ends the wait on the old page. The
  host names the feature `until_change`; `bothy-computer-mcp` leaves the member out at an older
  host. The `key` description says to start an app under its name in the system's language and
  to read the top hit of Spotlight or the Start menu before Return.
- `bothy-computer-mcp` ends a live session with `close` when it ends (the turn ended), so the
  session closes with `done` instead of `connection_lost`, and the tool `done` is no longer
  needed at the end of a turn.
- `bothy-computer-mcp` appends its log line per tool call (tool, code, duration, no arguments)
  to the file named by the optional variable `BOTHY_COMPUTER_TIMING_LOG`.
