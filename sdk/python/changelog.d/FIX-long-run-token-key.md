### Fixed

- A run whose token the server refuses for good (`403 invocation_token_invalid` with `invalid` on
  a patch) ends: `RunHandle.cancelled` is set, `RunHandle.token_refused` tells why, and the run
  finishes `failed` with `invalid_invocation_token`, sent without the refused token.
