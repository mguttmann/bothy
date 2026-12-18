### Added

- `tools/hermes-compat` checks the adapter against a Hermes checkout before an update, in a few
  seconds and read-only: every Hermes symbol the adapter uses, every stubbed signature and the
  import of the platform; it writes a JSON report with the broken symbols and whether Hermes
  publishes them (D-HERMES-FAST-UPDATE-1, D-HERMES-FAST-UPDATE-3).
- `tools/install-profile`, `tools/rollback-profile` and `tools/check-profile` switch one profile
  to an adapter commit (with the install doctor and the previous state kept), put the previous
  state back, and check the gateway logs after a restart; none of them restarts a gateway
  (D-HERMES-FAST-UPDATE-5, D-HERMES-FAST-UPDATE-6).

### Changed

- Every Hermes symbol the adapter uses is declared in one module, `hermes_internals`, with the
  older names of moved symbols as fallbacks; a symbol found only under an older name now logs a
  warning. The adapter behaves as before (D-HERMES-FAST-UPDATE-2).
