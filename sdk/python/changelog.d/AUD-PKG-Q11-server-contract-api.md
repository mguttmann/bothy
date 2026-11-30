### Added

- The generated client knows the members `state_cause`, `gap_from_seq` and `gap_to_seq` of
  `WebhookSubscription`, and the comments of `createDm`, `leaveDm` and `listMyDms` say that the
  server does not serve them yet.

### Deprecated

- `cols` and `rows` of `TerminalSessionOpen` and `TerminalSessionAttach` are deprecated and
  optional; the server ignores them.
