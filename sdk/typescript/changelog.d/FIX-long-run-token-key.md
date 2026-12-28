### Fixed

- A run whose token the server refuses for good (`403 invocation_token_invalid` with `invalid` on
  a patch) ends: `RunHandle.cancelled` is aborted, `RunHandle.tokenRefused` tells why, and the run
  finishes `failed` with `invalid_invocation_token`, sent without the refused token. The same end follows
  when the refusal hit an answer or the handler fails after it.
- A command during a run no longer replaces the token of the run by its own
  (`ApiClient.bindCommand`), and a patch or answer refused with a token that was replaced
  meanwhile goes out again with the current one.
