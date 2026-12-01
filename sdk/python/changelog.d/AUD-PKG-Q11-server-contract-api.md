### Added

- The generated client knows the members `state_cause`, `gap_from_seq` and `gap_to_seq` of
  `WebhookSubscription`, and the comments of `createDm`, `leaveDm` and `listMyDms` say that the
  server does not serve them yet.
- The operation `startViewAs` and the schema `ViewAsStart` of the API (the stored "View as
  person" of a console session); `cursor`, `limit` and `next_cursor` on `getThreadCosts` and
  `listMyNotificationPreferences`.

### Deprecated

- `cols` and `rows` of `TerminalSessionOpen` and `TerminalSessionAttach` are deprecated and
  optional; the server ignores them.
