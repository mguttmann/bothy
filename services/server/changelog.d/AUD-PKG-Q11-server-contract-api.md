### Added

- `WebhookSubscription` names why the server disabled or paused a subscription: `state_cause`
  (`gone`, `max_consecutive_failures`, `retry_max_age`, `gap`, `max_pending`, `app_uninstalled`)
  and, for a gap, the lost range `gap_from_seq` to `gap_to_seq`. The owner's pause or resume
  clears it. Migrations 00131 and 00132 add the three nullable columns and their check.

### Changed

- The action catalogue generator takes the actions an event type or a WebSocket op mentions, on
  which the app subscription check relies, only from the machine fields `receive_action`,
  `action` and `also_actions` of `docs/spec/actions.yaml` (`also_actions` is new for events),
  no longer from the text of chapter 05, and refuses a text that names an action those fields
  lack.
- `createDm`, `leaveDm` and `listMyDms` are marked in the contract with `x-availability: later`
  and say that the server answers `404 not_found` until V3; a gate keeps the mark equal to the
  operations the server does not serve yet.

### Deprecated

- `cols` and `rows` of `TerminalSessionOpen` and `TerminalSessionAttach` are deprecated and no
  longer required: the server never read them, the size travels in the encrypted `start` frame.
