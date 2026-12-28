### Fixed

- When the server refuses the token of a run for good, the runner stops the turn and ends the run
  `failed` with `invalid_invocation_token` instead of working on.
- The same holds for a run taken over from another runner whose turn then fails or is stopped, for
  a refused launch check, and for an end that is sent again after a server outage.
- A runner that adopts a run no longer takes the token of a command for the token of the run.
