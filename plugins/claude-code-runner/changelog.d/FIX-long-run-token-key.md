### Fixed

- When the server refuses the token of a run for good, the runner stops the turn and ends the run
  `failed` with `invalid_invocation_token` instead of working on.
