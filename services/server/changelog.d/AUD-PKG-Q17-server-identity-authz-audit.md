### Added

- Metrics for the rights check: `bothy.authz.authorize.duration` and `bothy.authz.scope.duration`,
  `bothy.authz.snapshot_cache.lookups` (hit, miss) and `bothy.authz.snapshot_cache.evictions`, and
  the reasons `internal` and `dependency_unavailable` in `bothy.authz.errors`. `BothyAuthzError`
  pages for `internal`, not for an unavailable source: a lost database connection, a statement
  timeout or an ended request inside a rights check counts as `dependency_unavailable` whichever
  module's store failed, and the rights store answers it with 503 `unavailable` instead of 500.
- After a change of `auth.totp_key_ref`, a successful login or password step-up moves the TOTP
  secret to the new key, so the old key file can be retired (`docs/operations/configuration.md`).

### Changed

- Above `authz.snapshot_cache_max_entries` the delivery state of the gateway forgets only its least
  recently used connections instead of all of them at once.
- The authz admin service takes the Authorizer and the rights hook once each and refuses a missing
  one at start; the identity services require an explicit session binding.
- Mention and pin lists read the thread and channel of their items once per page in the rights
  check.
- The pending window and the inactivity rule of a device are decided in one place, and other
  modules can name every device and session revoke reason by its identity constant.
- The data model specification registers every advisory lock key and its place in the lock order;
  a test keeps the register complete.

### Fixed

- The grant preview no longer lists an agent as triggerable when dev isolation (SR3) refuses every
  trigger of the subject there; "Who has access?" names SR3 also when the operator has no agent
  policy.
- A deleted app principal can no longer be enabled again; agent and app principals share one
  writer with row lock and state check.
- A database constraint that is not mapped no longer names a table column in a validation answer;
  people and owner handlers answer a missing body with `validation_failed`.
- A slow or failing OIDC provider no longer queues all logins; known metadata and keys keep
  serving for a bounded time.
- Redeeming a code on a device that is still pending no longer uses up an attempt of the code.
- `verifyAuditChain` no longer reports a false `seq_gap` when `retention.audit` trims the log
  while a verification runs.
- Auditing requests no longer queue behind one IP key load at start or at a key period boundary;
  a cancelled request stops waiting.
- `listAuditEvents` and `exportAuditEvents` keep working when a row was changed outside the
  server; such a row is returned as stored and fails its hash check.

### Removed

- Identity port methods without callers (identity resolve, link and login mark; enabled provider
  and discovery lists).
