# Minors of the runner fix for equal times and partial releases (#1790)

Collected, not fixed on their own; the next run in `plugins/claude-code-runner` (background mode)
reads and takes them along.

- A runner killed while it writes `bg/supervisor.json` may leave the record missing; the next
  runner takes the still running supervisor for a foreign one (`background_supervisor_foreign`,
  09 18.2) and launches no background session until the supervisor ends when idle (red team of 0eb1afad8).
- `World.until` (`tests/scenarios/conftest.py`) could list the bg folder in its diagnostics; the
  CI log of run 45611811948 did not name the leftover file (red team of 0eb1afad8).
