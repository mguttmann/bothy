### Changed

- `OutboxEntry.problem` is now also set on an entry that stays `pending` because the server answered a
  problem, for example a 403, also when an earlier entry of the thread got it. So a caller can tell a
  server that says no from a server that is away. `problem_code` stays `None` until the entry failed.
