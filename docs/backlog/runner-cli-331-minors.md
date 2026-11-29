# Minors of the runner fix for equal times and partial releases (#1790)

Collected, not fixed on their own; the next run in `plugins/claude-code-runner` (background mode)
reads and takes them along.

- A runner killed while it writes `bg/supervisor.json` (`store_supervisor`, an atomic write with
  `write_private`) leaves the temporary file `bg/.supervisor.json.<random>`; nothing removes it
  later. It holds only the supervisor's pid and start time and is never read. Seen in CI run
  45611811948 (`test_a_runner_killed_before_it_learnt_the_session_id_finds_it_by_name`), whose
  check of the bg folder now ignores such a file. `store_supervisor` or the start of the runner
  could remove older temporary files of that name, once it is clear that no runner of a handover
  writes the record at the same time.
- In the same case `bg/supervisor.json` itself may be missing; the next runner then takes the
  still running supervisor for a foreign one (`background_supervisor_foreign`, 09 18.2) and
  launches no background session until the supervisor ends when idle (red team of 0eb1afad8).
- `World.until` (`tests/scenarios/conftest.py`) could list the bg folder in its diagnostics; the
  CI log of run 45611811948 did not name the leftover file (red team of 0eb1afad8).
