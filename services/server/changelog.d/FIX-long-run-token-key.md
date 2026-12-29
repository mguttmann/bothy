### Fixed

- The scheduled rotation of the invocation signing key no longer takes the token from a running
  run: the old key stays published until every run that may present a token of it has ended. Before,
  every request of a run older than the rotation failed with `403 invocation_token_invalid`
  (`invalid`) about two minutes after it.
- With several server processes, a new invocation key made by an emergency rotation is known in
  every process at once.
