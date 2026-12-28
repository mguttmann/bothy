### Fixed

- When the server refuses the token of a run for good, the adapter interrupts the Hermes turn,
  cancels its background work and ends the run `failed` with `invalid_invocation_token`, so the
  next message gets a run whose tools work. Before, Hermes worked on in a run every request of
  which failed.
- A run whose closing answer the server refuses for good ends `failed` instead of `completed`.
- A control command of a second person during a run no longer takes the run its token.
