### Fixed

- Cloud agents: a run that waits for a cloud order no longer ends when its session goes away, for
  example when Claude Code retires an idle background session. The run waits on without a process,
  and at the end of the order, or at a follow-up, the runner resumes the same
  session in the same run, so the agent goes on by itself, once. An end that the agent had already
  seen with a tool does not wake it again. When the session cannot be resumed, the next run is told.
  A next runner takes the wait over, in print mode only with `runner.turn_handover`. New log lines:
  `cloud_wait_without_session` and `cloud_wait_ended`.
- A stop that comes while the check before the launch of an adopted run cannot reach the server no
  longer leaves the run `running`: the owner's stop ends it, and after a stop of the runner the next
  one does.
- A follow-up that such a waiting run took is no longer lost when the runner dies before the session
  got it.
- Background mode: the costs of a run with several session processes no longer leave out one that
  was killed before it wrote its totals.
