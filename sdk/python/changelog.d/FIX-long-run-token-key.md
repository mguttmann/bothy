### Fixed

- A run whose token the server refuses for good (`403 invocation_token_invalid` with `invalid` on
  any request of the run) ends: `RunHandle.cancelled` is set, `RunHandle.token_refused` tells why, and the run
  finishes `failed` with `invalid_invocation_token`, sent without the refused token. The same end
  follows when only the last patch was refused or the handler fails after the refusal, and every
  repeat of the end carries it.
- The end of a run whose handler was cancelled is sent again until the server stores it, and a last
  patch without an answer no longer keeps the end from being sent.
- A command during a run no longer replaces the token of the run by its own
  (`Client.bind_command`), and a patch or answer refused with a token that was replaced meanwhile
  goes out again with the current one.
