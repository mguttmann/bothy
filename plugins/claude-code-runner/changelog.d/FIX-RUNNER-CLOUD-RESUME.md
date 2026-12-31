### Fixed

- Cloud agents: a run that waits for a cloud order no longer ends when its session goes away, for
  example when Claude Code retires an idle background session after about an hour. The run waits
  on without a process, and at the end of the order, or at a follow-up, the runner resumes the same
  session in the same run, so the agent goes on by itself, once. A next runner takes the wait over,
  in print mode only with `runner.turn_handover`. New log lines: `cloud_wait_without_session` and
  `cloud_wait_ended`.
- A stop that comes while the check before the launch of an adopted run cannot reach the server no
  longer leaves the run `running`: the owner's stop ends it, and after a stop of the runner the next
  one does.
