### Added

- `ops/hermes-compat` checks the adapter against a Hermes checkout before an update, read-only:
  every Hermes symbol the adapter uses, every stubbed signature and the import of the platform,
  then the unit tests and the Fake-Hermes scenarios against the checkout's HEAD commit; it
  writes a JSON report with the broken symbols, whether Hermes publishes them, and the failed
  tests (D-HERMES-FAST-UPDATE-1, D-HERMES-FAST-UPDATE-3, D-HERMES-FAST-UPDATE-9).
- `ops/install-profile`, `ops/rollback-profile` and `ops/check-profile` switch one profile
  to an adapter commit (with the install doctor and the previous state kept), put the previous
  state back, and check the gateway logs after a restart; none of them restarts a gateway
  (D-HERMES-FAST-UPDATE-5, D-HERMES-FAST-UPDATE-6).

### Changed

- Every Hermes symbol the adapter uses is declared in one module, `hermes_internals`, with the
  older names of moved symbols as fallbacks; a symbol found only under an older name now logs a
  warning. The internals the adapter reads on Hermes' live objects (the gateway runner, the
  platform adapter, an event, the platform base class) go through accessors of the same module,
  which name a missing symbol. The adapter behaves as before (D-HERMES-FAST-UPDATE-2).
